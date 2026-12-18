"""M02 smoke. Exercise the guard without invoking a business handler."""
from common.contracts import CustomerIdentity, ErrorCode, PermissionContext, SessionContext, ToolCall
from common.ports import BusinessStore, Retriever, WorkflowService
from common.testing import CollectAudit, stub_port
from tools.gateway import GuardedToolGateway


def test_ticket_outside_allowlist_stops_before_store():
    audit = CollectAudit()
    gateway = GuardedToolGateway(business=stub_port(BusinessStore), retriever=stub_port(Retriever),
                                 workflow=stub_port(WorkflowService), audit=audit)
    session = SessionContext(customer=CustomerIdentity(customer_id="CUS001"), session_id="s", run_id="r")
    context = PermissionContext(session=session, allowed_tools=frozenset({"lookup_order"}))
    result = gateway.dispatch(ToolCall(name="create_ticket", arguments={}, call_id="host-2"), context)
    assert result.error == ErrorCode.FORBIDDEN
    assert audit.events[-1].outcome == "denied"
