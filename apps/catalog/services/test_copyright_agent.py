from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from apps.catalog.contracts.copyright.copyright_assessment import (
    CopyrightAssessment,
)
from apps.catalog.contracts.images.image_evidence_package import (
    ImageEvidencePackage,
)
from apps.catalog.services.copyright_agent import (
    COPYRIGHT_AGENT_NAME,
    COPYRIGHT_AGENT_VERSION,
    CopyrightAgent,
    CopyrightAgentError,
    CopyrightAgentResult,
    process_copyright_evidence_package,
    process_image_agent_result,
)


class CopyrightAgentTests(TestCase):

    def setUp(self):
        self.agent = CopyrightAgent()

        self.package = ImageEvidencePackage(
            candidate_id=15,
            image={
                "image_url": "https://upload.wikimedia.org/example.jpg",
            },
            source={
                "provider": "wikimedia",
                "provider_image_id": "test-image-15",
                "source_page_url": (
                    "https://commons.wikimedia.org/wiki/File:Example.jpg"
                ),
                "title": "Example image",
            },
            creator={
                "photographer_name": "Jane Doe",
                "rights_holder": "Jane Doe",
            },
            license={
                "code": "CC BY-SA 4.0",
                "name": "Creative Commons Attribution Share Alike 4.0",
                "url": "https://creativecommons.org/licenses/by-sa/4.0/",
            },
            attribution={
                "required": True,
                "text": "Jane Doe / CC BY-SA 4.0",
            },
            reported_permissions={
                "commercial_use_allowed": True,
                "modification_allowed": True,
                "permission_evidence_url": None,
            },
            evidence={
                "records": [],
                "total_count": 0,
                "collection_status": "partial",
            },
            integrity={
                "all_collected_records_valid": True,
                "failed_record_ids": [],
            },
            preliminary_assessment={
                "decision": "review",
                "verifier_version": "1.5.2",
                "policy_version": "1.2.0",
                "reasons": ["Manual review required"],
            },
        )

        self.assessment = CopyrightAssessment(
            candidate_id=15,
            recommendation="REVIEW",
            risk_level="MEDIUM",
            review_required=True,
            publication_allowed=False,
            checks=[],
            findings=[],
            evidence_ids=[],
            agent_name=COPYRIGHT_AGENT_NAME,
            agent_version=COPYRIGHT_AGENT_VERSION,
            policy_version="1.0.0",
            assessment_hash="a" * 64,
        )

        self.assessment_record = SimpleNamespace(pk=501)

    def test_agent_identity(self):
        self.assertEqual(self.agent.name, COPYRIGHT_AGENT_NAME)
        self.assertEqual(self.agent.version, COPYRIGHT_AGENT_VERSION)

    @patch(
        "apps.catalog.services.copyright_agent.persist_copyright_assessment"
    )
    @patch(
        "apps.catalog.services.copyright_agent.assess_image_evidence_package"
    )
    def test_processes_and_persists_evidence_package(
        self,
        mock_assess,
        mock_persist,
    ):
        mock_assess.return_value = self.assessment
        mock_persist.return_value = self.assessment_record

        result = self.agent.process_evidence_package(
            self.package,
            verification_id=101,
        )

        self.assertIsInstance(result, CopyrightAgentResult)
        self.assertEqual(result.candidate_id, 15)
        self.assertEqual(result.verification_id, 101)
        self.assertEqual(result.assessment_id, 501)
        self.assertEqual(result.recommendation, "REVIEW")
        self.assertEqual(result.risk_level, "MEDIUM")
        self.assertIs(result.assessment, self.assessment)
        self.assertIs(
            result.assessment_record,
            self.assessment_record,
        )

        mock_assess.assert_called_once_with(self.package)
        mock_persist.assert_called_once_with(
            self.package,
            self.assessment,
        )

    @patch(
        "apps.catalog.services.copyright_agent.persist_copyright_assessment"
    )
    @patch(
        "apps.catalog.services.copyright_agent.assess_image_evidence_package"
    )
    def test_consumes_image_agent_result(
        self,
        mock_assess,
        mock_persist,
    ):
        mock_assess.return_value = self.assessment
        mock_persist.return_value = self.assessment_record

        image_agent_result = SimpleNamespace(
            candidate_id=15,
            verification_id=101,
            evidence_package=self.package,
        )

        result = self.agent.process_image_agent_result(
            image_agent_result,
        )

        self.assertEqual(result.candidate_id, 15)
        self.assertEqual(result.verification_id, 101)
        self.assertEqual(result.assessment_id, 501)

        mock_assess.assert_called_once_with(self.package)
        mock_persist.assert_called_once_with(
            self.package,
            self.assessment,
        )

    def test_rejects_image_agent_result_without_package(self):
        image_agent_result = SimpleNamespace(
            candidate_id=15,
            verification_id=None,
            evidence_package=None,
        )

        with self.assertRaises(CopyrightAgentError):
            self.agent.process_image_agent_result(
                image_agent_result,
            )

    def test_rejects_candidate_id_mismatch(self):
        image_agent_result = SimpleNamespace(
            candidate_id=99,
            verification_id=101,
            evidence_package=self.package,
        )

        with self.assertRaises(CopyrightAgentError):
            self.agent.process_image_agent_result(
                image_agent_result,
            )

    def test_rejects_invalid_package_type(self):
        with self.assertRaises(CopyrightAgentError):
            self.agent.process_evidence_package(
                "invalid package",
            )

    @patch(
        "apps.catalog.services.copyright_agent.assess_image_evidence_package"
    )
    def test_wraps_assessment_engine_error(self, mock_assess):
        mock_assess.side_effect = RuntimeError("Assessment failed")

        with self.assertRaises(CopyrightAgentError) as context:
            self.agent.process_evidence_package(self.package)

        self.assertIn(
            "Copyright değerlendirmesi başarısız",
            str(context.exception),
        )

    @patch(
        "apps.catalog.services.copyright_agent.persist_copyright_assessment"
    )
    @patch(
        "apps.catalog.services.copyright_agent.assess_image_evidence_package"
    )
    def test_wraps_persistence_error(
        self,
        mock_assess,
        mock_persist,
    ):
        mock_assess.return_value = self.assessment
        mock_persist.side_effect = RuntimeError("Database error")

        with self.assertRaises(CopyrightAgentError) as context:
            self.agent.process_evidence_package(self.package)

        self.assertIn(
            "Copyright değerlendirmesi kaydedilemedi",
            str(context.exception),
        )

    @patch(
        "apps.catalog.services.copyright_agent.persist_copyright_assessment"
    )
    @patch(
        "apps.catalog.services.copyright_agent.assess_image_evidence_package"
    )
    def test_rejects_assessment_with_publication_permission(
        self,
        mock_assess,
        mock_persist,
    ):
        invalid_assessment = self.assessment.model_copy(
            update={"publication_allowed": True},
        )
        mock_assess.return_value = invalid_assessment

        with self.assertRaises(CopyrightAgentError):
            self.agent.process_evidence_package(self.package)

        mock_persist.assert_not_called()

    @patch(
        "apps.catalog.services.copyright_agent.persist_copyright_assessment"
    )
    @patch(
        "apps.catalog.services.copyright_agent.assess_image_evidence_package"
    )
    def test_rejects_assessment_without_human_review(
        self,
        mock_assess,
        mock_persist,
    ):
        invalid_assessment = self.assessment.model_copy(
            update={"review_required": False},
        )
        mock_assess.return_value = invalid_assessment

        with self.assertRaises(CopyrightAgentError):
            self.agent.process_evidence_package(self.package)

        mock_persist.assert_not_called()

    @patch(
        "apps.catalog.services.copyright_agent.persist_copyright_assessment"
    )
    @patch(
        "apps.catalog.services.copyright_agent.assess_image_evidence_package"
    )
    def test_rejects_assessment_for_another_candidate(
        self,
        mock_assess,
        mock_persist,
    ):
        invalid_assessment = self.assessment.model_copy(
            update={"candidate_id": 999},
        )
        mock_assess.return_value = invalid_assessment

        with self.assertRaises(CopyrightAgentError):
            self.agent.process_evidence_package(self.package)

        mock_persist.assert_not_called()

    @patch(
        "apps.catalog.services.copyright_agent.persist_copyright_assessment"
    )
    @patch(
        "apps.catalog.services.copyright_agent.assess_image_evidence_package"
    )
    def test_rejects_missing_persistence_record(
        self,
        mock_assess,
        mock_persist,
    ):
        mock_assess.return_value = self.assessment
        mock_persist.return_value = None

        with self.assertRaises(CopyrightAgentError):
            self.agent.process_evidence_package(self.package)

    @patch(
        "apps.catalog.services.copyright_agent.persist_copyright_assessment"
    )
    @patch(
        "apps.catalog.services.copyright_agent.assess_image_evidence_package"
    )
    def test_convenience_function_processes_package(
        self,
        mock_assess,
        mock_persist,
    ):
        mock_assess.return_value = self.assessment
        mock_persist.return_value = self.assessment_record

        result = process_copyright_evidence_package(
            self.package,
            verification_id=101,
        )

        self.assertIsInstance(result, CopyrightAgentResult)
        self.assertEqual(result.assessment_id, 501)

    @patch(
        "apps.catalog.services.copyright_agent.persist_copyright_assessment"
    )
    @patch(
        "apps.catalog.services.copyright_agent.assess_image_evidence_package"
    )
    def test_image_agent_convenience_function(
        self,
        mock_assess,
        mock_persist,
    ):
        mock_assess.return_value = self.assessment
        mock_persist.return_value = self.assessment_record

        image_agent_result = SimpleNamespace(
            candidate_id=15,
            verification_id=101,
            evidence_package=self.package,
        )

        result = process_image_agent_result(image_agent_result)

        self.assertIsInstance(result, CopyrightAgentResult)
        self.assertEqual(result.assessment_id, 501)