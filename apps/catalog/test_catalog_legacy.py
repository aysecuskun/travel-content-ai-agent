
import json
from decimal import Decimal
from unittest.mock import Mock

from django.test import TestCase, SimpleTestCase
from django.utils import timezone
from pydantic import ValidationError

from apps.catalog.models import (
    CatalogItem,
    ContentDraft,
    DiscoveryRun,
    DiscoverySourceResult,
    DiscoveryEvidence,
    DiscoveryCandidateReview,
)
from apps.catalog.services.candidate_validator import DiscoveryCandidate
from apps.catalog.services.candidate_persister import persist_candidate
from apps.catalog.services.duplicate_matcher import (
    find_duplicate_match,
    normalize_name,
)
from apps.catalog.services.discovery_runner import (
    process_discovery_candidates,
)
from apps.catalog.services.content_generator import (
    ContentGenerationError,
    generate_content_draft,
)


class DiscoveryCandidateTests(SimpleTestCase):

    def test_valid_candidate(self):
        candidate = DiscoveryCandidate(
            name="Galata Kulesi",
            alternative_names=["Galata Tower", "Galata Tower"],
            item_type="destination",
            country="Türkiye",
            city="İstanbul",
            district="Beyoğlu",
            latitude=Decimal("41.025600"),
            longitude=Decimal("28.974100"),
            discovery_summary=(
                "İstanbul'un tarihî simgelerinden biri "
                "olan önemli bir turistik yapıdır."
            ),
        )

        self.assertEqual(candidate.name, "Galata Kulesi")
        self.assertEqual(candidate.item_type, "destination")
        self.assertEqual(
            candidate.alternative_names,
            ["Galata Tower"],
        )

    def test_missing_coordinate_pair(self):
        with self.assertRaises(ValidationError):
            DiscoveryCandidate(
                name="Galata Kulesi",
                item_type="destination",
                country="Türkiye",
                city="İstanbul",
                discovery_summary="İstanbul'da bulunan tarihî bir yapıdır.",
                latitude=Decimal("41.025600"),
            )

    def test_invalid_item_type(self):
        with self.assertRaises(ValidationError):
            DiscoveryCandidate(
                name="Galata Kulesi",
                item_type="hotel",
                country="Türkiye",
                city="İstanbul",
                discovery_summary="İstanbul'da bulunan tarihî bir yapıdır.",
            )


class DuplicateMatcherNormalizationTests(SimpleTestCase):

    def test_turkish_character_normalization(self):
        self.assertEqual(
            normalize_name("İstanbul Şehir"),
            "istanbul sehir",
        )

    def test_case_and_whitespace_normalization(self):
        self.assertEqual(
            normalize_name("  GALATA   KULESİ  "),
            "galata kulesi",
        )

    def test_alternative_spelling_normalization(self):
        self.assertEqual(
            normalize_name("Galata-Tower"),
            "galata tower",
        )


class DuplicateMatcherTests(TestCase):

    def setUp(self):
        self.galata_tower = CatalogItem.objects.create(
            name="Galata Kulesi",
            alternative_names=["Galata Tower"],
            item_type="destination",
            country="Türkiye",
            city="İstanbul",
            district="Beyoğlu",
            latitude=Decimal("41.025600"),
            longitude=Decimal("28.974100"),
        )

    def create_candidate(self, **overrides):
        data = {
            "name": "Galata Kulesi",
            "alternative_names": [],
            "item_type": "destination",
            "country": "Türkiye",
            "city": "İstanbul",
            "district": "Beyoğlu",
            "latitude": Decimal("41.025600"),
            "longitude": Decimal("28.974100"),
            "discovery_summary": (
                "İstanbul'un önemli tarihî yapılarından biridir."
            ),
        }

        data.update(overrides)

        return DiscoveryCandidate(**data)

    def test_exact_name_and_near_coordinates(self):
        candidate = self.create_candidate()

        result = find_duplicate_match(candidate)

        self.assertEqual(
            result.status,
            CatalogItem.DuplicateStatus.CONFIRMED_MATCH,
        )
        self.assertEqual(result.matched_item, self.galata_tower)

    def test_alternative_name_match(self):
        candidate = self.create_candidate(
            name="Galata Tower",
        )

        result = find_duplicate_match(candidate)

        self.assertEqual(
            result.status,
            CatalogItem.DuplicateStatus.CONFIRMED_MATCH,
        )
        self.assertEqual(result.matched_item, self.galata_tower)

    def test_same_name_different_city(self):
        candidate = self.create_candidate(
            city="Ankara",
        )

        result = find_duplicate_match(candidate)

        self.assertEqual(
            result.status,
            CatalogItem.DuplicateStatus.NO_MATCH,
        )
        self.assertIsNone(result.matched_item)

    def test_same_name_without_coordinates(self):
        candidate = self.create_candidate(
            latitude=None,
            longitude=None,
        )

        result = find_duplicate_match(candidate)

        self.assertEqual(
            result.status,
            CatalogItem.DuplicateStatus.POSSIBLE_MATCH,
        )
        self.assertEqual(result.matched_item, self.galata_tower)

    def test_completely_different_name(self):
        candidate = self.create_candidate(
            name="Ayasofya",
            alternative_names=[],
        )

        result = find_duplicate_match(candidate)

        self.assertEqual(
            result.status,
            CatalogItem.DuplicateStatus.NO_MATCH,
        )
        self.assertIsNone(result.matched_item)


