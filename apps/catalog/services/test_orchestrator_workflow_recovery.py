"""Tests for conservative recovery of interrupted Orchestrator workflows."""

from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from apps.catalog.models import DiscoveryRun, OrchestratorWorkflow
from apps.catalog.services.orchestrator_workflow_store import (
    recover_stale_workflows,
)


class OrchestratorWorkflowRecoveryTests(TestCase):
    def setUp(self):
        self.discovery_run = DiscoveryRun.objects.create(
            name="İstanbul Destinasyonları",
            item_type=DiscoveryRun.ItemType.DESTINATION,
            country="Türkiye",
            city="İstanbul",
        )

    def make_workflow(self, *, status=OrchestratorWorkflow.Status.RUNNING):
        return OrchestratorWorkflow.objects.create(
            discovery_run=self.discovery_run,
            requested_by="recovery-test",
            status=status,
            current_stage="IMAGE",
            max_iterations=3,
            include_images=True,
        )

    def test_stale_running_workflow_is_quarantined_for_human_review(self):
        workflow = self.make_workflow()
        workflow.iteration = 2
        workflow.catalog_item_ids = [11, 12]
        workflow.agent_results = [
            {
                "workflow_id": str(workflow.workflow_id),
                "agent_name": "research_agent",
                "status": "SUCCESS",
                "subject_type": "DISCOVERY_RUN",
                "subject_id": str(self.discovery_run.pk),
                "iteration": 0,
                "output": {"discovery_run_id": self.discovery_run.pk},
            }
        ]
        workflow.transitions = [
            {
                "workflow_id": str(workflow.workflow_id),
                "from_stage": "RESEARCH",
                "to_stage": "CONTENT",
                "reason": "AGENT_COMPLETED",
                "iteration": 0,
                "details": "Research completed.",
            }
        ]
        workflow.save(
            update_fields=[
                "iteration",
                "catalog_item_ids",
                "agent_results",
                "transitions",
            ]
        )
        cutoff = timezone.now() + timedelta(seconds=1)

        recovered = recover_stale_workflows(stale_before=cutoff)

        self.assertEqual(recovered, [str(workflow.workflow_id)])
        workflow.refresh_from_db()
        self.assertEqual(
            workflow.status,
            OrchestratorWorkflow.Status.WAITING_FOR_REVIEW,
        )
        self.assertEqual(workflow.current_stage, "HUMAN_REVIEW")
        self.assertEqual(
            workflow.human_review["subject_type"],
            "DISCOVERY_RUN",
        )
        self.assertEqual(
            workflow.human_review["subject_id"],
            str(self.discovery_run.pk),
        )
        self.assertIn("otomatik yeniden", workflow.human_review["reason"])
        self.assertIn("IMAGE", workflow.human_review["reason"])
        self.assertTrue(workflow.last_error)
        self.assertEqual(len(workflow.transitions), 2)
        self.assertEqual(
            workflow.transitions[-1]["from_stage"],
            "IMAGE",
        )
        self.assertEqual(
            workflow.transitions[-1]["to_stage"],
            "HUMAN_REVIEW",
        )
        self.assertEqual(
            workflow.transitions[-1]["reason"],
            "ERROR",
        )
        self.assertEqual(
            workflow.transitions[-1]["iteration"],
            workflow.iteration,
        )
        self.assertIn("IMAGE", workflow.transitions[-1]["details"])
        self.assertEqual(workflow.iteration, 2)
        self.assertEqual(workflow.catalog_item_ids, [11, 12])
        self.assertEqual(len(workflow.agent_results), 1)
        self.assertEqual(workflow.agent_results[0]["agent_name"], "research_agent")
        self.assertEqual(len(workflow.transitions), 2)
        self.assertEqual(
            workflow.transitions[0]["reason"],
            "AGENT_COMPLETED",
        )

        # Recovery is idempotent for an already quarantined record.
        self.assertEqual(recover_stale_workflows(stale_before=cutoff), [])
        workflow.refresh_from_db()
        self.assertEqual(len(workflow.transitions), 2)

    def test_recovery_does_not_change_non_running_workflows(self):
        waiting = self.make_workflow(
            status=OrchestratorWorkflow.Status.WAITING_FOR_REVIEW
        )
        failed = self.make_workflow(
            status=OrchestratorWorkflow.Status.FAILED
        )

        recovered = recover_stale_workflows(
            stale_before=timezone.now() + timedelta(seconds=1)
        )

        self.assertEqual(recovered, [])
        waiting.refresh_from_db()
        failed.refresh_from_db()
        self.assertEqual(
            waiting.status,
            OrchestratorWorkflow.Status.WAITING_FOR_REVIEW,
        )
        self.assertEqual(failed.status, OrchestratorWorkflow.Status.FAILED)

    def test_recovery_requires_a_cutoff_and_positive_batch_size(self):
        with self.assertRaises(ValueError):
            recover_stale_workflows(stale_before=None)

        with self.assertRaises(ValueError):
            recover_stale_workflows(
                stale_before=timezone.now(),
                batch_size=0,
            )
