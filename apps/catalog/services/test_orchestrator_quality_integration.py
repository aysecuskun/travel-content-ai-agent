"""Integration tests for Quality decision translation inside Orchestrator."""

from types import SimpleNamespace
from unittest.mock import Mock

from django.test import TestCase

from apps.catalog.contracts.orchestrator import WorkflowState
from apps.catalog.contracts.quality.quality_assessment import QualityAssessment
from apps.catalog.models import CatalogItem, ContentDraft, DiscoveryRun
from apps.catalog.services.orchestrator import Orchestrator
from apps.catalog.services.quality_agent import QualityAgentResult


class OrchestratorQualityIntegrationTests(TestCase):
    def test_quality_pass_is_translated_to_human_review_directive(self):
        discovery_run = DiscoveryRun.objects.create(
            name="İstanbul Destinasyonları",
            item_type=DiscoveryRun.ItemType.DESTINATION,
        )
        item = CatalogItem.objects.create(
            name="Galata Kulesi",
            item_type=CatalogItem.ItemType.DESTINATION,
            country="Türkiye",
            city="İstanbul",
        )
        draft = ContentDraft.objects.create(
            discovery_run=discovery_run,
            catalog_item=item,
            version=1,
            story="Test taslağı.",
            status=ContentDraft.Status.PENDING_REVIEW,
        )

        workflow_state = WorkflowState(
            workflow_id="quality-workflow",
            status="RUNNING",
            current_stage="QUALITY",
            iteration=0,
            max_iterations=3,
        )
        assessment = QualityAssessment(
            assessment_id="assessment-1",
            workflow_id="quality-workflow",
            subject_type="DESTINATION_CONTENT",
            subject_id=str(draft.pk),
            iteration=0,
            decision="PASS",
            risk_level="LOW",
            review_required=True,
            publication_allowed=False,
        )
        quality_result = QualityAgentResult(
            workflow_id="quality-workflow",
            subject_type="DESTINATION_CONTENT",
            subject_id=str(draft.pk),
            iteration=0,
            decision="PASS",
            risk_level="LOW",
            assessment=assessment,
            agent_name="quality_agent",
            agent_version="0.1.0",
        )

        orchestrator = Orchestrator()
        orchestrator.quality_agent.assess_destination_content = Mock(
            return_value=quality_result
        )
        agent_results = []

        result = orchestrator._run_quality(
            discovery_run=discovery_run,
            draft=draft,
            workflow_id="quality-workflow",
            iteration=0,
            agent_results=agent_results,
            workflow_state=workflow_state,
        )

        self.assertIs(result, quality_result)
        self.assertEqual(len(agent_results), 1)
        self.assertEqual(
            agent_results[0].output["orchestrator_action"],
            "REQUEST_HUMAN_REVIEW",
        )
        self.assertTrue(
            agent_results[0].output["human_review_required"]
        )
        self.assertEqual(agent_results[0].output["routes"], [])
        self.assertEqual(agent_results[0].output["directives"], [])
        self.assertFalse(
            agent_results[0].output["publication_allowed"]
        )
