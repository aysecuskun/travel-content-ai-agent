
"""Quality decision contract for Orchestrator."""

from typing import Literal

from pydantic import Field

from apps.catalog.contracts.orchestrator.base import (
    OrchestratorContractModel,
)


QualityAction = Literal[
    "REQUEST_HUMAN_REVIEW",
    "ROUTE_FEEDBACK",
    "PAUSE_WORKFLOW",
    "STOP_WORKFLOW",
]


class QualityDecisionResult(OrchestratorContractModel):
    """Represents the Orchestrator's interpretation of a quality assessment."""

    workflow_id: str = Field(min_length=1)

    assessment_id: str = Field(min_length=1)

    decision: Literal[
        "PASS",
        "REWORK",
        "REVIEW",
        "FAIL",
    ]

    action: QualityAction

    iteration: int = Field(ge=0)
    max_iterations: int = Field(ge=1, le=10)

    routes: list = Field(default_factory=list)
    directives: list = Field(default_factory=list)

    human_review_required: bool = True

    publication_allowed: Literal[False] = False
