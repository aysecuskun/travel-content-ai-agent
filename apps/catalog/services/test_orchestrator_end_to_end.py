"""End-to-end tests for the persisted Orchestrator agent workflow."""

import json
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from apps.catalog.models import (
    CatalogItem,
    ContentDraft,
    DiscoveryEvidence,
    DiscoveryRun,
    DiscoverySourceResult,
    OrchestratorWorkflow,
)
"""End-to-end tests for the persisted Orchestrator agent workflow."""

import json
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from apps.catalog.models import (
    CatalogItem,
    ContentDraft,
    DiscoveryEvidence,
    DiscoveryRun,
    DiscoverySourceResult,
    OrchestratorWorkflow,
)
from apps.catalog.services.orchestrator import Orchestrator


class FakeResearchLLM:
    """Deterministic candidate-generation response for an E2E test."""

    model = "e2e-research-model"

    def __init__(self, sources):
        self.sources = sources
        self.calls = 0

    def generate_json(self, system_prompt, user_prompt):
        self.calls += 1
        evidences = []
        for source in self.sources:
            evidences.append({
                "source_url": source.source_url,
                "evidence_type": "tourism_value",
                "supports_criterion": "content_value",
                "evidence_text": source.content.split(" ")[0] + " " + " ".join(source.content.split(" ")[1:9]),
                "criterion_score": 90,
                "evidence_confidence": 0.95,
            })
        return {
            "candidates": [{
                "candidate": {
                    "name": "Galata Kulesi",
                    "alternative_names": ["Galata Tower"],
                    "item_type": "destination",
                    "country": "Türkiye",
                    "city": "İstanbul",
                    "district": "Beyoğlu",
                    "latitude": None,
                    "longitude": None,
                    "discovery_summary": (
                        "İstanbul'un tarihî ve kültürel simgelerinden biri."
                    ),
                },
                "evidences": evidences,
            }]
        }


class FakeContentLLM:
    """Deterministic, source-grounded content response for an E2E test."""

    model = "e2e-content-model"

    def __init__(self, sources):
        self.sources = sources
        self.calls = 0

    def generate_json(self, system_prompt, user_prompt):
        self.calls += 1
        insufficient = (
            "Mevcut kaynaklarda bu konuda yeterli doğrulanmış bilgi "
            "bulunmamaktadır. Bu nedenle doğrulanmamış bilgi paylaşılmamıştır."
        )
        response = {
            "story": {
                "text": (
                    "Galata Kulesi İstanbul'un tarihî dokusunda önemli bir "
                    "yere sahip olan ve Beyoğlu ilçesinde bulunan mimari "
                    "yapılardan biridir."
                ),
                "citations": [{
                    "source_result_id": self.sources[0].pk,
                    "quote": self.sources[0].content,
                }],
            },
            "why_visit": {
                "text": (
                    "Galata Kulesi'nin tarihî ve kültürel özellikleri, "
                    "İstanbul'un geçmişini tanımak isteyen ziyaretçiler "
                    "için anlamlı bir inceleme alanı oluşturur."
                ),
                "citations": [{
                    "source_result_id": self.sources[1].pk,
                    "quote": self.sources[1].content,
                }],
            },
            "visitor_tips": {
                "text": insufficient,
                "citations": [],
            },
        }
        return json.dumps(response, ensure_ascii=False)


