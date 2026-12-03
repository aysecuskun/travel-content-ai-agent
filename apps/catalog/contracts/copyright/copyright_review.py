"""Versioned contract for human copyright review decisions."""

from datetime import datetime
from typing import Literal

from pydantic import Field, model_validator

from apps.catalog.contracts.copyright.base import ContractModel


ReviewDecision = Literal["APPROVED", "REJECTED"]


class CopyrightReview(ContractModel):
    """Human review record; separate from the agent assessment."""

    contract_name: Literal["CopyrightReview"] = "CopyrightReview"
    contract_version: Literal["1.0.0"] = "1.0.0"

    assessment_id: int = Field(gt=0)
    candidate_id: int = Field(gt=0)

    reviewer_id: int = Field(gt=0)
    decision: ReviewDecision

    review_note: str = ""
    reviewed_at: datetime

    metadata_snapshot: dict = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_review(self):
        if self.decision == "REJECTED" and not self.review_note.strip():
            raise ValueError(
                "Ret kararı için inceleme gerekçesi zorunludur."
            )

        return self