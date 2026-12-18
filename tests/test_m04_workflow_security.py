"""M04 smoke. No actual approval or simulated financial effect."""
import pytest
from pydantic import ValidationError
from common.contracts import ReturnRequest


def test_proposal_cannot_supply_its_own_approval():
    proposal = dict(request_id="r", customer_id="CUS001", order_id="TC1001", kind="refund",
                    reason="Defect", amount_vnd=590000, idempotency_key="one")
    ReturnRequest.model_validate(proposal)
    with pytest.raises(ValidationError, match="approved"):
        ReturnRequest.model_validate({**proposal, "approved": True})