class OrchestratorEndToEndTests(TestCase):
    """Exercise real Research, Content and Quality agents through Orchestrator."""

    def setUp(self):
        self.discovery_run = DiscoveryRun.objects.create(
            name="Galata Kulesi",
            item_type=DiscoveryRun.ItemType.DESTINATION,
            country="Türkiye",
            city="İstanbul",
            discovery_goal="Galata Kulesi hakkında kaynak temelli araştırma",
        )
        self.source_contents = [
            (
                "Galata Kulesi İstanbul'un Beyoğlu ilçesinde bulunan "
                "tarihî bir yapıdır. Kule şehrin önemli mimari "
                "simgelerinden biri olarak bilinmektedir."
            ),
            (
                "Galata Kulesi İstanbul'un tarihî siluetinde önemli "
                "bir yere sahiptir. Yapı kentin kültürel mirasının "
                "tanınan unsurlarından biridir."
            ),
        ]
        self.sources = []
        for index, source_content in enumerate(self.source_contents, start=1):
            self.sources.append(
                DiscoverySourceResult.objects.create(
                    discovery_run=self.discovery_run,
                    provider="tavily",
                    search_query="Galata Kulesi İstanbul",
                    source_url=f"https://example.com/galata-source-{index}",
                    source_title=f"Galata Kulesi kaynak {index}",
                    content=source_content,
                    source_type=DiscoverySourceResult.SourceType.GOVERNMENT,
                    relevance_score=Decimal("0.950"),
                    reliability_score=Decimal("0.950"),
                    status=DiscoverySourceResult.Status.PROCESSED,
                    collected_at=timezone.now(),
                )
            )

        self.research_client = FakeResearchLLM(self.sources)
        self.content_client = FakeContentLLM(self.sources)

    def test_real_agent_chain_persists_a_review_pending_workflow(self):
        """Research → candidate/evidence persistence → Content → Quality."""

        extract_response = {
            "results": [
                {
                    "url": source.source_url,
                    "raw_content": source.content,
                }
                for source in self.sources
            ],
            "failed_results": [],
        }

        with (
            patch(
                "apps.catalog.services.research.research_pipeline.collect_sources",
                side_effect=[
                    SimpleNamespace(
                        sources=self.sources,
                        created_count=len(self.sources),
                        skipped_count=0,
                    ),
                    SimpleNamespace(
                        sources=self.sources,
                        created_count=0,
                        skipped_count=len(self.sources),
                    ),
                    SimpleNamespace(
                        sources=self.sources,
                        created_count=0,
                        skipped_count=len(self.sources),
                    ),
                ],
            ) as collect_mock,
            patch(
                "apps.catalog.services.research.research_pipeline.evaluate_source",
                side_effect=lambda **kwargs: kwargs["source"],
            ) as evaluate_mock,
            patch(
                "apps.catalog.services.research.research_pipeline.TavilySearchClient"
            ) as tavily_client,
        ):
            tavily_client.return_value.extract.return_value = extract_response

            result = Orchestrator(
                research_llm_client=self.research_client,
                content_llm_client=self.content_client,
                max_results=2,
            ).run({
                "discovery_run_id": self.discovery_run.pk,
                "subject_name": "Galata Kulesi",
                "requested_by": "orchestrator-e2e-test",
                "max_iterations": 2,
                "include_images": False,
            })

        self.assertEqual(collect_mock.call_count, 3)
        self.assertEqual(evaluate_mock.call_count, 2)
        tavily_client.return_value.extract.assert_called_once()
        self.assertEqual(self.research_client.calls, 1)
        self.assertEqual(self.content_client.calls, 1)

        item = CatalogItem.objects.get(name="Galata Kulesi")
        self.assertEqual(
            DiscoveryEvidence.objects.filter(
                discovery_run=self.discovery_run,
                catalog_item=item,
            ).count(),
            2,
        )

        draft = ContentDraft.objects.get(
            discovery_run=self.discovery_run,
            catalog_item=item,
        )
        self.assertEqual(
            draft.status,
            ContentDraft.Status.PENDING_REVIEW,
        )
        self.assertTrue(draft.source_references["story"])
        self.assertTrue(draft.source_references["why_visit"])

        self.assertEqual(
            result.state.status,
            "WAITING_FOR_REVIEW",
        )
        self.assertEqual(result.state.current_stage, "HUMAN_REVIEW")
        self.assertFalse(result.publication_allowed)
        self.assertIsNotNone(result.human_review)

        agent_names = [
            execution.agent_name
            for execution in result.agent_results
        ]
        self.assertEqual(
            agent_names,
            ["research_agent", "content_agent", "quality_agent"],
        )

        workflow = OrchestratorWorkflow.objects.get(
            workflow_id=result.state.workflow_id
        )
        self.assertEqual(
            workflow.status,
            OrchestratorWorkflow.Status.WAITING_FOR_REVIEW,
        )
        self.assertEqual(workflow.current_stage, "HUMAN_REVIEW")
        self.assertEqual(workflow.catalog_item_ids, [item.pk])

        self.discovery_run.refresh_from_db()
        self.assertEqual(
            self.discovery_run.status,
            DiscoveryRun.Status.COMPLETED,
        )

