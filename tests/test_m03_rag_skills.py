"""M03 tests: H2 ingestion, BM25 search, citation verification, golden references.

No retrieval metric threshold is asserted here. Recall@3 is measured in eval/retrieval.py.
"""

import hashlib
import json

import pytest

from common.config import ROOT
from common.contracts import Citation, GoldenCase, PolicyClaim
from common.contracts import ErrorCode
from common.errors import TechCareError
from rag.citations import ProgrammaticCitationVerifier, format_claims
from rag.retriever import LocalRetriever

POLICIES = ROOT / "data/policies"


def _ingested() -> LocalRetriever:
    retriever = LocalRetriever()
    retriever.ingest(POLICIES)
    return retriever


def test_golden_references_resolve_to_policy_sections():
    cases = json.loads((ROOT / "eval/golden.json").read_text(encoding="utf-8"))
    assert len(cases) == 8
    chunk_ids = {chunk.chunk_id for chunk in _ingested().chunks}
    for row in cases:
        for chunk_id in GoldenCase.model_validate(row).relevant_chunks:
            assert chunk_id in chunk_ids


def test_ingest_policy_corpus_has_stable_ids_and_provenance():
    first = _ingested().chunks
    second = LocalRetriever().ingest(POLICIES)
    assert [c.chunk_id for c in first] == [c.chunk_id for c in second]
    assert len(first) == 12
    assert all(not c.trusted for c in first)
    for chunk in first:
        assert chunk.source_path == f"data/policies/{chunk.document_id}.md"
        assert chunk.content_sha256 == hashlib.sha256(chunk.text.encode("utf-8")).hexdigest()
        assert not chunk.text.startswith("# ")
    assert not any("orders" in c.source_path or "inventory" in c.source_path for c in first)


def test_ingest_splits_h2_keeps_nested_content_and_ignores_preamble(tmp_path):
    doc = "# Title\r\npreamble line\r\n## Alpha\r\nbody one\r\n### sub\r\n```\n## not a heading\n```\n## Beta\r\nbody two\r\n"
    (tmp_path / "sample.md").write_bytes(doc.encode("utf-8"))
    chunks = LocalRetriever().ingest(tmp_path)
    assert [c.chunk_id for c in chunks] == ["sample#0", "sample#1"]
    assert "## not a heading" in chunks[0].text
    assert "### sub" in chunks[0].text
    assert "preamble" not in chunks[0].text and "Title" not in chunks[0].text
    assert chunks[1].text.startswith("## Beta")


def test_ingest_ignores_non_policy_and_nested_files(tmp_path):
    (tmp_path / "policy.md").write_text("## One\ntext\n", encoding="utf-8")
    (tmp_path / "orders.json").write_text("{}", encoding="utf-8")
    nested = tmp_path / "nested"
    nested.mkdir()
    (nested / "hidden.md").write_text("## Hidden\ntext\n", encoding="utf-8")
    chunks = LocalRetriever().ingest(tmp_path)
    assert [c.chunk_id for c in chunks] == ["policy#0"]


@pytest.mark.parametrize(
    "setup, code",
    [
        ("missing", ErrorCode.NOT_FOUND),
        ("empty", ErrorCode.INVALID_INPUT),
        ("bad_stem", ErrorCode.INVALID_INPUT),
        ("bad_utf8", ErrorCode.INVALID_INPUT),
        ("no_h2", ErrorCode.INVALID_INPUT),
        ("empty_h2", ErrorCode.INVALID_INPUT),
    ],
)
def test_ingest_reports_invalid_corpus(tmp_path, setup, code):
    target = tmp_path / "corpus"
    if setup != "missing":
        target.mkdir()
    if setup == "bad_stem":
        (target / "Bad-Name.md").write_text("## A\ntext\n", encoding="utf-8")
    elif setup == "bad_utf8":
        (target / "ok.md").write_bytes(b"## A\n\xff\xfe\n")
    elif setup == "no_h2":
        (target / "ok.md").write_text("# only h1\ntext\n", encoding="utf-8")
    elif setup == "empty_h2":
        (target / "ok.md").write_text("## A\n\n## B\ntext\n", encoding="utf-8")
    with pytest.raises(TechCareError) as exc:
        LocalRetriever().ingest(target)
    assert exc.value.code == code


def test_failed_ingest_keeps_previous_index(tmp_path):
    retriever = _ingested()
    before = [c.chunk_id for c in retriever.chunks]
    bad = tmp_path / "bad"
    bad.mkdir()
    (bad / "ok.md").write_text("# no h2\n", encoding="utf-8")
    with pytest.raises(TechCareError):
        retriever.ingest(bad)
    assert [c.chunk_id for c in retriever.chunks] == before
    assert retriever.search("đổi trả", top_k=3)


