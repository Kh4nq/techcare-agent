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
_SQLITE_TIMEOUT_SECONDS = 5.0
_UNAVAILABLE_HINT = "Memory store is unavailable or uninitialized."
_UTC_FORMAT = "%Y-%m-%dT%H:%M:%S.%fZ"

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

_UPSERT_STATEMENT = """
INSERT INTO memory_facts (
    customer_id, fact_key, fact_value, source, source_session_id, updated_at
)
VALUES (?, ?, ?, ?, ?, ?)
ON CONFLICT(customer_id, fact_key) DO UPDATE SET
    fact_value = excluded.fact_value,
    source = excluded.source,
    source_session_id = excluded.source_session_id,
    updated_at = excluded.updated_at
WHERE excluded.updated_at >= memory_facts.updated_at
"""


def _format_utc(value: datetime) -> str:
    # Fixed-width UTC ISO-8601 ensures exact SQLite lexicographical timestamp ordering.
    return value.astimezone(timezone.utc).strftime(_UTC_FORMAT)


def _parse_utc(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed.astimezone(timezone.utc)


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
        connection = sqlite3.connect(self.database_path, timeout=_SQLITE_TIMEOUT_SECONDS)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 5000")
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

    def _fail_remember(
        self,
        *,
        context: SessionContext,
        outcome: Literal["denied", "error"],
        call_id: str,
        arguments_digest: str,
        error: ErrorCode,
        hint: str,
    ) -> ToolResult[MemoryFact]:
        self._record_audit(
            context=context,
            outcome=outcome,
            call_id=call_id,
            arguments_digest=arguments_digest,
            error=error,
        )
        return ToolResult[MemoryFact](ok=False, error=error, hint=hint)

    def initialize(self) -> None:
        """Create the memory table if missing without resetting existing facts."""
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as connection, connection:
            connection.execute(_SCHEMA_STATEMENT)

    def remember(self, fact: MemoryFact, context: SessionContext) -> ToolResult[MemoryFact]:
        """Upsert a customer fact atomically with host-bound provenance and fail-closed audit."""
        call_id = f"mem-{uuid4().hex}"
        digest = _digest_fact(fact)

        if not fact.key.strip():
            return self._fail_remember(
                context=context,
                outcome="denied",
                call_id=call_id,
                arguments_digest=digest,
                error=ErrorCode.INVALID_INPUT,
                hint="Memory fact key must not be blank.",
            )

        if fact.customer_id != context.customer.customer_id:
            return self._fail_remember(
                context=context,
                outcome="denied",
                call_id=call_id,
                arguments_digest=digest,
                error=ErrorCode.FORBIDDEN,
                hint="Cannot store memory facts for a different customer.",
            )

        # Provenance and timestamp are always bound by the host, never model input.
        host_timestamp = _format_utc(context.now)
        host_source = f"host_session:{context.session_id}"

        # Audit attempt must succeed before any database write begins.
        self._record_audit(
            context=context,
            outcome="attempt",
            call_id=call_id,
            arguments_digest=digest,
        )

        if not self.database_path.exists():
            return self._fail_remember(
                context=context,
                outcome="error",
                call_id=call_id,
                arguments_digest=digest,
                error=ErrorCode.INTERNAL,
                hint=_UNAVAILABLE_HINT,
            )

        try:
            with closing(self._connect()) as connection, connection:
                connection.execute(
                    _UPSERT_STATEMENT,
                    (
                        context.customer.customer_id,
                        fact.key,
                        fact.value,
                        host_source,
                        context.session_id,
                        host_timestamp,
                    ),
                )
                stored_row = connection.execute(
                    """
                    SELECT customer_id, fact_key, fact_value, source, source_session_id, updated_at
                    FROM memory_facts
                    WHERE customer_id = ? AND fact_key = ?
                    """,
                    (context.customer.customer_id, fact.key),
                ).fetchone()
            if stored_row is None:
                return self._fail_remember(
                    context=context,
                    outcome="error",
                    call_id=call_id,
                    arguments_digest=digest,
                    error=ErrorCode.INTERNAL,
                    hint="Memory store failed to read back the written fact.",
                )
            stored_fact = _row_to_fact(stored_row)
        except (sqlite3.Error, ValueError):
            return self._fail_remember(
                context=context,
                outcome="error",
                call_id=call_id,
                arguments_digest=digest,
                error=ErrorCode.INTERNAL,
                hint=_UNAVAILABLE_HINT,
            )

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
        if keys is not None and (not isinstance(keys, list)
                                 or any(not isinstance(key, str) or not key.strip() for key in keys)):
            return ToolResult[list[MemoryFact]](
                ok=False,
                error=ErrorCode.INVALID_INPUT,
                hint="Memory keys filter must contain only non-empty strings.",
            )
        if not self.database_path.exists():
            return ToolResult[list[MemoryFact]](ok=False, error=ErrorCode.INTERNAL, hint=_UNAVAILABLE_HINT)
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
            facts = [_row_to_fact(row) for row in rows]
        except (sqlite3.Error, ValueError):
            return ToolResult[list[MemoryFact]](ok=False, error=ErrorCode.INTERNAL, hint=_UNAVAILABLE_HINT)

        return ToolResult[list[MemoryFact]](ok=True, data=facts)
