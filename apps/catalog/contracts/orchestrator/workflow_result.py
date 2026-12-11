"""Final workflow result contract for Orchestrator."""

from typing import Literal

from pydantic import Field

from apps.catalog.contracts.orchestrator.agent_result import AgentExecutionResult
from apps.catalog.contracts.orchestrator.base import OrchestratorContractModel
from apps.catalog.contracts.orchestrator.human_review import HumanReviewRequest
from apps.catalog.contracts.orchestrator.transition import WorkflowTransition
from apps.catalog.contracts.orchestrator.workflow import WorkflowState


class WorkflowResult(OrchestratorContractModel):
    """Aggregated result of an orchestrated workflow."""

    state: WorkflowState

    agent_results: list[AgentExecutionResult] = Field(default_factory=list)
    transitions: list[WorkflowTransition] = Field(default_factory=list)

    human_review: HumanReviewRequest | None = None

    publication_allowed: Literal[False] = False