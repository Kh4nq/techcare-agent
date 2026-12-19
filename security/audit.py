"""Append metadata-only audit records; storage failure must abort the caller."""
import hashlib
import os
from pathlib import Path
import re

from common.contracts import AuditEvent


def _safe_identifier(value: str) -> str:
    """Keep host identifiers readable; replace unsafe free text with a digest."""
    if (re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", value)
            and not re.search(r"(?i)(sk-|api[_-]?key|secret|bearer|password)", value)):
        return value
    return "sha256:" + hashlib.sha256(value.encode("utf-8")).hexdigest()


class JsonlAudit:
    def __init__(self, path: Path):
        self.path = path

    def append(self, event: AuditEvent) -> None:
        # Revalidate even model_construct/model_copy inputs before touching the file.
        try:
            record = AuditEvent.model_validate(event.model_dump(mode="json"))
            if not re.fullmatch(r"[a-f0-9]{64}", record.arguments_digest):
                raise ValueError
            record = record.model_copy(update={
                field: _safe_identifier(getattr(record, field))
                for field in ("event_id", "run_id", "session_id", "call_id", "tool")
            })
            payload = record.model_dump_json() + "\n"
        except (TypeError, ValueError):
            raise ValueError("Invalid audit metadata") from None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8", newline="\n") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
        except OSError:
            # Do not expose paths or raw storage exceptions to the agent.
            raise OSError("Audit persistence failed; operation must stop") from None
