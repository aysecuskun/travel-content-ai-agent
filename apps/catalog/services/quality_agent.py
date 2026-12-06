
"""Quality Agent orchestration service.

Coordinates deterministic quality assessment for destination content.

The Quality Agent evaluates quality and returns structured findings
and feedback. It does not invoke other agents, manage workflow routing,
retry tasks, persist workflow state or authorize publication.
"""

from dataclasses import dataclass

from apps.catalog.contracts.quality.quality_assessment import (
    QUALITY_AGENT_NAME,
    QUALITY_AGENT_VERSION,
    QualityAssessment,
)
from apps.catalog.services.quality_assessment_service import (
    QualityAssessmentServiceError,
    assess_destination_content_quality,
)


class QualityAgentError(Exception):
    """Raised when the Quality Agent workflow cannot be completed."""


@dataclass(frozen=True)
class QualityAgentResult:
    """Result of one destination content quality assessment."""

    workflow_id: str
    subject_type: str
    subject_id: str
    iteration: int
    decision: str
    risk_level: str
    assessment: QualityAssessment
    agent_name: str = QUALITY_AGENT_NAME
    agent_version: str = QUALITY_AGENT_VERSION


class QualityAgent:
    """Coordinates quality assessment without managing workflow routing."""

    name = QUALITY_AGENT_NAME
    version = QUALITY_AGENT_VERSION

    def assess_destination_content(
        self,
        discovery_run,
        content_draft,
        *,
        workflow_id=None,
        iteration=0,
    ) -> QualityAgentResult:
        """Assess generated destination content and return structured feedback."""

        try:
            assessment = assess_destination_content_quality(
                discovery_run=discovery_run,
                content_draft=content_draft,
                workflow_id=workflow_id,
                iteration=iteration,
            )

        except QualityAssessmentServiceError as exc:
            raise QualityAgentError(
                f"Quality değerlendirmesi başarısız: {exc}"
            ) from exc

        except Exception as exc:
            raise QualityAgentError(
                "Quality Agent değerlendirme servisi beklenmeyen bir hata verdi."
            ) from exc

        if not isinstance(assessment, QualityAssessment):
            raise QualityAgentError(
                "Assessment Service geçerli bir QualityAssessment üretmedi."
            )

        if assessment.subject_type != "DESTINATION_CONTENT":
            raise QualityAgentError(
                "Quality Agent yalnızca DESTINATION_CONTENT değerlendirebilir."
            )

        if assessment.subject_id != str(content_draft.pk):
            raise QualityAgentError(
                "Değerlendirme ile içerik taslağının kimliği eşleşmiyor."
            )

        if assessment.review_required is not True:
            raise QualityAgentError(
                "Quality Agent insan incelemesi gerekliliğini kaldıramaz."
            )

        if assessment.publication_allowed is not False:
            raise QualityAgentError(
                "Quality Agent yayın izni veremez."
            )

        return QualityAgentResult(
            workflow_id=assessment.workflow_id,
            subject_type=assessment.subject_type,
            subject_id=assessment.subject_id,
            iteration=assessment.iteration,
            decision=assessment.decision,
            risk_level=assessment.risk_level,
            assessment=assessment,
        )


def assess_destination_content_quality_with_agent(
    discovery_run,
    content_draft,
    *,
    workflow_id=None,
    iteration=0,
) -> QualityAgentResult:
    """Convenience function for assessing destination content."""

    return QualityAgent().assess_destination_content(
        discovery_run=discovery_run,
        content_draft=content_draft,
        workflow_id=workflow_id,
        iteration=iteration,
    )
