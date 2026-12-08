"""Integration tests for executable Quality decisions in Orchestrator."""

from types import SimpleNamespace
from unittest.mock import patch

from django.test import TestCase

from apps.catalog.contracts.orchestrator import AgentExecutionResult
from apps.catalog.models import (
    CatalogItem,
    ContentDraft,
    DiscoveryRun,
    OrchestratorWorkflow,
)
from apps.catalog.services.orchestrator import Orchestrator


class OrchestratorQualityRoutingTests(TestCase):
    def setUp(self):
        self.run_record = DiscoveryRun.objects.create(
            name="İstanbul Destinasyonları",
            item_type=DiscoveryRun.ItemType.DESTINATION,
            country="Türkiye",
            city="İstanbul",
        )
        self.item = CatalogItem.objects.create(
            name="Galata Kulesi",
            item_type=CatalogItem.ItemType.DESTINATION,
            country="Türkiye",
            city="İstanbul",
        )

    def request(self):
        return {
            "discovery_run_id": self.run_record.pk,
            "requested_by": "quality-routing-test",
            "max_iterations": 2,
            "include_images": False,
        }

    def research_result(self, **kwargs):
        kwargs["agent_results"].append(
            AgentExecutionResult(
                workflow_id=kwargs["workflow_id"],
                agent_name="research_agent",
                status="SUCCESS",
                subject_type="DISCOVERY_RUN",
                subject_id=str(self.run_record.pk),
                iteration=kwargs["iteration"],
            )
        )
        return SimpleNamespace(
            created_items=[self.item],
            matched_items=[],
        )

    def content_result(self, *, iteration, agent_results, feedback=None, **kwargs):
        workflow = OrchestratorWorkflow.objects.get(
            workflow_id=kwargs["workflow_id"]
        )
        self.assertEqual(
            workflow.status,
            OrchestratorWorkflow.Status.RUNNING,
        )
        self.assertEqual(workflow.current_stage, "CONTENT")
        self.assertTrue(
            any(
                result["agent_name"] == "research_agent"
                for result in workflow.agent_results
            )
        )
        draft = ContentDraft.objects.create(
            discovery_run=self.run_record,
            catalog_item=self.item,
            version=iteration + 1,
            story=("Galata Kulesi hakkında doğrulanmış test içeriği. " * 3),
            status=ContentDraft.Status.PENDING_REVIEW,
        )
        agent_results.append(
            AgentExecutionResult(
                workflow_id=kwargs["workflow_id"],
                agent_name="content_agent",
                status="SUCCESS",
                subject_type="CATALOG_ITEM",
                subject_id=str(self.item.pk),
                iteration=iteration,
                output={
                    "catalog_item_id": self.item.pk,
                    "draft_id": draft.pk,
                    "feedback_applied": bool(feedback),
                },
            )
        )
        return SimpleNamespace(draft_id=draft.pk)

    def quality_result(self, *, decision, action, workflow_id, draft, iteration, agent_results, routes=None):
        agent_results.append(
            AgentExecutionResult(
                workflow_id=workflow_id,
                agent_name="quality_agent",
                status="SUCCESS",
                subject_type="DESTINATION_CONTENT",
                subject_id=str(draft.pk),
                iteration=iteration,
                output={
                    "decision": decision,
                    "orchestrator_action": action,
                    "human_review_required": True,
                    "routes": routes or [],
                    "directives": [],
                    "publication_allowed": False,
                },
            )
        )
        return SimpleNamespace(decision=decision)

    @patch("apps.catalog.services.orchestrator.Orchestrator._run_research")
    @patch("apps.catalog.services.orchestrator.Orchestrator._run_content")
    @patch("apps.catalog.services.orchestrator.Orchestrator._run_quality")
    def test_content_rework_is_executed_and_reassessed(
        self, mock_quality, mock_content, mock_research
    ):
        mock_research.side_effect = self.research_result
        mock_content.side_effect = self.content_result

        def assess(*, discovery_run, draft, workflow_id, iteration, agent_results, workflow_state):
            if iteration == 0:
                return self.quality_result(
                    decision="REWORK",
                    action="ROUTE_FEEDBACK",
                    workflow_id=workflow_id,
                    draft=draft,
                    iteration=iteration,
                    agent_results=agent_results,
                    routes=[{
                        "workflow_id": workflow_id,
                        "target_agent": "content_agent",
                        "instruction": "Kaynak alıntılarını ve ilgili bölümü düzelt.",
                        "reason": "Kaynak bütünlüğü bulgusu.",
                        "iteration": iteration,
                        "priority": "HIGH",
                        "related_finding_codes": ["CONTENT_CITATION_INTEGRITY_STORY"],
                    }],
                )
            return self.quality_result(
                decision="PASS",
                action="REQUEST_HUMAN_REVIEW",
                workflow_id=workflow_id,
                draft=draft,
                iteration=iteration,
                agent_results=agent_results,
            )

        mock_quality.side_effect = assess

        result = Orchestrator().run(self.request())

        self.assertEqual(mock_content.call_count, 2)
        self.assertEqual(mock_quality.call_count, 2)
        self.assertEqual(mock_content.call_args.kwargs["iteration"], 1)
        self.assertTrue(mock_content.call_args.kwargs["feedback"])
        self.assertEqual(result.state.iteration, 1)
        self.assertEqual(result.state.status, "WAITING_FOR_REVIEW")
        self.assertFalse(result.publication_allowed)
        self.assertEqual(
            ContentDraft.objects.filter(
                discovery_run=self.run_record
            ).count(),
            2,
        )

    @patch("apps.catalog.services.orchestrator.Orchestrator._run_research")
    @patch("apps.catalog.services.orchestrator.Orchestrator._run_content")
    @patch("apps.catalog.services.orchestrator.Orchestrator._run_quality")
    def test_unsupported_research_route_is_escalated_without_rerunning_research(
        self, mock_quality, mock_content, mock_research
    ):
        mock_research.side_effect = self.research_result
        mock_content.side_effect = self.content_result

        def assess(*, discovery_run, draft, workflow_id, iteration, agent_results, workflow_state):
            return self.quality_result(
                decision="REWORK",
                action="ROUTE_FEEDBACK",
                workflow_id=workflow_id,
                draft=draft,
                iteration=iteration,
                agent_results=agent_results,
                routes=[{
                    "workflow_id": workflow_id,
                    "target_agent": "research_agent",
                    "instruction": "Araştırma kapsamını genişlet.",
                    "reason": "Kaynak çeşitliliği yetersiz.",
                    "iteration": iteration,
                    "priority": "HIGH",
                    "related_finding_codes": ["RESEARCH_INSUFFICIENT_SOURCE_DIVERSITY"],
                }],
            )

        mock_quality.side_effect = assess

        result = Orchestrator().run(self.request())

        self.assertEqual(result.state.status, "WAITING_FOR_REVIEW")
        self.assertEqual(mock_research.call_count, 1)
        self.assertEqual(mock_content.call_count, 1)
        self.assertEqual(mock_quality.call_count, 1)
        self.assertFalse(result.publication_allowed)

    @patch("apps.catalog.services.orchestrator.Orchestrator._run_research")
    @patch("apps.catalog.services.orchestrator.Orchestrator._run_content")
    @patch("apps.catalog.services.orchestrator.Orchestrator._run_quality")
    def test_quality_fail_stops_workflow(
        self, mock_quality, mock_content, mock_research
    ):
        mock_research.side_effect = self.research_result
        mock_content.side_effect = self.content_result

        def assess(*, discovery_run, draft, workflow_id, iteration, agent_results, workflow_state):
            return self.quality_result(
                decision="FAIL",
                action="STOP_WORKFLOW",
                workflow_id=workflow_id,
                draft=draft,
                iteration=iteration,
                agent_results=agent_results,
            )

        mock_quality.side_effect = assess

        result = Orchestrator().run(self.request())

        self.assertEqual(result.state.status, "FAILED")
        self.assertEqual(result.state.current_stage, "COMPLETED")
        self.assertIsNotNone(result.human_review)
        self.assertEqual(mock_content.call_count, 1)
        self.assertEqual(mock_quality.call_count, 1)
        self.assertFalse(result.publication_allowed)
