
"""Tests for the Orchestrator Agent."""

from types import SimpleNamespace
from unittest.mock import patch

from django.test import TestCase

from apps.catalog.contracts.orchestrator import AgentExecutionResult
from apps.catalog.models import (
    CatalogItem,
    ContentDraft,
    DiscoveryRun,
    ImageSearchRun,
    OrchestratorWorkflow,
)
from apps.catalog.services.orchestrator import (
    Orchestrator,
    OrchestratorError,
)


class OrchestratorTests(TestCase):
    def setUp(self):
        self.discovery_run = DiscoveryRun.objects.create(
            name="İstanbul Destinasyonları",
            item_type=DiscoveryRun.ItemType.DESTINATION,
            country="Türkiye",
            city="İstanbul",
            discovery_goal="İstanbul'daki önemli destinasyonları keşfet",
        )

        self.catalog_item = CatalogItem.objects.create(
            name="Galata Kulesi",
            item_type=CatalogItem.ItemType.DESTINATION,
            country="Türkiye",
            city="İstanbul",
        )

        self.orchestrator = Orchestrator()

    def build_request(self, **overrides):
        data = {
            "discovery_run_id": self.discovery_run.pk,
            "subject_name": "Galata Kulesi",
            "requested_by": "test",
            "max_iterations": 3,
            "include_images": False,
        }
        data.update(overrides)
        return data

    def add_research_success(self, agent_results):
        agent_results.append(
            AgentExecutionResult(
                workflow_id="test-workflow",
                agent_name="research_agent",
                status="SUCCESS",
                subject_type="DISCOVERY_RUN",
                subject_id=str(self.discovery_run.pk),
                iteration=0,
                output={
                    "discovery_run_id": self.discovery_run.pk,
                },
            )
        )

    def build_research_result(self, items=None):
        return SimpleNamespace(
            created_items=items or [],
            matched_items=[],
        )

    def test_invalid_request_is_rejected(self):
        with self.assertRaises(OrchestratorError):
            self.orchestrator.run(
                {"requested_by": "test"}
            )

    def test_missing_discovery_run_is_rejected(self):
        request = self.build_request(
            discovery_run_id=999999
        )

        with self.assertRaises(OrchestratorError):
            self.orchestrator.run(request)
 
    @patch(
        "apps.catalog.services.orchestrator.run_research_agent",
        side_effect=RuntimeError("stop after query capture"),
    )
    def test_research_query_excludes_workflow_discovery_goal(
        self,
        mock_research,
    ):
        self.orchestrator._run_research(
            discovery_run=self.discovery_run,
            subject_name="Galata Kulesi",
            workflow_id="query-test",
            iteration=0,
            agent_results=[],
        )

        self.assertEqual(
            mock_research.call_args.kwargs["query"],
            "Galata Kulesi İstanbul Türkiye",
        )

    @patch(
        "apps.catalog.services.orchestrator.run_research_agent",
        side_effect=RuntimeError("Research API unavailable"),
    )
    def test_research_failure_stops_workflow(self, mock_research):
        result = self.orchestrator.run(
            self.build_request()
        )

        self.assertEqual(result.state.status, "FAILED")
        self.assertEqual(
            result.state.current_stage,
            "RESEARCH",
        )
        self.assertIsNotNone(result.state.last_error)
        self.assertFalse(result.publication_allowed)

        mock_research.assert_called_once()

        workflow = OrchestratorWorkflow.objects.get(
            workflow_id=result.state.workflow_id
        )
        self.assertEqual(workflow.status, OrchestratorWorkflow.Status.FAILED)
        self.assertEqual(len(workflow.agent_results), 1)
        self.assertEqual(
            workflow.agent_results[0]["error_code"],
            "RESEARCH_AGENT_FAILED",
        )
        self.assertTrue(workflow.last_error)

    @patch.object(
        Orchestrator,
        "_run_research",
    )
    def test_no_catalog_items_completes_without_false_human_review(
        self,
        mock_research,
    ):
        def research_side_effect(
            *,
            discovery_run,
            subject_name=None,
            workflow_id,
            iteration,
            agent_results,
        ):
            self.add_research_success(agent_results)
            return self.build_research_result()

        mock_research.side_effect = research_side_effect

        result = self.orchestrator.run(
            self.build_request()
        )

        self.assertEqual(result.state.status, "COMPLETED")
        self.assertEqual(result.state.current_stage, "COMPLETED")
        self.assertIsNone(result.human_review)
        self.assertEqual(result.transitions[-1].reason, "NO_CANDIDATES")
        self.assertFalse(result.publication_allowed)

        workflow = OrchestratorWorkflow.objects.get(
            workflow_id=result.state.workflow_id
        )
        self.assertEqual(workflow.status, OrchestratorWorkflow.Status.COMPLETED)
        self.assertIsNone(workflow.human_review)

    @patch.object(
        Orchestrator,
        "_run_research",
    )
    @patch.object(
        Orchestrator,
        "_run_content",
        return_value=None,
    )
    def test_no_content_drafts_requests_human_review(
        self,
        mock_content,
        mock_research,
    ):
        def research_side_effect(
            *,
            discovery_run,
            subject_name=None,
            workflow_id,
            iteration,
            agent_results,
        ):
            self.add_research_success(agent_results)
            return self.build_research_result(
                [self.catalog_item]
            )

        mock_research.side_effect = research_side_effect

        result = self.orchestrator.run(
            self.build_request()
        )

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
            result.human_review.subject_id,
            str(self.discovery_run.pk),
        )
        mock_content.assert_called_once()

    @patch.object(
        Orchestrator,
        "_run_research",
    )
    @patch.object(
        Orchestrator,
        "_run_content",
    )
    @patch.object(
        Orchestrator,
        "_run_quality",
        return_value=SimpleNamespace(decision="PASS"),
    )
    def test_successful_content_reaches_quality_and_human_review(
        self,
        mock_quality,
        mock_content,
        mock_research,
    ):
        draft = ContentDraft.objects.create(
            discovery_run=self.discovery_run,
            catalog_item=self.catalog_item,
            version=1,
            story="Galata Kulesi hakkında test taslağı.",
            status=ContentDraft.Status.PENDING_REVIEW,
        )

        def research_side_effect(
            *,
            discovery_run,
            subject_name=None,
            workflow_id,
            iteration,
            agent_results,
        ):
            self.add_research_success(agent_results)
            return self.build_research_result(
                [self.catalog_item]
            )

        def content_side_effect(
            *,
            discovery_run,
            catalog_item,
            workflow_id,
            iteration,
            agent_results,
        ):
            agent_results.append(
                AgentExecutionResult(
                    workflow_id=workflow_id,
                    agent_name="content_agent",
                    status="SUCCESS",
                    subject_type="CATALOG_ITEM",
                    subject_id=str(catalog_item.pk),
                    iteration=iteration,
                    output={
                        "catalog_item_id": catalog_item.pk,
                        "draft_id": draft.pk,
                    },
                )
            )

            return SimpleNamespace(
                draft_id=draft.pk,
            )

        mock_research.side_effect = research_side_effect
        mock_content.side_effect = content_side_effect

        result = self.orchestrator.run(
            self.build_request()
        )

        self.assertEqual(
            result.state.status,
            "WAITING_FOR_REVIEW",
        )
        self.assertEqual(
            result.state.current_stage,
            "HUMAN_REVIEW",
        )
        self.assertIsNotNone(result.human_review)

        mock_content.assert_called_once()
        mock_quality.assert_called_once()

        draft.refresh_from_db()

        self.assertEqual(
            draft.status,
            ContentDraft.Status.PENDING_REVIEW,
        )
        self.assertFalse(result.publication_allowed)

    @patch.object(
        Orchestrator,
        "_run_research",
    )
    @patch.object(
        Orchestrator,
        "_run_content",
    )
    @patch.object(
        Orchestrator,
        "_run_quality",
        return_value=SimpleNamespace(decision="PASS"),
    )
    def test_images_are_skipped_when_not_requested(
        self,
        mock_quality,
        mock_content,
        mock_research,
    ):
        draft = ContentDraft.objects.create(
            discovery_run=self.discovery_run,
            catalog_item=self.catalog_item,
            version=1,
            story="Test içeriği.",
            status=ContentDraft.Status.PENDING_REVIEW,
        )

        def research_side_effect(
            *,
            discovery_run,
            subject_name=None,
            workflow_id,
            iteration,
            agent_results,
        ):
            self.add_research_success(agent_results)
            return self.build_research_result(
                [self.catalog_item]
            )

        def content_side_effect(
            *,
            discovery_run,
            catalog_item,
            workflow_id,
            iteration,
            agent_results,
        ):
            agent_results.append(
                AgentExecutionResult(
                    workflow_id=workflow_id,
                    agent_name="content_agent",
                    status="SUCCESS",
                    subject_type="CATALOG_ITEM",
                    subject_id=str(catalog_item.pk),
                    iteration=iteration,
                    output={"draft_id": draft.pk},
                )
            )

            return SimpleNamespace(draft_id=draft.pk)

        mock_research.side_effect = research_side_effect
        mock_content.side_effect = content_side_effect

        result = self.orchestrator.run(
            self.build_request(include_images=False)
        )

        self.assertEqual(
            result.state.status,
            "WAITING_FOR_REVIEW",
        )
        self.assertEqual(
            ImageSearchRun.objects.count(),
            0,
        )

        agent_names = {
            item.agent_name
            for item in result.agent_results
        }

        self.assertNotIn("image_agent", agent_names)
        self.assertNotIn("copyright_agent", agent_names)
        self.assertFalse(result.publication_allowed)


    @patch.object(Orchestrator, "_collect_catalog_items")
    @patch.object(Orchestrator, "_run_research")
    def test_unexpected_workflow_error_is_quarantined_with_checkpoint(
        self,
        mock_research,
        mock_collect_items,
    ):
        def research_side_effect(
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
                    output={"discovery_run_id": discovery_run.pk},
                )
            )
            return self.build_research_result([self.catalog_item])

        mock_research.side_effect = research_side_effect
        mock_collect_items.side_effect = RuntimeError(
            "unexpected orchestration failure"
        )

        result = self.orchestrator.run(self.build_request())

        self.assertEqual(result.state.status, "WAITING_FOR_REVIEW")
        self.assertEqual(result.state.current_stage, "HUMAN_REVIEW")
        self.assertIn("RuntimeError", result.state.last_error)
        self.assertFalse(result.publication_allowed)
        self.assertEqual(len(result.agent_results), 1)
        self.assertEqual(result.agent_results[0].agent_name, "research_agent")
        self.assertEqual(result.agent_results[0].status, "SUCCESS")
        self.assertEqual(len(result.transitions), 1)
        self.assertEqual(result.transitions[0].from_stage, "RESEARCH")
        self.assertEqual(result.transitions[0].to_stage, "HUMAN_REVIEW")
        self.assertEqual(result.transitions[0].reason, "ERROR")

        workflow = OrchestratorWorkflow.objects.get(
            workflow_id=result.state.workflow_id
        )
        self.assertEqual(
            workflow.status,
            OrchestratorWorkflow.Status.WAITING_FOR_REVIEW,
        )
        self.assertEqual(workflow.current_stage, "HUMAN_REVIEW")
        self.assertEqual(len(workflow.agent_results), 1)
        self.assertTrue(workflow.last_error)
        mock_research.assert_called_once()
        mock_collect_items.assert_called_once()

    def _run_research_with_mock_result(
        self,
        research_result,
        subject_name="Galata Kulesi",
    ):
        with patch(
            "apps.catalog.services.orchestrator.run_research_agent",
            return_value=research_result,
        ) as mock_research:
            agent_results = []
            result = self.orchestrator._run_research(
                discovery_run=self.discovery_run,
                subject_name=subject_name,
                workflow_id="research-validation-workflow",
                iteration=0,
                agent_results=agent_results,
            )
        return result, agent_results, mock_research

    def test_explicit_subject_is_used_for_research_and_search_query(self):
        research_result = SimpleNamespace(
            discovery_run_id=self.discovery_run.pk,
            status="completed",
            created_items=[],
            matched_items=[],
            reviews=[],
            errors=[],
            candidates_found=0,
            candidates_created=0,
            duplicates_found=0,
            failed_candidates=0,
        )

        result, agent_results, mock_research = (
            self._run_research_with_mock_result(
                research_result,
                subject_name="Galata Kulesi",
            )
        )

        self.assertIs(result, research_result)
        mock_research.assert_called_once()
        self.assertEqual(
            mock_research.call_args.kwargs["subject_name"],
            "Galata Kulesi",
        )
        self.assertTrue(
            mock_research.call_args.kwargs["query"].startswith(
                "Galata Kulesi "
            )
        )
        self.assertEqual(agent_results[0].status, "SUCCESS")
        self.assertEqual(
            agent_results[0].output["outcome"],
            "NO_CANDIDATES",
        )

    def test_research_agent_empty_result_is_recorded_as_failure(self):
        result, agent_results, _ = self._run_research_with_mock_result(None)

        self.assertIsNone(result)
        self.assertEqual(len(agent_results), 1)
        self.assertEqual(agent_results[0].status, "FAILED")
        self.assertEqual(
            agent_results[0].error_code,
            "RESEARCH_AGENT_FAILED",
        )
        self.assertIn("boş sonuç", agent_results[0].error_message)

    def test_research_agent_result_for_another_run_is_rejected(self):
        result, agent_results, _ = self._run_research_with_mock_result(
            SimpleNamespace(
                discovery_run_id=self.discovery_run.pk + 100,
                status="completed",
                created_items=[],
                matched_items=[],
                reviews=[],
                errors=[],
                candidates_found=0,
                candidates_created=0,
                duplicates_found=0,
                failed_candidates=0,
            )
        )

        self.assertIsNone(result)
        self.assertEqual(agent_results[0].status, "FAILED")
        self.assertEqual(
            agent_results[0].error_code,
            "RESEARCH_AGENT_FAILED",
        )
        self.assertIn("farklı bir DiscoveryRun", agent_results[0].error_message)

    def test_research_agent_item_without_run_evidence_is_rejected(self):
        result, agent_results, _ = self._run_research_with_mock_result(
            SimpleNamespace(
                discovery_run_id=self.discovery_run.pk,
                status="completed",
                created_items=[self.catalog_item],
                matched_items=[],
                reviews=[],
                errors=[],
                candidates_found=1,
                candidates_created=1,
                duplicates_found=0,
                failed_candidates=0,
            )
        )

        self.assertIsNone(result)
        self.assertEqual(agent_results[0].status, "FAILED")
        self.assertEqual(
            agent_results[0].error_code,
            "RESEARCH_AGENT_FAILED",
        )
        self.assertIn("kanıt bulunamadı", agent_results[0].error_message)
