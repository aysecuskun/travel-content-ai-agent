from datetime import datetime, timezone

from pydantic import ValidationError
from django.test import SimpleTestCase

from apps.catalog.contracts.copyright.copyright_assessment import (
    CopyrightAssessment,
)
from apps.catalog.contracts.copyright.copyright_review import (
    CopyrightReview,
)


class CopyrightAssessmentContractTests(SimpleTestCase):

    def valid_assessment_data(self):
        return {
            "candidate_id": 1,
            "recommendation": "REVIEW",
            "risk_level": "MEDIUM",
            "review_required": True,
            "publication_allowed": False,
            "checks": [
                {
                    "check_name": "evidence_integrity",
                    "status": "PASS",
                    "reason": "Evidence integrity is valid.",
                    "evidence_ids": [1],
                }
            ],
            "findings": [],
            "evidence_ids": [1],
            "agent_version": "0.1.0",
            "policy_version": "1.0.0",
        }

    def test_valid_assessment_is_created(self):
        assessment = CopyrightAssessment(
            **self.valid_assessment_data()
        )

        self.assertEqual(assessment.candidate_id, 1)
        self.assertEqual(assessment.recommendation, "REVIEW")
        self.assertFalse(assessment.publication_allowed)
        self.assertTrue(assessment.review_required)

    def test_publication_permission_true_is_rejected(self):
        data = self.valid_assessment_data()
        data["publication_allowed"] = True

        with self.assertRaises(ValidationError):
            CopyrightAssessment(**data)

    def test_review_required_false_is_rejected(self):
        data = self.valid_assessment_data()
        data["review_required"] = False

        with self.assertRaises(ValidationError):
            CopyrightAssessment(**data)

    def test_reject_without_findings_is_rejected(self):
        data = self.valid_assessment_data()
        data["recommendation"] = "REJECT"
        data["findings"] = []

        with self.assertRaises(ValidationError):
            CopyrightAssessment(**data)

    def test_reject_with_finding_is_accepted(self):
        data = self.valid_assessment_data()
        data["recommendation"] = "REJECT"
        data["risk_level"] = "HIGH"
        data["findings"] = [
            {
                "finding_code": "PROHIBITED_USAGE",
                "severity": "HIGH",
                "description": "Evidence confirms prohibited usage.",
                "evidence_ids": [1],
            }
        ]

        assessment = CopyrightAssessment(**data)

        self.assertEqual(assessment.recommendation, "REJECT")

    def test_duplicate_evidence_ids_are_rejected(self):
        data = self.valid_assessment_data()
        data["evidence_ids"] = [1, 1]

        with self.assertRaises(ValidationError):
            CopyrightAssessment(**data)

    def test_invalid_decision_is_rejected(self):
        data = self.valid_assessment_data()
        data["recommendation"] = "PENDING"

        with self.assertRaises(ValidationError):
            CopyrightAssessment(**data)

    def test_invalid_risk_level_is_rejected(self):
        data = self.valid_assessment_data()
        data["risk_level"] = "EXTREME"

        with self.assertRaises(ValidationError):
            CopyrightAssessment(**data)

    def test_unknown_field_is_rejected(self):
        data = self.valid_assessment_data()
        data["unexpected_field"] = "not allowed"

        with self.assertRaises(ValidationError):
            CopyrightAssessment(**data)

    def test_assignment_validation_is_enabled(self):
        assessment = CopyrightAssessment(
            **self.valid_assessment_data()
        )

        with self.assertRaises(ValidationError):
            assessment.candidate_id = 0


class CopyrightReviewContractTests(SimpleTestCase):

    def valid_review_data(self):
        return {
            "assessment_id": 1,
            "candidate_id": 1,
            "reviewer_id": 10,
            "decision": "APPROVED",
            "review_note": "Rights evidence reviewed.",
            "reviewed_at": datetime.now(timezone.utc),
            "metadata_snapshot": {
                "commercial_use_allowed": True,
                "modification_allowed": True,
            },
        }

    def test_valid_approval_review_is_created(self):
        review = CopyrightReview(**self.valid_review_data())

        self.assertEqual(review.decision, "APPROVED")
        self.assertEqual(review.reviewer_id, 10)

    def test_valid_rejection_requires_reason(self):
        data = self.valid_review_data()
        data["decision"] = "REJECTED"
        data["review_note"] = "Insufficient rights evidence."

        review = CopyrightReview(**data)

        self.assertEqual(review.decision, "REJECTED")

    def test_rejection_without_reason_is_rejected(self):
        data = self.valid_review_data()
        data["decision"] = "REJECTED"
        data["review_note"] = "   "

        with self.assertRaises(ValidationError):
            CopyrightReview(**data)

    def test_invalid_decision_is_rejected(self):
        data = self.valid_review_data()
        data["decision"] = "NEEDS_REVISION"

        with self.assertRaises(ValidationError):
            CopyrightReview(**data)

    def test_non_positive_ids_are_rejected(self):
        data = self.valid_review_data()
        data["reviewer_id"] = 0

        with self.assertRaises(ValidationError):
            CopyrightReview(**data)

    def test_unknown_field_is_rejected(self):
        data = self.valid_review_data()
        data["approved_for_publication"] = True

        with self.assertRaises(ValidationError):
            CopyrightReview(**data)

    def test_metadata_snapshot_defaults_to_empty_dict(self):
        data = self.valid_review_data()
        del data["metadata_snapshot"]

        review = CopyrightReview(**data)

        self.assertEqual(review.metadata_snapshot, {})