class CandidatePersisterTests(TestCase):

    def setUp(self):
        self.discovery_run = DiscoveryRun.objects.create(
            name="İstanbul Destinasyon Keşfi",
            item_type=DiscoveryRun.ItemType.DESTINATION,
            country="Türkiye",
            city="İstanbul",
        )

    def create_candidate(self, **overrides):
        data = {
            "name": "Galata Kulesi",
            "alternative_names": ["Galata Tower"],
            "item_type": "destination",
            "country": "Türkiye",
            "city": "İstanbul",
            "district": "Beyoğlu",
            "latitude": Decimal("41.025600"),
            "longitude": Decimal("28.974100"),
            "discovery_summary": (
                "İstanbul'un önemli tarihî yapılarından biridir."
            ),
        }

        data.update(overrides)

        return DiscoveryCandidate(**data)

    def create_evidence(self, **overrides):
        data = {
            "source_type": DiscoveryEvidence.SourceType.OFFICIAL,
            "source_name": "Resmî Turizm Kaynağı",
            "source_url": "https://example.com/galata",
            "source_title": "Galata Kulesi",
            "evidence_type": DiscoveryEvidence.EvidenceType.TOURISM_VALUE,
            "supports_criterion": (
                DiscoveryEvidence.SupportsCriterion.POPULARITY
            ),
            "evidence_text": "Galata Kulesi önemli bir turistik yapıdır.",
            "observed_data": {
                "visitor_interest": "high",
            },
            "reliability_score": Decimal("0.90"),
            "evidence_confidence": Decimal("0.95"),
        }

        data.update(overrides)

        return data

    def test_create_new_catalog_item(self):
        candidate = self.create_candidate()

        result = persist_candidate(
            self.discovery_run,
            candidate,
            [self.create_evidence()],
        )

        self.assertEqual(result.status, "created")
        self.assertIsNotNone(result.catalog_item)
        self.assertEqual(CatalogItem.objects.count(), 1)
        self.assertEqual(DiscoveryEvidence.objects.count(), 1)
        self.assertEqual(result.evidence_count, 1)

    def test_confirmed_match_reuses_existing_item(self):
        existing_item = CatalogItem.objects.create(
            name="Galata Kulesi",
            alternative_names=["Galata Tower"],
            item_type="destination",
            country="Türkiye",
            city="İstanbul",
            latitude=Decimal("41.025600"),
            longitude=Decimal("28.974100"),
        )

        candidate = self.create_candidate()

        result = persist_candidate(
            self.discovery_run,
            candidate,
            [self.create_evidence()],
        )

        self.assertEqual(result.status, "matched")
        self.assertEqual(result.catalog_item, existing_item)
        self.assertEqual(CatalogItem.objects.count(), 1)
        self.assertEqual(DiscoveryEvidence.objects.count(), 1)

    def test_possible_match_creates_review_without_new_item(self):
        existing_item = CatalogItem.objects.create(
            name="Galata Kulesi",
            item_type="destination",
            country="Türkiye",
            city="İstanbul",
        )

        candidate = self.create_candidate(
            latitude=None,
            longitude=None,
        )

        result = persist_candidate(
            self.discovery_run,
            candidate,
            [self.create_evidence()],
        )

        self.assertEqual(result.status, "review_required")
        self.assertIsNone(result.catalog_item)
        self.assertIsNotNone(result.review)

        self.assertEqual(CatalogItem.objects.count(), 1)
        self.assertEqual(DiscoveryCandidateReview.objects.count(), 1)
        self.assertEqual(DiscoveryEvidence.objects.count(), 0)

        self.assertEqual(
            result.review.matched_catalog_item,
            existing_item,
        )

        self.assertEqual(
            result.review.candidate_snapshot["name"],
            "Galata Kulesi",
        )

        self.assertEqual(
            len(result.review.candidate_snapshot["evidence"]),
            1,
        )

    def test_candidate_without_evidence_is_rejected(self):
        candidate = self.create_candidate()

        with self.assertRaises(ValueError):
            persist_candidate(
                self.discovery_run,
                candidate,
                [],
            )

        self.assertEqual(CatalogItem.objects.count(), 0)

    def test_invalid_evidence_rolls_back_transaction(self):
        candidate = self.create_candidate()

        invalid_evidence = self.create_evidence(
            source_name="",
        )

        with self.assertRaises(ValueError):
            persist_candidate(
                self.discovery_run,
                candidate,
                [invalid_evidence],
            )

        self.assertEqual(CatalogItem.objects.count(), 0)
        self.assertEqual(DiscoveryEvidence.objects.count(), 0)


