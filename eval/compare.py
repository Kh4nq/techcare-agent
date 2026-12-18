"""Compare measured results, refusing incomplete or mismatched datasets."""
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from common.contracts import EvalResult


def compare(before: Path, after: Path) -> dict:
    summaries = [json.loads((p / "summary.json").read_text(encoding="utf-8")) for p in [before, after]]
    manifests = [json.loads((p / "manifest.json").read_text(encoding="utf-8")) for p in [before, after]]
    if any(summaries[0][key] != summaries[1][key] for key in ["mode", "k", "case_count"]):
        raise ValueError("Cannot compare different modes, k or case counts")
    if manifests[0]["cases_sha256"] != manifests[1]["cases_sha256"]:
        raise ValueError("Cases changed; run a new paired baseline")
    if summaries[0]["k"] < 3 or summaries[0]["case_count"] != 10:
        raise ValueError("Expected 10 cases and k >= 3")
    groups = []
    for path, summary in zip([before, after], summaries):
        rows = [EvalResult.model_validate_json(line) for line in (path / "results.jsonl").read_text(encoding="utf-8").splitlines()]
        if any(r.status not in {"passed", "failed"} for r in rows):
            raise ValueError("No regression conclusion from incomplete scaffold results")
        if summary.get("feature_metrics") is None or summary["counts"] != dict(Counter(r.status for r in rows)):
            raise ValueError("Missing metrics or inconsistent verdict counts")
        if any(r.mode != summary["mode"] for r in rows):
            raise ValueError("Mixed evaluation modes")
        if any(r.status == "passed" and (not r.checks or not all(r.checks.values())) for r in rows):
            raise ValueError("Passing verdict without successful checks")
        group = defaultdict(list)
        for row in rows:
            group[row.case_id].append(row)
        expected_k = summaries[0]["k"]
        if len(group) != summaries[0]["case_count"] or any(
            len(v) != expected_k or {r.repetition for r in v} != set(range(1, expected_k + 1)) for v in group.values()
        ):
            raise ValueError("Missing or duplicate evaluation repetitions")
        groups.append({key: sum(r.status == "passed" for r in value) for key, value in group.items()})
    if groups[0].keys() != groups[1].keys():
        raise ValueError("Case identities differ")
    return {"mode": summaries[0]["mode"], "k": summaries[0]["k"], "before": groups[0], "after": groups[1],
            "regressions": [key for key in groups[0] if groups[1][key] < groups[0][key]]}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(compare(args.before, args.after), ensure_ascii=False, indent=2))
    except ValueError as exc:
        print(str(exc))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
