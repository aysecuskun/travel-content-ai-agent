
"""Orchestrator directive contract."""

from typing import Literal

from pydantic import Field

from apps.catalog.contracts.orchestrator.base import (
    OrchestratorContractModel,
)


DirectiveType = Literal[
    "PAUSE_WORKFLOW",
    "REQUEST_HUMAN_REVIEW",
    "STOP_WORKFLOW",
]

DirectivePriority = Literal[
    "LOW",
    "MEDIUM",
    "HIGH",
    "CRITICAL",
]


class OrchestratorDirective(OrchestratorContractModel):
    """Represents an internal workflow coordination directive."""

    workflow_id: str = Field(min_length=1)

    directive_type: DirectiveType

    instruction: str = Field(min_length=1)
    reason: str = Field(min_length=1)

    iteration: int = Field(ge=0)

    priority: DirectivePriority = "MEDIUM"

    related_finding_codes: list[str] = Field(
        default_factory=list
    )
