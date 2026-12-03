from django.core.exceptions import ValidationError
from django.test import TestCase

from apps.catalog.models import (
    CopyrightAssessment,
    DiscoveryRun,
    ImageCandidate,
    ImageSearchRun,
)
from apps.catalog.image_rights_models import ImageRightsVerification


class CopyrightAssessmentModelTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        discovery_run = DiscoveryRun.objects.create(
            name="Copyright Assessment Test"
        )

        search_run = ImageSearchRun.objects.create(
            discovery_run=discovery_run,
            provider=ImageSearchRun.Provider.WIKIMEDIA,
            search_query="Galata Tower",
        )

        cls.candidate = ImageCandidate.objects.create(
            search_run=search_run,
            provider_image_id="test-image-001",
            image_url="https://upload.wikimedia.org/test-image.jpg",
        )

        cls.metadata_snapshot = (
            cls.candidate.get_rights_metadata_snapshot()
        )

        cls.verification = ImageRightsVerification.objects.create(
            image_candidate=cls.candidate,
            decision=ImageRightsVerification.Decision.REVIEW,
            verifier_name="image_rights_verifier",
            verifier_version="1.5.2",
            policy_version="1.2.0",
            metadata_snapshot=cls.metadata_snapshot,
            evidence_snapshot=[],
            checks={},
            reasons=["Test verification"],
        )

    def build_assessment(self, **overrides):
        data = {
            "image_candidate": self.candidate,
            "preliminary_verification": self.verification,
            "recommendation": CopyrightAssessment.Recommendation.REVIEW,
            "risk_level": CopyrightAssessment.RiskLevel.MEDIUM,
            "review_required": True,
            "publication_allowed": False,
            "checks": [],
            "findings": [],
            "evidence_ids": [],
            "metadata_snapshot": self.metadata_snapshot,
            "evidence_snapshot": [],
            "agent_name": "copyright_agent",
            "agent_version": "0.1.0",
            "policy_version": "1.0.0",
            "assessment_hash": "a" * 64,
        }
        data.update(overrides)
        return CopyrightAssessment(**data)

    def build_assessment_with_snapshot(
        self,
        evidence_snapshot,
        evidence_ids,
    ):
        verification = ImageRightsVerification.objects.create(
            image_candidate=self.candidate,
            decision=ImageRightsVerification.Decision.REVIEW,
            verifier_name="image_rights_verifier",
            verifier_version="1.5.2",
            policy_version="1.2.0",
            metadata_snapshot=self.metadata_snapshot,
            evidence_snapshot=evidence_snapshot,
            checks={},
            reasons=["Test verification"],
        )

        return self.build_assessment(
            preliminary_verification=verification,
            evidence_snapshot=evidence_snapshot,
            evidence_ids=evidence_ids,
        )

    def test_valid_assessment_can_be_created(self):
        assessment = self.build_assessment()
        assessment.save()

        self.assertIsNotNone(assessment.pk)
        self.assertFalse(assessment.publication_allowed)
        self.assertTrue(assessment.review_required)

    def test_publication_allowed_is_forced_to_false(self):
        assessment = self.build_assessment(
            publication_allowed=True
        )
        assessment.save()

        self.assertFalse(assessment.publication_allowed)

    def test_review_required_is_forced_to_true(self):
        assessment = self.build_assessment(
            review_required=False
        )
        assessment.save()

        self.assertTrue(assessment.review_required)

    def test_reject_requires_findings(self):
        assessment = self.build_assessment(
            recommendation=CopyrightAssessment.Recommendation.REJECT,
            findings=[],
        )

        with self.assertRaises(ValidationError):
            assessment.save()

    def test_reject_with_findings_is_valid(self):
        assessment = self.build_assessment(
            recommendation=CopyrightAssessment.Recommendation.REJECT,
            findings=[
                {
                    "finding_code": "LICENSE_PROHIBITED",
                    "severity": "HIGH",
                    "description": "License prohibits the intended use.",
                    "evidence_ids": [],
                }
            ],
        )
        assessment.save()

        self.assertIsNotNone(assessment.pk)

    def test_invalid_assessment_hash_is_rejected(self):
        assessment = self.build_assessment(
            assessment_hash="invalid-hash"
        )

        with self.assertRaises(ValidationError):
            assessment.save()

    def test_duplicate_evidence_ids_are_rejected(self):
        assessment = self.build_assessment_with_snapshot(
            evidence_snapshot=[
                {"evidence_id": 1},
                {"evidence_id": 2},
            ],
            evidence_ids=[1, 1],
        )

        with self.assertRaises(ValidationError):
            assessment.save()

    def test_evidence_id_not_in_snapshot_is_rejected(self):
        assessment = self.build_assessment_with_snapshot(
            evidence_snapshot=[
                {"evidence_id": 1},
            ],
            evidence_ids=[2],
        )

        with self.assertRaises(ValidationError):
            assessment.save()

    def test_non_positive_evidence_id_is_rejected(self):
        assessment = self.build_assessment_with_snapshot(
            evidence_snapshot=[
                {"evidence_id": 1},
            ],
            evidence_ids=[0],
        )

        with self.assertRaises(ValidationError):
            assessment.save()

    def test_metadata_snapshot_mismatch_is_rejected(self):
        assessment = self.build_assessment(
            metadata_snapshot={"image_url": "https://example.com/other.jpg"}
        )

        with self.assertRaises(ValidationError):
            assessment.save()

    def test_evidence_snapshot_mismatch_is_rejected(self):
        assessment = self.build_assessment(
            evidence_snapshot=[{"evidence_id": 1}]
        )

        with self.assertRaises(ValidationError):
            assessment.save()

    def test_verification_must_belong_to_same_candidate(self):
        other_candidate = ImageCandidate.objects.create(
            search_run=self.candidate.search_run,
            provider_image_id="test-image-002",
            image_url="https://upload.wikimedia.org/other-image.jpg",
        )

        assessment = self.build_assessment(
            image_candidate=other_candidate
        )

        with self.assertRaises(ValidationError):
            assessment.save()

    def test_assessment_cannot_be_updated(self):
        assessment = self.build_assessment()
        assessment.save()

        assessment.risk_level = CopyrightAssessment.RiskLevel.HIGH

        with self.assertRaises(ValueError):
            assessment.save()

    def test_assessment_cannot_be_deleted(self):
        assessment = self.build_assessment()
        assessment.save()

        with self.assertRaises(ValueError):
            assessment.delete()