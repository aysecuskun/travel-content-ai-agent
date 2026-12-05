
import hashlib
import json

from django.test import TestCase

from apps.catalog.models import (
    CopyrightAssessment,
    DiscoveryRun,
    ImageCandidate,
    ImageSearchRun,
)

from apps.catalog.contracts.copyright.copyright_assessment import (
    CopyrightAssessment as CopyrightAssessmentContract,
)

from apps.catalog.services.images.rights_verification_service import (
    verify_image_rights,
)

from apps.catalog.services.images.evidence_package_builder import (
    build_image_evidence_package,
)

from apps.catalog.services.copyright_assessment_service import (
    CopyrightAssessmentServiceError,
    persist_copyright_assessment,
)


class CopyrightAssessmentServiceTests(TestCase):

    def setUp(self):
        discovery_run = DiscoveryRun.objects.create(
            name="Copyright Assessment Service Test",
        )

        search_run = ImageSearchRun.objects.create(
            discovery_run=discovery_run,
            provider=ImageSearchRun.Provider.WIKIMEDIA,
            search_query="Galata Tower",
        )

        self.candidate = ImageCandidate.objects.create(
            search_run=search_run,
            provider_image_id="copyright-service-001",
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

        self.verification = verify_image_rights(
            self.candidate
        )

        self.package = build_image_evidence_package(
            self.candidate
        )

    def calculate_hash(self, payload):
        canonical = json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )

        return hashlib.sha256(
            canonical.encode("utf-8")
        ).hexdigest()

    def build_assessment(self, candidate_id=None, **overrides):
        candidate_id = (
            candidate_id
            if candidate_id is not None
            else self.candidate.pk
        )

        payload = {
            "candidate_id": candidate_id,
            "recommendation": "REVIEW",
            "risk_level": "MEDIUM",
            "review_required": True,
            "publication_allowed": False,
            "checks": [],
            "findings": [],
            "evidence_ids": [],
            "agent_name": "copyright_agent",
            "agent_version": "0.1.0",
            "policy_version": "1.0.0",
        }

        payload.update(overrides)

        payload["assessment_hash"] = self.calculate_hash(
            payload
        )

        return CopyrightAssessmentContract(**payload)

    # ---------------------------------------------------------
    # Successful persistence
    # ---------------------------------------------------------

    def test_persists_valid_assessment(self):
        assessment = self.build_assessment()

        record = persist_copyright_assessment(
            self.package,
            assessment,
        )

        self.assertIsNotNone(record.pk)

        self.assertEqual(
            record.image_candidate_id,
            self.candidate.pk,
        )

        self.assertEqual(
            record.preliminary_verification_id,
            self.verification.pk,
        )

        self.assertEqual(
            record.recommendation,
            CopyrightAssessment.Recommendation.REVIEW,
        )

        self.assertEqual(
            record.risk_level,
            CopyrightAssessment.RiskLevel.MEDIUM,
        )

        self.assertTrue(record.review_required)
        self.assertFalse(record.publication_allowed)

        self.assertEqual(
            record.assessment_hash,
            assessment.assessment_hash,
        )

    def test_persists_verification_snapshots(self):
        assessment = self.build_assessment()

        record = persist_copyright_assessment(
            self.package,
            assessment,
        )

        self.assertEqual(
            record.metadata_snapshot,
            self.verification.metadata_snapshot,
        )

        self.assertEqual(
            record.evidence_snapshot,
            self.verification.evidence_snapshot,
        )

    def test_does_not_modify_existing_verification(self):
        original_decision = self.verification.decision
        original_reasons = self.verification.reasons

        assessment = self.build_assessment()

        persist_copyright_assessment(
            self.package,
            assessment,
        )

        self.verification.refresh_from_db()

        self.assertEqual(
            self.verification.decision,
            original_decision,
        )

        self.assertEqual(
            self.verification.reasons,
            original_reasons,
        )

    # ---------------------------------------------------------
    # Input validation
    # ---------------------------------------------------------

    def test_rejects_invalid_package_type(self):
        assessment = self.build_assessment()

        with self.assertRaises(CopyrightAssessmentServiceError):
            persist_copyright_assessment(
                {},
                assessment,
            )

    def test_rejects_invalid_assessment_type(self):
        with self.assertRaises(CopyrightAssessmentServiceError):
            persist_copyright_assessment(
                self.package,
                {},
            )

    def test_rejects_package_and_assessment_candidate_mismatch(self):
        other_candidate = ImageCandidate.objects.create(
            search_run=self.candidate.search_run,
            provider_image_id="copyright-service-002",
            image_url="https://upload.wikimedia.org/other.jpg",
        )

        assessment = self.build_assessment(
            candidate_id=other_candidate.pk,
        )

        with self.assertRaises(CopyrightAssessmentServiceError):
            persist_copyright_assessment(
                self.package,
                assessment,
            )

        self.assertEqual(
            CopyrightAssessment.objects.count(),
            0,
        )

    def test_rejects_nonexistent_candidate(self):
        assessment = self.build_assessment(
            candidate_id=999999,
        )

        with self.assertRaises(CopyrightAssessmentServiceError):
            persist_copyright_assessment(
                self.package,
                assessment,
            )

    # ---------------------------------------------------------
    # Assessment integrity
    # ---------------------------------------------------------

    def test_rejects_assessment_with_invalid_hash(self):
        assessment = self.build_assessment()

        assessment = assessment.model_copy(
            update={"assessment_hash": "0" * 64}
        )

        with self.assertRaises(CopyrightAssessmentServiceError):
            persist_copyright_assessment(
                self.package,
                assessment,
            )

        self.assertEqual(
            CopyrightAssessment.objects.count(),
            0,
        )

    # ---------------------------------------------------------
    # Snapshot consistency
    # ---------------------------------------------------------

    def test_rejects_stale_metadata_snapshot(self):
        assessment = self.build_assessment()

        self.candidate.license_code = "CC BY 4.0"
        self.candidate.save(
            update_fields=["license_code"]
        )

        with self.assertRaises(CopyrightAssessmentServiceError):
            persist_copyright_assessment(
                self.package,
                assessment,
            )

        self.assertEqual(
            CopyrightAssessment.objects.count(),
            0,
        )

    def test_rejects_package_from_an_old_verification(self):
        assessment = self.build_assessment()

        # Create a newer verification after the package was built.
        self.candidate.photographer_name = "Another Photographer"
        self.candidate.save(
            update_fields=["photographer_name"]
        )

        verify_image_rights(self.candidate)

        with self.assertRaises(CopyrightAssessmentServiceError):
            persist_copyright_assessment(
                self.package,
                assessment,
            )

        self.assertEqual(
            CopyrightAssessment.objects.count(),
            0,
        )

    # ---------------------------------------------------------
    # Immutability
    # ---------------------------------------------------------

    def test_persisted_assessment_cannot_be_updated(self):
        assessment = self.build_assessment()

        record = persist_copyright_assessment(
            self.package,
            assessment,
        )

        record.risk_level = CopyrightAssessment.RiskLevel.HIGH

        with self.assertRaises(ValueError):
            record.save()

    def test_persisted_assessment_cannot_be_deleted(self):
        assessment = self.build_assessment()

        record = persist_copyright_assessment(
            self.package,
            assessment,
        )

        with self.assertRaises(ValueError):
            record.delete()
