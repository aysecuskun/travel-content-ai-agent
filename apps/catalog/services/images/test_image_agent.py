
from unittest.mock import patch, MagicMock

from django.test import TestCase

from apps.catalog.models import (
    DiscoveryRun,
    ImageCandidate,
    ImageSearchRun,
    ImageRightsVerification,
)

from apps.catalog.services.images.image_agent import (
    IMAGE_AGENT_NAME,
    IMAGE_AGENT_VERSION,
    ImageAgent,
    ImageAgentError,
    ImageAgentResult,
    ImageAgentRunResult,
    process_image_candidate,
    process_image_search_run,
)

from apps.catalog.services.images.evidence_package_builder import (
    ImageEvidencePackageBuilderError,
)

from apps.catalog.services.images.search_service import (
    ImageSearchServiceError,
)

from apps.catalog.services.images.image_downloader import (
    ImageDownloadError,
)


class ImageAgentTests(TestCase):

    def setUp(self):
        discovery_run = DiscoveryRun.objects.create(
            name="Image Agent test run",
        )

        self.search_run = ImageSearchRun.objects.create(
            discovery_run=discovery_run,
            provider=ImageSearchRun.Provider.WIKIMEDIA,
            search_query="Galata Tower",
        )

        self.candidate = ImageCandidate.objects.create(
            search_run=self.search_run,
            provider_image_id="image-agent-test-001",
            image_url="https://upload.wikimedia.org/example.jpg",
            source_page_url=(
                "https://commons.wikimedia.org/wiki/File:Example.jpg"
            ),
            title="Galata Tower",
            photographer_name="Jane Doe",
            rights_holder="Jane Doe",
            license_name="CC BY-SA 4.0",
            license_code="CC BY-SA 4.0",
            license_url=(
                "https://creativecommons.org/licenses/by-sa/4.0/"
            ),
            commercial_use_allowed=True,
            modification_allowed=True,
            attribution_required=True,
            attribution_text="Jane Doe / CC BY-SA 4.0",
        )

        self.agent = ImageAgent()

    def make_verification(self, decision=None, pk=101):
        verification = MagicMock()
        verification.pk = pk
        verification.decision = (
            decision
            or ImageRightsVerification.Decision.REVIEW
        )
        return verification

    def make_search_result(
        self,
        results_count=1,
        created=1,
        updated=0,
    ):
        return {
            "results_count": results_count,
            "created": created,
            "updated": updated,
        }

    def create_second_candidate(self):
        return ImageCandidate.objects.create(
            search_run=self.search_run,
            provider_image_id="image-agent-test-002",
            image_url="https://upload.wikimedia.org/example-2.jpg",
            source_page_url=(
                "https://commons.wikimedia.org/wiki/File:Example2.jpg"
            ),
            title="Galata Tower second image",
            photographer_name="John Doe",
            rights_holder="John Doe",
            license_name="CC BY-SA 4.0",
            license_code="CC BY-SA 4.0",
            license_url=(
                "https://creativecommons.org/licenses/by-sa/4.0/"
            ),
            commercial_use_allowed=True,
            modification_allowed=True,
            attribution_required=True,
            attribution_text="John Doe / CC BY-SA 4.0",
        )

    # ---------------------------------------------------------
    # Basic agent tests
    # ---------------------------------------------------------

    @patch(
        "apps.catalog.services.images.image_agent.build_image_evidence_package"
    )
    @patch(
        "apps.catalog.services.images.image_agent.verify_image_rights"
    )
    def test_processes_candidate_successfully(
        self,
        mock_verify,
        mock_build_package,
    ):
        verification = self.make_verification()
        package = MagicMock()

        mock_verify.return_value = verification
        mock_build_package.return_value = package

        result = self.agent.process_candidate(self.candidate)

        self.assertIsInstance(result, ImageAgentResult)
        self.assertEqual(result.candidate_id, self.candidate.pk)
        self.assertEqual(result.verification_id, verification.pk)
        self.assertEqual(
            result.decision,
            ImageRightsVerification.Decision.REVIEW,
        )
        self.assertIs(result.evidence_package, package)

        mock_verify.assert_called_once_with(self.candidate)
        mock_build_package.assert_called_once_with(self.candidate)

    def test_result_contains_agent_identity(self):
        result = ImageAgentResult(
            candidate_id=self.candidate.pk,
            verification_id=101,
            decision=ImageRightsVerification.Decision.REVIEW,
            evidence_package=MagicMock(),
        )

        self.assertEqual(result.agent_name, IMAGE_AGENT_NAME)
        self.assertEqual(result.agent_version, IMAGE_AGENT_VERSION)

    # ---------------------------------------------------------
    # Decision preservation tests
    # ---------------------------------------------------------

    @patch(
        "apps.catalog.services.images.image_agent.build_image_evidence_package"
    )
    @patch(
        "apps.catalog.services.images.image_agent.verify_image_rights"
    )
    def test_preserves_review_decision(
        self,
        mock_verify,
        mock_build_package,
    ):
        verification = self.make_verification(
            ImageRightsVerification.Decision.REVIEW,
        )

        mock_verify.return_value = verification
        mock_build_package.return_value = MagicMock()

        result = self.agent.process_candidate(self.candidate)

        self.assertEqual(
            result.decision,
            ImageRightsVerification.Decision.REVIEW,
        )

    # ---------------------------------------------------------
    # Input validation tests
    # ---------------------------------------------------------

    def test_rejects_invalid_candidate_type(self):
        with self.assertRaises(ImageAgentError):
            self.agent.process_candidate("invalid candidate")

    def test_rejects_unsaved_candidate(self):
        unsaved_candidate = ImageCandidate(
            provider_image_id="unsaved-image",
        )

        with self.assertRaises(ImageAgentError):
            self.agent.process_candidate(unsaved_candidate)

    def test_rejects_invalid_search_run_type(self):
        with self.assertRaises(ImageAgentError):
            self.agent.process_search_run("invalid search run")

    def test_rejects_unsaved_search_run(self):
        unsaved_search_run = ImageSearchRun(
            search_query="Unsaved search",
        )

        with self.assertRaises(ImageAgentError):
            self.agent.process_search_run(unsaved_search_run)

    def test_rejects_non_boolean_download_option(self):
        with self.assertRaises(ImageAgentError):
            self.agent.process_search_run(
                self.search_run,
                download_images="yes",
            )

    # ---------------------------------------------------------
    # Service failure tests
    # ---------------------------------------------------------

    @patch(
        "apps.catalog.services.images.image_agent.build_image_evidence_package"
    )
    @patch(
        "apps.catalog.services.images.image_agent.verify_image_rights"
    )
    def test_wraps_evidence_package_builder_error(
        self,
        mock_verify,
        mock_build_package,
    ):
        mock_verify.return_value = self.make_verification()
        mock_build_package.side_effect = (
            ImageEvidencePackageBuilderError(
                "Invalid evidence package",
            )
        )

        with self.assertRaises(ImageAgentError) as context:
            self.agent.process_candidate(self.candidate)

        self.assertIn(
            "Evidence Package oluşturulamadı",
            str(context.exception),
        )

    @patch(
        "apps.catalog.services.images.image_agent.verify_image_rights"
    )
    def test_wraps_verification_service_error(self, mock_verify):
        mock_verify.side_effect = RuntimeError(
            "Verification service unavailable",
        )

        with self.assertRaises(ImageAgentError) as context:
            self.agent.process_candidate(self.candidate)

        self.assertIn(
            "Image Agent işlemi başarısız",
            str(context.exception),
        )

    @patch(
        "apps.catalog.services.images.image_agent.build_image_evidence_package"
    )
    @patch(
        "apps.catalog.services.images.image_agent.verify_image_rights"
    )
    def test_convenience_function_processes_candidate(
        self,
        mock_verify,
        mock_build_package,
    ):
        verification = self.make_verification()
        package = MagicMock()

        mock_verify.return_value = verification
        mock_build_package.return_value = package

        result = process_image_candidate(self.candidate)

        self.assertIsInstance(result, ImageAgentResult)
        self.assertEqual(result.candidate_id, self.candidate.pk)

        mock_verify.assert_called_once_with(self.candidate)
        mock_build_package.assert_called_once_with(self.candidate)

    # ---------------------------------------------------------
    # Search workflow tests
    # ---------------------------------------------------------

    @patch(
        "apps.catalog.services.images.image_agent.build_image_evidence_package"
    )
    @patch(
        "apps.catalog.services.images.image_agent.run_wikimedia_image_search"
    )
    def test_processes_search_run_successfully(
        self,
        mock_search,
        mock_build_package,
    ):
        verification = ImageRightsVerification.objects.create(
            image_candidate=self.candidate,
            decision=ImageRightsVerification.Decision.REVIEW,
            verifier_name="test_verifier",
            verifier_version="1.0",
            policy_version="1.0",
            metadata_snapshot={},
            evidence_snapshot={},
            checks={},
            reasons=["Manual review required"],
        )

        package = MagicMock()
        mock_search.return_value = self.make_search_result()
        mock_build_package.return_value = package

        result = self.agent.process_search_run(self.search_run)

        self.assertIsInstance(result, ImageAgentRunResult)
        self.assertEqual(result.search_run_id, self.search_run.pk)
        self.assertEqual(result.results_count, 1)
        self.assertEqual(result.created, 1)
        self.assertEqual(result.updated, 0)
        self.assertEqual(len(result.candidate_results), 1)

        candidate_result = result.candidate_results[0]

        self.assertEqual(
            candidate_result.candidate_id,
            self.candidate.pk,
        )
        self.assertEqual(
            candidate_result.verification_id,
            verification.pk,
        )
        self.assertEqual(
            candidate_result.decision,
            ImageRightsVerification.Decision.REVIEW,
        )
        self.assertIs(
            candidate_result.evidence_package,
            package,
        )

        mock_search.assert_called_once_with(
            self.search_run,
            client=None,
        )
        mock_build_package.assert_called_once_with(self.candidate)

    @patch(
        "apps.catalog.services.images.image_agent.verify_image_rights"
    )
    @patch(
        "apps.catalog.services.images.image_agent.build_image_evidence_package"
    )
    @patch(
        "apps.catalog.services.images.image_agent.run_wikimedia_image_search"
    )
    def test_does_not_repeat_rights_verification(
        self,
        mock_search,
        mock_build_package,
        mock_verify,
    ):
        verification = ImageRightsVerification.objects.create(
            image_candidate=self.candidate,
            decision=ImageRightsVerification.Decision.REVIEW,
            verifier_name="test_verifier",
            verifier_version="1.0",
            policy_version="1.0",
            metadata_snapshot={},
            evidence_snapshot={},
            checks={},
            reasons=["Manual review required"],
        )

        mock_search.return_value = self.make_search_result()
        mock_build_package.return_value = MagicMock()

        result = self.agent.process_search_run(self.search_run)

        self.assertEqual(
            result.candidate_results[0].verification_id,
            verification.pk,
        )
        mock_verify.assert_not_called()

    @patch(
        "apps.catalog.services.images.image_agent.build_image_evidence_package"
    )
    @patch(
        "apps.catalog.services.images.image_agent.run_wikimedia_image_search"
    )
    def test_returns_error_when_verification_is_missing(
        self,
        mock_search,
        mock_build_package,
    ):
        mock_search.return_value = self.make_search_result()

        result = self.agent.process_search_run(self.search_run)

        candidate_result = result.candidate_results[0]

        self.assertIsNone(candidate_result.verification_id)
        self.assertIsNone(candidate_result.evidence_package)
        self.assertIn("doğrulama kaydı bulunamadı", candidate_result.error)

        mock_build_package.assert_not_called()

    @patch(
        "apps.catalog.services.images.image_agent.build_image_evidence_package"
    )
    @patch(
        "apps.catalog.services.images.image_agent.run_wikimedia_image_search"
    )
    def test_continues_when_one_candidate_package_fails(
        self,
        mock_search,
        mock_build_package,
    ):
        second_candidate = self.create_second_candidate()

        first_verification = ImageRightsVerification.objects.create(
            image_candidate=self.candidate,
            decision=ImageRightsVerification.Decision.REVIEW,
            verifier_name="test_verifier",
            verifier_version="1.0",
            policy_version="1.0",
            metadata_snapshot={},
            evidence_snapshot={},
            checks={},
            reasons=["Manual review required"],
        )

        second_verification = ImageRightsVerification.objects.create(
            image_candidate=second_candidate,
            decision=ImageRightsVerification.Decision.REVIEW,
            verifier_name="test_verifier",
            verifier_version="1.0",
            policy_version="1.0",
            metadata_snapshot={},
            evidence_snapshot={},
            checks={},
            reasons=["Manual review required"],
        )

        mock_search.return_value = self.make_search_result(
            results_count=2,
            created=2,
        )

        mock_build_package.side_effect = [
            ImageEvidencePackageBuilderError("Package failed"),
            MagicMock(),
        ]

        result = self.agent.process_search_run(self.search_run)

        self.assertEqual(len(result.candidate_results), 2)
        self.assertEqual(result.failed_candidates, 1)
        self.assertEqual(result.successful_candidates, 1)

        first_result = result.candidate_results[0]
        second_result = result.candidate_results[1]

        self.assertEqual(
            first_result.verification_id,
            first_verification.pk,
        )
        self.assertIsNone(first_result.evidence_package)
        self.assertTrue(first_result.error)

        self.assertEqual(
            second_result.verification_id,
            second_verification.pk,
        )
        self.assertIsNotNone(second_result.evidence_package)

        self.assertEqual(mock_build_package.call_count, 2)

    @patch(
        "apps.catalog.services.images.image_agent.download_wikimedia_image"
    )
    @patch(
        "apps.catalog.services.images.image_agent.build_image_evidence_package"
    )
    @patch(
        "apps.catalog.services.images.image_agent.run_wikimedia_image_search"
    )
    def test_does_not_download_images_by_default(
        self,
        mock_search,
        mock_build_package,
        mock_download,
    ):
        verification = ImageRightsVerification.objects.create(
            image_candidate=self.candidate,
            decision=ImageRightsVerification.Decision.REVIEW,
            verifier_name="test_verifier",
            verifier_version="1.0",
            policy_version="1.0",
            metadata_snapshot={},
            evidence_snapshot={},
            checks={},
            reasons=["Manual review required"],
        )

        mock_search.return_value = self.make_search_result()
        mock_build_package.return_value = MagicMock()

        result = self.agent.process_search_run(self.search_run)

        mock_download.assert_not_called()
        self.assertEqual(
            result.candidate_results[0].verification_id,
            verification.pk,
        )
        self.assertIsNone(
            result.candidate_results[0].download_result,
        )

    @patch(
        "apps.catalog.services.images.image_agent.verify_image_rights"
    )
    @patch(
        "apps.catalog.services.images.image_agent.download_wikimedia_image"
    )
    @patch(
        "apps.catalog.services.images.image_agent.build_image_evidence_package"
    )
    @patch(
        "apps.catalog.services.images.image_agent.run_wikimedia_image_search"
    )
    def test_downloads_images_when_explicitly_requested(
        self,
        mock_search,
        mock_build_package,
        mock_download,
        mock_verify,
    ):
        verification = ImageRightsVerification.objects.create(
            image_candidate=self.candidate,
            decision=ImageRightsVerification.Decision.REVIEW,
            verifier_name="test_verifier",
            verifier_version="1.0",
            policy_version="1.0",
            metadata_snapshot={},
            evidence_snapshot={},
            checks={},
            reasons=["Manual review required"],
        )

        package = MagicMock()
        download_result = {"status": "downloaded"}

        mock_search.return_value = self.make_search_result()
        mock_build_package.return_value = package
        mock_download.return_value = download_result
        mock_verify.return_value = verification

        result = self.agent.process_search_run(
            self.search_run,
            download_images=True,
        )

        mock_download.assert_called_once_with(self.candidate)
        mock_verify.assert_called_once_with(self.candidate)
        mock_build_package.assert_called_once_with(self.candidate)

        candidate_result = result.candidate_results[0]

        self.assertEqual(
            candidate_result.download_result,
            download_result,
        )
        self.assertEqual(
            candidate_result.verification_id,
            verification.pk,
        )
        self.assertEqual(
            candidate_result.decision,
            ImageRightsVerification.Decision.REVIEW,
        )

    @patch(
        "apps.catalog.services.images.image_agent.download_wikimedia_image"
    )
    @patch(
        "apps.catalog.services.images.image_agent.build_image_evidence_package"
    )
    @patch(
        "apps.catalog.services.images.image_agent.run_wikimedia_image_search"
    )
    def test_download_failure_does_not_change_rights_decision(
        self,
        mock_search,
        mock_build_package,
        mock_download,
    ):
        ImageRightsVerification.objects.create(
            image_candidate=self.candidate,
            decision=ImageRightsVerification.Decision.REVIEW,
            verifier_name="test_verifier",
            verifier_version="1.0",
            policy_version="1.0",
            metadata_snapshot={},
            evidence_snapshot={},
            checks={},
            reasons=["Manual review required"],
        )

        mock_search.return_value = self.make_search_result()
        mock_build_package.return_value = MagicMock()
        mock_download.side_effect = ImageDownloadError(
            "Download failed",
        )

        result = self.agent.process_search_run(
            self.search_run,
            download_images=True,
        )

        candidate_result = result.candidate_results[0]

        self.assertEqual(
            candidate_result.decision,
            ImageRightsVerification.Decision.REVIEW,
        )
        self.assertIsNotNone(candidate_result.evidence_package)
        self.assertIn("Download failed", candidate_result.download_error)

    # ---------------------------------------------------------
    # Search service failure tests
    # ---------------------------------------------------------

    @patch(
        "apps.catalog.services.images.image_agent.run_wikimedia_image_search"
    )
    def test_wraps_search_service_error(self, mock_search):
        mock_search.side_effect = ImageSearchServiceError(
            "Wikimedia unavailable",
        )

        with self.assertRaises(ImageAgentError) as context:
            self.agent.process_search_run(self.search_run)

        self.assertIn(
            "Görsel arama işlemi başarısız",
            str(context.exception),
        )

    @patch(
        "apps.catalog.services.images.image_agent.run_wikimedia_image_search"
    )
    def test_wraps_unexpected_search_error(self, mock_search):
        mock_search.side_effect = RuntimeError("Unexpected failure")

        with self.assertRaises(ImageAgentError):
            self.agent.process_search_run(self.search_run)

    # ---------------------------------------------------------
    # Run result and convenience function tests
    # ---------------------------------------------------------

    def test_run_result_counts_candidates(self):
        result = ImageAgentRunResult(
            search_run_id=self.search_run.pk,
            status="completed",
            results_count=2,
            created=2,
            updated=0,
            candidate_results=(
                MagicMock(evidence_package=MagicMock()),
                MagicMock(evidence_package=None),
            ),
        )

        self.assertEqual(result.successful_candidates, 1)
        self.assertEqual(result.failed_candidates, 1)

    @patch(
        "apps.catalog.services.images.image_agent.ImageAgent.process_search_run"
    )
    def test_search_run_convenience_function(self, mock_process):
        expected_result = MagicMock(spec=ImageAgentRunResult)
        mock_process.return_value = expected_result

        result = process_image_search_run(
            self.search_run,
            download_images=True,
        )

        self.assertIs(result, expected_result)

        mock_process.assert_called_once_with(
            self.search_run,
            client=None,
            download_images=True,
        )
