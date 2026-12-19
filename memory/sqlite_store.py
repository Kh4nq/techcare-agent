"""SQLite-backed customer memory store with host-enforced provenance and audit logging."""
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sqlite3
from typing import Literal
from uuid import uuid4

from common.contracts import (
    AuditEvent,
    CustomerId,
    ErrorCode,
    MemoryFact,
    SessionContext,
    SideEffect,
    ToolResult,
)
from common.ports import AuditSink

_CUSTOMER_ID_PATTERN = re.compile(r"^CUS[0-9]{3}$")

_SCHEMA_STATEMENT = """
CREATE TABLE IF NOT EXISTS memory_facts (
    customer_id TEXT NOT NULL,
    fact_key TEXT NOT NULL,
    fact_value TEXT NOT NULL,
    source TEXT NOT NULL,
    source_session_id TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (customer_id, fact_key)
)
"""


def _parse_utc(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _row_to_fact(row: sqlite3.Row) -> MemoryFact:
    return MemoryFact(
        customer_id=row["customer_id"],
        key=row["fact_key"],
        value=row["fact_value"],
        source=row["source"],
        source_session_id=row["source_session_id"],
        updated_at=_parse_utc(row["updated_at"]),
    )


def _digest_fact(fact: MemoryFact) -> str:
    payload = {"customer_id": fact.customer_id, "key": fact.key, "value": fact.value}
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


class SQLiteMemoryStore:
    """Customer-scoped SQLite memory store preserving provenance and timestamps."""

    def __init__(self, database_path: Path, *, audit: AuditSink):
        self.audit = audit
        self.database_path = Path(database_path)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _record_audit(
        self,
        *,
        context: SessionContext,
        outcome: Literal["attempt", "denied", "success", "error"],
        call_id: str,
        arguments_digest: str,
        error: ErrorCode | None = None,
    ) -> None:
        self.audit.append(
            AuditEvent(
                event_id=str(uuid4()),
                run_id=context.run_id,
                session_id=context.session_id,
                customer_id=context.customer.customer_id,
                tool="remember_fact",
                side_effect=SideEffect.REVERSIBLE_WRITE,
                outcome=outcome,
                call_id=call_id,
                arguments_digest=arguments_digest,
                error=error,
                tainted=False,
            )
        )

    def initialize(self) -> None:
        """Create the memory table if missing without resetting existing facts."""
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as connection, connection:
            connection.execute(_SCHEMA_STATEMENT)

    def remember(self, fact: MemoryFact, context: SessionContext) -> ToolResult[MemoryFact]:
        """Upsert a customer fact with host-bound provenance and fail-closed audit."""
        call_id = f"mem-{uuid4().hex}"
        digest = _digest_fact(fact)

        if fact.customer_id != context.customer.customer_id:
            self._record_audit(
                context=context,
                outcome="denied",
                call_id=call_id,
                arguments_digest=digest,
                error=ErrorCode.FORBIDDEN,
            )
            return ToolResult[MemoryFact](
                ok=False,
                error=ErrorCode.FORBIDDEN,
                hint="Cannot store memory facts for a different customer.",
            )

        # Provenance and timestamp are always bound by the host, never model input.
        host_fact = MemoryFact(
            customer_id=context.customer.customer_id,
            key=fact.key,
            value=fact.value,
            source=f"host_session:{context.session_id}",
            source_session_id=context.session_id,
            updated_at=context.now.astimezone(timezone.utc),
        )

        # Audit attempt must succeed before any database write begins.
        self._record_audit(
            context=context,
            outcome="attempt",
            call_id=call_id,
            arguments_digest=digest,
        )

        if not self.database_path.exists():
            self._record_audit(
                context=context,
                outcome="error",
                call_id=call_id,
                arguments_digest=digest,
                error=ErrorCode.INTERNAL,
            )
            return ToolResult[MemoryFact](
                ok=False,
                error=ErrorCode.INTERNAL,
                hint="Memory store is unavailable or uninitialized.",
            )

        try:
            with closing(self._connect()) as connection, connection:
                existing = connection.execute(
                    """
                    SELECT customer_id, fact_key, fact_value, source, source_session_id, updated_at
                    FROM memory_facts
                    WHERE customer_id = ? AND fact_key = ?
                    """,
                    (host_fact.customer_id, host_fact.key),
                ).fetchone()

                should_write = existing is None or host_fact.updated_at >= _parse_utc(
                    existing["updated_at"]
                )
                if should_write:
                    connection.execute(
                        """
                        INSERT INTO memory_facts (
                            customer_id, fact_key, fact_value, source, source_session_id, updated_at
                        )
                        VALUES (?, ?, ?, ?, ?, ?)
                        ON CONFLICT(customer_id, fact_key) DO UPDATE SET
                            fact_value = excluded.fact_value,
                            source = excluded.source,
                            source_session_id = excluded.source_session_id,
                            updated_at = excluded.updated_at
                        """,
                        (
                            host_fact.customer_id,
                            host_fact.key,
                            host_fact.value,
                            host_fact.source,
                            host_fact.source_session_id,
                            host_fact.updated_at.isoformat(),
                        ),
                    )

                stored_row = connection.execute(
                    """
                    SELECT customer_id, fact_key, fact_value, source, source_session_id, updated_at
                    FROM memory_facts
                    WHERE customer_id = ? AND fact_key = ?
                    """,
                    (host_fact.customer_id, host_fact.key),
                ).fetchone()
        except sqlite3.Error:
            self._record_audit(
                context=context,
                outcome="error",
                call_id=call_id,
                arguments_digest=digest,
                error=ErrorCode.INTERNAL,
            )
            return ToolResult[MemoryFact](
                ok=False,
                error=ErrorCode.INTERNAL,
                hint="Memory store is unavailable or uninitialized.",
            )

        if stored_row is None:
            self._record_audit(
                context=context,
                outcome="error",
                call_id=call_id,
                arguments_digest=digest,
                error=ErrorCode.INTERNAL,
            )
            return ToolResult[MemoryFact](
                ok=False,
                error=ErrorCode.INTERNAL,
                hint="Memory store failed to read back the written fact.",
            )

        stored_fact = _row_to_fact(stored_row)
        self._record_audit(
            context=context,
            outcome="success",
            call_id=call_id,
            arguments_digest=digest,
        )
        return ToolResult[MemoryFact](ok=True, data=stored_fact)

    def recall(
        self,
        customer_id: CustomerId,
        keys: list[str] | None,
        context: SessionContext,
    ) -> ToolResult[list[MemoryFact]]:
        """Retrieve scoped memory facts for the current customer."""
        if not isinstance(customer_id, str) or not _CUSTOMER_ID_PATTERN.fullmatch(customer_id):
            return ToolResult[list[MemoryFact]](
                ok=False,
                error=ErrorCode.INVALID_INPUT,
                hint="Customer ID must match CUS followed by 3 digits, for example CUS001.",
            )

        if customer_id != context.customer.customer_id:
            return ToolResult[list[MemoryFact]](
                ok=False,
                error=ErrorCode.FORBIDDEN,
                hint="Cannot recall memory facts for a different customer.",
            )

        if keys is not None and any(not isinstance(key, str) or not key for key in keys):
            return ToolResult[list[MemoryFact]](
                ok=False,
                error=ErrorCode.INVALID_INPUT,
                hint="Memory keys filter must contain only non-empty strings.",
            )

        if not self.database_path.exists():
            return ToolResult[list[MemoryFact]](
                ok=False,
                error=ErrorCode.INTERNAL,
                hint="Memory store is unavailable or uninitialized.",
            )

        if keys is not None and len(keys) == 0:
            return ToolResult[list[MemoryFact]](ok=True, data=[])

        try:
            with closing(self._connect()) as connection:
                if keys is None:
                    rows = connection.execute(
                        """
                        SELECT customer_id, fact_key, fact_value, source, source_session_id, updated_at
                        FROM memory_facts
                        WHERE customer_id = ?
                        ORDER BY updated_at DESC, fact_key ASC
                        """,
                        (customer_id,),
                    ).fetchall()
                else:
                    placeholders = ", ".join("?" for _ in keys)
                    rows = connection.execute(
                        f"""
                        SELECT customer_id, fact_key, fact_value, source, source_session_id, updated_at
                        FROM memory_facts
                        WHERE customer_id = ? AND fact_key IN ({placeholders})
                        ORDER BY updated_at DESC, fact_key ASC
                        """,
                        (customer_id, *keys),
                    ).fetchall()
        except sqlite3.Error:
            return ToolResult[list[MemoryFact]](
                ok=False,
                error=ErrorCode.INTERNAL,
                hint="Memory store is unavailable or uninitialized.",
            )

        return ToolResult[list[MemoryFact]](ok=True, data=[_row_to_fact(row) for row in rows])
