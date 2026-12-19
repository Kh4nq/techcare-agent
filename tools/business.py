"""SQLite-backed business store for orders, inventory, and support tickets."""
from contextlib import closing
from datetime import date, datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sqlite3
from uuid import uuid4

from common.contracts import (
    CustomerIdentity,
    ErrorCode,
    InventoryItem,
    Order,
    OrderLine,
    SessionContext,
    SupportTicket,
    TicketDraft,
    ToolResult,
)

_ORDER_ID_PATTERN = re.compile(r"^TC[0-9]{4}$")
_PRODUCT_ID_PATTERN = re.compile(r"^SKU[0-9]{3}$")


def _parse_utc(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _ticket_payload_digest(draft: TicketDraft) -> str:
    payload = {
        "subject": draft.subject,
        "description": draft.description,
        "order_id": draft.order_id,
    }
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def _row_to_ticket(row: sqlite3.Row) -> SupportTicket:
    return SupportTicket(
        ticket_id=row["ticket_id"],
        customer_id=row["customer_id"],
        draft=TicketDraft(
            subject=row["subject"],
            description=row["description"],
            order_id=row["order_id"],
            idempotency_key=row["idempotency_key"],
        ),
        status=row["status"],
        created_at=_parse_utc(row["created_at"]),
    )

_SCHEMA_STATEMENTS = (
    """
    CREATE TABLE IF NOT EXISTS customers (
        customer_id TEXT PRIMARY KEY,
        phone TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS inventory (
        product_id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        stock INTEGER NOT NULL CHECK (stock >= 0),
        price_vnd INTEGER NOT NULL CHECK (price_vnd >= 0)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS orders (
        order_id TEXT PRIMARY KEY,
        customer_id TEXT NOT NULL REFERENCES customers(customer_id),
        status TEXT NOT NULL CHECK (status IN ('processing', 'shipping', 'delivered', 'cancelled')),
        placed_on TEXT NOT NULL,
        delivered_on TEXT,
        total_vnd INTEGER NOT NULL CHECK (total_vnd >= 0)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS order_items (
        order_id TEXT NOT NULL REFERENCES orders(order_id) ON DELETE CASCADE,
        line_no INTEGER NOT NULL CHECK (line_no >= 0),
        product_id TEXT NOT NULL REFERENCES inventory(product_id),
        quantity INTEGER NOT NULL CHECK (quantity > 0),
        unit_price_vnd INTEGER NOT NULL CHECK (unit_price_vnd >= 0),
        PRIMARY KEY (order_id, line_no)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS tickets (
        ticket_id TEXT PRIMARY KEY,
        customer_id TEXT NOT NULL REFERENCES customers(customer_id),
        order_id TEXT REFERENCES orders(order_id),
        subject TEXT NOT NULL,
        description TEXT NOT NULL,
        idempotency_key TEXT NOT NULL,
        payload_digest TEXT NOT NULL,
        status TEXT NOT NULL CHECK (status IN ('open', 'closed')),
        created_at TEXT NOT NULL,
        UNIQUE (customer_id, idempotency_key)
    )
    """,
)


class SQLiteBusinessStore:
    """Local SQLite persistence for TechCare orders, inventory, and tickets."""

    def __init__(self, database_path: Path, seed_dir: Path):
        self.database_path = Path(database_path)
        self.seed_dir = Path(seed_dir)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _load_seed(self, filename: str, schema: type) -> list:
        raw_items = json.loads((self.seed_dir / filename).read_text(encoding="utf-8"))
        return [schema.model_validate(item) for item in raw_items]

    def initialize(self) -> None:
        """Create required tables and seed fixture data only when the database is empty."""
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as connection, connection:
            for statement in _SCHEMA_STATEMENTS:
                connection.execute(statement)

            table_counts = (
                connection.execute("SELECT COUNT(*) FROM customers").fetchone()[0],
                connection.execute("SELECT COUNT(*) FROM inventory").fetchone()[0],
                connection.execute("SELECT COUNT(*) FROM orders").fetchone()[0],
            )
            if any(count > 0 for count in table_counts):
                return

            customers: list[CustomerIdentity] = self._load_seed("customers.json", CustomerIdentity)
            inventory: list[InventoryItem] = self._load_seed("inventory.json", InventoryItem)
            orders: list[Order] = self._load_seed("orders.json", Order)

            if len(inventory) < 10:
                raise ValueError("Seed inventory must contain at least 10 products.")
            if len(orders) < 20:
                raise ValueError("Seed orders must contain at least 20 orders.")

            connection.executemany(
                "INSERT INTO customers (customer_id, phone) VALUES (?, ?)",
                [(customer.customer_id, customer.phone) for customer in customers],
            )
            connection.executemany(
                """
                INSERT INTO inventory (product_id, name, stock, price_vnd)
                VALUES (?, ?, ?, ?)
                """,
                [
                    (item.product_id, item.name, item.stock, item.price_vnd)
                    for item in inventory
                ],
            )
            connection.executemany(
                """
                INSERT INTO orders (order_id, customer_id, status, placed_on, delivered_on, total_vnd)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        order.order_id,
                        order.customer_id,
                        order.status,
                        order.placed_on.isoformat(),
                        order.delivered_on.isoformat() if order.delivered_on else None,
                        order.total_vnd,
                    )
                    for order in orders
                ],
            )
            order_lines = [
                (order.order_id, line_no, line.product_id, line.quantity, line.unit_price_vnd)
                for order in orders
                for line_no, line in enumerate(order.items)
            ]
            connection.executemany(
                """
                INSERT INTO order_items (order_id, line_no, product_id, quantity, unit_price_vnd)
                VALUES (?, ?, ?, ?, ?)
                """,
                order_lines,
            )

    def get_order(self, order_id: str, context: SessionContext) -> ToolResult[Order]:
        """Fetch one order scoped to the current host-provided customer identity."""
        if not isinstance(order_id, str) or not _ORDER_ID_PATTERN.fullmatch(order_id):
            return ToolResult[Order](
                ok=False,
                error=ErrorCode.INVALID_INPUT,
                hint="Order ID must match TC followed by 4 digits, for example TC1001.",
            )

        if not self.database_path.exists():
            return ToolResult[Order](
                ok=False,
                error=ErrorCode.INTERNAL,
                hint="Business store is unavailable or uninitialized.",
            )

        try:
            with closing(self._connect()) as connection:
                order_row = connection.execute(
                    """
                    SELECT order_id, customer_id, status, placed_on, delivered_on, total_vnd
                    FROM orders
                    WHERE order_id = ?
                    """,
                    (order_id,),
                ).fetchone()
                if order_row is None:
                    return ToolResult[Order](
                        ok=False,
                        error=ErrorCode.NOT_FOUND,
                        hint="Order not found. Ask the customer to verify the order ID.",
                    )

                if order_row["customer_id"] != context.customer.customer_id:
                    return ToolResult[Order](
                        ok=False,
                        error=ErrorCode.FORBIDDEN,
                        hint="Order does not belong to the current customer.",
                    )

                item_rows = connection.execute(
                    """
                    SELECT product_id, quantity, unit_price_vnd
                    FROM order_items
                    WHERE order_id = ?
                    ORDER BY line_no ASC
                    """,
                    (order_id,),
                ).fetchall()
        except sqlite3.Error:
            return ToolResult[Order](
                ok=False,
                error=ErrorCode.INTERNAL,
                hint="Business store is unavailable or uninitialized.",
            )

        order = Order(
            order_id=order_row["order_id"],
            customer_id=order_row["customer_id"],
            status=order_row["status"],
            placed_on=date.fromisoformat(order_row["placed_on"]),
            delivered_on=(
                date.fromisoformat(order_row["delivered_on"])
                if order_row["delivered_on"] is not None
                else None
            ),
            items=[
                OrderLine(
                    product_id=row["product_id"],
                    quantity=row["quantity"],
                    unit_price_vnd=row["unit_price_vnd"],
                )
                for row in item_rows
            ],
            total_vnd=order_row["total_vnd"],
        )
        return ToolResult[Order](ok=True, data=order)

    def get_inventory(self, product_id: str) -> ToolResult[InventoryItem]:
        """Fetch current stock and price for one product SKU."""
        if not isinstance(product_id, str) or not _PRODUCT_ID_PATTERN.fullmatch(product_id):
            return ToolResult[InventoryItem](
                ok=False,
                error=ErrorCode.INVALID_INPUT,
                hint="Product ID must match SKU followed by 3 digits, for example SKU001.",
            )

        if not self.database_path.exists():
            return ToolResult[InventoryItem](
                ok=False,
                error=ErrorCode.INTERNAL,
                hint="Business store is unavailable or uninitialized.",
            )

        try:
            with closing(self._connect()) as connection:
                row = connection.execute(
                    """
                    SELECT product_id, name, stock, price_vnd
                    FROM inventory
                    WHERE product_id = ?
                    """,
                    (product_id,),
                ).fetchone()
        except sqlite3.Error:
            return ToolResult[InventoryItem](
                ok=False,
                error=ErrorCode.INTERNAL,
                hint="Business store is unavailable or uninitialized.",
            )

        if row is None:
            return ToolResult[InventoryItem](
                ok=False,
                error=ErrorCode.NOT_FOUND,
                hint="Product SKU not found. Ask the customer to verify the product ID.",
            )

        item = InventoryItem(
            product_id=row["product_id"],
            name=row["name"],
            stock=row["stock"],
            price_vnd=row["price_vnd"],
        )
        return ToolResult[InventoryItem](ok=True, data=item)

    def create_ticket(self, draft: TicketDraft, context: SessionContext) -> ToolResult[SupportTicket]:
        """Create a customer-scoped support ticket idempotently using `(customer_id, idempotency_key)`."""
        if not draft.subject.strip() or not draft.description.strip() or not draft.idempotency_key.strip():
            return ToolResult[SupportTicket](
                ok=False,
                error=ErrorCode.INVALID_INPUT,
                hint="Ticket subject, description, and idempotency_key must not be blank.",
            )

        if not self.database_path.exists():
            return ToolResult[SupportTicket](
                ok=False,
                error=ErrorCode.INTERNAL,
                hint="Business store is unavailable or uninitialized.",
            )

        customer_id = context.customer.customer_id
        payload_digest = _ticket_payload_digest(draft)
        created_at = context.now.astimezone(timezone.utc).isoformat()
        ticket_id = f"TKT-{uuid4().hex[:8].upper()}"

        try:
            with closing(self._connect()) as connection, connection:
                customer_row = connection.execute(
                    "SELECT customer_id FROM customers WHERE customer_id = ?",
                    (customer_id,),
                ).fetchone()
                if customer_row is None:
                    return ToolResult[SupportTicket](
                        ok=False,
                        error=ErrorCode.NOT_FOUND,
                        hint="Customer record not found. Verify the active customer session.",
                    )

                if draft.order_id is not None:
                    order_row = connection.execute(
                        "SELECT customer_id FROM orders WHERE order_id = ?",
                        (draft.order_id,),
                    ).fetchone()
                    if order_row is None:
                        return ToolResult[SupportTicket](
                            ok=False,
                            error=ErrorCode.NOT_FOUND,
                            hint="Order not found. Ask the customer to verify the order ID.",
                        )
                    if order_row["customer_id"] != customer_id:
                        return ToolResult[SupportTicket](
                            ok=False,
                            error=ErrorCode.FORBIDDEN,
                            hint="Order does not belong to the current customer.",
                        )

                # Read back before writing so timeout retries never duplicate tickets.
                existing = connection.execute(
                    """
                    SELECT ticket_id, customer_id, order_id, subject, description,
                           idempotency_key, payload_digest, status, created_at
                    FROM tickets
                    WHERE customer_id = ? AND idempotency_key = ?
                    """,
                    (customer_id, draft.idempotency_key),
                ).fetchone()
                if existing is not None:
                    if existing["payload_digest"] == payload_digest:
                        return ToolResult[SupportTicket](ok=True, data=_row_to_ticket(existing))
                    return ToolResult[SupportTicket](
                        ok=False,
                        error=ErrorCode.CONFLICT,
                        hint="Idempotency key was already used for a different ticket payload.",
                    )

                try:
                    connection.execute(
                        """
                        INSERT INTO tickets (
                            ticket_id, customer_id, order_id, subject, description,
                            idempotency_key, payload_digest, status, created_at
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            ticket_id,
                            customer_id,
                            draft.order_id,
                            draft.subject,
                            draft.description,
                            draft.idempotency_key,
                            payload_digest,
                            "open",
                            created_at,
                        ),
                    )
                except sqlite3.IntegrityError:
                    # Handle concurrent writers racing on the unique idempotency constraint.
                    concurrent = connection.execute(
                        """
                        SELECT ticket_id, customer_id, order_id, subject, description,
                               idempotency_key, payload_digest, status, created_at
                        FROM tickets
                        WHERE customer_id = ? AND idempotency_key = ?
                        """,
                        (customer_id, draft.idempotency_key),
                    ).fetchone()
                    if concurrent is not None:
                        if concurrent["payload_digest"] == payload_digest:
                            return ToolResult[SupportTicket](ok=True, data=_row_to_ticket(concurrent))
                        return ToolResult[SupportTicket](
                            ok=False,
                            error=ErrorCode.CONFLICT,
                            hint="Idempotency key was already used for a different ticket payload.",
                        )
                    return ToolResult[SupportTicket](
                        ok=False,
                        error=ErrorCode.CONFLICT,
                        hint="Ticket could not be saved due to a database constraint conflict.",
                    )

                stored_row = connection.execute(
                    """
                    SELECT ticket_id, customer_id, order_id, subject, description,
                           idempotency_key, payload_digest, status, created_at
                    FROM tickets
                    WHERE customer_id = ? AND idempotency_key = ?
                    """,
                    (customer_id, draft.idempotency_key),
                ).fetchone()
        except sqlite3.Error:
            return ToolResult[SupportTicket](
                ok=False,
                error=ErrorCode.INTERNAL,
                hint="Business store is unavailable or uninitialized.",
            )

        if stored_row is None:
            return ToolResult[SupportTicket](
                ok=False,
                error=ErrorCode.INTERNAL,
                hint="Business store failed to read back the created ticket.",
            )

        return ToolResult[SupportTicket](ok=True, data=_row_to_ticket(stored_row))
