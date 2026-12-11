
"""Tests for Orchestrator quality decision service."""

from django.test import SimpleTestCase

from apps.catalog.contracts.orchestrator.workflow import WorkflowState
from apps.catalog.contracts.quality.quality_assessment import (
    QualityAssessment,
    QualityFinding,
    QualityFeedback,
)
from apps.catalog.services.orchestrator_quality_decision import (
    decide_quality_outcome,
)


class OrchestratorQualityDecisionTests(SimpleTestCase):
    """Test quality assessment interpretation by Orchestrator."""

    def make_workflow(self, **overrides):
        data = {
            "workflow_id": "workflow-001",
            "iteration": 0,
            "max_iterations": 3,
        }
        data.update(overrides)
        return WorkflowState(**data)

    def make_assessment(self, decision="PASS", **overrides):
        data = {
            "assessment_id": "assessment-001",
            "workflow_id": "workflow-001",
            "subject_type": "DESTINATION_CONTENT",
            "subject_id": "content-001",
            "iteration": 0,
            "decision": decision,
            "risk_level": "LOW",
            "review_required": True,
        }
        data.update(overrides)
        return QualityAssessment(**data)

    def make_finding(self):
        return QualityFinding(
            finding_code="CONTENT-001",
            category="CONTENT",
            severity="HIGH",
            description="Destination content requires correction.",
            affected_agent="content_agent",
        )

    def make_feedback(self, target_agent="content_agent"):
        return QualityFeedback(
            target_agent=target_agent,
            instruction="Correct the identified content issue.",
            reason="The quality assessment identified an issue.",
            related_finding_codes=["CONTENT-001"],
            priority="HIGH",
        )

    def test_pass_requests_human_review(self):
        result = decide_quality_outcome(
            self.make_assessment("PASS"),
            self.make_workflow(),
        )

        self.assertEqual(result.action, "REQUEST_HUMAN_REVIEW")
        self.assertTrue(result.human_review_required)
        self.assertFalse(result.publication_allowed)

    def test_review_requests_human_review(self):
        result = decide_quality_outcome(
            self.make_assessment("REVIEW"),
            self.make_workflow(),
        )

        self.assertEqual(result.action, "REQUEST_HUMAN_REVIEW")
        self.assertTrue(result.human_review_required)

    def test_fail_stops_workflow(self):
        finding = self.make_finding()
        assessment = self.make_assessment(
            "FAIL",
            findings=[finding],
        )

        result = decide_quality_outcome(
            assessment,
            self.make_workflow(),
        )

        self.assertEqual(result.action, "STOP_WORKFLOW")
        self.assertEqual(len(result.directives), 1)
        self.assertEqual(
            result.directives[0].directive_type,
            "STOP_WORKFLOW",
        )
        self.assertEqual(
            result.directives[0].related_finding_codes,
            ["CONTENT-001"],
        )
        self.assertFalse(result.publication_allowed)

    def test_rework_routes_feedback_to_specialist_agent(self):
        assessment = self.make_assessment(
            "REWORK",
            findings=[self.make_finding()],
            feedback=[self.make_feedback()],
        )

        result = decide_quality_outcome(
            assessment,
            self.make_workflow(),
        )

        self.assertEqual(result.action, "ROUTE_FEEDBACK")
        self.assertEqual(len(result.routes), 1)
        self.assertEqual(
            result.routes[0].target_agent,
            "content_agent",
        )
        self.assertFalse(result.publication_allowed)

    def test_rework_to_orchestrator_creates_pause_directive(self):
        assessment = self.make_assessment(
            "REWORK",
            findings=[self.make_finding()],
            feedback=[
                self.make_feedback(target_agent="orchestrator")
            ],
        )

        result = decide_quality_outcome(
            assessment,
            self.make_workflow(),
        )

        self.assertEqual(result.action, "PAUSE_WORKFLOW")
        self.assertEqual(len(result.routes), 0)
        self.assertEqual(len(result.directives), 1)
        self.assertEqual(
            result.directives[0].directive_type,
            "PAUSE_WORKFLOW",
        )

    def test_mixed_feedback_creates_routes_and_directives(self):
        assessment = self.make_assessment(
            "REWORK",
            findings=[self.make_finding()],
            feedback=[
                self.make_feedback("content_agent"),
                self.make_feedback("orchestrator"),
            ],
        )

        result = decide_quality_outcome(
            assessment,
            self.make_workflow(),
        )

        self.assertEqual(result.action, "ROUTE_FEEDBACK")
        self.assertEqual(len(result.routes), 1)
        self.assertEqual(len(result.directives), 1)

    def test_iteration_limit_requests_human_review(self):
        workflow = self.make_workflow(
            iteration=3,
            max_iterations=3,
        )
        assessment = self.make_assessment(
            "REWORK",
            iteration=3,
            findings=[self.make_finding()],
            feedback=[self.make_feedback()],
        )

        result = decide_quality_outcome(assessment, workflow)

        self.assertEqual(result.action, "REQUEST_HUMAN_REVIEW")
        self.assertEqual(len(result.routes), 0)
        self.assertEqual(len(result.directives), 1)
        self.assertEqual(
            result.directives[0].directive_type,
            "REQUEST_HUMAN_REVIEW",
        )

    def test_missing_workflow_id_is_rejected(self):
        assessment = self.make_assessment(
            "PASS",
            workflow_id=None,
        )

        with self.assertRaises(ValueError):
            decide_quality_outcome(
                assessment,
                self.make_workflow(),
            )

    def test_mismatched_workflow_id_is_rejected(self):
        assessment = self.make_assessment(
            "PASS",
            workflow_id="workflow-002",
        )

        with self.assertRaises(ValueError):
            decide_quality_outcome(
                assessment,
                self.make_workflow(),
            )

    def test_mismatched_iteration_is_rejected(self):
        assessment = self.make_assessment(
            "PASS",
            iteration=1,
        )

        with self.assertRaises(ValueError):
            decide_quality_outcome(
                assessment,
                self.make_workflow(),
            )

    def test_invalid_assessment_type_is_rejected(self):
        with self.assertRaises(TypeError):
            decide_quality_outcome(
                {"decision": "PASS"},
                self.make_workflow(),
            )

    def test_invalid_workflow_type_is_rejected(self):
        with self.assertRaises(TypeError):
            decide_quality_outcome(
                self.make_assessment("PASS"),
                {"workflow_id": "workflow-001"},
            )
