
"""Workflow contracts for Orchestrator."""

from typing import Literal

from pydantic import Field

from apps.catalog.contracts.orchestrator.base import OrchestratorContractModel


WorkflowStatus = Literal[
    "PENDING",
    "RUNNING",
    "WAITING_FOR_REVIEW",
    "COMPLETED",
    "FAILED",
    "CANCELLED",
]

WorkflowStage = Literal[
    "RESEARCH",
    "CONTENT",
    "IMAGE",
    "COPYRIGHT",
    "QUALITY",
    "HUMAN_REVIEW",
    "COMPLETED",
]


class WorkflowState(OrchestratorContractModel):
    """Represents the current state of an orchestrated workflow."""

    workflow_id: str = Field(min_length=1)
    status: WorkflowStatus = "PENDING"
    current_stage: WorkflowStage = "RESEARCH"

    iteration: int = Field(default=0, ge=0)
    max_iterations: int = Field(default=3, ge=1, le=10)

    last_error: str | None = None

    @property
    def iteration_limit_reached(self) -> bool:
        """Return whether the workflow has reached its iteration limit."""

        return self.iteration >= self.max_iterations
