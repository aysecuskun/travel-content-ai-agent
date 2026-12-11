"""Candidate-review continuation tests for durable Orchestrator workflows."""

from types import SimpleNamespace
from unittest.mock import patch

from django.test import TestCase

from apps.catalog.models import (
    CatalogItem,
    ContentDraft,
    DiscoveryCandidateReview,
    DiscoveryRun,
    OrchestratorWorkflow,
)
from apps.catalog.services.orchestrator import (
    Orchestrator,
    OrchestratorError,
)


class OrchestratorResumeTests(TestCase):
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
        self.review = DiscoveryCandidateReview.objects.create(
            discovery_run=self.discovery_run,
            matched_catalog_item=self.catalog_item,
            candidate_snapshot={
                "name": "Galata Kulesi",
                "item_type": "destination",
                "evidence": [{"source_name": "Test source"}],
            },
            match_confidence=90,
            status=DiscoveryCandidateReview.Status.PENDING,
        )
        self.orchestrator = Orchestrator()
        self.request = {
            "discovery_run_id": self.discovery_run.pk,
            "subject_name": "Galata Kulesi",
            "requested_by": "resume-test",
            "max_iterations": 3,
            "include_images": False,
        }

    def test_workflow_resumes_after_all_candidate_reviews_are_resolved(self):
        research_result = SimpleNamespace(
            created_items=[],
            matched_items=[],
            reviews=[self.review],
        )

        with patch.object(
            Orchestrator,
            "_run_research",
            return_value=research_result,
        ) as research_mock:
            paused = self.orchestrator.run(self.request)

        self.assertEqual(paused.state.status, "WAITING_FOR_REVIEW")
        self.assertEqual(paused.state.current_stage, "HUMAN_REVIEW")
        self.assertFalse(paused.publication_allowed)
        research_mock.assert_called_once()

        record = OrchestratorWorkflow.objects.get(
            workflow_id=paused.state.workflow_id
        )
        self.assertEqual(
            record.status,
            OrchestratorWorkflow.Status.WAITING_FOR_REVIEW,
        )

        with self.assertRaises(OrchestratorError):
            self.orchestrator.resume_after_candidate_reviews(
                paused.state.workflow_id,
                self.request,
            )

        DiscoveryCandidateReview.objects.filter(
            pk=self.review.pk
        ).update(status=DiscoveryCandidateReview.Status.APPROVED)

        draft = ContentDraft.objects.create(
            discovery_run=self.discovery_run,
            catalog_item=self.catalog_item,
            version=1,
            story="Galata Kulesi için test taslağı.",
            status=ContentDraft.Status.PENDING_REVIEW,
        )

        with (
            patch.object(
                Orchestrator,
                "_run_research",
            ) as research_on_resume,
            patch.object(
                Orchestrator,
                "_run_content",
                return_value=SimpleNamespace(draft_id=draft.pk),
            ) as content_mock,
            patch.object(
                Orchestrator,
                "_run_quality",
                return_value=SimpleNamespace(decision="PASS"),
            ) as quality_mock,
        ):
            resumed = self.orchestrator.resume_after_candidate_reviews(
                paused.state.workflow_id,
                self.request,
            )

        research_on_resume.assert_not_called()
        content_mock.assert_called_once()
        quality_mock.assert_called_once()

        self.assertEqual(
            resumed.state.workflow_id,
            paused.state.workflow_id,
        )
        self.assertEqual(resumed.state.status, "WAITING_FOR_REVIEW")
        self.assertEqual(resumed.state.current_stage, "HUMAN_REVIEW")
        self.assertFalse(resumed.publication_allowed)

        record.refresh_from_db()
        self.assertEqual(
            record.status,
            OrchestratorWorkflow.Status.WAITING_FOR_REVIEW,
        )
        self.assertEqual(record.current_stage, "HUMAN_REVIEW")
        self.assertIn(self.catalog_item.pk, record.catalog_item_ids)

        draft.refresh_from_db()
        self.assertEqual(
            draft.status,
            ContentDraft.Status.PENDING_REVIEW,
        )

    def test_resume_rejects_a_workflow_from_another_discovery_run(self):
        result = SimpleNamespace(
            created_items=[],
            matched_items=[],
            reviews=[self.review],
        )
        with patch.object(
            Orchestrator,
            "_run_research",
            return_value=result,
        ):
            paused = self.orchestrator.run(self.request)

        other_run = DiscoveryRun.objects.create(
            name="Ankara Destinasyonları",
            item_type=DiscoveryRun.ItemType.DESTINATION,
        )
        request = dict(self.request)
        request["discovery_run_id"] = other_run.pk

        with self.assertRaises(OrchestratorError):
            self.orchestrator.resume_after_candidate_reviews(
                paused.state.workflow_id,
                request,
            )
