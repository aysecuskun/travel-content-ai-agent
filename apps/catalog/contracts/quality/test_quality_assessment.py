
from unittest import TestCase

from pydantic import ValidationError

from apps.catalog.contracts.quality.quality_assessment import (
    QUALITY_AGENT_NAME,
    QUALITY_AGENT_VERSION,
    QUALITY_POLICY_VERSION,
    QualityAssessment,
    QualityCheck,
    QualityFeedback,
    QualityFinding,
)


class QualityAssessmentContractTests(TestCase):

    def make_finding(self, **overrides):
        data = {
            "finding_code": "CONTENT_MISSING_INFORMATION",
            "category": "CONTENT",
            "severity": "HIGH",
            "description": "Some required destination information is missing.",
            "affected_agent": "content_agent",
            "evidence_refs": ["content_draft:12"],
        }
        data.update(overrides)
        return QualityFinding(**data)

    def make_feedback(self, **overrides):
        data = {
            "target_agent": "content_agent",
            "instruction": "Add the missing destination information.",
            "reason": "The content does not meet completeness requirements.",
            "related_finding_codes": [
                "CONTENT_MISSING_INFORMATION",
            ],
            "priority": "HIGH",
        }
        data.update(overrides)
        return QualityFeedback(**data)

    def make_assessment(self, **overrides):
        data = {
            "assessment_id": "quality-001",
            "workflow_id": "workflow-001",
            "subject_type": "DESTINATION_CONTENT",
            "subject_id": "destination-001",
            "iteration": 0,
            "decision": "PASS",
            "risk_level": "LOW",
            "checks": [
                QualityCheck(
                    check_name="content_completeness",
                    category="CONTENT",
                    status="PASS",
                    evaluator="DETERMINISTIC",
                    reason="All required content fields are present.",
                    evidence_refs=["content_draft:12"],
                    confidence=1.0,
                )
            ],
            "findings": [],
            "feedback": [],
            "review_required": True,
            "publication_allowed": False,
        }
        data.update(overrides)
        return QualityAssessment(**data)

    def test_creates_valid_assessment(self):
        assessment = self.make_assessment()

        self.assertIsInstance(assessment, QualityAssessment)
        self.assertEqual(assessment.decision, "PASS")

    def test_contains_contract_version(self):
        assessment = self.make_assessment()

        self.assertEqual(
            assessment.contract_name,
            "QualityAssessment",
        )
        self.assertEqual(
            assessment.contract_version,
            "1.0.0",
        )

    def test_contains_agent_identity(self):
        assessment = self.make_assessment()

        self.assertEqual(assessment.agent_name, QUALITY_AGENT_NAME)
        self.assertEqual(assessment.agent_version, QUALITY_AGENT_VERSION)
        self.assertEqual(assessment.policy_version, QUALITY_POLICY_VERSION)

    def test_publication_is_never_allowed(self):
        assessment = self.make_assessment()

        self.assertFalse(assessment.publication_allowed)

    def test_rejects_publication_permission(self):
        with self.assertRaises(ValidationError):
            self.make_assessment(publication_allowed=True)

    def test_rework_requires_findings(self):
        with self.assertRaises(ValidationError):
            self.make_assessment(
                decision="REWORK",
                feedback=[self.make_feedback()],
            )

    def test_rework_requires_feedback(self):
        with self.assertRaises(ValidationError):
            self.make_assessment(
                decision="REWORK",
                findings=[self.make_finding()],
            )

    def test_valid_rework_assessment(self):
        assessment = self.make_assessment(
            decision="REWORK",
            risk_level="HIGH",
            findings=[self.make_finding()],
            feedback=[self.make_feedback()],
        )

        self.assertEqual(assessment.decision, "REWORK")
        self.assertEqual(len(assessment.findings), 1)
        self.assertEqual(len(assessment.feedback), 1)

    def test_review_requires_human_review(self):
        with self.assertRaises(ValidationError):
            self.make_assessment(
                decision="REVIEW",
                review_required=False,
            )

    def test_fail_requires_human_review(self):
        with self.assertRaises(ValidationError):
            self.make_assessment(
                decision="FAIL",
                findings=[self.make_finding()],
                review_required=False,
            )

    def test_fail_requires_findings(self):
        with self.assertRaises(ValidationError):
            self.make_assessment(decision="FAIL")

    def test_rejects_duplicate_finding_codes(self):
        finding = self.make_finding()

        with self.assertRaises(ValidationError):
            self.make_assessment(
                decision="REWORK",
                findings=[
                    finding,
                    finding.model_copy(),
                ],
                feedback=[self.make_feedback()],
            )

    def test_feedback_must_reference_existing_finding(self):
        feedback = self.make_feedback(
            related_finding_codes=["UNKNOWN_FINDING"],
        )

        with self.assertRaises(ValidationError):
            self.make_assessment(
                decision="REWORK",
                findings=[self.make_finding()],
                feedback=[feedback],
            )

    def test_feedback_can_reference_multiple_existing_findings(self):
        first = self.make_finding()
        second = self.make_finding(
            finding_code="CONTENT_LANGUAGE_QUALITY",
            description="The content requires language improvements.",
        )

        feedback = self.make_feedback(
            related_finding_codes=[
                "CONTENT_MISSING_INFORMATION",
                "CONTENT_LANGUAGE_QUALITY",
            ],
        )

        assessment = self.make_assessment(
            decision="REWORK",
            risk_level="HIGH",
            findings=[first, second],
            feedback=[feedback],
        )

        self.assertEqual(
            len(assessment.feedback[0].related_finding_codes),
            2,
        )

    def test_rejects_invalid_iteration(self):
        with self.assertRaises(ValidationError):
            self.make_assessment(iteration=-1)

    def test_rejects_invalid_confidence(self):
        with self.assertRaises(ValidationError):
            QualityCheck(
                check_name="test_check",
                category="CONTENT",
                status="PASS",
                evaluator="LLM",
                reason="Test result.",
                confidence=1.5,
            )

    def test_rejects_unknown_fields(self):
        with self.assertRaises(ValidationError):
            self.make_assessment(unexpected_field="not_allowed")

    def test_rejects_invalid_target_agent(self):
        with self.assertRaises(ValidationError):
            self.make_feedback(target_agent="unknown_agent")

    def test_rejects_invalid_quality_decision(self):
        with self.assertRaises(ValidationError):
            self.make_assessment(decision="APPROVED")


if __name__ == "__main__":
    import unittest

    unittest.main()
