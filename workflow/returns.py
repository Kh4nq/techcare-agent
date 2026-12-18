from pathlib import Path
from common.contracts import ApprovalDecision, ReturnRequest, SessionContext, WorkflowState
from common.errors import FeatureNotImplemented
from common.ports import AuditSink, BusinessStore


class ReturnWorkflow:
    def __init__(self, checkpoint_path: Path, business_path: Path, *,
                 business: BusinessStore, audit: AuditSink):
        self.business, self.audit = business, audit
        self.checkpoint_path, self.business_path = checkpoint_path, business_path

    def submit(self, request: ReturnRequest, context: SessionContext) -> WorkflowState:
        raise FeatureNotImplemented("TODO-M04-WORKFLOW-SUBMIT")

    def resume(self, workflow_id: str, decision: ApprovalDecision) -> WorkflowState:
        # TODO: verify staff origin, request digest, current pending checkpoint;
        # persist decision and consume it once in the same business transaction.
        raise FeatureNotImplemented("TODO-M04-TRUSTED-RESUME")