class DiscoveryRunnerTests(TestCase):

    def setUp(self):
        self.discovery_run = DiscoveryRun.objects.create(
            name="İstanbul Destinasyon Toplu Keşfi",
            item_type=DiscoveryRun.ItemType.DESTINATION,
            country="Türkiye",
            city="İstanbul",
        )

    def create_candidate(self, name="Galata Kulesi", **overrides):
        data = {
            "name": name,
            "alternative_names": [],
            "item_type": "destination",
            "country": "Türkiye",
            "city": "İstanbul",
            "district": "Beyoğlu",
            "latitude": Decimal("41.025600"),
            "longitude": Decimal("28.974100"),
            "discovery_summary": (
                "İstanbul'un önemli tarihî yapılarından biridir."
            ),
        }

        data.update(overrides)

        return data

    def create_evidence(self):
        return {
            "source_type": DiscoveryEvidence.SourceType.OFFICIAL,
            "source_name": "Resmî Turizm Kaynağı",
            "source_url": "https://example.com/destination",
            "source_title": "Turistik Yer",
            "evidence_type": DiscoveryEvidence.EvidenceType.TOURISM_VALUE,
            "supports_criterion": (
                DiscoveryEvidence.SupportsCriterion.POPULARITY
            ),
            "evidence_text": "Kaynakta destinasyon hakkında bilgi bulunmaktadır.",
            "observed_data": {
                "visitor_interest": "high",
            },
            "reliability_score": Decimal("0.90"),
            "evidence_confidence": Decimal("0.95"),
        }

    def create_candidate_entry(self, name="Galata Kulesi", **overrides):
        candidate = self.create_candidate(
            name=name,
            **overrides,
        )

        return {
            "candidate": candidate,
            "evidences": [self.create_evidence()],
        }

    def test_process_multiple_candidates_successfully(self):
        candidates = [
            self.create_candidate_entry("Galata Kulesi"),
            self.create_candidate_entry(
                "Ayasofya",
                district="Fatih",
                latitude=Decimal("41.008600"),
                longitude=Decimal("28.980200"),
            ),
        ]

        result = process_discovery_candidates(
            self.discovery_run,
            candidates,
        )

        self.discovery_run.refresh_from_db()

        self.assertEqual(result.candidates_found, 2)
        self.assertEqual(result.candidates_created, 2)
        self.assertEqual(result.duplicates_found, 0)
        self.assertEqual(result.failed_candidates, 0)

        self.assertEqual(CatalogItem.objects.count(), 2)
        self.assertEqual(DiscoveryEvidence.objects.count(), 2)

        self.assertEqual(
            self.discovery_run.status,
            DiscoveryRun.Status.COMPLETED,
        )
        self.assertIsNotNone(self.discovery_run.completed_at)

    def test_confirmed_duplicate_is_counted(self):
        CatalogItem.objects.create(
            name="Galata Kulesi",
            item_type="destination",
            country="Türkiye",
            city="İstanbul",
            latitude=Decimal("41.025600"),
            longitude=Decimal("28.974100"),
        )

        candidates = [
            self.create_candidate_entry("Galata Kulesi"),
        ]

        result = process_discovery_candidates(
            self.discovery_run,
            candidates,
        )

        self.discovery_run.refresh_from_db()

        self.assertEqual(result.candidates_created, 0)
        self.assertEqual(result.duplicates_found, 1)
        self.assertEqual(result.failed_candidates, 0)

        self.assertEqual(CatalogItem.objects.count(), 1)
        self.assertEqual(DiscoveryEvidence.objects.count(), 1)
        self.assertEqual(self.discovery_run.duplicates_found, 1)

    def test_possible_duplicate_is_sent_for_review(self):
        CatalogItem.objects.create(
            name="Galata Kulesi",
            item_type="destination",
            country="Türkiye",
            city="İstanbul",
        )

        candidates = [
            self.create_candidate_entry(
                "Galata Kulesi",
                latitude=None,
                longitude=None,
            ),
        ]

        result = process_discovery_candidates(
            self.discovery_run,
            candidates,
        )

        self.discovery_run.refresh_from_db()

        self.assertEqual(result.duplicates_found, 1)
        self.assertEqual(result.failed_candidates, 0)
        self.assertEqual(len(result.reviews), 1)

        self.assertEqual(DiscoveryCandidateReview.objects.count(), 1)
        self.assertEqual(DiscoveryEvidence.objects.count(), 0)
        self.assertEqual(self.discovery_run.duplicates_found, 1)

    def test_failed_candidate_does_not_stop_other_candidates(self):
        invalid_candidate = self.create_candidate(
            name="Geçersiz Aday",
            item_type="hotel",
        )

        candidates = [
            {
                "candidate": invalid_candidate,
                "evidences": [self.create_evidence()],
            },
            self.create_candidate_entry("Ayasofya"),
        ]

        result = process_discovery_candidates(
            self.discovery_run,
            candidates,
        )

        self.discovery_run.refresh_from_db()

        self.assertEqual(result.candidates_found, 2)
        self.assertEqual(result.candidates_created, 1)
        self.assertEqual(result.failed_candidates, 1)

        self.assertEqual(len(result.errors), 1)
        self.assertEqual(CatalogItem.objects.count(), 1)
        self.assertEqual(DiscoveryEvidence.objects.count(), 1)

        self.assertEqual(
            self.discovery_run.status,
            DiscoveryRun.Status.COMPLETED,
        )
        self.assertEqual(self.discovery_run.failed_candidates, 1)

    def test_runner_updates_all_counters(self):
        CatalogItem.objects.create(
            name="Galata Kulesi",
            item_type="destination",
            country="Türkiye",
            city="İstanbul",
            latitude=Decimal("41.025600"),
            longitude=Decimal("28.974100"),
        )

        invalid_candidate = self.create_candidate(
            name="Geçersiz Aday",
            item_type="hotel",
        )

        candidates = [
            self.create_candidate_entry("Ayasofya"),
            self.create_candidate_entry("Galata Kulesi"),
            {
                "candidate": invalid_candidate,
                "evidences": [self.create_evidence()],
            },
        ]

        result = process_discovery_candidates(
            self.discovery_run,
            candidates,
        )

        self.discovery_run.refresh_from_db()

        self.assertEqual(result.candidates_found, 3)
        self.assertEqual(result.candidates_created, 1)
        self.assertEqual(result.duplicates_found, 1)
        self.assertEqual(result.failed_candidates, 1)

        self.assertEqual(self.discovery_run.candidates_found, 3)
        self.assertEqual(self.discovery_run.candidates_created, 1)
        self.assertEqual(self.discovery_run.duplicates_found, 1)
        self.assertEqual(self.discovery_run.failed_candidates, 1)

        self.assertEqual(
            self.discovery_run.status,
            DiscoveryRun.Status.COMPLETED,
        )
        self.assertTrue(self.discovery_run.summary)


