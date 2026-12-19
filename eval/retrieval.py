"""M03: offline macro Recall@3 evaluation over the golden retrieval dataset."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from pydantic import ValidationError

from common.config import ROOT, Settings
from common.contracts import ErrorCode, GoldenCase
from common.errors import TechCareError
from common.ports import Retriever

TOP_K = 3
REPORT_FILENAME = "retrieval.json"


def _load_golden(golden_path: Path) -> tuple[list[GoldenCase], str]:
    """Read, hash, and validate golden retrieval cases from a UTF-8 JSON file."""
    if not golden_path.exists():
        raise TechCareError(ErrorCode.NOT_FOUND, "Golden dataset file not found")
    if not golden_path.is_file():
        raise TechCareError(ErrorCode.INVALID_INPUT, "Golden dataset path is not a file")
    try:
        raw_bytes = golden_path.read_bytes()
    except OSError:
        raise TechCareError(ErrorCode.INVALID_INPUT, "Could not read golden dataset file") from None

    golden_sha256 = hashlib.sha256(raw_bytes).hexdigest()
    try:
        payload = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise TechCareError(
            ErrorCode.INVALID_INPUT, "Golden dataset must be valid UTF-8 JSON"
        ) from None

    if not isinstance(payload, list):
        raise TechCareError(ErrorCode.INVALID_INPUT, "Golden dataset must be a JSON list")
    if not payload:
        raise TechCareError(ErrorCode.INVALID_INPUT, "Golden dataset must not be empty")

    cases: list[GoldenCase] = []
    seen_ids: set[str] = set()
    for index, item in enumerate(payload):
        try:
            case = GoldenCase.model_validate(item)
        except ValidationError:
            raise TechCareError(
                ErrorCode.INVALID_INPUT, f"Invalid golden case at index {index}"
            ) from None
        if not case.id.strip():
            raise TechCareError(
                ErrorCode.INVALID_INPUT, f"Blank golden case id at index {index}"
            )
        if case.id in seen_ids:
            raise TechCareError(
                ErrorCode.INVALID_INPUT, f"Duplicate golden case id at index {index}"
            )
        if not case.question.strip():
            raise TechCareError(
                ErrorCode.INVALID_INPUT, f"Blank golden question at index {index}"
            )
        seen_ids.add(case.id)
        cases.append(case)

    return cases, golden_sha256


def evaluate_recall(retriever: Retriever, golden_path: Path) -> dict:
    """Measure macro Recall@3 from actual top-3 retriever hits."""
    cases, golden_sha256 = _load_golden(golden_path)
    per_query: list[dict] = []
    recalls: list[float] = []

    for case in cases:
        hits = list(retriever.search(case.question, top_k=TOP_K))
        top3_ids = {hit.chunk.chunk_id for hit in hits[:TOP_K]}
        gold_ids = set(case.relevant_chunks)
        recall_at_3 = len(gold_ids & top3_ids) / len(gold_ids)
        recalls.append(recall_at_3)
        per_query.append(
            {
                "case_id": case.id,
                "query": case.question,
                "relevant_chunks": list(case.relevant_chunks),
                "hits": [
                    {"chunk_id": hit.chunk.chunk_id, "score": float(hit.score)}
                    for hit in hits
                ],
                "recall_at_3": recall_at_3,
            }
        )

    macro_recall = sum(recalls) / len(recalls)
    return {
        "metric": "macro_recall_at_3",
        "k": TOP_K,
        "case_count": len(per_query),
        "macro_recall_at_3": macro_recall,
        "golden_sha256": golden_sha256,
        "per_query": per_query,
    }


def _next_run_dir(output_root: Path) -> Path:
    """Create and return a fresh UTC-timestamped run directory without overwriting old runs."""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output_root.mkdir(parents=True, exist_ok=True)
    candidate = output_root / timestamp
    suffix = 2
    while candidate.exists():
        candidate = output_root / f"{timestamp}-{suffix}"
        suffix += 1
    candidate.mkdir(parents=True, exist_ok=False)
    return candidate


def _write_report(report: dict, output_root: Path) -> Path:
    """Write a retrieval report JSON file to a new timestamped directory."""
    run_dir = _next_run_dir(output_root)
    report_path = run_dir / REPORT_FILENAME
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return report_path


def main() -> int:
    """Run offline macro Recall@3 evaluation with LocalRetriever over data/policies."""
    from rag.retriever import LocalRetriever

    try:
        settings = Settings()
        corpus = settings.resolve(Path("data/policies"))
        golden = ROOT / "eval/golden.json"
        retriever = LocalRetriever()
        chunks = retriever.ingest(corpus)
        report = evaluate_recall(retriever, golden)
        report["backend"] = "bm25"
        report["chunk_count"] = len(chunks)
        report["corpus_sha256"] = hashlib.sha256(
            "".join(c.model_dump_json() for c in chunks).encode()
        ).hexdigest()
        output_root = settings.resolve(settings.runs_dir / "m03-retrieval")
        report_path = _write_report(report, output_root)
    except TechCareError as exc:
        print(f"{exc.code.value}: {exc.hint}")
        return 2

    print(f"report_path={report_path}")
    print(f"macro_recall_at_3={report['macro_recall_at_3']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
