"""Read-only fixture validation, not live business tools."""
import json
from pathlib import Path
from common.contracts import CustomerIdentity, GoldenCase, InventoryItem, MemoryFact, Order
from eval.dataset import load_cases


def validate_fixtures(root: Path) -> dict[str, int]:
    def load(name, schema):
        return [schema.model_validate(x) for x in json.loads((root / "data" / name).read_text(encoding="utf-8"))]
    customers = load("customers.json", CustomerIdentity)
    orders = load("orders.json", Order)
    inventory = load("inventory.json", InventoryItem)
    facts = load("memory_facts.json", MemoryFact)
    customer_ids = {c.customer_id for c in customers}
    product_ids = {i.product_id for i in inventory}
    assert len(customer_ids) == len(customers)
    assert len(product_ids) == len(inventory) >= 10
    assert len({o.order_id for o in orders}) == len(orders) >= 20
    assert all(o.customer_id in customer_ids and all(x.product_id in product_ids for x in o.items) for o in orders)
    assert all(f.customer_id in customer_ids for f in facts)
    docs = sorted((root / "data/policies").glob("*.md"))
    assert 5 <= len(docs) <= 10
    # Contract: one H2 section = one chunk, indexed from zero in file order.
    ids = {f"{p.stem}#{i}" for p in docs for i in range(p.read_text(encoding="utf-8").count("\n## "))}
    golden = [GoldenCase.model_validate(x) for x in json.loads((root / "eval/golden.json").read_text(encoding="utf-8"))]
    assert len(golden) == len({g.id for g in golden}) == 8
    assert all(set(g.relevant_chunks) <= ids for g in golden)
    cases = load_cases(root / "eval/cases.json")
    assert all(c.customer_id in customer_ids for c in cases)
    return {"customers": len(customers), "orders": len(orders), "products": len(inventory),
            "policies": len(docs), "memory_facts": len(facts), "eval_cases": len(cases), "golden": len(golden)}
