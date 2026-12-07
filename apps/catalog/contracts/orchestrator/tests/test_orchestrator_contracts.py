
"""Contract tests for Orchestrator."""

from django.test import SimpleTestCase
from pydantic import ValidationError

from apps.catalog.contracts.orchestrator.base import (
    OrchestratorContractModel,
)

from apps.catalog.contracts.orchestrator import (
    AgentExecutionResult,
    AgentRoute,
    HumanReviewRequest,
    WorkflowRequest,
    WorkflowResult,
    WorkflowState,
    WorkflowTransition,
)


class WorkflowRequestContractTests(SimpleTestCase):

    def valid_data(self):
        return {
            "discovery_run_id": 1,
            "catalog_item_id": 10,
            "requested_by": "admin",
            "max_iterations": 3,
            "include_images": True,
        }

    def test_valid_request_is_created(self):
        request = WorkflowRequest(**self.valid_data())

        self.assertEqual(request.discovery_run_id, 1)
        self.assertEqual(request.catalog_item_id, 10)
        self.assertEqual(request.max_iterations, 3)
        self.assertTrue(request.include_images)

    def test_discovery_run_id_must_be_positive(self):
        data = self.valid_data()
        data["discovery_run_id"] = 0

        with self.assertRaises(ValidationError):
            WorkflowRequest(**data)

    def test_catalog_item_id_must_be_positive(self):
        data = self.valid_data()
        data["catalog_item_id"] = 0

        with self.assertRaises(ValidationError):
            WorkflowRequest(**data)

    def test_requested_by_cannot_be_empty(self):
        data = self.valid_data()
        data["requested_by"] = " "

        with self.assertRaises(ValidationError):
            WorkflowRequest(**data)

    def test_max_iterations_must_be_between_one_and_ten(self):
        for value in (0, 11):
            data = self.valid_data()
            data["max_iterations"] = value

            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    WorkflowRequest(**data)

    def test_unknown_fields_are_rejected(self):
        data = self.valid_data()
        data["unexpected_field"] = True

        with self.assertRaises(ValidationError):
            WorkflowRequest(**data)


class WorkflowStateContractTests(SimpleTestCase):

    def test_default_workflow_state(self):
        state = WorkflowState(workflow_id="workflow-001")

        self.assertEqual(state.status, "PENDING")
        self.assertEqual(state.current_stage, "RESEARCH")
        self.assertEqual(state.iteration, 0)
        self.assertEqual(state.max_iterations, 3)
        self.assertFalse(state.iteration_limit_reached)

    def test_iteration_limit_is_detected(self):
        state = WorkflowState(
            workflow_id="workflow-001",
            iteration=3,
            max_iterations=3,
        )

        self.assertTrue(state.iteration_limit_reached)

    def test_iteration_above_limit_is_detected(self):
        state = WorkflowState(
            workflow_id="workflow-001",
            iteration=4,
            max_iterations=3,
        )

        self.assertTrue(state.iteration_limit_reached)

    def test_negative_iteration_is_rejected(self):
        with self.assertRaises(ValidationError):
            WorkflowState(
                workflow_id="workflow-001",
                iteration=-1,
            )

    def test_invalid_status_is_rejected(self):
        with self.assertRaises(ValidationError):
            WorkflowState(
                workflow_id="workflow-001",
                status="UNKNOWN",
            )


class WorkflowTransitionContractTests(SimpleTestCase):

    def valid_data(self):
        return {
            "workflow_id": "workflow-001",
            "from_stage": "RESEARCH",
            "to_stage": "CONTENT",
            "reason": "AGENT_COMPLETED",
            "iteration": 0,
        }

    def test_valid_transition_is_created(self):
        transition = WorkflowTransition(**self.valid_data())

        self.assertEqual(transition.from_stage, "RESEARCH")
        self.assertEqual(transition.to_stage, "CONTENT")

    def test_invalid_stage_is_rejected(self):
        data = self.valid_data()
        data["to_stage"] = "UNKNOWN"

        with self.assertRaises(ValidationError):
            WorkflowTransition(**data)

    def test_invalid_transition_reason_is_rejected(self):
        data = self.valid_data()
        data["reason"] = "UNKNOWN"

        with self.assertRaises(ValidationError):
            WorkflowTransition(**data)

    def test_negative_iteration_is_rejected(self):
        data = self.valid_data()
        data["iteration"] = -1

        with self.assertRaises(ValidationError):
            WorkflowTransition(**data)


