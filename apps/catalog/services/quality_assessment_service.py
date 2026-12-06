
"""Application service for Quality Agent assessments.

Coordinates deterministic quality assessment and validates its output.
Does not persist workflow state, invoke other agents, retry tasks
or authorize publication. The Orchestrator owns workflow decisions.
"""

from apps.catalog.contracts.quality.quality_assessment import (
    QualityAssessment,
)
from apps.catalog.services.quality_assessment_engine import (
    QualityAssessmentEngineError,
    assess_destination_content,
)


class QualityAssessmentServiceError(Exception):
    """Raised when the quality assessment service cannot complete."""


class QualityAssessmentService:
    """Application-level entry point for quality assessments."""

    def assess_destination_content(
        self,
        discovery_run,
        content_draft,
        *,
        workflow_id=None,
        iteration=0,
    ) -> QualityAssessment:
        """Assess a persisted destination content draft.

        The service delegates quality rules to the deterministic engine.
        It does not modify the research or content records.
        """

        try:
            assessment = assess_destination_content(
                discovery_run=discovery_run,
                content_draft=content_draft,
                workflow_id=workflow_id,
                iteration=iteration,
            )
        except QualityAssessmentEngineError as exc:
            raise QualityAssessmentServiceError(
                f"Quality değerlendirmesi tamamlanamadı: {exc}"
            ) from exc
        except Exception as exc:
            raise QualityAssessmentServiceError(
                "Quality değerlendirmesi sırasında beklenmeyen bir hata oluştu."
            ) from exc

        if not isinstance(assessment, QualityAssessment):
            raise QualityAssessmentServiceError(
                "Assessment Engine geçerli bir QualityAssessment üretmedi."
            )

        if assessment.publication_allowed is not False:
            raise QualityAssessmentServiceError(
                "Quality Agent yayın izni veremez."
            )

        if assessment.review_required is not True:
            raise QualityAssessmentServiceError(
                "İnsan incelemesi zorunluluğu kaldırılamaz."
            )

        if assessment.subject_type != "DESTINATION_CONTENT":
            raise QualityAssessmentServiceError(
                "Assessment beklenen subject_type değerini taşımıyor."
            )

        if assessment.subject_id != str(content_draft.pk):
            raise QualityAssessmentServiceError(
                "Assessment ile ContentDraft kimlikleri eşleşmiyor."
            )

        return assessment


def assess_destination_content_quality(
    discovery_run,
    content_draft,
    *,
    workflow_id=None,
    iteration=0,
) -> QualityAssessment:
    """Convenience function for destination content quality assessment."""

    return QualityAssessmentService().assess_destination_content(
        discovery_run=discovery_run,
        content_draft=content_draft,
        workflow_id=workflow_id,
        iteration=iteration,
    )
