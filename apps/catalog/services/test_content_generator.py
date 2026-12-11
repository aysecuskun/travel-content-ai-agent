
import json
from decimal import Decimal
from unittest.mock import Mock

from django.test import TestCase
from django.utils import timezone

from apps.catalog.models import (
    CatalogItem,
    ContentDraft,
    DiscoveryEvidence,
    DiscoveryRun,
    DiscoverySourceResult,
)
from apps.catalog.services.content_generator import (
    ContentGenerationError,
    _get_eligible_sources,
    generate_content_draft,
)


class FakeLLMClient:
    model = "test-model"

    def __init__(self, response):
        self.response = response
        self.calls = []

    def generate_json(self, system_prompt, user_prompt):
        self.calls.append(
            {
                "system_prompt": system_prompt,
                "user_prompt": user_prompt,
            }
        )
        return self.response


class ContentGeneratorTests(TestCase):

    def setUp(self):
        self.discovery_run = self.create_discovery_run()
        self.catalog_item = self.create_catalog_item(
            name="Galata Kulesi",
        )

        self.source_1 = self.create_source(
            self.discovery_run,
            title="Galata Kulesi resmî tarihçe",
            content=(
                "Galata Kulesi İstanbul'un Beyoğlu ilçesinde "
                "bulunan tarihî bir yapıdır. Kule uzun yıllardır "
                "şehrin önemli simgelerinden biri olarak bilinmektedir."
            ),
        )
        self.source_2 = self.create_source(
            self.discovery_run,
            title="Galata Kulesi kültürel bilgiler",
            content=(
                "Galata Kulesi İstanbul'un tarihî ve kültürel "
                "mirası açısından önemli bir yapıdır. Mimari "
                "özellikleri ziyaretçilerin ilgisini çekmektedir."
            ),
        )

        self.create_evidence(
            self.discovery_run,
            self.catalog_item,
            self.source_1,
        )
        self.create_evidence(
            self.discovery_run,
            self.catalog_item,
            self.source_2,
        )

    def create_discovery_run(self, **overrides):
        data = {
            "name": "İstanbul destinasyon keşfi",
            "item_type": DiscoveryRun.ItemType.DESTINATION,
            "country": "Türkiye",
            "city": "İstanbul",
        }
        data.update(overrides)
        return DiscoveryRun.objects.create(**data)

    def create_catalog_item(self, **overrides):
        data = {
            "name": "Test destinasyonu",
            "item_type": CatalogItem.ItemType.DESTINATION,
            "country": "Türkiye",
            "city": "İstanbul",
            "district": "Beyoğlu",
            "status": CatalogItem.Status.DISCOVERED,
            "duplicate_status": CatalogItem.DuplicateStatus.NO_MATCH,
        }
        data.update(overrides)
        return CatalogItem.objects.create(**data)

    def create_source(
        self,
        discovery_run,
        title="Test kaynak başlığı",
        content="Bu kaynak test amacıyla hazırlanmış yeterli uzunlukta bir içeriktir.",
        **overrides,
    ):
        data = {
            "discovery_run": discovery_run,
            "provider": "tavily",
            "search_query": "Galata Kulesi",
            "source_url": (
                f"https://example.com/"
                f"{DiscoverySourceResult.objects.count() + 1}"
            ),
            "source_title": title,
            "content": content,
            "source_type": DiscoverySourceResult.SourceType.GOVERNMENT,
            "relevance_score": Decimal("0.950"),
            "reliability_score": Decimal("0.950"),
            "status": DiscoverySourceResult.Status.PROCESSED,
            "collected_at": timezone.now(),
        }
        data.update(overrides)
        return DiscoverySourceResult.objects.create(**data)

    def create_evidence(self, discovery_run, catalog_item, source):
        return DiscoveryEvidence.objects.create(
            discovery_run=discovery_run,
            catalog_item=catalog_item,
            source_result=source,
            source_type="government",
            source_name="Resmî kaynak",
            source_url=source.source_url,
            source_title=source.source_title,
            evidence_type="tourism_value",
            supports_criterion="content_value",
            evidence_text=source.content,
            observed_data={"criterion_score": 90},
            reliability_score=Decimal("0.95"),
            evidence_confidence=Decimal("0.90"),
            collected_at=timezone.now(),
        )

    def create_valid_response(self, source_1, source_2):
        insufficient_evidence = (
            "Mevcut güvenilir kaynaklarda bu konuyla ilgili "
            "yeterli doğrulanmış bilgi bulunmamaktadır."
        )

        response = {
            "story": {
                "text": (
                    "Galata Kulesi İstanbul'un tarihî geçmişinde "
                    "önemli bir yere sahip olan mimari yapılardan biridir."
                ),
                "citations": [
                    {
                        "source_result_id": source_1.pk,
                        "quote": (
                            "Galata Kulesi İstanbul'un Beyoğlu ilçesinde "
                            "bulunan tarihî bir yapıdır."
                        ),
                    }
                ],
            },
            "why_visit": {
                "text": (
                    "Galata Kulesi tarihî ve kültürel mirasıyla "
                    "İstanbul'un dikkat çeken yapılarından biridir."
                ),
                "citations": [
                    {
                        "source_result_id": source_2.pk,
                        "quote": (
                            "Galata Kulesi İstanbul'un tarihî ve kültürel "
                            "mirası açısından önemli bir yapıdır."
                            if source_2.pk != source_1.pk
                            else (
                                "Kule uzun yıllardır şehrin önemli "
                                "simgelerinden biri olarak bilinmektedir."
                            )
                        ),
                    }
                ],
            },
            "visitor_tips": {
                "text": insufficient_evidence,
                "citations": [],
            },
        }

        return json.dumps(response, ensure_ascii=False)

    def create_llm_client(self, source_1=None, source_2=None):
        response = self.create_valid_response(
            source_1 or self.source_1,
            source_2 or self.source_2,
        )
        return FakeLLMClient(response)

    def test_eligible_sources_are_limited_to_catalog_item_evidence(self):
        another_item = self.create_catalog_item(
            name="Başka destinasyon",
        )

        foreign_source_1 = self.create_source(
            self.discovery_run,
            title="Başka destinasyon kaynak 1",
        )
        foreign_source_2 = self.create_source(
            self.discovery_run,
            title="Başka destinasyon kaynak 2",
        )

        self.create_evidence(
            self.discovery_run,
            another_item,
            foreign_source_1,
        )
        self.create_evidence(
            self.discovery_run,
            another_item,
            foreign_source_2,
        )

        selected, skipped_count = _get_eligible_sources(
            self.discovery_run,
            catalog_item=self.catalog_item,
        )

        selected_ids = {
            source.pk
            for source, content in selected
        }

        self.assertEqual(
            selected_ids,
            {self.source_1.pk, self.source_2.pk},
        )
        self.assertEqual(len(selected), 2)
        self.assertEqual(skipped_count, 0)

    def test_successful_generation_saves_draft_for_catalog_item(self):
        llm_client = self.create_llm_client()

        result = generate_content_draft(
            discovery_run=self.discovery_run,
            catalog_item=self.catalog_item,
            llm_client=llm_client,
        )

        self.assertIsInstance(result.draft, ContentDraft)
        self.assertEqual(
            result.draft.catalog_item,
            self.catalog_item,
        )
        self.assertEqual(
            result.draft.discovery_run,
            self.discovery_run,
        )
        self.assertEqual(
            result.draft.status,
            "pending_review",
        )
        self.assertEqual(result.draft.version, 1)
        self.assertEqual(
            set(result.used_source_ids),
            {self.source_1.pk, self.source_2.pk},
        )
        self.assertEqual(len(llm_client.calls), 1)

    def test_quality_feedback_is_included_in_generation_prompt(self):
        llm_client = self.create_llm_client()
        feedback = [{
            "instruction": "Kaynak alıntısını doğrula ve düzelt.",
            "reason": "Alıntı kaynak metninde bulunamadı.",
            "related_finding_codes": ["CONTENT_CITATION_INTEGRITY_STORY"],
            "priority": "HIGH",
        }]

        generate_content_draft(
            discovery_run=self.discovery_run,
            catalog_item=self.catalog_item,
            llm_client=llm_client,
            feedback=feedback,
        )

        user_prompt = llm_client.calls[0]["user_prompt"]
        self.assertIn("quality_feedback", user_prompt)
        self.assertIn("Kaynak alıntısını doğrula ve düzelt.", user_prompt)
        self.assertIn("CONTENT_CITATION_INTEGRITY_STORY", user_prompt)

    def test_other_catalog_item_sources_are_not_sent_to_llm(self):
        another_item = self.create_catalog_item(
            name="Başka destinasyon",
        )

        foreign_source_1 = self.create_source(
            self.discovery_run,
            title="FOREIGN SOURCE ONE",
        )
        foreign_source_2 = self.create_source(
            self.discovery_run,
            title="FOREIGN SOURCE TWO",
        )

        self.create_evidence(
            self.discovery_run,
            another_item,
            foreign_source_1,
        )
        self.create_evidence(
            self.discovery_run,
            another_item,
            foreign_source_2,
        )

        llm_client = self.create_llm_client()

        generate_content_draft(
            discovery_run=self.discovery_run,
            catalog_item=self.catalog_item,
            llm_client=llm_client,
            sources=[
                self.source_1,
                self.source_2,
                foreign_source_1,
                foreign_source_2,
            ],
        )

        user_prompt = llm_client.calls[0]["user_prompt"]

        self.assertIn(self.source_1.source_title, user_prompt)
        self.assertIn(self.source_2.source_title, user_prompt)
        self.assertNotIn(foreign_source_1.source_title, user_prompt)
        self.assertNotIn(foreign_source_2.source_title, user_prompt)

    def test_sources_from_another_discovery_run_are_not_used(self):
        another_run = self.create_discovery_run(
            name="Ankara keşfi",
            city="Ankara",
        )

        another_item = self.create_catalog_item(
            name="Ankara destinasyonu",
            city="Ankara",
        )

        self.create_evidence(
            another_run,
            another_item,
            self.create_source(another_run),
        )

        llm_client = Mock()

        with self.assertRaises(ContentGenerationError):
            generate_content_draft(
                discovery_run=self.discovery_run,
                catalog_item=another_item,
                llm_client=llm_client,
            )

        llm_client.generate_json.assert_not_called()
        self.assertEqual(ContentDraft.objects.count(), 0)

    def test_catalog_item_without_evidence_is_rejected_before_llm_call(self):
        unlinked_item = self.create_catalog_item(
            name="Kanıtsız destinasyon",
        )

        llm_client = Mock()

        with self.assertRaises(ContentGenerationError):
            generate_content_draft(
                discovery_run=self.discovery_run,
                catalog_item=unlinked_item,
                llm_client=llm_client,
            )

        llm_client.generate_json.assert_not_called()
        self.assertEqual(ContentDraft.objects.count(), 0)

    def test_single_reliable_linked_source_is_sufficient_for_generation(self):
        DiscoveryEvidence.objects.filter(
            discovery_run=self.discovery_run,
            catalog_item=self.catalog_item,
        ).exclude(
            source_result=self.source_1,
        ).delete()

        llm_client = FakeLLMClient(
            self.create_valid_response(
                self.source_1,
                self.source_1,
            )
        )

        result = generate_content_draft(
            discovery_run=self.discovery_run,
            catalog_item=self.catalog_item,
            llm_client=llm_client,
        )

        self.assertIsInstance(result.draft, ContentDraft)
        self.assertEqual(
            result.draft.status,
            ContentDraft.Status.PENDING_REVIEW,
        )
        self.assertEqual(
            result.used_source_ids,
            [self.source_1.pk],
        )
        self.assertEqual(len(llm_client.calls), 1)

        user_prompt = llm_client.calls[0]["user_prompt"]
        self.assertIn(self.source_1.source_title, user_prompt)
        self.assertNotIn(self.source_2.source_title, user_prompt)

    def test_unsaved_catalog_item_is_rejected(self):
        unsaved_item = CatalogItem(
            name="Kaydedilmemiş destinasyon",
            item_type=CatalogItem.ItemType.DESTINATION,
            country="Türkiye",
            city="İstanbul",
        )

        llm_client = Mock()

        with self.assertRaises(ContentGenerationError):
            generate_content_draft(
                discovery_run=self.discovery_run,
                catalog_item=unsaved_item,
                llm_client=llm_client,
            )

        llm_client.generate_json.assert_not_called()

    def test_invalid_catalog_item_type_is_rejected(self):
        llm_client = Mock()

        with self.assertRaises(ContentGenerationError):
            generate_content_draft(
                discovery_run=self.discovery_run,
                catalog_item="not-a-catalog-item",
                llm_client=llm_client,
            )

        llm_client.generate_json.assert_not_called()

    def test_catalog_item_name_is_used_in_model_prompt(self):
        llm_client = self.create_llm_client()

        generate_content_draft(
            discovery_run=self.discovery_run,
            catalog_item=self.catalog_item,
            llm_client=llm_client,
        )

        user_prompt = llm_client.calls[0]["user_prompt"]

        self.assertIn("Galata Kulesi", user_prompt)
        self.assertNotIn(
            '"destination": "İstanbul destinasyon keşfi"',
            user_prompt,
        )

    def test_draft_is_never_automatically_published(self):
        llm_client = self.create_llm_client()

        result = generate_content_draft(
            discovery_run=self.discovery_run,
            catalog_item=self.catalog_item,
            llm_client=llm_client,
        )

        result.draft.refresh_from_db()

        self.assertEqual(
            result.draft.status,
            ContentDraft.Status.PENDING_REVIEW,
        )

    def test_uncited_section_is_replaced_with_explicit_abstention(self):
        llm_client = self.create_llm_client()
        response = json.loads(llm_client.response)

        response["why_visit"] = {
            "text": (
                "Galata Kulesi hakkında doğrulanmamış bir iddia "
                "ve kaynakla desteklenmeyen bir anlatım."
            ),
            "citations": [],
        }

        llm_client.response = json.dumps(response, ensure_ascii=False)

        result = generate_content_draft(
            discovery_run=self.discovery_run,
            catalog_item=self.catalog_item,
            llm_client=llm_client,
        )

        self.assertEqual(
            result.draft.why_visit,
            (
                "Mevcut güvenilir kaynaklarda bu bölümde aktarılabilecek "
                "yeterli doğrulanmış bilgi bulunmamaktadır."
            ),
        )

        self.assertEqual(
            result.draft.source_references["why_visit"],
            [],
        )

        self.assertEqual(result.draft.legends, "")
