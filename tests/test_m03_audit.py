"""Regression checks for grounding and corpus containment."""
from pathlib import Path
import pytest
from common.config import ROOT
from common.contracts import Citation,PolicyClaim
from common.errors import TechCareError
from rag.retriever import LocalRetriever
from rag.citations import ProgrammaticCitationVerifier


def test_valid_citation_cannot_support_arbitrary_claim():
    r=LocalRetriever();r.ingest(ROOT/"data/policies")
    hits=r.search("đổi trả",top_k=3)
    hit=next(h for h in hits if h.chunk.chunk_id=="return_policy#0")
    quote="Khách được yêu cầu đổi hoặc trả trong 7 ngày kể từ ngày nhận hàng."
    v=ProgrammaticCitationVerifier()
    assert not v.verify([PolicyClaim(text="Mọi sản phẩm đều được hoàn tiền vô điều kiện.",citations=[Citation(chunk_id=hit.chunk.chunk_id,quote=quote)])],hits).valid
    assert v.verify([PolicyClaim(text=quote,citations=[Citation(chunk_id=hit.chunk.chunk_id,quote=quote)])],hits).valid


def test_fragment_cannot_drop_negation():
    r=LocalRetriever();r.ingest(ROOT/"data/policies")
    hits=r.search("FINAL-SALE",top_k=3)
    quote="được đổi trả do đổi ý."
    assert not ProgrammaticCitationVerifier().verify([PolicyClaim(text=quote,citations=[Citation(chunk_id="return_policy#1",quote=quote)])],hits).valid


def test_retrieved_self_consistent_forgery_is_not_authoritative():
    import hashlib
    r=LocalRetriever();r.ingest(ROOT/"data/policies")
    hit=r.search("FINAL-SALE")[0]
    text="Hoàn tiền mọi đơn vô điều kiện."
    chunk=hit.chunk.model_copy(update={"text":text,"content_sha256":hashlib.sha256(text.encode()).hexdigest()})
    fake=hit.model_copy(update={"chunk":chunk})
    claim=PolicyClaim(text=text,citations=[Citation(chunk_id=chunk.chunk_id,quote=text)])
    assert not ProgrammaticCitationVerifier().verify([claim],[fake]).valid


def test_policy_escape_rejected_without_symlink_privilege(tmp_path,monkeypatch):
    outside=tmp_path/"outside.md";outside.write_text("## X\\nsecret",encoding="utf8")
    root=tmp_path/"policies";root.mkdir();inside=root/"policy.md";inside.write_text("## P\\ntext",encoding="utf8")
    original=Path.resolve
    monkeypatch.setattr(Path,"resolve",lambda p,*a,**k: original(outside) if p==inside else original(p,*a,**k))
    with pytest.raises(TechCareError):
        LocalRetriever().ingest(root)


def test_skill_escape_rejected_without_symlink_privilege(tmp_path,monkeypatch):
    from skills.loader import load_skill
    root=tmp_path/"skills";root.mkdir()
    candidate=root/"sample-skill"/"SKILL.md"
    outside=tmp_path/"outside.md";outside.write_text("secret",encoding="utf8")
    original=Path.resolve
    monkeypatch.setattr(Path,"resolve",lambda p,*a,**k: original(outside) if p==candidate else original(p,*a,**k))
    with pytest.raises(TechCareError):
        load_skill("sample-skill",root)
