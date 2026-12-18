from common.contracts import PolicyClaim, RetrievalHit, VerificationResult
from common.errors import FeatureNotImplemented


class ProgrammaticCitationVerifier:
    def verify(self, claims: list[PolicyClaim], hits: list[RetrievalHit]) -> VerificationResult:
        # TODO: verify membership, content digest, quoted substring and claim coverage.
        # This does not by itself prove semantic entailment (optional Reviewer).
        raise FeatureNotImplemented("TODO-M03-CITATIONS")


def format_claims(claims: list[PolicyClaim]) -> str:
    raise FeatureNotImplemented("TODO-M03-FORMAT")
