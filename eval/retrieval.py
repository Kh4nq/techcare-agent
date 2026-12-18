"""M03: retrieval metric must come from actual top-3 hits."""
from pathlib import Path
from common.errors import FeatureNotImplemented
from common.ports import Retriever


def evaluate_recall(retriever: Retriever, golden_path: Path) -> dict:
    raise FeatureNotImplemented("TODO-M03-RECALL3")


if __name__ == "__main__":
    print("TODO-M03-RECALL3: Recall@3 pending; no measured retrieval results")
    raise SystemExit(2)
