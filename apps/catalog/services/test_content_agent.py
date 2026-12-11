
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from apps.catalog.models import CatalogItem, ContentDraft, DiscoveryRun
from apps.catalog.services.content_agent import (
    ContentAgent,
    ContentAgentError,
    generate_content_with_agent,
)
from apps.catalog.services.content_generator import ContentGenerationError


class ContentAgentTests(SimpleTestCase):

    def setUp(self):
        self.discovery_run = DiscoveryRun(
            pk=1,
            name="Galata Kulesi",
            item_type=DiscoveryRun.ItemType.DESTINATION,
        )

        self.catalog_item = CatalogItem(
            pk=10,
            name="Galata Kulesi",
            item_type=CatalogItem.ItemType.DESTINATION,
        )

        self.draft = ContentDraft(
            pk=100,
            discovery_run=self.discovery_run,
            catalog_item=self.catalog_item,
            status=ContentDraft.Status.PENDING_REVIEW,
        )

        self.generation_result = SimpleNamespace(
            draft=self.draft,
            used_source_ids=[1, 2],
            skipped_source_count=1,
            message="Taslak oluşturuldu.",
        )

        evidence_patcher = patch(
            "apps.catalog.services.content_agent."
            "ensure_approved_candidate_review_evidence"
        )
        self.mock_ensure_evidence = evidence_patcher.start()
        self.addCleanup(evidence_patcher.stop)

    @patch(
        "apps.catalog.services.content_agent.generate_content_draft"
    )
    def test_generate_content_delegates_to_existing_service(self, mock_generate):
        mock_generate.return_value = self.generation_result

        result = ContentAgent().generate_content(
            self.discovery_run,
            self.catalog_item,
        )

        self.mock_ensure_evidence.assert_called_once_with(
            discovery_run=self.discovery_run,
        )
        mock_generate.assert_called_once_with(
            discovery_run=self.discovery_run,
            catalog_item=self.catalog_item,
            llm_client=None,
        )

        self.assertEqual(result.catalog_item_id, 10)
        self.assertEqual(result.draft_id, 100)
        self.assertEqual(result.used_source_ids, [1, 2])
        self.assertEqual(result.skipped_source_count, 1)

    @patch(
        "apps.catalog.services.content_agent.generate_content_draft"
    )
    def test_approved_review_evidence_is_prepared_before_generation(
        self,
        mock_generate,
    ):
        mock_generate.return_value = self.generation_result
        call_order = []

        self.mock_ensure_evidence.side_effect = (
            lambda **kwargs: call_order.append("evidence")
        )
        mock_generate.side_effect = (
            lambda **kwargs: (
                call_order.append("generation")
                or self.generation_result
            )
        )

        ContentAgent().generate_content(
            self.discovery_run,
            self.catalog_item,
        )

        self.assertEqual(
            call_order,
            ["evidence", "generation"],
        )

    @patch(
        "apps.catalog.services.content_agent.generate_content_draft"
    )
    def test_llm_client_is_forwarded(self, mock_generate):
        mock_generate.return_value = self.generation_result
        client = object()

        ContentAgent().generate_content(
            self.discovery_run,
            self.catalog_item,
            llm_client=client,
        )

        mock_generate.assert_called_once_with(
            discovery_run=self.discovery_run,
            catalog_item=self.catalog_item,
            llm_client=client,
        )

    @patch(
        "apps.catalog.services.content_agent.generate_content_draft"
    )
    def test_quality_feedback_is_forwarded(self, mock_generate):
        mock_generate.return_value = self.generation_result
        feedback = [{
            "instruction": "Kaynak alıntısını düzelt.",
            "reason": "Alıntı kaynak metninde bulunamadı.",
            "related_finding_codes": ["CONTENT_CITATION_INTEGRITY_STORY"],
            "priority": "HIGH",
        }]

        ContentAgent().generate_content(
            self.discovery_run,
            self.catalog_item,
            feedback=feedback,
        )

        mock_generate.assert_called_once_with(
            discovery_run=self.discovery_run,
            catalog_item=self.catalog_item,
            llm_client=None,
            feedback=feedback,
        )

    def test_invalid_discovery_run_is_rejected(self):
        with self.assertRaises(ContentAgentError):
            ContentAgent().generate_content(
                object(),
                self.catalog_item,
            )

    def test_unsaved_discovery_run_is_rejected(self):
        run = DiscoveryRun(
            name="Galata Kulesi",
            item_type=DiscoveryRun.ItemType.DESTINATION,
        )

        with self.assertRaises(ContentAgentError):
            ContentAgent().generate_content(
                run,
                self.catalog_item,
            )

    def test_invalid_catalog_item_is_rejected(self):
        with self.assertRaises(ContentAgentError):
            ContentAgent().generate_content(
                self.discovery_run,
                object(),
            )

    def test_unsaved_catalog_item_is_rejected(self):
        item = CatalogItem(
            name="Galata Kulesi",
            item_type=CatalogItem.ItemType.DESTINATION,
        )

        with self.assertRaises(ContentAgentError):
            ContentAgent().generate_content(
                self.discovery_run,
                item,
            )

    def test_unsupported_item_type_is_rejected(self):
        item = CatalogItem(
            pk=10,
            name="Galata Kulesi",
            item_type=CatalogItem.ItemType.FOOD,
        )

        with self.assertRaises(ContentAgentError):
            ContentAgent().generate_content(
                self.discovery_run,
                item,
            )

    @patch(
        "apps.catalog.services.content_agent.generate_content_draft"
    )
    def test_generation_error_is_wrapped(self, mock_generate):
        mock_generate.side_effect = ContentGenerationError("Yetersiz kaynak")

        with self.assertRaises(ContentAgentError):
            ContentAgent().generate_content(
                self.discovery_run,
                self.catalog_item,
            )

    @patch(
        "apps.catalog.services.content_agent.generate_content_draft"
    )
    def test_unexpected_error_is_wrapped(self, mock_generate):
        mock_generate.side_effect = RuntimeError("Unexpected")

        with self.assertRaises(ContentAgentError):
            ContentAgent().generate_content(
                self.discovery_run,
                self.catalog_item,
            )

    @patch(
        "apps.catalog.services.content_agent.generate_content_draft"
    )
    def test_draft_must_be_saved(self, mock_generate):
        self.generation_result.draft = ContentDraft(
            discovery_run=self.discovery_run,
            catalog_item=self.catalog_item,
        )
        mock_generate.return_value = self.generation_result

        with self.assertRaises(ContentAgentError):
            ContentAgent().generate_content(
                self.discovery_run,
                self.catalog_item,
            )

    @patch(
        "apps.catalog.services.content_agent.generate_content_draft"
    )
    def test_draft_must_be_pending_review(self, mock_generate):
        self.draft.status = ContentDraft.Status.DRAFT
        mock_generate.return_value = self.generation_result

        with self.assertRaises(ContentAgentError):
            ContentAgent().generate_content(
                self.discovery_run,
                self.catalog_item,
            )

    @patch(
        "apps.catalog.services.content_agent.generate_content_draft"
    )
    def test_draft_must_belong_to_requested_item(self, mock_generate):
        self.draft.catalog_item_id = 999
        mock_generate.return_value = self.generation_result

        with self.assertRaises(ContentAgentError):
            ContentAgent().generate_content(
                self.discovery_run,
                self.catalog_item,
            )

    @patch(
        "apps.catalog.services.content_agent.generate_content_draft"
    )
    def test_draft_must_belong_to_requested_discovery_run(self, mock_generate):
        self.draft.discovery_run_id = 999
        mock_generate.return_value = self.generation_result

        with self.assertRaises(ContentAgentError):
            ContentAgent().generate_content(
                self.discovery_run,
                self.catalog_item,
            )

    @patch(
        "apps.catalog.services.content_agent.generate_content_draft"
    )
    def test_convenience_function_uses_content_agent(self, mock_generate):
        mock_generate.return_value = self.generation_result

        result = generate_content_with_agent(
            self.discovery_run,
            self.catalog_item,
        )

        self.assertEqual(result.draft_id, 100)
        mock_generate.assert_called_once()