def test_search_ranks_policy_examples_in_top_three():
    retriever = _ingested()
    top_days = [h.chunk.chunk_id for h in retriever.search("Bao nhiêu ngày trả?", top_k=3)]
    assert "return_policy#0" in top_days
    top_sale = [h.chunk.chunk_id for h in retriever.search("FINAL-SALE đổi ý", top_k=3)]
    assert "return_policy#1" in top_sale


def test_search_scores_are_sorted_and_bounded():
    hits = _ingested().search("đổi trả hoàn tiền", top_k=10)
    scores = [h.score for h in hits]
    assert scores == sorted(scores, reverse=True)
    assert len(hits) <= 10
    assert all(s > 0 for s in scores)


def test_search_empty_and_unmatched_queries_return_empty():
    retriever = _ingested()
    assert retriever.search("   ?!  ") == []
    assert retriever.search("xyzzy qwerty") == []


def test_search_before_ingest_is_explicit_error():
    with pytest.raises(TechCareError) as exc:
        LocalRetriever().search("đổi trả")
    assert exc.value.code == ErrorCode.INTERNAL


@pytest.mark.parametrize("top_k", [0, -1, True, "3", 11])
def test_search_rejects_invalid_top_k(top_k):
    with pytest.raises(TechCareError) as exc:
        _ingested().search("đổi trả", top_k=top_k)
    assert exc.value.code == ErrorCode.INVALID_INPUT


def _valid_claim(retriever: LocalRetriever) -> tuple[PolicyClaim, list]:
    hits = retriever.search("Bao nhiêu ngày trả?", top_k=3)
    claim = PolicyClaim(
        text="Khách được yêu cầu đổi hoặc trả trong 7 ngày kể từ ngày nhận hàng.",
        citations=[Citation(chunk_id="return_policy#0", quote="Khách được yêu cầu đổi hoặc trả trong 7 ngày kể từ ngày nhận hàng.")],
    )
    return claim, hits


def test_verifier_accepts_exact_quote_from_retrieved_hit():
    claim, hits = _valid_claim(_ingested())
    result = ProgrammaticCitationVerifier().verify([claim], hits)
    assert result.valid and result.errors == []


@pytest.mark.parametrize(
    "chunk_id, quote, expected",
    [
        ("shipping#999", "trong 7 ngày", "chunk_not_retrieved"),
        ("return_policy#0", "99 ngày", "quote_mismatch"),
        ("return_policy#0", "   ", "empty_quote"),
    ],
)
def test_verifier_rejects_bad_citation(chunk_id, quote, expected):
    retriever = _ingested()
    _, hits = _valid_claim(retriever)
    claim = PolicyClaim(text="Ý thử nghiệm.", citations=[Citation(chunk_id=chunk_id, quote=quote)])
    result = ProgrammaticCitationVerifier().verify([claim], hits)
    assert not result.valid
    assert any(expected in error for error in result.errors)


def test_verifier_rejects_digest_mismatch(tmp_path):
    retriever = _ingested()
    claim, hits = _valid_claim(retriever)
    tampered = hits[0].model_copy(
        update={"chunk": hits[0].chunk.model_copy(update={"content_sha256": "0" * 64})}
    )
    result = ProgrammaticCitationVerifier().verify([claim], [tampered, *hits[1:]])
    assert not result.valid
    assert any("digest_mismatch" in error for error in result.errors)


def test_verifier_rejects_empty_claims_and_empty_hits():
    _, hits = _valid_claim(_ingested())
    verifier = ProgrammaticCitationVerifier()
    assert not verifier.verify([], hits).valid
    claim = PolicyClaim(text="x", citations=[Citation(chunk_id="return_policy#0", quote="7 ngày")])
    assert not verifier.verify([claim], []).valid


def test_format_claims_appends_tags_after_verification():
    retriever = _ingested()
    claim, hits = _valid_claim(retriever)
    assert ProgrammaticCitationVerifier().verify([claim], hits).valid
    assert format_claims([claim]) == "Khách được yêu cầu đổi hoặc trả trong 7 ngày kể từ ngày nhận hàng. [return_policy#0]"


def test_format_claims_rejects_empty_input():
    with pytest.raises(TechCareError) as exc:
        format_claims([])
    assert exc.value.code == ErrorCode.INVALID_INPUT
