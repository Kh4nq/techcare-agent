"""Agent entry point. No business success is synthesized in Phase 0."""
from common.config import Settings
from common.contracts import AgentRequest, AgentResponse, IntentOutput
from common.errors import FeatureNotImplemented
from common.ports import AuditSink, CitationVerifier, LLMClient, MemoryStore, Retriever, ToolGateway, TraceSink, WorkflowService


class HelpdeskAgent:
    def __init__(self, settings: Settings, *, llm: LLMClient, tools: ToolGateway,
                 memory: MemoryStore, retriever: Retriever, verifier: CitationVerifier,
                 workflow: WorkflowService, audit: AuditSink, trace: TraceSink):
        self.settings, self.llm, self.tools = settings, llm, tools
        self.memory, self.retriever, self.verifier = memory, retriever, verifier
        self.workflow, self.audit, self.trace = workflow, audit, trace

    def classify(self, request: AgentRequest) -> IntentOutput:
        raise FeatureNotImplemented("TODO-M01-CLASSIFY")

    def run(self, request: AgentRequest) -> AgentResponse:
        raise FeatureNotImplemented("TODO-M01-LOOP")


class ScaffoldAgent:
    """Used only to test evaluation plumbing until composition is implemented."""
    def run(self, request: AgentRequest) -> AgentResponse:
        raise FeatureNotImplemented("TODO-M01-INTEGRATION")
