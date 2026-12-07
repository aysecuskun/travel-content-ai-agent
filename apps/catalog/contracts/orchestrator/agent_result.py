
"""Agent execution result contract for Orchestrator."""

from typing import Any, Literal

from pydantic import Field, model_validator

from apps.catalog.contracts.orchestrator.base import OrchestratorContractModel
from apps.catalog.contracts.quality.quality_assessment import (
    QualityAssessment,
)


AgentName = Literal[
    "research_agent",
    "content_agent",
    "image_agent",
    "copyright_agent",
    "quality_agent",
]

AgentExecutionStatus = Literal[
    "SUCCESS",
    "FAILED",
    "SKIPPED",
]


class AgentExecutionResult(OrchestratorContractModel):
    """Standardized result returned by a specialist agent."""

    workflow_id: str = Field(min_length=1)

    agent_name: AgentName
    status: AgentExecutionStatus

    subject_type: str = Field(min_length=1)
    subject_id: str | None = None

    output: dict[str, Any] = Field(default_factory=dict)

    quality_assessment: QualityAssessment | None = None

    error_code: str | None = None
    error_message: str | None = None

    iteration: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_quality_assessment(self):
        """Validate the relationship between the execution and assessment."""

        if self.quality_assessment is None:
            return self

        if self.agent_name != "quality_agent":
            raise ValueError(
                "QualityAssessment can only be attached to quality_agent results."
            )

        if self.status != "SUCCESS":
            raise ValueError(
                "QualityAssessment requires a successful agent execution."
            )

        assessment = self.quality_assessment

        if assessment.workflow_id != self.workflow_id:
            raise ValueError(
                "QualityAssessment workflow_id does not match execution workflow_id."
            )

        if assessment.iteration != self.iteration:
            raise ValueError(
                "QualityAssessment iteration does not match execution iteration."
            )

        if assessment.subject_type != self.subject_type:
            raise ValueError(
                "QualityAssessment subject_type does not match execution subject_type."
            )

        if assessment.subject_id != self.subject_id:
            raise ValueError(
                "QualityAssessment subject_id does not match execution subject_id."
            )

        if assessment.publication_allowed is not False:
            raise ValueError(
                "QualityAssessment cannot authorize publication."
            )

        return self