from apps.catalog.services.orchestrator import Orchestrator


class FakeResearchLLM:
    """Deterministic candidate-generation response for an E2E test."""

    model = "e2e-research-model"

    def __init__(self, sources):
        self.sources = sources
        self.calls = 0

    def generate_json(self, system_prompt, user_prompt):
        self.calls += 1
        evidences = []
        for source in self.sources:
            evidences.append({
                "source_url": source.source_url,
                "evidence_type": "tourism_value",
                "supports_criterion": "content_value",
                "evidence_text": source.content.split(" ")[0] + " " + " ".join(source.content.split(" ")[1:9]),
                "criterion_score": 90,
                "evidence_confidence": 0.95,
            })
        return {
            "candidates": [{
                "candidate": {
                    "name": "Galata Kulesi",
                    "alternative_names": ["Galata Tower"],
                    "item_type": "destination",
                    "country": "Türkiye",
                    "city": "İstanbul",
                    "district": "Beyoğlu",
                    "latitude": None,
                    "longitude": None,
                    "discovery_summary": (
                        "İstanbul'un tarihî ve kültürel simgelerinden biri."
                    ),
                },
                "evidences": evidences,
            }]
        }


class FakeContentLLM:
    """Deterministic, source-grounded content response for an E2E test."""

    model = "e2e-content-model"

    def __init__(self, sources):
        self.sources = sources
        self.calls = 0

    def generate_json(self, system_prompt, user_prompt):
        self.calls += 1
        insufficient = (
            "Mevcut kaynaklarda bu konuda yeterli doğrulanmış bilgi "
            "bulunmamaktadır. Bu nedenle doğrulanmamış bilgi paylaşılmamıştır."
        )
        response = {
            "story": {
                "text": (
                    "Galata Kulesi İstanbul'un tarihî dokusunda önemli bir "
                    "yere sahip olan ve Beyoğlu ilçesinde bulunan mimari "
                    "yapılardan biridir."
                ),
                "citations": [{
                    "source_result_id": self.sources[0].pk,
                    "quote": self.sources[0].content,
                }],
            },
            "legends": {
                "text": insufficient,
                "citations": [],
            },
            "why_visit": {
                "text": (
                    "Galata Kulesi'nin tarihî ve kültürel özellikleri, "
                    "İstanbul'un geçmişini tanımak isteyen ziyaretçiler "
                    "için anlamlı bir inceleme alanı oluşturur."
                ),
                "citations": [{
                    "source_result_id": self.sources[1].pk,
                    "quote": self.sources[1].content,
                }],
            },
            "visitor_tips": {
                "text": insufficient,
                "citations": [],
            },
        }
        return json.dumps(response, ensure_ascii=False)


