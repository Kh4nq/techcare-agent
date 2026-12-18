"""M01 owns orchestration; owners contribute state/trace checks listed in EVALUATION.md."""
from pathlib import Path
from common.contracts import EvalCase, VerificationResult
from common.errors import FeatureNotImplemented


def verify_case(case: EvalCase, artifact_dir: Path) -> VerificationResult:
    # Do not infer pass from agent wording, expected labels, or mock scripts.
    raise FeatureNotImplemented("TODO-M01-EVAL-ORACLE")
