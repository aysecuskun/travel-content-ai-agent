
"""Agent routing contracts for Orchestrator."""

from typing import Literal

from pydantic import Field

from apps.catalog.contracts.orchestrator.base import OrchestratorContractModel


# Agents that Orchestrator can execute directly.
AgentName = Literal[
    "research_agent",
    "content_agent",
    "image_agent",
    "copyright_agent",
]

# Targets that Quality Agent feedback can refer to.
FeedbackTarget = Literal[
    "research_agent",
    "content_agent",
    "image_agent",
    "copyright_agent",
    "orchestrator",
]


class AgentRoute(OrchestratorContractModel):
    """Defines a routing instruction for a specialist agent."""

    workflow_id: str = Field(min_length=1)

    target_agent: AgentName
    instruction: str = Field(min_length=1)
    reason: str = Field(min_length=1)

    iteration: int = Field(ge=0)
    priority: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"] = "MEDIUM"

    related_finding_codes: list[str] = Field(default_factory=list)
