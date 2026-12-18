"""Content inspection is advisory; permission enforcement is the security boundary."""
from common.contracts import VerificationResult
from common.errors import FeatureNotImplemented


def inspect_untrusted(text: str, source: str) -> VerificationResult:
    raise FeatureNotImplemented("TODO-M04-INJECTION")
