"""Conservative extractive grounding and structural citation validation."""

import hashlib
import re
import unicodedata

from common.config import ROOT
from rag.retriever import LocalRetriever

from common.contracts import ErrorCode, PolicyClaim, RetrievalHit, VerificationResult
from common.errors import TechCareError


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class ProgrammaticCitationVerifier:
    def __init__(self, policy_dir=None):
        self.policy_dir = policy_dir or ROOT / "data/policies"

    def verify(self, claims: list[PolicyClaim], hits: list[RetrievalHit]) -> VerificationResult:
        """Check claims against the exact hits returned by this retrieval call."""
        if not claims:
            return VerificationResult(valid=False, errors=["empty_claims"])

        authoritative = {c.chunk_id: c for c in LocalRetriever().ingest(self.policy_dir)}
        by_id: dict[str, RetrievalHit] = {}
        errors: list[str] = []
        for hit in hits:
            existing = by_id.get(hit.chunk.chunk_id)
            if existing is not None and existing.chunk != hit.chunk:
                errors.append(f"{hit.chunk.chunk_id}: ambiguous_hit")
                continue
            by_id.setdefault(hit.chunk.chunk_id, hit)

        for i, claim in enumerate(claims):
            quoted = " ".join(c.quote.strip() for c in claim.citations)
            normalize = lambda text: " ".join(unicodedata.normalize("NFC", text).split())
            if normalize(claim.text) != normalize(quoted):
                errors.append(f"claim[{i}]: unsupported_claim_use_exact_quotes")
            if not claim.text.strip():
                errors.append(f"claim[{i}]: empty_text")
            if not claim.citations:
                errors.append(f"claim[{i}]: missing_citation")
                continue
            for j, citation in enumerate(claim.citations):
                where = f"claim[{i}].citation[{j}]"
                hit = by_id.get(citation.chunk_id)
                if hit is None:
                    errors.append(f"{where}: chunk_not_retrieved")
                    continue
                chunk = hit.chunk
                if chunk.chunk_id not in authoritative or chunk != authoritative[chunk.chunk_id]:
                    errors.append(f"{where}: source_not_authoritative")
                if _digest(chunk.text) != chunk.content_sha256:
                    errors.append(f"{where}: digest_mismatch")
                if not citation.quote.strip():
                    errors.append(f"{where}: empty_quote")
                elif citation.quote not in chunk.text:
                    errors.append(f"{where}: quote_mismatch")
                else:
                    body = "\n".join(line for line in chunk.text.splitlines() if not line.startswith("#")).strip()
                    sentences = re.split(r"(?<=[.!?])\s+", body)
                    if citation.quote.strip() not in sentences:
                        errors.append(f"{where}: quote_must_be_complete_sentence")

        return VerificationResult(valid=not errors, errors=errors)


def format_claims(claims: list[PolicyClaim]) -> str:
    """Render verified claims as text with [chunk_id] tags.

    Call only after ProgrammaticCitationVerifier.verify returned valid=True.
    """
    if not claims:
        raise TechCareError(ErrorCode.INVALID_INPUT, "no claims to format")
    lines: list[str] = []
    for claim in claims:
        if not claim.citations:
            raise TechCareError(ErrorCode.INVALID_INPUT, "claim without citation cannot be formatted")
        tags: list[str] = []
        for citation in claim.citations:
            tag = f"[{citation.chunk_id}]"
            if tag not in tags:
                tags.append(tag)
        lines.append(f"{claim.text} {''.join(tags)}")
    return "\n".join(lines)
