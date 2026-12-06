
"""Tests for the Quality Assessment Service."""

from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from apps.catalog.contracts.quality.quality_assessment import (
    QualityAssessment,
)
from apps.catalog.services.quality_assessment_engine import (
    QualityAssessmentEngineError,
)
from apps.catalog.services.quality_assessment_service import (
    QualityAssessmentService,
    QualityAssessmentServiceError,
)


class QualityAssessmentServiceTests(SimpleTestCase):
    def setUp(self):
        self.service = QualityAssessmentService()

        self.discovery_run = SimpleNamespace(pk=10)
        self.content_draft = SimpleNamespace(pk=25)

        self.assessment = QualityAssessment(
            assessment_id="quality-assessment-test-001",
            workflow_id="workflow-test-001",
            subject_type="DESTINATION_CONTENT",
            subject_id="25",
            iteration=0,
            decision="PASS",
            risk_level="LOW",
            checks=[],
            findings=[],
            feedback=[],
            review_required=True,
            publication_allowed=False,
        )

    @patch(
        "apps.catalog.services.quality_assessment_service."
        "assess_destination_content"
    )
    def test_successful_assessment_returns_engine_result(
        self,
        engine_mock,
    ):
        engine_mock.return_value = self.assessment

        result = self.service.assess_destination_content(
            self.discovery_run,
            self.content_draft,
            workflow_id="workflow-test-001",
            iteration=0,
        )

        self.assertIs(result, self.assessment)

        engine_mock.assert_called_once_with(
            discovery_run=self.discovery_run,
            content_draft=self.content_draft,
            workflow_id="workflow-test-001",
            iteration=0,
        )

    @patch(
        "apps.catalog.services.quality_assessment_service."
        "assess_destination_content"
    )
    def test_engine_error_is_wrapped_as_service_error(
        self,
        engine_mock,
    ):
        engine_mock.side_effect = QualityAssessmentEngineError(
            "Invalid content draft."
        )

        with self.assertRaises(QualityAssessmentServiceError) as context:
            self.service.assess_destination_content(
                self.discovery_run,
                self.content_draft,
            )

        self.assertIn(
            "Quality değerlendirmesi tamamlanamadı",
            str(context.exception),
        )

        self.assertIsInstance(
            context.exception.__cause__,
            QualityAssessmentEngineError,
        )

    @patch(
        "apps.catalog.services.quality_assessment_service."
        "assess_destination_content"
    )
    def test_unexpected_engine_error_is_wrapped(
        self,
        engine_mock,
    ):
        engine_mock.side_effect = RuntimeError("Unexpected failure")

        with self.assertRaises(QualityAssessmentServiceError) as context:
            self.service.assess_destination_content(
                self.discovery_run,
                self.content_draft,
            )

        self.assertIn(
            "beklenmeyen bir hata",
            str(context.exception),
        )

        self.assertIsInstance(
            context.exception.__cause__,
            RuntimeError,
        )

    @patch(
        "apps.catalog.services.quality_assessment_service."
        "assess_destination_content"
    )
    def test_invalid_engine_result_is_rejected(
        self,
        engine_mock,
    ):
        engine_mock.return_value = {
            "decision": "PASS",
        }

        with self.assertRaises(QualityAssessmentServiceError) as context:
            self.service.assess_destination_content(
                self.discovery_run,
                self.content_draft,
            )

        self.assertIn(
            "geçerli bir QualityAssessment",
            str(context.exception),
        )

    @patch(
        "apps.catalog.services.quality_assessment_service."
        "assess_destination_content"
    )
    def test_wrong_subject_type_is_rejected(
        self,
        engine_mock,
    ):
        invalid_assessment = self.assessment.model_copy(
            update={"subject_type": "IMAGE_CANDIDATE"}
        )
        engine_mock.return_value = invalid_assessment

        with self.assertRaises(QualityAssessmentServiceError) as context:
            self.service.assess_destination_content(
                self.discovery_run,
                self.content_draft,
            )

        self.assertIn(
            "subject_type",
            str(context.exception),
        )

    @patch(
        "apps.catalog.services.quality_assessment_service."
        "assess_destination_content"
    )
    def test_wrong_subject_id_is_rejected(
        self,
        engine_mock,
    ):
        invalid_assessment = self.assessment.model_copy(
            update={"subject_id": "999"}
        )
        engine_mock.return_value = invalid_assessment

        with self.assertRaises(QualityAssessmentServiceError) as context:
            self.service.assess_destination_content(
                self.discovery_run,
                self.content_draft,
            )

        self.assertIn(
            "kimlikleri eşleşmiyor",
            str(context.exception),
        )

    @patch(
        "apps.catalog.services.quality_assessment_service."
        "assess_destination_content"
    )
    def test_human_review_requirement_cannot_be_disabled(
        self,
        engine_mock,
    ):
        invalid_assessment = self.assessment.model_copy(
            update={"review_required": False}
        )
        engine_mock.return_value = invalid_assessment

        with self.assertRaises(QualityAssessmentServiceError) as context:
            self.service.assess_destination_content(
                self.discovery_run,
                self.content_draft,
            )

        self.assertIn(
            "İnsan incelemesi zorunluluğu",
            str(context.exception),
        )

    @patch(
        "apps.catalog.services.quality_assessment_service."
        "assess_destination_content"
    )
    def test_convenience_function_uses_service(
        self,
        engine_mock,
    ):
        from apps.catalog.services.quality_assessment_service import (
            assess_destination_content_quality,
        )

        engine_mock.return_value = self.assessment

        result = assess_destination_content_quality(
            self.discovery_run,
            self.content_draft,
            workflow_id="workflow-test-001",
            iteration=2,
        )

        self.assertIs(result, self.assessment)

        engine_mock.assert_called_once_with(
            discovery_run=self.discovery_run,
            content_draft=self.content_draft,
            workflow_id="workflow-test-001",
            iteration=2,
        )
