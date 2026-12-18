"""M01 owns model/tool/verifier traces; M04 owns security audit."""
from pathlib import Path
from common.contracts import TraceSpan


class JsonlTrace:
    def __init__(self, path: Path):
        self.path = path

    def append(self, span: TraceSpan) -> None:
        # Payloads must be sanitized at the caller; no raw provider exceptions.
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as stream:
            stream.write(span.model_dump_json() + "\n")
