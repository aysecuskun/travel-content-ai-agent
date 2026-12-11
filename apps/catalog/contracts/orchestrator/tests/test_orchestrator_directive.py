
"""Tests for the OrchestratorDirective contract."""

from unittest import TestCase

from pydantic import ValidationError

from apps.catalog.contracts.orchestrator.orchestrator_directive import (
    OrchestratorDirective,
)


class OrchestratorDirectiveContractTests(TestCase):

    def valid_data(self):
        return {
            "workflow_id": "workflow-001",
            "directive_type": "PAUSE_WORKFLOW",
            "instruction": "Pause the current workflow.",
            "reason": "A workflow-level issue requires assessment.",
            "iteration": 1,
        }

    def test_valid_directive_creation(self):
        directive = OrchestratorDirective(**self.valid_data())

        self.assertEqual(directive.workflow_id, "workflow-001")
        self.assertEqual(directive.directive_type, "PAUSE_WORKFLOW")
        self.assertEqual(directive.iteration, 1)

    def test_all_supported_directive_types_are_valid(self):
        directive_types = [
            "PAUSE_WORKFLOW",
            "REQUEST_HUMAN_REVIEW",
            "STOP_WORKFLOW",
        ]

        for directive_type in directive_types:
            with self.subTest(directive_type=directive_type):
                data = self.valid_data()
                data["directive_type"] = directive_type

                directive = OrchestratorDirective(**data)

                self.assertEqual(
                    directive.directive_type,
                    directive_type,
                )

    def test_invalid_directive_type_is_rejected(self):
        data = self.valid_data()
        data["directive_type"] = "RESTART_WORKFLOW"

        with self.assertRaises(ValidationError):
            OrchestratorDirective(**data)

    def test_default_priority_is_medium(self):
        directive = OrchestratorDirective(**self.valid_data())

        self.assertEqual(directive.priority, "MEDIUM")

    def test_invalid_priority_is_rejected(self):
        data = self.valid_data()
        data["priority"] = "URGENT"

        with self.assertRaises(ValidationError):
            OrchestratorDirective(**data)

    def test_negative_iteration_is_rejected(self):
        data = self.valid_data()
        data["iteration"] = -1

        with self.assertRaises(ValidationError):
            OrchestratorDirective(**data)

    def test_empty_instruction_is_rejected(self):
        data = self.valid_data()
        data["instruction"] = ""

        with self.assertRaises(ValidationError):
            OrchestratorDirective(**data)

    def test_empty_reason_is_rejected(self):
        data = self.valid_data()
        data["reason"] = ""

        with self.assertRaises(ValidationError):
            OrchestratorDirective(**data)

    def test_related_finding_codes_default_to_empty_list(self):
        directive = OrchestratorDirective(**self.valid_data())

        self.assertEqual(directive.related_finding_codes, [])

    def test_unknown_fields_are_rejected(self):
        data = self.valid_data()
        data["unexpected_field"] = "not allowed"

        with self.assertRaises(ValidationError):
            OrchestratorDirective(**data)
