
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from apps.catalog.models import (
    DiscoveryRun,
    ImageCandidate,
    ImageSearchRun,
    ImageRightsEvidence,
    ImageRightsVerification,
)

from apps.catalog.services.images.rights_evidence_service import (
    record_image_rights_evidence,
)

from apps.catalog.services.images.rights_verification_service import (
    verify_image_rights,
)

from apps.catalog.services.images.evidence_package_builder import (
    ImageEvidencePackageBuilderError,
    build_image_evidence_package,
)


class ImageEvidencePackageBuilderTests(TestCase):

    def setUp(self):
        discovery_run = DiscoveryRun.objects.create(
            name="Galata Kulesi kanıt paketi testi",
        )

        search_run = ImageSearchRun.objects.create(
            discovery_run=discovery_run,
            provider=ImageSearchRun.Provider.WIKIMEDIA,
            search_query="Galata Tower",
        )

        self.candidate = ImageCandidate.objects.create(
            search_run=search_run,
            provider_image_id="galata-package-001",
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

    def add_evidence(
        self,
        evidence_type=ImageRightsEvidence.EvidenceType.SOURCE_PAGE,
        collection_status="collected",
        source_url="https://example.com/evidence",
        content_snapshot=None,
        claims=None,
    ):
        return record_image_rights_evidence(
            image_candidate=self.candidate,
            evidence_type=evidence_type,
            source_url=source_url,
            source_name="Test evidence source",
            content_snapshot=(
                content_snapshot
                if content_snapshot is not None
                else {"verified_test_content": True}
            ),
            claims=claims or {},
            collection_status=collection_status,
            http_status=(
                200 if collection_status == "collected" else 503
            ),
        )

    def create_verification(self):
        return verify_image_rights(self.candidate)

    def assert_package_rejected_after_tampering(
        self,
        evidence,
        **updates,
    ):
        """Simulate direct database modification after verification."""

        ImageRightsEvidence.objects.filter(
            pk=evidence.pk,
        ).update(**updates)

        with self.assertRaises(ImageEvidencePackageBuilderError):
            build_image_evidence_package(self.candidate)

    # ---------------------------------------------------------
    # Basic package creation tests
    # ---------------------------------------------------------

    def test_builds_package_successfully(self):
        evidence = self.add_evidence()
        verification = self.create_verification()

        package = build_image_evidence_package(self.candidate)

        self.assertEqual(package.candidate_id, self.candidate.pk)

        self.assertEqual(
            package.image.image_url,
            self.candidate.image_url,
        )

        self.assertEqual(
            package.source.provider,
            self.candidate.search_run.provider,
        )

        self.assertEqual(
            package.source.provider_image_id,
            self.candidate.provider_image_id,
        )

        self.assertEqual(
            package.creator.photographer_name,
            self.candidate.photographer_name,
        )

        self.assertEqual(
            package.license.code,
            self.candidate.license_code,
        )

        self.assertEqual(
            package.attribution.text,
            self.candidate.attribution_text,
        )

        self.assertEqual(
            package.preliminary_assessment.decision,
            verification.decision,
        )

        self.assertEqual(package.evidence.total_count, 1)

        self.assertEqual(
            package.evidence.records[0].evidence_id,
            evidence.pk,
        )

    def test_package_contains_evidence_integrity_information(self):
        self.add_evidence()
        self.create_verification()

        package = build_image_evidence_package(self.candidate)

        evidence_reference = package.evidence.records[0]

        self.assertTrue(evidence_reference.integrity_valid)
        self.assertTrue(evidence_reference.usable_for_verification)
        self.assertTrue(
            package.integrity.all_collected_records_valid
        )

        self.assertEqual(
            evidence_reference.collection_status,
            ImageRightsEvidence.CollectionStatus.COLLECTED,
        )

    def test_package_preserves_preliminary_review_decision(self):
        self.add_evidence()

        verification = self.create_verification()

        package = build_image_evidence_package(self.candidate)

        self.assertEqual(
            package.preliminary_assessment.decision,
            ImageRightsVerification.Decision.REVIEW,
        )

        self.assertEqual(
            package.preliminary_assessment.verifier_version,
            verification.verifier_version,
        )

        self.assertEqual(
            package.preliminary_assessment.policy_version,
            verification.policy_version,
        )

    # ---------------------------------------------------------
    # Missing and invalid input tests
    # ---------------------------------------------------------

    def test_rejects_invalid_candidate_type(self):
        with self.assertRaises(ImageEvidencePackageBuilderError):
            build_image_evidence_package("invalid candidate")

    def test_rejects_unsaved_candidate(self):
        unsaved_candidate = ImageCandidate(
            provider_image_id="unsaved-image",
        )

        with self.assertRaises(ImageEvidencePackageBuilderError):
            build_image_evidence_package(unsaved_candidate)

    def test_rejects_candidate_without_verification(self):
        self.add_evidence()

        with self.assertRaises(ImageEvidencePackageBuilderError):
            build_image_evidence_package(self.candidate)

    # ---------------------------------------------------------
    # Metadata and evidence snapshot consistency tests
    # ---------------------------------------------------------

    def test_rejects_stale_metadata_snapshot(self):
        self.add_evidence()
        self.create_verification()

        self.candidate.license_code = "CC BY 4.0"
        self.candidate.save(update_fields=["license_code"])

        with self.assertRaises(ImageEvidencePackageBuilderError):
            build_image_evidence_package(self.candidate)

    def test_rejects_evidence_added_after_verification(self):
        self.add_evidence()
        self.create_verification()

        self.add_evidence(
            evidence_type=ImageRightsEvidence.EvidenceType.LICENSE_TERMS,
            source_url="https://example.com/license",
        )

        with self.assertRaises(ImageEvidencePackageBuilderError):
            build_image_evidence_package(self.candidate)

    def test_rejects_evidence_changed_after_verification(self):
        evidence = self.add_evidence()
        self.create_verification()

        self.assert_package_rejected_after_tampering(
            evidence,
            source_url="https://example.com/modified-evidence",
        )

    # ---------------------------------------------------------
    # Evidence snapshot field tampering tests
    # ---------------------------------------------------------

    def test_rejects_source_name_changed_after_verification(self):
        evidence = self.add_evidence()
        self.create_verification()

        self.assert_package_rejected_after_tampering(
            evidence,
            source_name="Modified evidence source",
        )

    def test_rejects_http_status_changed_after_verification(self):
        evidence = self.add_evidence()
        self.create_verification()

        self.assert_package_rejected_after_tampering(
            evidence,
            http_status=201,
        )

    def test_rejects_claims_changed_after_verification(self):
        evidence = self.add_evidence(
            claims={"original_claim": True},
        )
        self.create_verification()

        self.assert_package_rejected_after_tampering(
            evidence,
            claims={"original_claim": False},
        )

    def test_rejects_collected_at_changed_after_verification(self):
        evidence = self.add_evidence()
        self.create_verification()

        self.assert_package_rejected_after_tampering(
            evidence,
            collected_at=evidence.collected_at + timedelta(seconds=1),
        )

    # ---------------------------------------------------------
    # Content and hash tampering tests
    # ---------------------------------------------------------

    def test_rejects_content_snapshot_changed_after_verification(self):
        evidence = self.add_evidence()
        self.create_verification()

        self.assert_package_rejected_after_tampering(
            evidence,
            content_snapshot={"tampered_content": True},
        )

    def test_rejects_evidence_hash_changed_after_verification(self):
        evidence = self.add_evidence()
        self.create_verification()

        self.assert_package_rejected_after_tampering(
            evidence,
            evidence_sha256="0" * 64,
        )

    def test_rejects_content_hash_changed_after_verification(self):
        evidence = self.add_evidence()
        self.create_verification()

        self.assert_package_rejected_after_tampering(
            evidence,
            content_sha256="0" * 64,
        )

    # ---------------------------------------------------------
    # Collection status tests
    # ---------------------------------------------------------

    def test_package_reports_complete_collection(self):
        self.add_evidence()
        self.create_verification()

        package = build_image_evidence_package(self.candidate)

        self.assertEqual(
            package.evidence.collection_status,
            "complete",
        )

    def test_package_reports_partial_collection(self):
        self.add_evidence()

        self.add_evidence(
            evidence_type=ImageRightsEvidence.EvidenceType.LICENSE_TERMS,
            collection_status="failed",
            source_url="https://example.com/failed-license",
            content_snapshot={},
        )

        self.create_verification()

        package = build_image_evidence_package(self.candidate)

        self.assertEqual(
            package.evidence.collection_status,
            "partial",
        )

        self.assertEqual(package.evidence.total_count, 2)

    def test_package_reports_failed_collection(self):
        self.add_evidence(
            collection_status="failed",
            source_url="https://example.com/failed",
            content_snapshot={},
        )

        self.create_verification()

        package = build_image_evidence_package(self.candidate)

        self.assertEqual(
            package.evidence.collection_status,
            "failed",
        )

        self.assertFalse(
            package.integrity.all_collected_records_valid
        )
