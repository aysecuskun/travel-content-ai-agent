
"""Human review contracts for Orchestrator."""

from typing import Literal

from pydantic import Field

from apps.catalog.contracts.orchestrator.base import OrchestratorContractModel


HumanReviewStatus = Literal[
    "PENDING",
    "APPROVED",
    "REJECTED",
    "CHANGES_REQUESTED",
]


class HumanReviewRequest(OrchestratorContractModel):
    """Represents a request for human review."""

    workflow_id: str = Field(min_length=1)

    subject_type: str = Field(min_length=1)
    subject_id: str = Field(min_length=1)

    reason: str = Field(min_length=1)
    status: HumanReviewStatus = "PENDING"

    reviewer: str | None = None
    review_notes: str | None = None
