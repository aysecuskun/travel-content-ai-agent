
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import TestCase

from apps.catalog.contracts.orchestrator import AgentExecutionResult
from apps.catalog.models import (
    CatalogItem,
    ContentDraft,
    DiscoveryCandidateReview,
    DiscoveryRun,
    ImageSearchRun,
)
from apps.catalog.services.orchestrator import Orchestrator


class OrchestratorCandidateReviewTests(TestCase):

    def setUp(self):
        self.discovery_run = DiscoveryRun.objects.create(
            name="İstanbul Destinasyonları",
            item_type=DiscoveryRun.ItemType.DESTINATION,
            country="Türkiye",
            city="İstanbul",
            discovery_goal="İstanbul destinasyonlarını keşfet",
        )

        self.catalog_item = CatalogItem.objects.create(
            name="Galata Kulesi",
            alternative_names=["Galata Tower"],
            item_type=CatalogItem.ItemType.DESTINATION,
            country="Türkiye",
            city="İstanbul",
            district="Beyoğlu",
            status=CatalogItem.Status.DISCOVERED,
            duplicate_status=CatalogItem.DuplicateStatus.NO_MATCH,
        )

        self.review = DiscoveryCandidateReview.objects.create(
            discovery_run=self.discovery_run,
            matched_catalog_item=self.catalog_item,
            candidate_snapshot={
                "name": "Galata Kulesi",
                "alternative_names": ["Galata Tower"],
                "item_type": "destination",
                "country": "Türkiye",
                "city": "İstanbul",
                "district": "Beyoğlu",
                "latitude": None,
                "longitude": None,
                "discovery_summary": (
                    "İstanbul'un tarihi ve turistik "
                    "simgelerinden biridir."
                ),
                "evidence": [
                    {
                        "source_url": "https://example.com/galata",
                        "evidence_type": "tourism_value",
                        "supports_criterion": "product_value",
                        "evidence_text": (
                            "Galata Kulesi İstanbul'da bulunan "
                            "tarihi bir kuledir."
                        ),
                        "criterion_score": 90,
                        "evidence_confidence": 0.90,
                    }
                ],
            },
            match_confidence=90,
            match_reason=(
                "İsim eşleşiyor ancak koordinat bilgisi "
                "karşılaştırılamıyor."
            ),
            status=DiscoveryCandidateReview.Status.PENDING,
        )

        self.orchestrator = Orchestrator()

    def build_request(self, **overrides):
        data = {
            "discovery_run_id": self.discovery_run.pk,
            "subject_name": "Galata Kulesi",
            "requested_by": "candidate-review-integration-test",
            "max_iterations": 3,
            "include_images": True,
        }
        data.update(overrides)
        return data

    def research_side_effect(
        self,
        *,
        discovery_run,
        subject_name=None,
        workflow_id,
        iteration,
        agent_results,
    ):
        agent_results.append(
            AgentExecutionResult(
                workflow_id=workflow_id,
                agent_name="research_agent",
                status="SUCCESS",
                subject_type="DISCOVERY_RUN",
                subject_id=str(discovery_run.pk),
                iteration=iteration,
                output={
                    "discovery_run_id": discovery_run.pk,
                    "status": "completed",
                    "created_item_ids": [],
                    "matched_item_ids": [],
                    "candidates_found": 1,
                    "candidates_created": 0,
                    "duplicates_found": 1,
                    "failed_candidates": 0,
                    "errors": [],
                },
            )
        )

        return SimpleNamespace(
            created_items=[],
            matched_items=[],
            reviews=[self.review],
            candidates_found=1,
            candidates_created=0,
            duplicates_found=1,
            failed_candidates=0,
        )

    def test_pending_candidate_review_stops_downstream_agents(self):
        """
        Yalnızca PENDING Candidate Review bulunduğunda
        Orchestrator sonraki ajanları çalıştırmamalıdır.
        """

        self.orchestrator.image_agent.process_search_run = Mock()
        self.orchestrator.copyright_agent.process_image_agent_result = (
            Mock()
        )

        with (
            patch.object(
                Orchestrator,
                "_run_research",
                side_effect=self.research_side_effect,
            ) as mock_research,
            patch.object(
                Orchestrator,
                "_run_content",
            ) as mock_content,
            patch.object(
                Orchestrator,
                "_run_quality",
            ) as mock_quality,
        ):
            result = self.orchestrator.run(
                self.build_request(include_images=True)
            )

        # Research Agent sonucu
        mock_research.assert_called_once()

        self.review.refresh_from_db()

        self.assertEqual(
            self.review.status,
            DiscoveryCandidateReview.Status.PENDING,
        )

        # Workflow insan incelemesini beklemeli.
        self.assertEqual(
            result.state.status,
            "WAITING_FOR_REVIEW",
        )
        self.assertEqual(
            result.state.current_stage,
            "HUMAN_REVIEW",
        )

        self.assertIsNotNone(result.human_review)

        self.assertEqual(
            result.human_review.subject_type,
            "DISCOVERY_RUN",
        )
        self.assertEqual(
            result.human_review.subject_id,
            str(self.discovery_run.pk),
        )
        self.assertEqual(
            result.human_review.status,
            "PENDING",
        )

        self.assertFalse(result.publication_allowed)

        # Content ve Quality çalıştırılmamalı.
        mock_content.assert_not_called()
        mock_quality.assert_not_called()

        # Image ve Copyright çalıştırılmamalı.
        self.orchestrator.image_agent.process_search_run.assert_not_called()
        self.orchestrator.copyright_agent.process_image_agent_result.assert_not_called()

        # Sonraki aşamalara ait kayıt oluşmamalı.
        self.assertEqual(
            ContentDraft.objects.filter(
                discovery_run=self.discovery_run
            ).count(),
            0,
        )

        self.assertEqual(
            ImageSearchRun.objects.filter(
                discovery_run=self.discovery_run
            ).count(),
            0,
        )

        # Yalnızca Research Agent sonucu bulunmalı.
        agent_names = [
            execution.agent_name
            for execution in result.agent_results
        ]

        self.assertEqual(
            agent_names,
            ["research_agent"],
        )

        self.assertNotIn("content_agent", agent_names)
        self.assertNotIn("image_agent", agent_names)
        self.assertNotIn("copyright_agent", agent_names)
        self.assertNotIn("quality_agent", agent_names)