class AgentRouteContractTests(SimpleTestCase):

    def valid_data(self):
        return {
            "workflow_id": "workflow-001",
            "target_agent": "content_agent",
            "instruction": "Improve destination content completeness.",
            "reason": "Quality feedback requires content revision.",
            "iteration": 1,
            "priority": "HIGH",
            "related_finding_codes": [
                "CONTENT_MISSING_INFORMATION",
            ],
        }

    def test_valid_route_is_created(self):
        route = AgentRoute(**self.valid_data())

        self.assertEqual(route.target_agent, "content_agent")
        self.assertEqual(route.priority, "HIGH")
        self.assertEqual(len(route.related_finding_codes), 1)

    def test_all_specialist_agents_are_valid_targets(self):
        specialist_agents = [
            "research_agent",
            "content_agent",
            "image_agent",
            "copyright_agent",
        ]

        for agent_name in specialist_agents:
            with self.subTest(agent_name=agent_name):
                data = self.valid_data()
                data["target_agent"] = agent_name

                route = AgentRoute(**data)

                self.assertEqual(route.target_agent, agent_name)

    def test_quality_agent_is_rejected_as_route_target(self):
        data = self.valid_data()
        data["target_agent"] = "quality_agent"

        with self.assertRaises(ValidationError):
            AgentRoute(**data)

    def test_orchestrator_is_rejected_as_route_target(self):
        data = self.valid_data()
        data["target_agent"] = "orchestrator"

        with self.assertRaises(ValidationError):
            AgentRoute(**data)

    def test_invalid_agent_is_rejected(self):
        data = self.valid_data()
        data["target_agent"] = "unknown_agent"

        with self.assertRaises(ValidationError):
            AgentRoute(**data)

    def test_invalid_priority_is_rejected(self):
        data = self.valid_data()
        data["priority"] = "URGENT"

        with self.assertRaises(ValidationError):
            AgentRoute(**data)

    def test_empty_instruction_is_rejected(self):
        data = self.valid_data()
        data["instruction"] = " "

        with self.assertRaises(ValidationError):
            AgentRoute(**data)


class AgentExecutionResultContractTests(SimpleTestCase):

    def valid_data(self):
        return {
            "workflow_id": "workflow-001",
            "agent_name": "content_agent",
            "status": "SUCCESS",
            "subject_type": "DESTINATION_CONTENT",
            "subject_id": "destination-001",
            "output": {"draft_id": 12},
            "iteration": 0,
        }

    def test_valid_execution_result_is_created(self):
        result = AgentExecutionResult(**self.valid_data())

        self.assertEqual(result.status, "SUCCESS")
        self.assertEqual(result.output["draft_id"], 12)

    def test_invalid_agent_name_is_rejected(self):
        data = self.valid_data()
        data["agent_name"] = "unknown_agent"

        with self.assertRaises(ValidationError):
            AgentExecutionResult(**data)

    def test_invalid_execution_status_is_rejected(self):
        data = self.valid_data()
        data["status"] = "COMPLETED"

        with self.assertRaises(ValidationError):
            AgentExecutionResult(**data)

    def test_negative_iteration_is_rejected(self):
        data = self.valid_data()
        data["iteration"] = -1

        with self.assertRaises(ValidationError):
            AgentExecutionResult(**data)


class HumanReviewRequestContractTests(SimpleTestCase):

    def valid_data(self):
        return {
            "workflow_id": "workflow-001",
            "subject_type": "DESTINATION_CONTENT",
            "subject_id": "destination-001",
            "reason": "Human approval is required.",
        }

    def test_valid_review_request_is_created(self):
        review = HumanReviewRequest(**self.valid_data())

        self.assertEqual(review.status, "PENDING")
        self.assertIsNone(review.reviewer)

    def test_invalid_review_status_is_rejected(self):
        data = self.valid_data()
        data["status"] = "APPROVED_AUTOMATICALLY"

        with self.assertRaises(ValidationError):
            HumanReviewRequest(**data)

    def test_empty_reason_is_rejected(self):
        data = self.valid_data()
        data["reason"] = " "

        with self.assertRaises(ValidationError):
            HumanReviewRequest(**data)


