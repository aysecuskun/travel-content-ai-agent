
"""Tests for the Orchestrator quality decision contract."""

from pydantic import ValidationError
from django.test import SimpleTestCase

from apps.catalog.contracts.orchestrator.quality_decision import (
    QualityDecisionResult,
)


class QualityDecisionResultTests(SimpleTestCase):

    def valid_data(self):
        return {
            "workflow_id": "workflow-001",
            "assessment_id": "assessment-001",
            "decision": "REWORK",
            "action": "ROUTE_FEEDBACK",
            "iteration": 1,
            "max_iterations": 3,
            "routes": [
                {
                    "workflow_id": "workflow-001",
                    "target_agent": "content_agent",
                    "instruction": "Improve destination content completeness.",
                    "reason": "Quality findings require content revision.",
                    "iteration": 1,
                    "priority": "HIGH",
                    "related_finding_codes": ["CONTENT-001"],
                }
            ],
            "directives": [],
            "human_review_required": True,
            "publication_allowed": False,
        }

    def test_valid_quality_decision_is_accepted(self):
        result = QualityDecisionResult(**self.valid_data())

        self.assertEqual(result.workflow_id, "workflow-001")
        self.assertEqual(result.decision, "REWORK")
        self.assertEqual(result.action, "ROUTE_FEEDBACK")
        self.assertEqual(len(result.routes), 1)

    def test_empty_workflow_id_is_rejected(self):
        data = self.valid_data()
        data["workflow_id"] = ""

        with self.assertRaises(ValidationError):
            QualityDecisionResult(**data)

    def test_empty_assessment_id_is_rejected(self):
        data = self.valid_data()
        data["assessment_id"] = ""

        with self.assertRaises(ValidationError):
            QualityDecisionResult(**data)

    def test_invalid_decision_is_rejected(self):
        data = self.valid_data()
        data["decision"] = "UNKNOWN"

        with self.assertRaises(ValidationError):
            QualityDecisionResult(**data)

    def test_invalid_action_is_rejected(self):
        data = self.valid_data()
        data["action"] = "PUBLISH"

        with self.assertRaises(ValidationError):
            QualityDecisionResult(**data)

    def test_negative_iteration_is_rejected(self):
        data = self.valid_data()
        data["iteration"] = -1

        with self.assertRaises(ValidationError):
            QualityDecisionResult(**data)

    def test_max_iterations_must_be_positive(self):
        data = self.valid_data()
        data["max_iterations"] = 0

        with self.assertRaises(ValidationError):
            QualityDecisionResult(**data)

    def test_max_iterations_cannot_exceed_ten(self):
        data = self.valid_data()
        data["max_iterations"] = 11

        with self.assertRaises(ValidationError):
            QualityDecisionResult(**data)

    def test_route_from_another_workflow_is_rejected(self):
        data = self.valid_data()
        data["routes"][0]["workflow_id"] = "workflow-999"

        with self.assertRaises(ValidationError):
            QualityDecisionResult(**data)

    def test_route_from_another_iteration_is_rejected(self):
        data = self.valid_data()
        data["routes"][0]["iteration"] = 2

        with self.assertRaises(ValidationError):
            QualityDecisionResult(**data)

    def test_route_feedback_requires_at_least_one_route(self):
        data = self.valid_data()
        data["routes"] = []

        with self.assertRaises(ValidationError):
            QualityDecisionResult(**data)

    def test_publication_cannot_be_allowed(self):
        data = self.valid_data()
        data["publication_allowed"] = True

        with self.assertRaises(ValidationError):
            QualityDecisionResult(**data)

    def test_directive_from_another_workflow_is_rejected(self):
        data = self.valid_data()
        data["directives"] = [
            {
                "workflow_id": "workflow-999",
                "directive_type": "PAUSE_WORKFLOW",
                "instruction": "Pause the workflow.",
                "reason": "Workflow consistency test.",
                "iteration": 1,
                "priority": "MEDIUM",
                "related_finding_codes": [],
            }
        ]

        with self.assertRaises(ValidationError):
            QualityDecisionResult(**data)

    def test_directive_from_another_iteration_is_rejected(self):
        data = self.valid_data()
        data["directives"] = [
            {
                "workflow_id": "workflow-001",
                "directive_type": "PAUSE_WORKFLOW",
                "instruction": "Pause the workflow.",
                "reason": "Iteration consistency test.",
                "iteration": 2,
                "priority": "MEDIUM",
                "related_finding_codes": [],
            }
        ]

        with self.assertRaises(ValidationError):
            QualityDecisionResult(**data)

    def test_non_route_action_can_have_empty_routes(self):
        data = self.valid_data()
        data["decision"] = "REVIEW"
        data["action"] = "REQUEST_HUMAN_REVIEW"
        data["routes"] = []

        result = QualityDecisionResult(**data)

        self.assertEqual(result.routes, [])
        self.assertEqual(result.action, "REQUEST_HUMAN_REVIEW")
