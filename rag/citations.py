"""M03 programmatic citation verification and formatting.

Verification is structural only: it proves that each citation points at a retrieved chunk,
that the chunk digest is intact, and that the quote is a verbatim substring of that chunk.
It does not prove semantic entailment; that belongs to the optional Reviewer.
"""

import hashlib

from common.contracts import ErrorCode, PolicyClaim, RetrievalHit, VerificationResult
from common.errors import TechCareError


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class ProgrammaticCitationVerifier:
    def verify(self, claims: list[PolicyClaim], hits: list[RetrievalHit]) -> VerificationResult:
        """Check claims against the exact hits returned by this retrieval call."""
        if not claims:
            return VerificationResult(valid=False, errors=["empty_claims"])

        by_id: dict[str, RetrievalHit] = {}
        errors: list[str] = []
        for hit in hits:
            existing = by_id.get(hit.chunk.chunk_id)
            if existing is not None and existing.chunk != hit.chunk:
                errors.append(f"{hit.chunk.chunk_id}: ambiguous_hit")
                continue
            by_id.setdefault(hit.chunk.chunk_id, hit)

        for i, claim in enumerate(claims):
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
                if _digest(chunk.text) != chunk.content_sha256:
                    errors.append(f"{where}: digest_mismatch")
                if not citation.quote.strip():
                    errors.append(f"{where}: empty_quote")
                elif citation.quote not in chunk.text:
                    errors.append(f"{where}: quote_mismatch")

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
