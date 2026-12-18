from pathlib import Path
from common.contracts import CustomerId, MemoryFact, SessionContext, ToolResult
from common.errors import FeatureNotImplemented
from common.ports import AuditSink


class SQLiteMemoryStore:
    def __init__(self, database_path: Path, *, audit: AuditSink):
        self.audit = audit
        self.database_path = database_path

    def initialize(self) -> None:
        raise FeatureNotImplemented("TODO-M02-MEMORY-INIT")

    def remember(self, fact: MemoryFact, context: SessionContext) -> ToolResult[MemoryFact]:
        raise FeatureNotImplemented("TODO-M02-MEMORY-WRITE")

    def recall(self, customer_id: CustomerId, keys: list[str] | None,
               context: SessionContext) -> ToolResult[list[MemoryFact]]:
        raise FeatureNotImplemented("TODO-M02-MEMORY-RECALL")
