
"""Integration-oriented tests for Orchestrator Agent."""

from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import TestCase

from apps.catalog.contracts.orchestrator import AgentExecutionResult
from apps.catalog.models import (
    CatalogItem,
    ContentDraft,
    DiscoveryRun,
)
from apps.catalog.services.orchestrator import Orchestrator


class OrchestratorIntegrationTests(TestCase):
    def setUp(self):
        self.discovery_run = DiscoveryRun.objects.create(
            name="İstanbul Destinasyonları",
            item_type=DiscoveryRun.ItemType.DESTINATION,
            country="Türkiye",
            city="İstanbul",
            discovery_goal="İstanbul destinasyonlarını keşfet",
        )

        self.item_one = CatalogItem.objects.create(
            name="Galata Kulesi",
            item_type=CatalogItem.ItemType.DESTINATION,
            country="Türkiye",
            city="İstanbul",
        )

        self.item_two = CatalogItem.objects.create(
            name="Kız Kulesi",
            item_type=CatalogItem.ItemType.DESTINATION,
            country="Türkiye",
            city="İstanbul",
        )

        self.orchestrator = Orchestrator()

    def build_request(self, **overrides):
        data = {
            "discovery_run_id": self.discovery_run.pk,
            "subject_name": "Galata Kulesi",
            "requested_by": "integration-test",
            "max_iterations": 3,
            "include_images": False,
        }
        data.update(overrides)
        return data

    def build_research_result(self, items):
        return SimpleNamespace(
            created_items=items,
            matched_items=[],
        )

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
                },
            )
        )

        return self.build_research_result(
            [self.item_one, self.item_two]
        )

    def create_draft(self, catalog_item):
        version = (
            ContentDraft.objects.filter(
                discovery_run=self.discovery_run
            ).count()
            + 1
        )

        return ContentDraft.objects.create(
            discovery_run=self.discovery_run,
            catalog_item=catalog_item,
            version=version,
            story=f"{catalog_item.name} test içeriği.",
            status=ContentDraft.Status.PENDING_REVIEW,
        )

    def content_side_effect(
        self,
        *,
        discovery_run,
        catalog_item,
        workflow_id,
        iteration,
        agent_results,
    ):
        draft = self.create_draft(catalog_item)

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

        return SimpleNamespace(draft_id=draft.pk)

    def build_image_candidate(
        self,
        *,
        candidate_id=123,
        evidence_package=None,
        error="",
    ):
        return SimpleNamespace(
            candidate_id=candidate_id,
            verification_id=456,
            decision="REVIEW",
            evidence_package=evidence_package,
            download_result=None,
            error=error,
            download_error="",
        )

    def bind_image_result_to_search_run(self, image_result, search_run):
        payload = vars(image_result).copy()
        payload["search_run_id"] = search_run.pk
        return SimpleNamespace(**payload)

    def build_image_result(
        self,
        candidate_results,
        *,
        status="completed",
    ):
        return SimpleNamespace(
            search_run_id=None,
            status=status,
            results_count=len(candidate_results),
            created=len(candidate_results),
            updated=0,
            candidate_results=tuple(candidate_results),
        )

    @patch.object(Orchestrator, "_run_research")
    @patch.object(Orchestrator, "_run_content")
    @patch.object(
        Orchestrator,
        "_run_quality",
        return_value=SimpleNamespace(decision="PASS"),
    )
    def test_multiple_catalog_items_are_processed(
        self,
        mock_quality,
        mock_content,
        mock_research,
    ):
        mock_research.side_effect = self.research_side_effect
        mock_content.side_effect = self.content_side_effect

        result = self.orchestrator.run(
            self.build_request()
        )

        self.assertEqual(mock_content.call_count, 2)
        self.assertEqual(mock_quality.call_count, 2)

        self.assertEqual(
            ContentDraft.objects.filter(
                discovery_run=self.discovery_run
            ).count(),
            2,
        )

        self.assertEqual(
            result.state.status,
            "WAITING_FOR_REVIEW",
        )
        self.assertFalse(result.publication_allowed)

    @patch.object(Orchestrator, "_run_research")
    @patch.object(Orchestrator, "_run_content")
    @patch.object(
        Orchestrator,
        "_run_quality",
        return_value=SimpleNamespace(decision="REWORK"),
    )
    def test_quality_rework_requests_human_review_without_retry(
        self,
        mock_quality,
        mock_content,
        mock_research,
    ):
        mock_research.side_effect = self.research_side_effect
        mock_content.side_effect = self.content_side_effect

        result = self.orchestrator.run(
            self.build_request()
        )

        self.assertEqual(
            result.state.status,
            "WAITING_FOR_REVIEW",
        )
        self.assertIsNotNone(result.human_review)

        self.assertIn(
            "ek işlem gerektiren",
            result.human_review.reason,
        )

        # A mocked Quality result without a persisted route is safely escalated.
        self.assertEqual(mock_content.call_count, 2)
        self.assertEqual(mock_quality.call_count, 2)

        self.assertFalse(result.publication_allowed)

    @patch.object(Orchestrator, "_run_research")
    @patch.object(Orchestrator, "_run_content")
    @patch.object(
        Orchestrator,
        "_run_quality",
        return_value=None,
    )
    def test_quality_failure_keeps_workflow_for_human_review(
        self,
        mock_quality,
        mock_content,
        mock_research,
    ):
        mock_research.side_effect = self.research_side_effect
        mock_content.side_effect = self.content_side_effect

        result = self.orchestrator.run(
            self.build_request()
        )

        self.assertEqual(
            result.state.status,
            "WAITING_FOR_REVIEW",
        )
        self.assertIsNotNone(result.human_review)

        self.assertIn(
            "insan incelemesi",
            result.human_review.reason.lower(),
        )

        self.assertEqual(mock_quality.call_count, 2)
        self.assertFalse(result.publication_allowed)

    @patch.object(
        Orchestrator,
        "_build_image_query",
        return_value="Galata Kulesi İstanbul Türkiye",
    )
    def test_image_evidence_package_is_passed_to_copyright_agent(
        self,
        mock_query,
    ):
        evidence_package = object()

        candidate_result = self.build_image_candidate(
            evidence_package=evidence_package,
        )

        image_result = self.build_image_result(
            [candidate_result],
        )

        image_agent_mock = Mock(
            side_effect=lambda search_run, **kwargs: (
                self.bind_image_result_to_search_run(
                    image_result,
                    search_run,
                )
            )
        )

        self.orchestrator.image_agent.process_search_run = (
            image_agent_mock
        )

        copyright_result = SimpleNamespace(
            candidate_id=123,
            verification_id=456,
            assessment_id=789,
            recommendation="REVIEW",
            risk_level="MEDIUM",
        )

        copyright_mock = Mock(
            return_value=copyright_result
        )

        self.orchestrator.copyright_agent.process_image_agent_result = (
            copyright_mock
        )

        agent_results = []

        self.orchestrator._run_images_and_copyright(
            discovery_run=self.discovery_run,
            catalog_item=self.item_one,
            workflow_id="image-workflow",
            iteration=0,
            agent_results=agent_results,
        )

        image_agent_mock.assert_called_once()

        image_call = image_agent_mock.call_args
        actual_search_run = image_call.args[0]

        self.assertEqual(
            actual_search_run.discovery_run_id,
            self.discovery_run.pk,
        )
        self.assertEqual(
            actual_search_run.catalog_item_id,
            self.item_one.pk,
        )
        self.assertEqual(
            actual_search_run.provider,
            "wikimedia",
        )
        self.assertEqual(
            actual_search_run.search_query,
            "Galata Kulesi İstanbul Türkiye",
        )
        self.assertIsNone(image_call.kwargs["client"])
        self.assertTrue(
            image_call.kwargs["download_images"]
        )

        copyright_mock.assert_called_once_with(
            candidate_result
        )

        self.assertIs(
            copyright_mock.call_args.args[0].evidence_package,
            evidence_package,
        )

        image_execution = next(
            item
            for item in agent_results
            if item.agent_name == "image_agent"
        )

        copyright_execution = next(
            item
            for item in agent_results
            if item.agent_name == "copyright_agent"
        )

        self.assertEqual(image_execution.status, "SUCCESS")
        self.assertEqual(copyright_execution.status, "SUCCESS")
        self.assertEqual(
            copyright_execution.output["assessment_id"],
            789,
        )
        self.assertIs(
            copyright_execution.output["publication_allowed"],
            False,
        )

    @patch.object(
        Orchestrator,
        "_build_image_query",
        return_value="Galata Kulesi İstanbul Türkiye",
    )
    def test_download_failure_is_recorded_without_blocking_copyright_review(
        self,
        mock_query,
    ):
        candidate_result = self.build_image_candidate(
            evidence_package=object(),
        )
        candidate_result = SimpleNamespace(
            **{
                **vars(candidate_result),
                "download_error": "Wikimedia dosyasına erişilemedi.",
            }
        )
        image_result = self.build_image_result([candidate_result])
        self.orchestrator.image_agent.process_search_run = Mock(
            side_effect=lambda search_run, **kwargs: (
                self.bind_image_result_to_search_run(image_result, search_run)
            )
        )
        copyright_result = SimpleNamespace(
            candidate_id=123,
            verification_id=456,
            assessment_id=789,
            recommendation="REVIEW",
            risk_level="MEDIUM",
        )
        copyright_mock = Mock(return_value=copyright_result)
        self.orchestrator.copyright_agent.process_image_agent_result = copyright_mock

        agent_results = []
        self.orchestrator._run_images_and_copyright(
            discovery_run=self.discovery_run,
            catalog_item=self.item_one,
            workflow_id="download-failure-workflow",
            iteration=0,
            agent_results=agent_results,
        )

        self.assertTrue(
            self.orchestrator.image_agent.process_search_run.call_args.kwargs[
                "download_images"
            ]
        )
        copyright_mock.assert_called_once_with(candidate_result)

        download_failure = next(
            item for item in agent_results
            if item.error_code == "IMAGE_DOWNLOAD_FAILED"
        )
        self.assertEqual(download_failure.status, "FAILED")
        self.assertEqual(
            download_failure.subject_id,
            str(candidate_result.candidate_id),
        )
        copyright_execution = next(
            item for item in agent_results
            if item.agent_name == "copyright_agent"
        )
        self.assertEqual(copyright_execution.status, "SUCCESS")

        image_execution = next(
            item for item in agent_results
            if item.agent_name == "image_agent"
        )
        self.assertEqual(image_execution.output["downloaded_candidates"], 0)
        self.assertEqual(image_execution.output["download_failed_candidates"], 1)

    @patch.object(
        Orchestrator,
        "_build_image_query",
        return_value="Galata Kulesi İstanbul Türkiye",
    )
    def test_image_agent_failure_does_not_call_copyright_agent(
        self,
        mock_query,
    ):
        self.orchestrator.image_agent.process_search_run = Mock(
            side_effect=RuntimeError("Wikimedia erişim hatası")
        )

        self.orchestrator.copyright_agent.process_image_agent_result = (
            Mock()
        )

        agent_results = []

        self.orchestrator._run_images_and_copyright(
            discovery_run=self.discovery_run,
            catalog_item=self.item_one,
            workflow_id="image-failure-workflow",
            iteration=0,
            agent_results=agent_results,
        )

        self.orchestrator.copyright_agent.process_image_agent_result.assert_not_called()

        image_failure = next(
            item
            for item in agent_results
            if item.agent_name == "image_agent"
        )

        self.assertEqual(image_failure.status, "FAILED")
        self.assertEqual(
            image_failure.error_code,
            "IMAGE_AGENT_FAILED",
        )

    @patch.object(
        Orchestrator,
        "_build_image_query",
        return_value="Galata Kulesi İstanbul Türkiye",
    )
    def test_partial_image_search_is_recorded_as_failure(
        self,
        mock_query,
    ):
        candidate_result = self.build_image_candidate(
            evidence_package=object(),
        )

        partial_result = self.build_image_result(
            [candidate_result],
            status="partial",
        )
        self.orchestrator.image_agent.process_search_run = Mock(
            side_effect=lambda search_run, **kwargs: (
                self.bind_image_result_to_search_run(
                    partial_result,
                    search_run,
                )
            )
        )

        self.orchestrator.copyright_agent.process_image_agent_result = (
            Mock(
                return_value=SimpleNamespace(
                    candidate_id=123,
                    verification_id=456,
                    assessment_id=789,
                    recommendation="REVIEW",
                    risk_level="MEDIUM",
                )
            )
        )

        agent_results = []

        self.orchestrator._run_images_and_copyright(
            discovery_run=self.discovery_run,
            catalog_item=self.item_one,
            workflow_id="partial-image-workflow",
            iteration=0,
            agent_results=agent_results,
        )

        image_execution = next(
            item
            for item in agent_results
            if item.agent_name == "image_agent"
        )

        self.assertEqual(image_execution.status, "FAILED")
        self.assertEqual(
            image_execution.error_code,
            "IMAGE_SEARCH_FAILED",
        )

        # A usable evidence package can still be assessed,
        # even if the overall image search was partial.
        self.orchestrator.copyright_agent.process_image_agent_result.assert_called_once_with(
            candidate_result
        )

    @patch.object(
        Orchestrator,
        "_build_image_query",
        return_value="Galata Kulesi İstanbul Türkiye",
    )
    def test_candidate_without_evidence_package_is_recorded_as_failure(
        self,
        mock_query,
    ):
        candidate_result = self.build_image_candidate(
            candidate_id=321,
            evidence_package=None,
            error="",
        )

        completed_result = self.build_image_result(
            [candidate_result],
            status="completed",
        )
        self.orchestrator.image_agent.process_search_run = Mock(
            side_effect=lambda search_run, **kwargs: (
                self.bind_image_result_to_search_run(
                    completed_result,
                    search_run,
                )
            )
        )

        copyright_mock = Mock()

        self.orchestrator.copyright_agent.process_image_agent_result = (
            copyright_mock
        )

        agent_results = []

        self.orchestrator._run_images_and_copyright(
            discovery_run=self.discovery_run,
            catalog_item=self.item_one,
            workflow_id="missing-evidence-workflow",
            iteration=0,
            agent_results=agent_results,
        )

        copyright_mock.assert_not_called()

        image_execution = next(
            item
            for item in agent_results
            if (
                item.agent_name == "image_agent"
                and item.subject_type == "CATALOG_ITEM"
            )
        )

        candidate_failure = next(
            item
            for item in agent_results
            if (
                item.agent_name == "image_agent"
                and item.subject_type == "IMAGE_CANDIDATE"
            )
        )

        self.assertEqual(image_execution.status, "FAILED")
        self.assertEqual(
            image_execution.error_code,
            "IMAGE_CANDIDATE_PROCESSING_FAILED",
        )

        self.assertEqual(candidate_failure.status, "FAILED")
        self.assertEqual(
            candidate_failure.subject_id,
            "321",
        )
        self.assertEqual(
            candidate_failure.error_code,
            "IMAGE_EVIDENCE_PACKAGE_MISSING",
        )

    @patch.object(
        Orchestrator,
        "_build_image_query",
        return_value="İstanbul destinasyonu",
    )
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
    def test_copyright_agent_failure_requires_human_review(
        self,
        mock_quality,
        mock_content,
        mock_research,
        mock_query,
    ):
        mock_research.side_effect = self.research_side_effect
        mock_content.side_effect = self.content_side_effect

        candidate_result = self.build_image_candidate(
            evidence_package=object(),
        )

        completed_result = self.build_image_result(
            [candidate_result],
        )
        self.orchestrator.image_agent.process_search_run = Mock(
            side_effect=lambda search_run, **kwargs: (
                self.bind_image_result_to_search_run(
                    completed_result,
                    search_run,
                )
            )
        )

        self.orchestrator.copyright_agent.process_image_agent_result = (
            Mock(
                side_effect=RuntimeError(
                    "Copyright değerlendirme hatası"
                )
            )
        )

        result = self.orchestrator.run(
            self.build_request(include_images=True)
        )

        copyright_failures = [
            item
            for item in result.agent_results
            if (
                item.agent_name == "copyright_agent"
                and item.status == "FAILED"
            )
        ]

        self.assertEqual(len(copyright_failures), 2)
        self.assertEqual(mock_quality.call_count, 2)

        self.assertEqual(
            result.state.status,
            "WAITING_FOR_REVIEW",
        )
        self.assertIsNotNone(result.human_review)
        self.assertFalse(result.publication_allowed)

    @patch.object(
        Orchestrator,
        "_run_research",
    )
    @patch.object(
        Orchestrator,
        "_run_quality",
        return_value=SimpleNamespace(decision="PASS"),
    )
    def test_content_failure_for_one_item_does_not_stop_other_items(
        self,
        mock_quality,
        mock_research,
    ):
        mock_research.side_effect = self.research_side_effect

        def generate_content(
            *,
            discovery_run,
            catalog_item,
            llm_client,
        ):
            if catalog_item.pk == self.item_one.pk:
                raise RuntimeError(
                    "Galata Kulesi içerik üretim hatası"
                )

            draft = self.create_draft(catalog_item)

            return SimpleNamespace(
                catalog_item_id=catalog_item.pk,
                draft_id=draft.pk,
                used_source_ids=[],
                skipped_source_count=0,
                message="Test içeriği oluşturuldu.",
            )

        self.orchestrator.content_agent.generate_content = Mock(
            side_effect=generate_content
        )

        result = self.orchestrator.run(
            self.build_request()
        )

        self.orchestrator.content_agent.generate_content.assert_any_call(
            discovery_run=self.discovery_run,
            catalog_item=self.item_one,
            llm_client=None,
        )

        self.orchestrator.content_agent.generate_content.assert_any_call(
            discovery_run=self.discovery_run,
            catalog_item=self.item_two,
            llm_client=None,
        )

        self.assertEqual(
            ContentDraft.objects.filter(
                discovery_run=self.discovery_run
            ).count(),
            1,
        )

        self.assertTrue(
            ContentDraft.objects.filter(
                discovery_run=self.discovery_run,
                catalog_item=self.item_two,
            ).exists()
        )

        self.assertEqual(mock_quality.call_count, 1)

        content_failures = [
            item
            for item in result.agent_results
            if (
                item.agent_name == "content_agent"
                and item.status == "FAILED"
            )
        ]

        self.assertEqual(len(content_failures), 1)
        self.assertEqual(
            content_failures[0].subject_id,
            str(self.item_one.pk),
        )

        self.assertEqual(
            result.state.status,
            "WAITING_FOR_REVIEW",
        )
        self.assertIsNotNone(result.human_review)
        self.assertFalse(result.publication_allowed)


    def test_malformed_image_agent_result_is_recorded_as_failure(self):
        self.orchestrator.image_agent.process_search_run = Mock(
            return_value=None
        )
        copyright_mock = Mock()
        self.orchestrator.copyright_agent.process_image_agent_result = (
            copyright_mock
        )

        agent_results = []

        self.orchestrator._run_images_and_copyright(
            discovery_run=self.discovery_run,
            catalog_item=self.item_one,
            workflow_id="malformed-image-workflow",
            iteration=0,
            agent_results=agent_results,
        )

        copyright_mock.assert_not_called()
        image_failure = next(
            item
            for item in agent_results
            if item.agent_name == "image_agent"
        )
        self.assertEqual(image_failure.status, "FAILED")
        self.assertEqual(
            image_failure.error_code,
            "IMAGE_AGENT_FAILED",
        )
        self.assertIn("boş sonuç", image_failure.error_message)


    def test_image_agent_result_for_another_search_run_is_rejected(self):
        self.orchestrator.image_agent.process_search_run = Mock(
            side_effect=lambda search_run, **kwargs: SimpleNamespace(
                search_run_id=search_run.pk + 1,
                status="completed",
                results_count=0,
                created=0,
                updated=0,
                candidate_results=(),
            )
        )
        copyright_mock = Mock()
        self.orchestrator.copyright_agent.process_image_agent_result = (
            copyright_mock
        )

        agent_results = []
        self.orchestrator._run_images_and_copyright(
            discovery_run=self.discovery_run,
            catalog_item=self.item_one,
            workflow_id="wrong-image-search-run",
            iteration=0,
            agent_results=agent_results,
        )

        copyright_mock.assert_not_called()
        failure = next(
            item for item in agent_results
            if item.agent_name == "image_agent"
        )
        self.assertEqual(failure.status, "FAILED")
        self.assertEqual(failure.error_code, "IMAGE_AGENT_FAILED")
        self.assertIn("ImageSearchRun", failure.error_message)

    def test_content_agent_empty_result_is_recorded_as_failure(self):
        self.orchestrator.content_agent.generate_content = Mock(
            return_value=None
        )
        agent_results = []

        result = self.orchestrator._run_content(
            discovery_run=self.discovery_run,
            catalog_item=self.item_one,
            workflow_id="empty-content-result",
            iteration=0,
            agent_results=agent_results,
        )

        self.assertIsNone(result)
        self.assertEqual(len(agent_results), 1)
        self.assertEqual(agent_results[0].status, "FAILED")
        self.assertEqual(
            agent_results[0].error_code,
            "CONTENT_AGENT_FAILED",
        )
        self.assertIn("boş sonuç", agent_results[0].error_message)

    def test_content_agent_result_with_invalid_source_ids_is_rejected(self):
        self.orchestrator.content_agent.generate_content = Mock(
            return_value=SimpleNamespace(
                catalog_item_id=self.item_one.pk,
                draft_id=1,
                used_source_ids=[True, 2],
                skipped_source_count=0,
                message="Invalid source IDs",
            )
        )
        agent_results = []

        result = self.orchestrator._run_content(
            discovery_run=self.discovery_run,
            catalog_item=self.item_one,
            workflow_id="invalid-content-source-ids",
            iteration=0,
            agent_results=agent_results,
        )

        self.assertIsNone(result)
        self.assertEqual(agent_results[0].status, "FAILED")
        self.assertEqual(
            agent_results[0].error_code,
            "CONTENT_AGENT_FAILED",
        )
        self.assertIn("used_source_ids", agent_results[0].error_message)

    def test_content_agent_result_with_invalid_draft_id_is_rejected(self):
        self.orchestrator.content_agent.generate_content = Mock(
            return_value=SimpleNamespace(
                catalog_item_id=self.item_one.pk,
                draft_id="not-an-id",
                used_source_ids=[],
                skipped_source_count=0,
                message="Invalid test result",
            )
        )
        agent_results = []

        result = self.orchestrator._run_content(
            discovery_run=self.discovery_run,
            catalog_item=self.item_one,
            workflow_id="invalid-content-draft-id",
            iteration=0,
            agent_results=agent_results,
        )

        self.assertIsNone(result)
        self.assertEqual(agent_results[0].status, "FAILED")
        self.assertEqual(
            agent_results[0].error_code,
            "CONTENT_AGENT_FAILED",
        )
        self.assertIn("draft_id", agent_results[0].error_message)

    def test_content_agent_result_for_another_catalog_item_is_rejected(self):
        self.orchestrator.content_agent.generate_content = Mock(
            return_value=SimpleNamespace(
                catalog_item_id=self.item_two.pk,
                draft_id=1,
                used_source_ids=[],
                skipped_source_count=0,
                message="Wrong item",
            )
        )
        agent_results = []

        result = self.orchestrator._run_content(
            discovery_run=self.discovery_run,
            catalog_item=self.item_one,
            workflow_id="wrong-content-item",
            iteration=0,
            agent_results=agent_results,
        )

        self.assertIsNone(result)
        self.assertEqual(agent_results[0].status, "FAILED")
        self.assertEqual(
            agent_results[0].error_code,
            "CONTENT_AGENT_FAILED",
        )
        self.assertIn("farklı veya geçersiz bir CatalogItem", agent_results[0].error_message)
