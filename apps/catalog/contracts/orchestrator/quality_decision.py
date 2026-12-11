
"""Quality decision contract for Orchestrator."""

from typing import Literal

from pydantic import Field, model_validator

from apps.catalog.contracts.orchestrator.base import (
    OrchestratorContractModel,
)
from apps.catalog.contracts.orchestrator.orchestrator_directive import (
    OrchestratorDirective,
)
from apps.catalog.contracts.orchestrator.routing import AgentRoute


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

    routes: list[AgentRoute] = Field(default_factory=list)
    directives: list[OrchestratorDirective] = Field(
        default_factory=list
    )

    human_review_required: bool = True

    publication_allowed: Literal[False] = False

    @model_validator(mode="after")
    def validate_workflow_consistency(self):
        """Ensure nested instructions belong to the same workflow iteration."""

        for route in self.routes:
            if route.workflow_id != self.workflow_id:
                raise ValueError(
                    "Every route must belong to the same workflow."
                )

            if route.iteration != self.iteration:
                raise ValueError(
                    "Every route must use the current workflow iteration."
                )

        for directive in self.directives:
            if directive.workflow_id != self.workflow_id:
                raise ValueError(
                    "Every directive must belong to the same workflow."
                )

            if directive.iteration != self.iteration:
                raise ValueError(
                    "Every directive must use the current workflow iteration."
                )

        if self.action == "ROUTE_FEEDBACK" and not self.routes:
            raise ValueError(
                "ROUTE_FEEDBACK requires at least one agent route."
            )

        return self