class ContentGeneratorTests(TestCase):

    SOURCE_QUOTE_1 = (
        "Galata Kulesi, İstanbul'un tarihî siluetinin "
        "önemli yapılarından biridir."
    )

    SOURCE_QUOTE_2 = (
        "Kule, geçmişte farklı dönemlerde çeşitli "
        "amaçlarla kullanılmıştır."
    )

    def setUp(self):
        self.discovery_run = DiscoveryRun.objects.create(
            name="Galata Kulesi",
            item_type=DiscoveryRun.ItemType.DESTINATION,
            country="Türkiye",
            city="İstanbul",
            discovery_goal="Galata Kulesi hakkında güvenilir içerik üretimi",
        )

        self.source_1 = self.create_source(
            source_title="T.C. Kültür ve Turizm Bakanlığı",
            source_url="https://galatakulesi.gov.tr",
            content=(
                self.SOURCE_QUOTE_1
                + " Kule, tarihî kent dokusunun önemli parçalarındandır."
            ),
        )

        self.source_2 = self.create_source(
            source_title="Kültür Portalı",
            source_url="https://www.kulturportali.gov.tr/galata",
            content=(
                self.SOURCE_QUOTE_2
                + " Yapının tarihî geçmişi farklı dönemlere uzanmaktadır."
            ),
        )

        self.pinterest_source = self.create_source(
            source_title="Pinterest Galata Kulesi",
            source_url="https://www.pinterest.com/example",
            content="Galata Kulesi fotoğrafları ve gezi paylaşımları.",
            source_type="user_generated",
            reliability_score=Decimal("0.300"),
        )

        self.yelp_source = self.create_source(
            source_title="Yelp Richmond İstanbul",
            source_url="https://www.yelp.com/example",
            content="Otel ve işletme bilgileri.",
            source_type="commercial",
            reliability_score=Decimal("0.550"),
        )

    def create_source(
        self,
        source_title,
        source_url,
        content,
        source_type="government",
        relevance_score=Decimal("1.000"),
        reliability_score=Decimal("0.950"),
        status="processed",
    ):
        return DiscoverySourceResult.objects.create(
            discovery_run=self.discovery_run,
            provider="tavily",
            search_query="Galata Kulesi",
            source_url=source_url,
            source_title=source_title,
            content=content,
            provider_score=Decimal("0.900"),
            source_type=source_type,
            relevance_score=relevance_score,
            reliability_score=reliability_score,
            status=status,
            collected_at=timezone.now(),
        )

    def create_valid_response(self):
        sections = {}

        for field in (
            "story",
            "why_visit",
            "visitor_tips",
        ):
            sections[field] = {
                "text": (
                    "Galata Kulesi hakkında kaynaklarla desteklenen "
                    "bilgilendirici bir içerik bölümüdür. "
                    "Bu metin test amacıyla hazırlanmıştır."
                ),
                "citations": [
                    {
                        "source_result_id": self.source_1.pk,
                        "quote": self.SOURCE_QUOTE_1,
                    },
                    {
                        "source_result_id": self.source_2.pk,
                        "quote": self.SOURCE_QUOTE_2,
                    },
                ],
            }

        return json.dumps(sections, ensure_ascii=False)

    def create_llm_client(self, response=None):
        client = Mock()
        client.model = "test-model"
        client.generate_json.return_value = (
            response if response is not None else self.create_valid_response()
        )
        return client

    def test_generates_content_draft_successfully(self):
        llm_client = self.create_llm_client()

        result = generate_content_draft(
            self.discovery_run,
            llm_client=llm_client,
        )

        self.assertIsNotNone(result.draft)
        self.assertEqual(ContentDraft.objects.count(), 1)

        self.assertEqual(result.draft.version, 1)
        self.assertEqual(result.draft.status, "pending_review")
        self.assertEqual(result.draft.generation_model, "test-model")

        self.assertTrue(result.draft.story)
        self.assertEqual(result.draft.legends, "")
        self.assertTrue(result.draft.why_visit)
        self.assertTrue(result.draft.visitor_tips)

        self.assertEqual(
            set(result.used_source_ids),
            {self.source_1.pk, self.source_2.pk},
        )

        self.assertEqual(result.skipped_source_count, 2)

        llm_client.generate_json.assert_called_once()

    def test_ineligible_sources_are_not_sent_to_model(self):
        llm_client = self.create_llm_client()

        result = generate_content_draft(
            self.discovery_run,
            llm_client=llm_client,
        )

        _, user_prompt = llm_client.generate_json.call_args.args

        self.assertIn(self.source_1.source_url, user_prompt)
        self.assertIn(self.source_2.source_url, user_prompt)

        self.assertNotIn(self.pinterest_source.source_url, user_prompt)
        self.assertNotIn(self.yelp_source.source_url, user_prompt)

        self.assertEqual(result.skipped_source_count, 2)

    def test_rejects_quote_not_found_in_source(self):
        response = json.loads(self.create_valid_response())

        response["story"]["citations"][0]["quote"] = (
            "Bu ifade kaynak metninde kesinlikle bulunmayan "
            "uydurulmuş bir alıntıdır."
        )

        llm_client = self.create_llm_client(
            json.dumps(response, ensure_ascii=False)
        )

        with self.assertRaises(ContentGenerationError):
            generate_content_draft(
                self.discovery_run,
                llm_client=llm_client,
            )

        self.assertEqual(ContentDraft.objects.count(), 0)

    def test_rejects_invalid_json_response(self):
        llm_client = self.create_llm_client(
            "Bu yanıt geçerli JSON değil."
        )

        with self.assertRaises(ContentGenerationError):
            generate_content_draft(
                self.discovery_run,
                llm_client=llm_client,
            )

        self.assertEqual(ContentDraft.objects.count(), 0)

    def test_rejects_unknown_source_id(self):
        response = json.loads(self.create_valid_response())

        response["story"]["citations"][0]["source_result_id"] = 999999

        llm_client = self.create_llm_client(
            json.dumps(response, ensure_ascii=False)
        )

        with self.assertRaises(ContentGenerationError):
            generate_content_draft(
                self.discovery_run,
                llm_client=llm_client,
            )

        self.assertEqual(ContentDraft.objects.count(), 0)

    def test_generates_content_with_one_eligible_source(self):
        self.source_2.delete()

        response = {
            "story": {
                "text": (
                    "Galata Kulesi hakkında tek kaynakla "
                    "desteklenen bilgilendirici bir açıklamadır."
                ),
                "citations": [
                    {
                        "source_result_id": self.source_1.pk,
                        "quote": self.SOURCE_QUOTE_1,
                    }
                ],
            },
            "why_visit": {
                "text": (
                    "Mevcut güvenilir kaynaklarda bu bölümde "
                    "aktarılabilecek yeterli doğrulanmış bilgi "
                    "bulunmamaktadır."
                ),
                "citations": [],
            },
            "visitor_tips": {
                "text": (
                    "Mevcut güvenilir kaynaklarda bu bölümde "
                    "aktarılabilecek yeterli doğrulanmış bilgi "
                    "bulunmamaktadır."
                ),
                "citations": [],
            },
        }

        llm_client = self.create_llm_client(
            json.dumps(response, ensure_ascii=False)
        )

        result = generate_content_draft(
            self.discovery_run,
            llm_client=llm_client,
        )

        llm_client.generate_json.assert_called_once()

        self.assertIsNotNone(result.draft)
        self.assertEqual(result.draft.status, "pending_review")
        self.assertEqual(
            result.used_source_ids,
            [self.source_1.pk],
        )
        self.assertEqual(result.skipped_source_count, 2)
        self.assertEqual(ContentDraft.objects.count(), 1)

        self.assertEqual(
            result.draft.why_visit,
            response["why_visit"]["text"],
        )
        self.assertEqual(
            result.draft.visitor_tips,
            response["visitor_tips"]["text"],
        )

    def test_creates_new_version_without_deleting_previous_draft(self):
        first_client = self.create_llm_client()

        first_result = generate_content_draft(
            self.discovery_run,
            llm_client=first_client,
        )

        second_client = self.create_llm_client()

        second_result = generate_content_draft(
            self.discovery_run,
            llm_client=second_client,
        )

        self.assertEqual(ContentDraft.objects.count(), 2)

        self.assertEqual(first_result.draft.version, 1)
        self.assertEqual(second_result.draft.version, 2)

        self.assertTrue(
            ContentDraft.objects.filter(
                pk=first_result.draft.pk,
            ).exists()
        )

        self.assertEqual(second_result.draft.status, "pending_review")
