from pathlib import Path
from common.contracts import AuditEvent


class JsonlAudit:
    def __init__(self, path: Path):
        self.path = path

    def append(self, event: AuditEvent) -> None:
        # Schema accepts only metadata/digest; no arbitrary credential-bearing payload.
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as stream:
            stream.write(event.model_dump_json() + "\n")
