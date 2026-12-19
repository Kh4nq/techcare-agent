"""Unit tests for M03 macro Recall@3 evaluation using a fake retriever."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest

import eval.retrieval as retrieval_mod
from common.contracts import ErrorCode, RagChunk, RetrievalHit
from common.errors import TechCareError
from eval.retrieval import _write_report, evaluate_recall, main

_DIGEST = "0" * 64


def _make_hit(chunk_id: str, score: float) -> RetrievalHit:
    document_id = chunk_id.split("#", 1)[0]
    chunk = RagChunk(
        chunk_id=chunk_id,
        document_id=document_id,
        text=f"Text for {chunk_id}",
        source_path=f"data/policies/{document_id}.md",
        content_sha256=_DIGEST,
        trusted=False,
    )
    return RetrievalHit(chunk=chunk, score=score)


class FakeRetriever:
    """Protocol-compatible fake retriever returning scripted hits per query."""

    def __init__(self, responses: dict[str, list[RetrievalHit]] | None = None, error: Exception | None = None):
        self.responses = responses or {}
        self.error = error
        self.calls: list[tuple[str, int]] = []
        self.ingested_dirs: list[Path] = []

    def ingest(self, documents_dir: Path) -> list[RagChunk]:
        self.ingested_dirs.append(documents_dir)
        return []

    def search(self, query: str, *, top_k: int = 3) -> list[RetrievalHit]:
        self.calls.append((query, top_k))
        if self.error is not None:
            raise self.error
        return list(self.responses.get(query, []))


def _write_golden(path: Path, payload: object) -> Path:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def test_evaluate_recall_macro_and_schema(tmp_path: Path):
    golden_path = _write_golden(
        tmp_path / "golden.json",
        [
            {"id": "g1", "question": "Q1?", "relevant_chunks": ["return_policy#0"]},
            {
                "id": "g2",
                "question": "Q2?",
                "relevant_chunks": ["refund_policy#0", "refund_policy#1"],
            },
        ],
    )
    raw_sha = hashlib.sha256(golden_path.read_bytes()).hexdigest()
    retriever = FakeRetriever(
        {
            "Q1?": [
                _make_hit("faq#0", 2.123456789),
                _make_hit("return_policy#0", 1.987654321),
            ],
            "Q2?": [
                _make_hit("refund_policy#1", 3.5),
                _make_hit("shipping#0", 1.25),
            ],
        }
    )

    report = evaluate_recall(retriever, golden_path)

    assert set(report.keys()) == {
        "metric",
        "k",
        "case_count",
        "macro_recall_at_3",
        "golden_sha256",
        "per_query",
    }
    assert report["metric"] == "macro_recall_at_3"
    assert report["k"] == 3
    assert report["case_count"] == 2
    assert report["macro_recall_at_3"] == pytest.approx(0.75)
    assert report["golden_sha256"] == raw_sha
    assert retriever.calls == [("Q1?", 3), ("Q2?", 3)]

    first, second = report["per_query"]
    assert set(first.keys()) == {"case_id", "query", "relevant_chunks", "hits", "recall_at_3"}
    assert first["case_id"] == "g1"
    assert first["query"] == "Q1?"
    assert first["relevant_chunks"] == ["return_policy#0"]
    assert first["hits"] == [
        {"chunk_id": "faq#0", "score": 2.123456789},
        {"chunk_id": "return_policy#0", "score": 1.987654321},
    ]
    assert first["recall_at_3"] == 1.0

    assert second["case_id"] == "g2"
    assert second["recall_at_3"] == 0.5
    assert second["hits"] == [
        {"chunk_id": "refund_policy#1", "score": 3.5},
        {"chunk_id": "shipping#0", "score": 1.25},
    ]


def test_duplicate_hits_not_double_counted(tmp_path: Path):
    golden_path = _write_golden(
        tmp_path / "golden.json",
        [
            {
                "id": "g1",
                "question": "Q dup?",
                "relevant_chunks": ["return_policy#0", "return_policy#1"],
            }
        ],
    )
    retriever = FakeRetriever(
        {
            "Q dup?": [
                _make_hit("return_policy#0", 2.0),
                _make_hit("return_policy#0", 1.9),
                _make_hit("return_policy#0", 1.8),
            ]
        }
    )

    report = evaluate_recall(retriever, golden_path)

    assert report["per_query"][0]["recall_at_3"] == 0.5
    assert report["macro_recall_at_3"] == 0.5
    assert len(report["per_query"][0]["hits"]) == 3


def test_empty_hits_scores_zero(tmp_path: Path):
    golden_path = _write_golden(
        tmp_path / "golden.json",
        [{"id": "g1", "question": "Q empty?", "relevant_chunks": ["faq#0"]}],
    )
    retriever = FakeRetriever({"Q empty?": []})

    report = evaluate_recall(retriever, golden_path)

    assert report["per_query"][0]["hits"] == []
    assert report["per_query"][0]["recall_at_3"] == 0.0
    assert report["macro_recall_at_3"] == 0.0


def test_search_exception_propagates(tmp_path: Path):
    golden_path = _write_golden(
        tmp_path / "golden.json",
        [{"id": "g1", "question": "Q fail?", "relevant_chunks": ["faq#0"]}],
    )
    retriever = FakeRetriever(error=RuntimeError("boom"))

    with pytest.raises(RuntimeError, match="boom"):
        evaluate_recall(retriever, golden_path)


def test_missing_golden_raises_not_found(tmp_path: Path):
    retriever = FakeRetriever()

    with pytest.raises(TechCareError) as exc_info:
        evaluate_recall(retriever, tmp_path / "missing.json")

    assert exc_info.value.code is ErrorCode.NOT_FOUND
    assert retriever.calls == []


def test_malformed_json_raises_invalid_input(tmp_path: Path):
    golden_path = tmp_path / "broken.json"
    golden_path.write_text("{not valid json", encoding="utf-8")

    with pytest.raises(TechCareError) as exc_info:
        evaluate_recall(FakeRetriever(), golden_path)

    assert exc_info.value.code is ErrorCode.INVALID_INPUT


def test_empty_golden_raises_invalid_input(tmp_path: Path):
    golden_path = _write_golden(tmp_path / "empty.json", [])

    with pytest.raises(TechCareError) as exc_info:
        evaluate_recall(FakeRetriever(), golden_path)

    assert exc_info.value.code is ErrorCode.INVALID_INPUT


def test_duplicate_case_ids_raise_invalid_input(tmp_path: Path):
    golden_path = _write_golden(
        tmp_path / "dup.json",
        [
            {"id": "g1", "question": "Q1?", "relevant_chunks": ["faq#0"]},
            {"id": "g1", "question": "Q2?", "relevant_chunks": ["faq#1"]},
        ],
    )

    with pytest.raises(TechCareError) as exc_info:
        evaluate_recall(FakeRetriever(), golden_path)

    assert exc_info.value.code is ErrorCode.INVALID_INPUT


def test_blank_question_raises_invalid_input(tmp_path: Path):
    golden_path = _write_golden(
        tmp_path / "blank.json",
        [{"id": "g1", "question": "   ", "relevant_chunks": ["faq#0"]}],
    )

    with pytest.raises(TechCareError) as exc_info:
        evaluate_recall(FakeRetriever(), golden_path)

    assert exc_info.value.code is ErrorCode.INVALID_INPUT


def test_non_list_and_invalid_item_raise_invalid_input(tmp_path: Path):
    non_list = _write_golden(tmp_path / "obj.json", {"id": "g1"})
    with pytest.raises(TechCareError) as exc_info:
        evaluate_recall(FakeRetriever(), non_list)
    assert exc_info.value.code is ErrorCode.INVALID_INPUT

    bad_item = _write_golden(
        tmp_path / "bad.json",
        [{"id": "g1", "question": "Q?", "relevant_chunks": ["bad-id"]}],
    )
    with pytest.raises(TechCareError) as exc_info:
        evaluate_recall(FakeRetriever(), bad_item)
    assert exc_info.value.code is ErrorCode.INVALID_INPUT


def test_write_report_creates_timestamped_file_without_overwrite(tmp_path: Path):
    output_root = tmp_path / "m03-retrieval"
    report = {
        "metric": "macro_recall_at_3",
        "k": 3,
        "case_count": 1,
        "macro_recall_at_3": 1.0,
        "golden_sha256": _DIGEST,
        "per_query": [],
    }

    first_path = _write_report(report, output_root)
    second_path = _write_report(report, output_root)

    assert first_path.name == "retrieval.json"
    assert second_path.name == "retrieval.json"
    assert first_path != second_path
    assert re.match(r"^\d{8}T\d{6}Z(?:-\d+)?$", first_path.parent.name)
    assert json.loads(first_path.read_text(encoding="utf-8")) == report
    assert json.loads(second_path.read_text(encoding="utf-8")) == report


def test_main_writes_to_patched_runs_dir_and_handles_techcare_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    import rag.retriever as rag_retriever_mod

    fake_instance = FakeRetriever(
        {
            "Tôi có bao nhiêu ngày để đổi trả?": [_make_hit("return_policy#0", 1.0)],
        }
    )

    class PatchedLocalRetriever:
        def __new__(cls):
            return fake_instance

    monkeypatch.setattr(rag_retriever_mod, "LocalRetriever", PatchedLocalRetriever)

    class FakeSettings:
        runs_dir = tmp_path / "runs"

        def resolve(self, path: Path) -> Path:
            return path if path.is_absolute() else tmp_path / path

    monkeypatch.setattr(retrieval_mod, "Settings", FakeSettings)
    golden_path = _write_golden(
        tmp_path / "golden.json",
        [
            {
                "id": "g1",
                "question": "Tôi có bao nhiêu ngày để đổi trả?",
                "relevant_chunks": ["return_policy#0"],
            }
        ],
    )
    monkeypatch.setattr(retrieval_mod, "ROOT", tmp_path)
    (tmp_path / "eval").mkdir()
    (tmp_path / "eval/golden.json").write_bytes(golden_path.read_bytes())

    exit_code = main()
    out = capsys.readouterr().out

    assert exit_code == 0
    assert "macro_recall_at_3=1.0" in out
    assert fake_instance.ingested_dirs == [tmp_path / "data/policies"]
    written = list((tmp_path / "runs/m03-retrieval").glob("*/retrieval.json"))
    assert len(written) == 1
    assert json.loads(written[0].read_text(encoding="utf-8"))["macro_recall_at_3"] == 1.0

    (tmp_path / "eval/golden.json").unlink()
    err_code = main()
    err_out = capsys.readouterr().out
    assert err_code == 2
    assert "not_found:" in err_out
