from pathlib import Path
from common.contracts import InventoryItem, Order, SessionContext, SupportTicket, TicketDraft, ToolResult
from common.errors import FeatureNotImplemented


class SQLiteBusinessStore:
    def __init__(self, database_path: Path, seed_dir: Path):
        self.database_path, self.seed_dir = database_path, seed_dir

    def initialize(self) -> None:
        raise FeatureNotImplemented("TODO-M02-BUSINESS-INIT")

    def get_order(self, order_id: str, context: SessionContext) -> ToolResult[Order]:
        raise FeatureNotImplemented("TODO-M02-ORDER")

    def get_inventory(self, product_id: str) -> ToolResult[InventoryItem]:
        raise FeatureNotImplemented("TODO-M02-INVENTORY")

    def create_ticket(self, draft: TicketDraft, context: SessionContext) -> ToolResult[SupportTicket]:
        raise FeatureNotImplemented("TODO-M02-TICKET")
