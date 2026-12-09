from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.catalog.models import (
    DiscoveryRun, OrchestratorWorkflow, OrchestratorWorkflowReview,
)
from apps.catalog.services.orchestrator_review_service import (
    OrchestratorWorkflowReviewError, review_orchestrator_workflow,
)


class OrchestratorWorkflowHumanReviewTests(TestCase):
    def setUp(self):
        run = DiscoveryRun.objects.create(name="Workflow review test")
        self.workflow = OrchestratorWorkflow.objects.create(
            discovery_run=run,
            requested_by="test",
            status=OrchestratorWorkflow.Status.WAITING_FOR_REVIEW,
            current_stage="HUMAN_REVIEW",
            human_review={
                "workflow_id": "workflow-test",
                "subject_type": "DISCOVERY_RUN",
                "subject_id": str(run.pk),
                "reason": "Human review required",
                "status": "PENDING",
            },
        )
        self.reviewer = get_user_model().objects.create_user(
            username="workflow-reviewer", password="test-password",
            is_active=True, is_staff=True,
        )

    def decide(self, decision, note=""):
        return review_orchestrator_workflow(
            workflow=self.workflow, reviewed_by=self.reviewer,
            decision=decision, review_note=note,
        )

    def test_approval_is_recorded_without_resuming_or_publishing(self):
        self.decide(OrchestratorWorkflowReview.Decision.APPROVED)
        self.workflow.refresh_from_db()
        self.assertEqual(self.workflow.human_review["status"], "APPROVED")
        self.assertEqual(
            self.workflow.status, OrchestratorWorkflow.Status.WAITING_FOR_REVIEW
        )
        self.assertEqual(self.workflow.current_stage, "HUMAN_REVIEW")
        self.assertEqual(self.workflow.human_review_decisions.count(), 1)

    def test_rejection_requires_reason_and_is_recorded(self):
        with self.assertRaises(OrchestratorWorkflowReviewError):
            self.decide(OrchestratorWorkflowReview.Decision.REJECTED)
        self.decide(OrchestratorWorkflowReview.Decision.REJECTED, "Risk remains.")
        self.workflow.refresh_from_db()
        self.assertEqual(self.workflow.human_review["status"], "REJECTED")

    def test_revision_request_requires_reason_and_is_recorded(self):
        with self.assertRaises(OrchestratorWorkflowReviewError):
            self.decide(OrchestratorWorkflowReview.Decision.CHANGES_REQUESTED)
        self.decide(
            OrchestratorWorkflowReview.Decision.CHANGES_REQUESTED,
            "Additional evidence is needed.",
        )
        self.workflow.refresh_from_db()
        self.assertEqual(self.workflow.human_review["status"], "CHANGES_REQUESTED")

    def test_decision_cannot_be_recorded_twice(self):
        self.decide(OrchestratorWorkflowReview.Decision.APPROVED)
        with self.assertRaises(OrchestratorWorkflowReviewError):
            self.decide(OrchestratorWorkflowReview.Decision.REJECTED, "Changed mind.")
        self.assertEqual(self.workflow.human_review_decisions.count(), 1)

    def test_non_staff_user_cannot_decide(self):
        user = get_user_model().objects.create_user(
            username="not-staff", password="test-password",
            is_active=True, is_staff=False,
        )
        with self.assertRaises(OrchestratorWorkflowReviewError):
            review_orchestrator_workflow(
                workflow=self.workflow, reviewed_by=user,
                decision=OrchestratorWorkflowReview.Decision.APPROVED,
            )

    def test_workflow_not_waiting_for_review_cannot_be_decided(self):
        self.workflow.status = OrchestratorWorkflow.Status.RUNNING
        self.workflow.save(update_fields=["status"])
        with self.assertRaises(OrchestratorWorkflowReviewError):
            self.decide(OrchestratorWorkflowReview.Decision.APPROVED)
