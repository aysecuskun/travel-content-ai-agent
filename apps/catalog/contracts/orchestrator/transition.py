
"""Workflow transition contracts for Orchestrator."""

from typing import Literal

from pydantic import Field

from apps.catalog.contracts.orchestrator.base import OrchestratorContractModel
from apps.catalog.contracts.orchestrator.workflow import WorkflowStage


TransitionReason = Literal[
    "AGENT_COMPLETED",
    "QUALITY_PASSED",
    "QUALITY_REWORK",
    "HUMAN_APPROVED",
    "HUMAN_REJECTED",
    "ITERATION_LIMIT_REACHED",
    "ERROR",
    "WORKFLOW_COMPLETED",
    "REVIEW_REQUIRED",
    "NO_CANDIDATES",
    "CONTENT_RETRY",
]


class WorkflowTransition(OrchestratorContractModel):
    """Records a transition between workflow stages."""

    workflow_id: str = Field(min_length=1)

    from_stage: WorkflowStage
    to_stage: WorkflowStage

    reason: TransitionReason
    iteration: int = Field(ge=0)

    details: str | None = None
