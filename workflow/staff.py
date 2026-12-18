"""Host-only adapter. Never import or register this function in tool catalogs."""
from common.contracts import ApprovalDecision, ReturnRequest
from common.errors import FeatureNotImplemented


def read_staff_decision(request: ReturnRequest) -> ApprovalDecision:
    # TODO: local interactive demo staff boundary; no input => no approval.
    raise FeatureNotImplemented("TODO-M04-STAFF-CLI")
