"""Single future composition root; feature modules do not import each other."""
from common.config import Settings
from common.ports import AgentService
from common.errors import FeatureNotImplemented


def build_agent(settings: Settings) -> AgentService:
    raise FeatureNotImplemented("TODO-M01-COMPOSITION")