class WorkflowResultContractTests(SimpleTestCase):

    def valid_data(self):
        return {
            "state": {
                "workflow_id": "workflow-001",
                "status": "COMPLETED",
                "current_stage": "COMPLETED",
            },
            "agent_results": [
                {
                    "workflow_id": "workflow-001",
                    "agent_name": "content_agent",
                    "status": "SUCCESS",
                    "subject_type": "DESTINATION_CONTENT",
                    "subject_id": "destination-001",
                    "output": {"draft_id": 12},
                    "iteration": 0,
                }
            ],
            "transitions": [],
            "human_review": None,
            "publication_allowed": False,
        }

    def test_valid_workflow_result_is_created(self):
        result = WorkflowResult(**self.valid_data())

        self.assertEqual(result.state.status, "COMPLETED")
        self.assertEqual(len(result.agent_results), 1)
        self.assertFalse(result.publication_allowed)

    def test_publication_permission_true_is_rejected(self):
        data = self.valid_data()
        data["publication_allowed"] = True

        with self.assertRaises(ValidationError):
            WorkflowResult(**data)

    def test_agent_results_default_to_empty_list(self):
        result = WorkflowResult(
            state={"workflow_id": "workflow-001"}
        )

        self.assertEqual(result.agent_results, [])
        self.assertEqual(result.transitions, [])

    def test_unknown_fields_are_rejected(self):
        data = self.valid_data()
        data["unexpected_field"] = True

        with self.assertRaises(ValidationError):
            WorkflowResult(**data)


class AgentQualityAssessmentIntegrationTests(SimpleTestCase):

    def valid_assessment(self):
        return {
            "assessment_id": "assessment-001",
            "workflow_id": "workflow-001",
            "subject_type": "DESTINATION_CONTENT",
            "subject_id": "destination-001",
            "iteration": 1,
            "decision": "PASS",
            "risk_level": "LOW",
        }

    def valid_execution(self):
        return {
            "workflow_id": "workflow-001",
            "agent_name": "quality_agent",
            "status": "SUCCESS",
            "subject_type": "DESTINATION_CONTENT",
            "subject_id": "destination-001",
            "iteration": 1,
            "quality_assessment": self.valid_assessment(),
        }

    def test_valid_quality_assessment_is_accepted(self):
        result = AgentExecutionResult(**self.valid_execution())

        self.assertEqual(result.agent_name, "quality_agent")
        self.assertEqual(
            result.quality_assessment.decision,
            "PASS",
        )

    def test_mismatched_workflow_id_is_rejected(self):
        data = self.valid_execution()
        data["quality_assessment"]["workflow_id"] = "another-workflow"

        with self.assertRaises(ValidationError):
            AgentExecutionResult(**data)

    def test_missing_assessment_workflow_id_is_rejected(self):
        data = self.valid_execution()
        data["quality_assessment"]["workflow_id"] = None

        with self.assertRaises(ValidationError):
            AgentExecutionResult(**data)

    def test_mismatched_iteration_is_rejected(self):
        data = self.valid_execution()
        data["quality_assessment"]["iteration"] = 2

        with self.assertRaises(ValidationError):
            AgentExecutionResult(**data)

    def test_mismatched_subject_type_is_rejected(self):
        data = self.valid_execution()
        data["quality_assessment"]["subject_type"] = "WORKFLOW"

        with self.assertRaises(ValidationError):
            AgentExecutionResult(**data)

    def test_mismatched_subject_id_is_rejected(self):
        data = self.valid_execution()
        data["quality_assessment"]["subject_id"] = "another-destination"

        with self.assertRaises(ValidationError):
            AgentExecutionResult(**data)

    def test_non_quality_agent_cannot_return_assessment(self):
        data = self.valid_execution()
        data["agent_name"] = "content_agent"

        with self.assertRaises(ValidationError):
            AgentExecutionResult(**data)

    def test_failed_execution_cannot_return_assessment(self):
        data = self.valid_execution()
        data["status"] = "FAILED"

        with self.assertRaises(ValidationError):
            AgentExecutionResult(**data)


class OrchestratorBaseContractTests(SimpleTestCase):

    def test_unknown_fields_are_rejected(self):
        with self.assertRaises(ValidationError):
            OrchestratorContractModel(
                unexpected_field="not_allowed"
            )

    def test_assignment_validation_rejects_invalid_values(self):
        state = WorkflowState(
            workflow_id="workflow-001"
        )

        with self.assertRaises(ValidationError):
            state.iteration = -1

    def test_assignment_validation_rejects_invalid_status(self):
        state = WorkflowState(
            workflow_id="workflow-001"
        )

        with self.assertRaises(ValidationError):
            state.status = "UNKNOWN"

    def test_whitespace_is_stripped_from_string_fields(self):
        state = WorkflowState(
            workflow_id="  workflow-001  "
        )

        self.assertEqual(state.workflow_id, "workflow-001")

    def test_empty_workflow_id_is_rejected(self):
        with self.assertRaises(ValidationError):
            WorkflowState(workflow_id=" ")


if __name__ == "__main__":
    import unittest

    unittest.main()
