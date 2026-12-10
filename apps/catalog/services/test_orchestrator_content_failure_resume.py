"""Guarded retry tests for failed Content Agent workflow stages."""

from types import SimpleNamespace
from unittest.mock import patch

from django.test import TestCase

from apps.catalog.models import (
    CatalogItem,
    ContentDraft,
    DiscoveryRun,
    OrchestratorWorkflow,
)
from apps.catalog.services.orchestrator import (
    Orchestrator,
    OrchestratorError,
)


class OrchestratorContentFailureResumeTests(TestCase):
    def setUp(self):
        self.discovery_run = DiscoveryRun.objects.create(
            name="İstanbul Destinasyonları",
            item_type=DiscoveryRun.ItemType.DESTINATION,
            country="Türkiye",
            city="İstanbul",
        )
        self.catalog_item = CatalogItem.objects.create(
            name="Galata Kulesi",
            item_type=CatalogItem.ItemType.DESTINATION,
            country="Türkiye",
            city="İstanbul",
        )
        self.workflow = OrchestratorWorkflow.objects.create(
            discovery_run=self.discovery_run,
            requested_by="galata-content-retry-test",
            status=OrchestratorWorkflow.Status.WAITING_FOR_REVIEW,
            current_stage="HUMAN_REVIEW",
            max_iterations=3,
            include_images=False,
            catalog_item_ids=[self.catalog_item.pk],
            agent_results=[
                {
                    "workflow_id": "00000000-0000-0000-0000-000000000001",
                    "agent_name": "research_agent",
                    "status": "SUCCESS",
                    "subject_type": "DISCOVERY_RUN",
                    "subject_id": str(self.discovery_run.pk),
                    "iteration": 0,
                    "output": {"discovery_run_id": self.discovery_run.pk},
                },
                {
                    "workflow_id": "00000000-0000-0000-0000-000000000001",
                    "agent_name": "content_agent",
                    "status": "FAILED",
                    "subject_type": "CATALOG_ITEM",
                    "subject_id": str(self.catalog_item.pk),
                    "iteration": 0,
                    "error_code": "CONTENT_AGENT_FAILED",
                    "error_message": "Insufficient evidence in one section.",
                },
            ],
            human_review={
                "workflow_id": "00000000-0000-0000-0000-000000000001",
                "subject_type": "DISCOVERY_RUN",
                "subject_id": str(self.discovery_run.pk),
                "reason": (
                    "Hiçbir katalog kaydı için içerik taslağı "
                    "oluşturulamadı. İnsan incelemesi gerekiyor."
                ),
            },
        )
        self.workflow_id = str(self.workflow.workflow_id)
        # Keep the persisted result internally consistent with the UUID.
        for item in self.workflow.agent_results:
            item["workflow_id"] = self.workflow_id
        self.workflow.human_review["workflow_id"] = self.workflow_id
        self.workflow.save(update_fields=["agent_results", "human_review"])
        self.request = {
            "discovery_run_id": self.discovery_run.pk,
            "subject_name": "Galata Kulesi",
            "requested_by": "galata-content-retry-test",
            "max_iterations": 3,
            "include_images": False,
        }

    def test_retries_content_without_rerunning_research_and_only_once(self):
        def generate_draft(**kwargs):
            draft = ContentDraft.objects.create(
                discovery_run=self.discovery_run,
                catalog_item=self.catalog_item,
                version=1,
                story="Galata Kulesi hakkında kaynaklı taslak.",
                status=ContentDraft.Status.PENDING_REVIEW,
            )
            return SimpleNamespace(
                catalog_item_id=self.catalog_item.pk,
                draft_id=draft.pk,
                used_source_ids=[],
                skipped_source_count=0,
                message="Content draft generated.",
            )

        with (
            patch(
                "apps.catalog.services.orchestrator.run_research_agent"
            ) as research_mock,
            patch.object(
                Orchestrator,
                "_run_quality",
                return_value=SimpleNamespace(decision="PASS"),
            ) as quality_mock,
            patch.object(
                Orchestrator,
                "_run_images_and_copyright",
            ) as image_mock,
        ):
            orchestrator = Orchestrator()
            with patch.object(
                orchestrator.content_agent,
                "generate_content",
                side_effect=generate_draft,
            ):
                result = orchestrator.resume_after_content_failure(
                    self.workflow_id,
                    self.request,
                )

        research_mock.assert_not_called()
        quality_mock.assert_called_once()
        image_mock.assert_not_called()
        self.assertEqual(result.state.workflow_id, self.workflow_id)
        self.assertEqual(result.state.status, "WAITING_FOR_REVIEW")
        self.assertFalse(result.publication_allowed)

        content_executions = [
            item for item in result.agent_results
            if item.agent_name == "content_agent"
        ]
        self.assertEqual(
            [item.status for item in content_executions],
            ["FAILED", "SUCCESS"],
        )

        self.workflow.refresh_from_db()
        self.assertEqual(
            self.workflow.status,
            OrchestratorWorkflow.Status.WAITING_FOR_REVIEW,
        )
        self.assertIn(
            "CONTENT_RETRY",
            [item["reason"] for item in self.workflow.transitions],
        )
        self.assertEqual(
            ContentDraft.objects.filter(
                discovery_run=self.discovery_run,
                catalog_item=self.catalog_item,
            ).count(),
            1,
        )

        with self.assertRaises(OrchestratorError):
            Orchestrator().resume_after_content_failure(
                self.workflow_id,
                self.request,
            )

    def test_rejects_content_retry_when_any_content_execution_succeeded(self):
        self.workflow.agent_results.append({
            **self.workflow.agent_results[-1],
            "status": "SUCCESS",
            "output": {"draft_id": 99},
        })
        self.workflow.save(update_fields=["agent_results"])

        with self.assertRaises(OrchestratorError):
            Orchestrator().resume_after_content_failure(
                self.workflow_id,
                self.request,
            )