class OrchestratorEndToEndTests(TestCase):
    """Exercise real Research, Content and Quality agents through Orchestrator."""

    def setUp(self):
        self.discovery_run = DiscoveryRun.objects.create(
            name="Galata Kulesi",
            item_type=DiscoveryRun.ItemType.DESTINATION,
            country="Türkiye",
            city="İstanbul",
            discovery_goal="Galata Kulesi hakkında kaynak temelli araştırma",
        )
        self.source_contents = [
            (
                "Galata Kulesi İstanbul'un Beyoğlu ilçesinde bulunan "
                "tarihî bir yapıdır. Kule şehrin önemli mimari "
                "simgelerinden biri olarak bilinmektedir."
            ),
            (
                "Galata Kulesi İstanbul'un tarihî siluetinde önemli "
                "bir yere sahiptir. Yapı kentin kültürel mirasının "
                "tanınan unsurlarından biridir."
            ),
        ]
        self.sources = []
        for index, source_content in enumerate(self.source_contents, start=1):
            self.sources.append(
                DiscoverySourceResult.objects.create(
                    discovery_run=self.discovery_run,
                    provider="tavily",
                    search_query="Galata Kulesi İstanbul",
                    source_url=f"https://example.com/galata-source-{index}",
                    source_title=f"Galata Kulesi kaynak {index}",
                    content=source_content,
                    source_type=DiscoverySourceResult.SourceType.GOVERNMENT,
                    relevance_score=Decimal("0.950"),
                    reliability_score=Decimal("0.950"),
                    status=DiscoverySourceResult.Status.PROCESSED,
                    collected_at=timezone.now(),
                )
            )

        self.research_client = FakeResearchLLM(self.sources)
        self.content_client = FakeContentLLM(self.sources)

    def test_real_agent_chain_persists_a_review_pending_workflow(self):
        """Research → candidate/evidence persistence → Content → Quality."""

        extract_response = {
            "results": [
                {
                    "url": source.source_url,
                    "raw_content": source.content,
                }
                for source in self.sources
            ],
            "failed_results": [],
        }

        with (
            patch(
                "apps.catalog.services.research.research_pipeline.collect_sources",
                side_effect=[
                    SimpleNamespace(
                        sources=self.sources,
                        created_count=len(self.sources),
                        skipped_count=0,
                    ),
                    SimpleNamespace(
                        sources=self.sources,
                        created_count=0,
                        skipped_count=len(self.sources),
                    ),
                    SimpleNamespace(
                        sources=self.sources,
                        created_count=0,
                        skipped_count=len(self.sources),
                    ),
                ],
            ) as collect_mock,
            patch(
                "apps.catalog.services.research.research_pipeline.evaluate_source",
                side_effect=lambda **kwargs: kwargs["source"],
            ) as evaluate_mock,
            patch(
                "apps.catalog.services.research.research_pipeline.TavilySearchClient"
            ) as tavily_client,
        ):
            tavily_client.return_value.extract.return_value = extract_response

            result = Orchestrator(
                research_llm_client=self.research_client,
                content_llm_client=self.content_client,
                max_results=2,
            ).run({
                "discovery_run_id": self.discovery_run.pk,
                "subject_name": "Galata Kulesi",
                "requested_by": "orchestrator-e2e-test",
                "max_iterations": 2,
                "include_images": False,
            })

        self.assertEqual(collect_mock.call_count, 3)
        self.assertEqual(evaluate_mock.call_count, 2)
        tavily_client.return_value.extract.assert_called_once()
        self.assertEqual(self.research_client.calls, 1)
        self.assertEqual(self.content_client.calls, 1)

        item = CatalogItem.objects.get(name="Galata Kulesi")
        self.assertEqual(
            DiscoveryEvidence.objects.filter(
                discovery_run=self.discovery_run,
                catalog_item=item,
            ).count(),
            2,
        )

        draft = ContentDraft.objects.get(
            discovery_run=self.discovery_run,
            catalog_item=item,
        )
        self.assertEqual(
            draft.status,
            ContentDraft.Status.PENDING_REVIEW,
        )
        self.assertTrue(draft.source_references["story"])
        self.assertTrue(draft.source_references["why_visit"])

        self.assertEqual(
            result.state.status,
            "WAITING_FOR_REVIEW",
        )
        self.assertEqual(result.state.current_stage, "HUMAN_REVIEW")
        self.assertFalse(result.publication_allowed)
        self.assertIsNotNone(result.human_review)

        agent_names = [
            execution.agent_name
            for execution in result.agent_results
        ]
        self.assertEqual(
            agent_names,
            ["research_agent", "content_agent", "quality_agent"],
        )

        workflow = OrchestratorWorkflow.objects.get(
            workflow_id=result.state.workflow_id
        )
        self.assertEqual(
            workflow.status,
            OrchestratorWorkflow.Status.WAITING_FOR_REVIEW,
        )
        self.assertEqual(workflow.current_stage, "HUMAN_REVIEW")
        self.assertEqual(workflow.catalog_item_ids, [item.pk])

        self.discovery_run.refresh_from_db()
        self.assertEqual(
            self.discovery_run.status,
            DiscoveryRun.Status.COMPLETED,
        )
