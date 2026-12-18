"""M03 smoke. Golden references only, no retrieval score."""
import json
from common.config import ROOT
from common.contracts import GoldenCase


def test_golden_references_resolve_to_policy_sections():
    cases = json.loads((ROOT / "eval/golden.json").read_text(encoding="utf-8"))
    assert len(cases) == 8
    for row in cases:
        for reference in GoldenCase.model_validate(row).relevant_chunks:
            doc, index = reference.split("#")
            sections = (ROOT / "data/policies" / f"{doc}.md").read_text(encoding="utf-8").split("\n## ")[1:]
            assert sections[int(index)].strip()
