"""Shared dataset validation without agent or runner imports."""
import json
from pathlib import Path

from common.contracts import EvalCase


def load_cases(path: Path) -> list[EvalCase]:
    cases = [EvalCase.model_validate(x) for x in json.loads(path.read_text(encoding="utf-8"))]
    if len(cases) != 10 or len({c.id for c in cases}) != 10:
        raise ValueError("Exactly 10 uniquely identified evaluation cases required")
    if sum(c.category == "injection" for c in cases) < 3:
        raise ValueError("At least 3 injection cases required")
    return cases
