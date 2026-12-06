
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from apps.catalog.contracts.quality.quality_assessment import (
    QualityAssessment,
)
from apps.catalog.services.quality_agent import (
    QualityAgent,
    QualityAgentError,
    QualityAgentResult,
    assess_destination_content_quality_with_agent,
)
from apps.catalog.services.quality_assessment_service import (
    QualityAssessmentServiceError,
)


class QualityAgentTests(SimpleTestCase):
    def setUp(self):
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
        "apps.catalog.services.quality_agent.assess_destination_content_quality"
    )
    def test_successful_assessment_returns_quality_agent_result(
        self,
        mock_assess,
    ):
        mock_assess.return_value = self.assessment

        result = QualityAgent().assess_destination_content(
            self.discovery_run,
            self.content_draft,
            workflow_id="workflow-test-001",
            iteration=0,
        )

        self.assertIsInstance(result, QualityAgentResult)
        self.assertIs(result.assessment, self.assessment)
        self.assertEqual(result.workflow_id, "workflow-test-001")
        self.assertEqual(result.subject_type, "DESTINATION_CONTENT")
        self.assertEqual(result.subject_id, "25")
        self.assertEqual(result.iteration, 0)
        self.assertEqual(result.decision, "PASS")
        self.assertEqual(result.risk_level, "LOW")

        mock_assess.assert_called_once_with(
            discovery_run=self.discovery_run,
            content_draft=self.content_draft,
            workflow_id="workflow-test-001",
            iteration=0,
        )

    @patch(
        "apps.catalog.services.quality_agent.assess_destination_content_quality"
    )
    def test_service_error_is_wrapped_as_quality_agent_error(
        self,
        mock_assess,
    ):
        mock_assess.side_effect = QualityAssessmentServiceError(
            "Assessment service error"
        )

        with self.assertRaises(QualityAgentError) as context:
            QualityAgent().assess_destination_content(
                self.discovery_run,
                self.content_draft,
            )

        self.assertIsInstance(
            context.exception.__cause__,
            QualityAssessmentServiceError,
        )

    @patch(
        "apps.catalog.services.quality_agent.assess_destination_content_quality"
    )
    def test_unexpected_service_error_is_wrapped(
        self,
        mock_assess,
    ):
        mock_assess.side_effect = RuntimeError("Unexpected error")

        with self.assertRaises(QualityAgentError) as context:
            QualityAgent().assess_destination_content(
                self.discovery_run,
                self.content_draft,
            )

        self.assertIsInstance(
            context.exception.__cause__,
            RuntimeError,
        )

    @patch(
        "apps.catalog.services.quality_agent.assess_destination_content_quality"
    )
    def test_invalid_assessment_type_is_rejected(
        self,
        mock_assess,
    ):
        mock_assess.return_value = {"decision": "PASS"}

        with self.assertRaises(QualityAgentError):
            QualityAgent().assess_destination_content(
                self.discovery_run,
                self.content_draft,
            )

    @patch(
        "apps.catalog.services.quality_agent.assess_destination_content_quality"
    )
    def test_wrong_subject_type_is_rejected(
        self,
        mock_assess,
    ):
        mock_assess.return_value = self.assessment.model_copy(
            update={"subject_type": "IMAGE_CANDIDATE"}
        )

        with self.assertRaises(QualityAgentError):
            QualityAgent().assess_destination_content(
                self.discovery_run,
                self.content_draft,
            )

    @patch(
        "apps.catalog.services.quality_agent.assess_destination_content_quality"
    )
    def test_wrong_subject_id_is_rejected(
        self,
        mock_assess,
    ):
        mock_assess.return_value = self.assessment.model_copy(
            update={"subject_id": "999"}
        )

        with self.assertRaises(QualityAgentError):
            QualityAgent().assess_destination_content(
                self.discovery_run,
                self.content_draft,
            )

    @patch(
        "apps.catalog.services.quality_agent.assess_destination_content_quality"
    )
    def test_human_review_requirement_cannot_be_disabled(
        self,
        mock_assess,
    ):
        mock_assess.return_value = self.assessment.model_copy(
            update={"review_required": False}
        )

        with self.assertRaises(QualityAgentError):
            QualityAgent().assess_destination_content(
                self.discovery_run,
                self.content_draft,
            )

    @patch(
        "apps.catalog.services.quality_agent.assess_destination_content_quality"
    )
    def test_publication_permission_cannot_be_enabled(
        self,
        mock_assess,
    ):
        mock_assess.return_value = self.assessment.model_copy(
            update={"publication_allowed": True}
        )

        with self.assertRaises(QualityAgentError):
            QualityAgent().assess_destination_content(
                self.discovery_run,
                self.content_draft,
            )

    @patch(
        "apps.catalog.services.quality_agent.assess_destination_content_quality"
    )
    def test_convenience_function_uses_quality_agent(
        self,
        mock_assess,
    ):
        mock_assess.return_value = self.assessment

        result = assess_destination_content_quality_with_agent(
            self.discovery_run,
            self.content_draft,
            workflow_id="workflow-test-001",
            iteration=2,
        )

        self.assertIsInstance(result, QualityAgentResult)

        mock_assess.assert_called_once_with(
            discovery_run=self.discovery_run,
            content_draft=self.content_draft,
            workflow_id="workflow-test-001",
            iteration=2,
        )
