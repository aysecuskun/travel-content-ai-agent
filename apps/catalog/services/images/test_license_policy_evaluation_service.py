
from django.test import TestCase

from apps.catalog.models import (
    DiscoveryRun,
    ImageCandidate,
    ImageLicensePolicyEvaluation,
    ImageSearchRun,
)

from apps.catalog.services.images.license_policy_evaluation_service import (
    ImageLicensePolicyEvaluationError,
    evaluate_and_record_license_policy,
)


class ImageLicensePolicyEvaluationServiceTests(TestCase):
    def setUp(self):
        self.discovery_run = DiscoveryRun.objects.create(
            name="Lisans politikası test çalışması",
        )

        self.search_run = ImageSearchRun.objects.create(
            discovery_run=self.discovery_run,
            provider=ImageSearchRun.Provider.WIKIMEDIA,
            search_query="Galata Tower",
        )

        self.candidate = ImageCandidate.objects.create(
            search_run=self.search_run,
            provider_image_id="test-image-001",
            image_url=(
                "https://upload.wikimedia.org/"
                "wikipedia/commons/test-image.jpg"
            ),
            source_page_url=(
                "https://commons.wikimedia.org/wiki/File:Test.jpg"
            ),
            title="Test image",
            photographer_name="Test Photographer",
            license_code="CC BY 4.0",
            license_name="Creative Commons Attribution 4.0",
            license_url="https://creativecommons.org/licenses/by/4.0/",
            commercial_use_allowed=True,
            modification_allowed=True,
            attribution_required=True,
            attribution_text="Photo by Test Photographer",
            copyright_status=ImageCandidate.CopyrightStatus.PENDING,
            rights_evidence={
                "provider": "wikimedia",
                "license_metadata": "CC BY 4.0",
            },
        )

    def test_evaluation_record_is_created(self):
        evaluation = evaluate_and_record_license_policy(
            self.candidate
        )

        self.assertIsInstance(
            evaluation,
            ImageLicensePolicyEvaluation,
        )
        self.assertTrue(evaluation.pk)
        self.assertEqual(
            evaluation.image_candidate_id,
            self.candidate.pk,
        )
        self.assertEqual(
            evaluation.decision,
            ImageLicensePolicyEvaluation.Decision.ACCEPT,
        )

    def test_evaluation_stores_policy_information(self):
        evaluation = evaluate_and_record_license_policy(
            self.candidate
        )

        self.assertTrue(evaluation.policy_code)
        self.assertEqual(evaluation.policy_version, "1.1.0")
        self.assertIsInstance(evaluation.reasons, list)
        self.assertTrue(evaluation.reasons)

    def test_evaluation_stores_metadata_snapshot(self):
        evaluation = evaluate_and_record_license_policy(
            self.candidate
        )

        snapshot = evaluation.metadata_snapshot

        self.assertEqual(snapshot["image_url"], self.candidate.image_url)
        self.assertEqual(
            snapshot["source_page_url"],
            self.candidate.source_page_url,
        )
        self.assertEqual(
            snapshot["license_code"],
            self.candidate.license_code,
        )
        self.assertEqual(
            snapshot["license_name"],
            self.candidate.license_name,
        )
        self.assertEqual(
            snapshot["commercial_use_allowed"],
            self.candidate.commercial_use_allowed,
        )
        self.assertEqual(
            snapshot["modification_allowed"],
            self.candidate.modification_allowed,
        )
        self.assertEqual(
            snapshot["attribution_required"],
            self.candidate.attribution_required,
        )
        self.assertEqual(
            snapshot["rights_evidence"],
            self.candidate.rights_evidence,
        )

    def test_non_commercial_license_is_rejected(self):
        self.candidate.license_code = "CC BY-NC 4.0"
        self.candidate.license_name = (
            "Creative Commons Attribution-NonCommercial 4.0"
        )
        self.candidate.commercial_use_allowed = False
        self.candidate.save()

        evaluation = evaluate_and_record_license_policy(
            self.candidate
        )

        self.assertEqual(
            evaluation.decision,
            ImageLicensePolicyEvaluation.Decision.REJECT,
        )

    def test_unknown_license_requires_review(self):
        self.candidate.license_code = "UNKNOWN LICENSE"
        self.candidate.license_name = "Unknown license"
        self.candidate.save()

        evaluation = evaluate_and_record_license_policy(
            self.candidate
        )

        self.assertEqual(
            evaluation.decision,
            ImageLicensePolicyEvaluation.Decision.REVIEW,
        )

    def test_each_evaluation_creates_a_new_immutable_record(self):
        first = evaluate_and_record_license_policy(
            self.candidate
        )

        self.candidate.license_code = "CC BY-SA 4.0"
        self.candidate.license_name = (
            "Creative Commons Attribution-ShareAlike 4.0"
        )
        self.candidate.save()

        second = evaluate_and_record_license_policy(
            self.candidate
        )

        self.assertNotEqual(first.pk, second.pk)
        self.assertEqual(
            ImageLicensePolicyEvaluation.objects.filter(
                image_candidate=self.candidate
            ).count(),
            2,
        )

        first.refresh_from_db()

        self.assertEqual(
            first.metadata_snapshot["license_code"],
            "CC BY 4.0",
        )

    def test_evaluation_does_not_change_human_copyright_status(self):
        original_status = self.candidate.copyright_status

        evaluate_and_record_license_policy(self.candidate)

        self.candidate.refresh_from_db()

        self.assertEqual(
            self.candidate.copyright_status,
            original_status,
        )
        self.assertEqual(
            self.candidate.copyright_status,
            ImageCandidate.CopyrightStatus.PENDING,
        )

    def test_invalid_object_raises_service_error(self):
        with self.assertRaises(ImageLicensePolicyEvaluationError):
            evaluate_and_record_license_policy(object())

    def test_unsaved_candidate_raises_service_error(self):
        unsaved_candidate = ImageCandidate()

        with self.assertRaises(ImageLicensePolicyEvaluationError):
            evaluate_and_record_license_policy(unsaved_candidate)

    def test_existing_evaluation_cannot_be_updated(self):
        evaluation = evaluate_and_record_license_policy(
            self.candidate
        )

        evaluation.review_note = "Değiştirilmiş kayıt"

        with self.assertRaises(ValueError):
            evaluation.save()

    def test_existing_evaluation_cannot_be_deleted(self):
        evaluation = evaluate_and_record_license_policy(
            self.candidate
        )

        with self.assertRaises(ValueError):
            evaluation.delete()

        self.assertTrue(
            ImageLicensePolicyEvaluation.objects.filter(
                pk=evaluation.pk
            ).exists()
        )
