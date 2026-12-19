"""Single composition root; feature modules do not import each other."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from agent.core import HelpdeskAgent
from agent.llm import OpenAICompatibleClient
from agent.trace import JsonlTrace
from common.config import Settings
from common.contracts import ErrorCode, JsonObject, LLMReply, ToolDefinition
from common.errors import TechCareError
from common.ports import (
    AgentService,
    AuditSink,
    BusinessStore,
    CitationVerifier,
    LLMClient,
    MemoryStore,
    Retriever,
    ToolGateway,
    TraceSink,
    WorkflowService,
)
from memory.sqlite_store import SQLiteMemoryStore
from rag.citations import ProgrammaticCitationVerifier
from rag.retriever import LocalRetriever
from security.audit import JsonlAudit
from tools.business import SQLiteBusinessStore
from tools.gateway import GuardedToolGateway
from workflow.returns import ReturnWorkflow


class _UnscriptedMockLLM:
    """Explicit placeholder in mock mode when no ScriptedLLM has been supplied."""

    def complete(
        self,
        messages: list[JsonObject],
        *,
        tools: list[ToolDefinition],
        output_schema: JsonObject | None = None,
    ) -> LLMReply:
        raise TechCareError(
            ErrorCode.INVALID_INPUT,
            "Mock mode requires scripted LLM replies (use --script, tests, or eval runner) or configure TECHCARE_MODE=real",
        )


@dataclass(frozen=True)
class AgentRuntime:
    agent: HelpdeskAgent
    business: BusinessStore
    memory: MemoryStore
    retriever: Retriever
    verifier: CitationVerifier
    workflow: WorkflowService
    tools: ToolGateway
    audit: AuditSink
    trace: TraceSink
    state_dir: Path


def compose_runtime(
    settings: Settings,
    *,
    llm: LLMClient | None = None,
    state_dir: Path | None = None,
    trace_path: Path | None = None,
    audit_path: Path | None = None,
    business: BusinessStore | None = None,
    memory: MemoryStore | None = None,
    retriever: Retriever | None = None,
    verifier: CitationVerifier | None = None,
    workflow: WorkflowService | None = None,
    tools: ToolGateway | None = None,
    audit: AuditSink | None = None,
    trace: TraceSink | None = None,
) -> AgentRuntime:
    """Wire all ports into a HelpdeskAgent without performing network calls or DB resets."""
    resolved_state = state_dir if state_dir is not None else settings.resolve(settings.state_dir)
    data_dir = settings.resolve(settings.data_dir)
    business_db = resolved_state / "business.sqlite"
    memory_db = resolved_state / "memory.sqlite"
    checkpoint_db = resolved_state / "checkpoints.sqlite"

    resolved_audit: AuditSink = audit if audit is not None else JsonlAudit(audit_path or (resolved_state / "audit.jsonl"))
    resolved_trace: TraceSink = trace if trace is not None else JsonlTrace(trace_path or (resolved_state / "trace.jsonl"))
    resolved_business: BusinessStore = (
        business if business is not None else SQLiteBusinessStore(business_db, data_dir)
    )
    resolved_memory: MemoryStore = (
        memory if memory is not None else SQLiteMemoryStore(memory_db, audit=resolved_audit)
    )
    resolved_retriever: Retriever = retriever if retriever is not None else LocalRetriever()
    resolved_verifier: CitationVerifier = verifier if verifier is not None else ProgrammaticCitationVerifier(data_dir / "policies")
    resolved_workflow: WorkflowService = (
        workflow
        if workflow is not None
        else ReturnWorkflow(
            checkpoint_db,
            business_db,
            business=resolved_business,
            audit=resolved_audit,
        )
    )
    resolved_tools: ToolGateway = (
        tools
        if tools is not None
        else GuardedToolGateway(
            business=resolved_business,
            retriever=resolved_retriever,
            workflow=resolved_workflow,
            audit=resolved_audit,
        )
    )
    if llm is not None:
        resolved_llm: LLMClient = llm
    elif settings.mode == "real":
        resolved_llm = OpenAICompatibleClient(settings)
    else:
        resolved_llm = _UnscriptedMockLLM()

    if business is None:
        resolved_business.initialize()
    if memory is None:
        resolved_memory.initialize()
    if retriever is None:
        resolved_retriever.ingest(data_dir / "policies")

    agent = HelpdeskAgent(
        settings,
        llm=resolved_llm,
        tools=resolved_tools,
        memory=resolved_memory,
        retriever=resolved_retriever,
        verifier=resolved_verifier,
        workflow=resolved_workflow,
        audit=resolved_audit,
        trace=resolved_trace,
    )
    return AgentRuntime(
        agent=agent,
        business=resolved_business,
        memory=resolved_memory,
        retriever=resolved_retriever,
        verifier=resolved_verifier,
        workflow=resolved_workflow,
        tools=resolved_tools,
        audit=resolved_audit,
        trace=resolved_trace,
        state_dir=resolved_state,
    )


def build_agent(settings: Settings) -> AgentService:
    """Build the wired HelpdeskAgent from Settings."""
    return compose_runtime(settings).agent
