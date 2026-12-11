
"""Tests for Research Agent."""

from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import TestCase
from django.utils import timezone

from apps.catalog.models import (
    DiscoveryRun,
    DiscoverySourceResult,
)
from apps.catalog.services.research.research_agent import (
    ResearchAgentError,
    run_research_agent,
)


class ResearchAgentTests(TestCase):
    """Research Agent orchestration tests."""

    def setUp(self):
        self.discovery_run = DiscoveryRun.objects.create(
            name="Research Agent Test",
            item_type=DiscoveryRun.ItemType.DESTINATION,
            country="Türkiye",
            city="İstanbul",
        )

        self.source = DiscoverySourceResult.objects.create(
            discovery_run=self.discovery_run,
            search_query="Galata Tower Istanbul",
            source_url="https://example.com/galata",
            source_title="Galata Tower",
            content="Galata Tower is a historical landmark in Istanbul.",
            reliability_score="0.800",
            status=DiscoverySourceResult.Status.PROCESSED,
            collected_at=timezone.now(),
        )

        self.research_result = SimpleNamespace(
            sources=[self.source],
            evaluation_errors=[],
            extract_error="",
        )

        self.candidate_result = SimpleNamespace(
            candidates=[{"candidate": {"name": "Galata Kulesi"}}],
            errors=[],
        )

        self.discovery_result = SimpleNamespace(
            candidates_found=1,
            candidates_created=1,
            duplicates_found=0,
            failed_candidates=0,
            created_items=["created-item"],
            matched_items=[],
            reviews=[],
            errors=[],
        )

    def run_agent(self, **overrides):
        """Run the agent with standard test arguments."""

        arguments = {
            "discovery_run": self.discovery_run,
            "query": "Galata Tower Istanbul",
            "subject_name": "Galata Kulesi",
        }
        arguments.update(overrides)

        return run_research_agent(**arguments)

    @patch(
        "apps.catalog.services.research.research_agent."
        "process_discovery_candidates"
    )
    @patch(
        "apps.catalog.services.research.research_agent."
        "generate_candidates"
    )
    @patch(
        "apps.catalog.services.research.research_agent."
        "run_research_pipeline"
    )
    def test_services_execute_in_correct_order(
        self,
        mock_pipeline,
        mock_generate,
        mock_discovery,
    ):
        """Pipeline, candidate generation and persistence order is stable."""

        def pipeline_after_claim(**kwargs):
            self.discovery_run.refresh_from_db()
            self.assertEqual(
                self.discovery_run.status,
                DiscoveryRun.Status.RUNNING,
            )
            return self.research_result

        mock_pipeline.side_effect = pipeline_after_claim
        mock_generate.return_value = self.candidate_result
        mock_discovery.return_value = self.discovery_result

        result = self.run_agent(llm_client=Mock())

        self.assertEqual(result.status, "completed")
        self.assertEqual(
            result.discovery_run_id,
            self.discovery_run.pk,
        )
        self.assertEqual(
            result.created_items,
            ["created-item"],
        )
        self.assertEqual(result.candidates_found, 1)
        self.assertEqual(result.candidates_created, 1)

        mock_pipeline.assert_called_once()

        mock_generate.assert_called_once_with(
            llm_client=mock_generate.call_args.kwargs["llm_client"],
            subject="Galata Kulesi",
            country="Türkiye",
            city="İstanbul",
            item_type="destination",
            sources=[self.source],
        )

        mock_discovery.assert_called_once_with(
            discovery_run=self.discovery_run,
            candidates=self.candidate_result.candidates,
            run_already_started=True,
        )

        self.assertIs(
            mock_generate.call_args.kwargs["sources"][0],
            self.source,
        )

    @patch(
        "apps.catalog.services.research.research_agent."
        "process_discovery_candidates"
    )
    @patch(
        "apps.catalog.services.research.research_agent."
        "generate_candidates"
    )
    @patch(
        "apps.catalog.services.research.research_agent."
        "run_research_pipeline"
    )
    @patch(
        "apps.catalog.services.research.research_agent."
        "OpenAIJSONClient"
    )
    def test_openai_client_is_created_for_eligible_sources(
        self,
        mock_openai_client,
        mock_pipeline,
        mock_generate,
        mock_discovery,
    ):
        """The default LLM client is created only when needed."""

        mock_pipeline.return_value = self.research_result
        mock_generate.return_value = self.candidate_result
        mock_discovery.return_value = self.discovery_result

        client = Mock()
        mock_openai_client.return_value = client

        self.run_agent()

        mock_openai_client.assert_called_once_with()

        self.assertIs(
            mock_generate.call_args.kwargs["llm_client"],
            client,
        )

    @patch(
        "apps.catalog.services.research.research_agent."
        "process_discovery_candidates"
    )
    @patch(
        "apps.catalog.services.research.research_agent."
        "generate_candidates"
    )
    @patch(
        "apps.catalog.services.research.research_agent."
        "run_research_pipeline"
    )
    @patch(
        "apps.catalog.services.research.research_agent."
        "OpenAIJSONClient"
    )
    def test_openai_client_is_not_created_without_eligible_sources(
        self,
        mock_openai_client,
        mock_pipeline,
        mock_generate,
        mock_discovery,
    ):
        """No LLM client is created when no source is eligible."""

        mock_pipeline.return_value = SimpleNamespace(
            sources=[],
            evaluation_errors=[],
            extract_error="",
        )

        mock_generate.return_value = SimpleNamespace(
            candidates=[],
            errors=[
                "Aday üretimi için kullanılabilir kaynak bulunamadı."
            ],
        )

        mock_discovery.return_value = SimpleNamespace(
            candidates_found=0,
            candidates_created=0,
            duplicates_found=0,
            failed_candidates=0,
            created_items=[],
            matched_items=[],
            reviews=[],
            errors=[],
        )

        result = self.run_agent()

        mock_openai_client.assert_not_called()
        mock_generate.assert_called_once()

        self.assertIsNone(
            mock_generate.call_args.kwargs["llm_client"]
        )

        mock_discovery.assert_called_once_with(
            discovery_run=self.discovery_run,
            candidates=[],
            run_already_started=True,
        )

        self.assertEqual(
            result.status,
            "completed_with_warnings",
        )

    @patch(
        "apps.catalog.services.research.research_agent."
        "process_discovery_candidates"
    )
    @patch(
        "apps.catalog.services.research.research_agent."
        "generate_candidates"
    )
    @patch(
        "apps.catalog.services.research.research_agent."
        "run_research_pipeline"
    )
    @patch(
        "apps.catalog.services.research.research_agent."
        "OpenAIJSONClient"
    )
    def test_low_reliability_source_does_not_initialize_openai(
        self,
        mock_openai_client,
        mock_pipeline,
        mock_generate,
        mock_discovery,
    ):
        """Weak sources are retained for traceability but do not trigger an LLM call."""

        self.source.reliability_score = "0.500"
        self.source.save(update_fields=["reliability_score"])

        mock_pipeline.return_value = self.research_result
        mock_generate.return_value = SimpleNamespace(
            candidates=[],
            errors=["Aday üretimi için kullanılabilir kaynak bulunamadı."],
        )
        mock_discovery.return_value = SimpleNamespace(
            candidates_found=0,
            candidates_created=0,
            duplicates_found=0,
            failed_candidates=0,
            created_items=[],
            matched_items=[],
            reviews=[],
            errors=[],
        )

        result = self.run_agent()

        mock_openai_client.assert_not_called()
        mock_generate.assert_called_once_with(
            llm_client=None,
            subject="Galata Kulesi",
            country="Türkiye",
            city="İstanbul",
            item_type="destination",
            sources=[self.source],
        )
        mock_discovery.assert_called_once_with(
            discovery_run=self.discovery_run,
            candidates=[],
            run_already_started=True,
        )
        self.assertEqual(result.status, "completed_with_warnings")

    @patch(
        "apps.catalog.services.research.research_agent."
        "generate_candidates"
    )
    @patch(
        "apps.catalog.services.research.research_agent."
        "run_research_pipeline"
    )
    def test_foreign_source_is_rejected_before_candidate_generation(
        self,
        mock_pipeline,
        mock_generate,
    ):
        """A source from another run must never reach candidate generation."""

        another_run = DiscoveryRun.objects.create(
            name="Another Discovery Run",
            item_type=DiscoveryRun.ItemType.DESTINATION,
        )

        foreign_source = DiscoverySourceResult.objects.create(
            discovery_run=another_run,
            search_query="Different query",
            source_url="https://another-example.com",
            content="Different source content.",
            status=DiscoverySourceResult.Status.PROCESSED,
            collected_at=timezone.now(),
        )

        mock_pipeline.return_value = SimpleNamespace(
            sources=[foreign_source],
            evaluation_errors=[],
            extract_error="",
        )

        with self.assertRaises(ResearchAgentError):
            self.run_agent(llm_client=Mock())

        mock_generate.assert_not_called()

    @patch(
        "apps.catalog.services.research.research_agent."
        "run_research_pipeline"
    )
    def test_non_pending_discovery_run_is_rejected_before_pipeline(
        self,
        mock_pipeline,
    ):
        """Only PENDING discovery runs can start."""

        self.discovery_run.status = DiscoveryRun.Status.COMPLETED
        self.discovery_run.save(update_fields=["status"])

        with self.assertRaises(ValueError):
            self.run_agent()

        mock_pipeline.assert_not_called()

    @patch(
        "apps.catalog.services.research.research_agent."
        "run_research_pipeline"
    )
    def test_stale_pending_instance_cannot_claim_a_running_database_run(
        self,
        mock_pipeline,
    ):
        """The database claim rejects a second caller before API work."""

        # Keep the in-memory object PENDING while another caller claims the
        # persisted row. The conditional UPDATE must reject this stale object.
        DiscoveryRun.objects.filter(pk=self.discovery_run.pk).update(
            status=DiscoveryRun.Status.RUNNING
        )

        with self.assertRaises(ValueError):
            self.run_agent()

        mock_pipeline.assert_not_called()

    @patch(
        "apps.catalog.services.research.research_agent."
        "run_research_pipeline"
    )
    def test_unsupported_item_type_is_rejected_before_pipeline(
        self,
        mock_pipeline,
    ):
        """Version 0.3.0 supports destination discovery only."""

        self.discovery_run.item_type = DiscoveryRun.ItemType.FOOD
        self.discovery_run.save(update_fields=["item_type"])

        with self.assertRaises(ValueError):
            self.run_agent()

        mock_pipeline.assert_not_called()

    @patch(
        "apps.catalog.services.research.research_agent."
        "run_research_pipeline"
    )
    def test_invalid_query_is_rejected_before_pipeline(
        self,
        mock_pipeline,
    ):
        """An empty query must be rejected before external work."""

        with self.assertRaises(ValueError):
            self.run_agent(query=" ")

        mock_pipeline.assert_not_called()

    @patch(
        "apps.catalog.services.research.research_agent."
        "process_discovery_candidates"
    )
    @patch(
        "apps.catalog.services.research.research_agent."
        "generate_candidates"
    )
    @patch(
        "apps.catalog.services.research.research_agent."
        "run_research_pipeline"
    )
    def test_pipeline_extract_and_candidate_errors_are_aggregated(
        self,
        mock_pipeline,
        mock_generate,
        mock_discovery,
    ):
        """Non-fatal stage errors are retained in the result."""

        evaluation_error = {
            "source_id": self.source.pk,
            "error": "Evaluation warning",
        }

        mock_pipeline.return_value = SimpleNamespace(
            sources=[self.source],
            evaluation_errors=[evaluation_error],
            extract_error="Extract warning",
        )

        mock_generate.return_value = SimpleNamespace(
            candidates=[],
            errors=["Candidate generation warning"],
        )

        mock_discovery.return_value = SimpleNamespace(
            candidates_found=0,
            candidates_created=0,
            duplicates_found=0,
            failed_candidates=0,
            created_items=[],
            matched_items=[],
            reviews=[],
            errors=["Discovery warning"],
        )

        result = self.run_agent(llm_client=Mock())

        self.assertEqual(
            result.status,
            "completed_with_warnings",
        )

        self.assertIn(evaluation_error, result.errors)

        self.assertIn(
            {
                "stage": "extract",
                "error": "Extract warning",
            },
            result.errors,
        )

        self.assertIn(
            "Candidate generation warning",
            result.errors,
        )

        self.assertIn(
            "Discovery warning",
            result.errors,
        )

    @patch(
        "apps.catalog.services.research.research_agent."
        "generate_candidates"
    )
    @patch(
        "apps.catalog.services.research.research_agent."
        "run_research_pipeline"
    )
    def test_candidate_generation_error_releases_run_for_retry(
        self,
        mock_pipeline,
        mock_generate,
    ):
        mock_pipeline.return_value = self.research_result
        mock_generate.side_effect = RuntimeError(
            "Candidate generation failure"
        )

        with self.assertRaises(ResearchAgentError):
            self.run_agent(llm_client=Mock())

        self.discovery_run.refresh_from_db()
        self.assertEqual(
            self.discovery_run.status,
            DiscoveryRun.Status.PENDING,
        )
        self.assertIsNone(self.discovery_run.started_at)

    @patch(
        "apps.catalog.services.research.research_agent."
        "run_research_pipeline"
    )
    def test_pipeline_error_is_wrapped_as_research_agent_error(
        self,
        mock_pipeline,
    ):
        """Unexpected pipeline errors are exposed consistently."""

        mock_pipeline.side_effect = RuntimeError(
            "Pipeline failure"
        )

        with self.assertRaises(ResearchAgentError) as context:
            self.run_agent(llm_client=Mock())

        self.assertIsInstance(
            context.exception.__cause__,
            RuntimeError,
        )
        self.assertIn("RuntimeError: Pipeline failure", str(context.exception))

        self.assertEqual(
            self.discovery_run.status,
            DiscoveryRun.Status.PENDING,
        )

    @patch(
        "apps.catalog.services.research.research_agent."
        "process_discovery_candidates"
    )
    @patch(
        "apps.catalog.services.research.research_agent."
        "generate_candidates"
    )
    @patch(
        "apps.catalog.services.research.research_agent."
        "run_research_pipeline"
    )
    def test_alternative_names_are_forwarded_to_pipeline(
        self,
        mock_pipeline,
        mock_generate,
        mock_discovery,
    ):
        """Alternative names are preserved in the research request."""

        mock_pipeline.return_value = self.research_result
        mock_generate.return_value = self.candidate_result
        mock_discovery.return_value = self.discovery_result

        alternatives = ["Galata Tower", "Galata Kulesi"]

        self.run_agent(
            alternative_names=alternatives,
            llm_client=Mock(),
        )

        self.assertEqual(
            mock_pipeline.call_args.kwargs["alternative_names"],
            alternatives,
        )

        self.assertEqual(
            mock_pipeline.call_args.kwargs["query"],
            "Galata Tower Istanbul",
        )

        self.assertEqual(
            mock_pipeline.call_args.kwargs["subject_name"],
            "Galata Kulesi",
        )
