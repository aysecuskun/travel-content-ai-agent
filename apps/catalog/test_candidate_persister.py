
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from apps.catalog.models import (
    CatalogItem,
    DiscoveryCandidateReview,
    DiscoveryEvidence,
    DiscoveryRun,
    DiscoverySourceResult,
)
from apps.catalog.services.candidate_persister import persist_candidate
from apps.catalog.services.candidate_validator import DiscoveryCandidate


class CandidatePersisterTests(TestCase):

    def setUp(self):
        self.discovery_run = DiscoveryRun.objects.create(
            name="İstanbul destinasyon keşfi",
            item_type=DiscoveryRun.ItemType.DESTINATION,
            country="Türkiye",
            city="İstanbul",
        )

        self.source = self.create_source(self.discovery_run)
        self.candidate = self.create_candidate()
        self.evidence = self.create_evidence(self.source)

    def create_source(self, discovery_run, **overrides):
        data = {
            "discovery_run": discovery_run,
            "provider": "tavily",
            "search_query": "Galata Kulesi",
            "source_url": "https://example.com/galata",
            "source_title": "Galata Kulesi hakkında bilgi",
            "content": (
                "Galata Kulesi İstanbul'un Beyoğlu ilçesinde "
                "bulunan tarihi bir kuledir."
            ),
            "source_type": DiscoverySourceResult.SourceType.GOVERNMENT,
            "relevance_score": Decimal("0.950"),
            "reliability_score": Decimal("0.950"),
            "status": DiscoverySourceResult.Status.PROCESSED,
            "collected_at": timezone.now(),
        }
        data.update(overrides)
        return DiscoverySourceResult.objects.create(**data)

    def create_candidate(self, **overrides):
        data = {
            "name": "Galata Kulesi",
            "alternative_names": ["Galata Tower"],
            "item_type": "destination",
            "country": "Türkiye",
            "city": "İstanbul",
            "district": "Beyoğlu",
            "latitude": None,
            "longitude": None,
            "discovery_summary": (
                "İstanbul'un tarihi ve turistik simgelerinden biridir."
            ),
        }
        data.update(overrides)
        return DiscoveryCandidate(**data)

    def create_evidence(self, source, **overrides):
        data = {
            "source_result_id": source.pk,
            "source_type": "government",
            "source_name": "Resmî kaynak",
            "source_url": source.source_url,
            "source_title": source.source_title,
            "evidence_type": "tourism_value",
            "supports_criterion": "content_value",
            "evidence_text": (
                "Galata Kulesi İstanbul'un Beyoğlu ilçesinde "
                "bulunan tarihi bir kuledir."
            ),
            "observed_data": {"criterion_score": 90},
            "reliability_score": Decimal("0.95"),
            "evidence_confidence": Decimal("0.90"),
            "collected_at": timezone.now(),
        }
        data.update(overrides)
        return data

    def mock_no_match(self):
        return patch(
            "apps.catalog.services.candidate_persister.find_duplicate_match",
            return_value=SimpleNamespace(
                status=CatalogItem.DuplicateStatus.NO_MATCH,
                matched_item=None,
                confidence=0,
                reason="Eşleşme bulunamadı.",
            ),
        )

    def mock_confirmed_match(self, catalog_item):
        return patch(
            "apps.catalog.services.candidate_persister.find_duplicate_match",
            return_value=SimpleNamespace(
                status=CatalogItem.DuplicateStatus.CONFIRMED_MATCH,
                matched_item=catalog_item,
                confidence=100,
                reason="Kesin eşleşme.",
            ),
        )

    def mock_possible_match(self, catalog_item):
        return patch(
            "apps.catalog.services.candidate_persister.find_duplicate_match",
            return_value=SimpleNamespace(
                status=CatalogItem.DuplicateStatus.POSSIBLE_MATCH,
                matched_item=catalog_item,
                confidence=88,
                reason="İsim benzerliği bulundu.",
            ),
        )

    def create_existing_catalog_item(self):
        return CatalogItem.objects.create(
            name="Galata Kulesi",
            item_type=CatalogItem.ItemType.DESTINATION,
            country="Türkiye",
            city="İstanbul",
            district="Beyoğlu",
            status=CatalogItem.Status.DISCOVERED,
            duplicate_status=CatalogItem.DuplicateStatus.NO_MATCH,
        )

    def test_creates_new_catalog_item(self):
        with self.mock_no_match():
            result = persist_candidate(
                self.discovery_run,
                self.candidate,
                [self.evidence],
            )

        self.assertEqual(result.status, "created")
        self.assertIsNotNone(result.catalog_item)
        self.assertIsNone(result.review)
        self.assertEqual(CatalogItem.objects.count(), 1)

    def test_saves_evidence_for_new_catalog_item(self):
        with self.mock_no_match():
            result = persist_candidate(
                self.discovery_run,
                self.candidate,
                [self.evidence],
            )

        evidence = DiscoveryEvidence.objects.get()

        self.assertEqual(result.evidence_count, 1)
        self.assertEqual(evidence.catalog_item, result.catalog_item)
        self.assertEqual(evidence.discovery_run, self.discovery_run)
        self.assertEqual(evidence.source_result, self.source)

    def test_preserves_candidate_information(self):
        with self.mock_no_match():
            result = persist_candidate(
                self.discovery_run,
                self.candidate,
                [self.evidence],
            )

        item = result.catalog_item

        self.assertEqual(item.name, "Galata Kulesi")
        self.assertEqual(item.alternative_names, ["Galata Tower"])
        self.assertEqual(item.country, "Türkiye")
        self.assertEqual(item.city, "İstanbul")
        self.assertEqual(item.district, "Beyoğlu")
        self.assertEqual(item.status, CatalogItem.Status.DISCOVERED)

    def test_adds_evidence_to_confirmed_catalog_match(self):
        existing_item = self.create_existing_catalog_item()

        with self.mock_confirmed_match(existing_item):
            result = persist_candidate(
                self.discovery_run,
                self.candidate,
                [self.evidence],
            )

        self.assertEqual(result.status, "matched")
        self.assertEqual(result.catalog_item.pk, existing_item.pk)
        self.assertIsNone(result.review)
        self.assertEqual(CatalogItem.objects.count(), 1)
        self.assertEqual(DiscoveryEvidence.objects.count(), 1)

    def test_does_not_overwrite_confirmed_catalog_item(self):
        existing_item = self.create_existing_catalog_item()
        original_name = existing_item.name
        original_status = existing_item.status

        with self.mock_confirmed_match(existing_item):
            persist_candidate(
                self.discovery_run,
                self.candidate,
                [self.evidence],
            )

        existing_item.refresh_from_db()

        self.assertEqual(existing_item.name, original_name)
        self.assertEqual(existing_item.status, original_status)

    def test_creates_review_for_possible_match(self):
        existing_item = self.create_existing_catalog_item()

        with self.mock_possible_match(existing_item):
            result = persist_candidate(
                self.discovery_run,
                self.candidate,
                [self.evidence],
            )

        self.assertEqual(result.status, "review_required")
        self.assertIsNone(result.catalog_item)
        self.assertIsNotNone(result.review)
        self.assertEqual(CatalogItem.objects.count(), 1)
        self.assertEqual(DiscoveryCandidateReview.objects.count(), 1)

    def test_possible_match_review_contains_candidate_snapshot(self):
        existing_item = self.create_existing_catalog_item()

        with self.mock_possible_match(existing_item):
            result = persist_candidate(
                self.discovery_run,
                self.candidate,
                [self.evidence],
            )

        review = result.review

        self.assertEqual(
            review.status,
            DiscoveryCandidateReview.Status.PENDING,
        )
        self.assertEqual(review.matched_catalog_item, existing_item)
        self.assertEqual(
            review.candidate_snapshot["name"],
            "Galata Kulesi",
        )
        self.assertEqual(
            len(review.candidate_snapshot["evidence"]),
            1,
        )

    def test_rejects_source_from_another_discovery_run(self):
        another_run = DiscoveryRun.objects.create(
            name="Ankara keşfi",
            item_type=DiscoveryRun.ItemType.DESTINATION,
            country="Türkiye",
            city="Ankara",
        )

        another_source = self.create_source(another_run)
        evidence = self.create_evidence(another_source)

        with self.mock_no_match():
            with self.assertRaises(ValueError):
                persist_candidate(
                    self.discovery_run,
                    self.candidate,
                    [evidence],
                )

        self.assertEqual(CatalogItem.objects.count(), 0)
        self.assertEqual(DiscoveryEvidence.objects.count(), 0)

    def test_rejects_non_integer_source_result_id(self):
        evidence = self.create_evidence(
            self.source,
            source_result_id="invalid",
        )

        with self.assertRaises(ValueError):
            persist_candidate(
                self.discovery_run,
                self.candidate,
                [evidence],
            )

        self.assertEqual(CatalogItem.objects.count(), 0)

    def test_rejects_boolean_source_result_id(self):
        evidence = self.create_evidence(
            self.source,
            source_result_id=True,
        )

        with self.assertRaises(ValueError):
            persist_candidate(
                self.discovery_run,
                self.candidate,
                [evidence],
            )

        self.assertEqual(CatalogItem.objects.count(), 0)

    def test_rejects_nonexistent_source_result_id(self):
        evidence = self.create_evidence(
            self.source,
            source_result_id=999999,
        )

        with self.assertRaises(ValueError):
            persist_candidate(
                self.discovery_run,
                self.candidate,
                [evidence],
            )

        self.assertEqual(CatalogItem.objects.count(), 0)

    def test_rejects_empty_evidence_list(self):
        with self.assertRaises(ValueError):
            persist_candidate(
                self.discovery_run,
                self.candidate,
                [],
            )

        self.assertEqual(CatalogItem.objects.count(), 0)

    def test_rejects_unknown_evidence_field(self):
        evidence = self.create_evidence(
            self.source,
            unknown_field="unexpected",
        )

        with self.assertRaises(ValueError):
            persist_candidate(
                self.discovery_run,
                self.candidate,
                [evidence],
            )

        self.assertEqual(CatalogItem.objects.count(), 0)

    def test_rejects_empty_source_name(self):
        evidence = self.create_evidence(
            self.source,
            source_name="",
        )

        with self.assertRaises(ValueError):
            persist_candidate(
                self.discovery_run,
                self.candidate,
                [evidence],
            )

        self.assertEqual(CatalogItem.objects.count(), 0)

    def test_rejects_candidate_with_wrong_item_type(self):
        food_candidate = self.create_candidate(
            name="İstanbul Sokak Lezzeti",
            item_type="food",
        )

        with self.assertRaises(ValueError):
            persist_candidate(
                self.discovery_run,
                food_candidate,
                [self.evidence],
            )

        self.assertEqual(CatalogItem.objects.count(), 0)

    def test_rejects_unsaved_discovery_run(self):
        unsaved_run = DiscoveryRun(
            name="Kaydedilmemiş keşif",
            item_type=DiscoveryRun.ItemType.DESTINATION,
        )

        with self.assertRaises(ValueError):
            persist_candidate(
                unsaved_run,
                self.candidate,
                [self.evidence],
            )

        self.assertEqual(CatalogItem.objects.count(), 0)

    def test_rejects_invalid_evidence_choice_and_rolls_back(self):
        evidence = self.create_evidence(
            self.source,
            source_type="invalid_source_type",
        )

        with self.mock_no_match():
            with self.assertRaises(ValidationError):
                persist_candidate(
                    self.discovery_run,
                    self.candidate,
                    [evidence],
                )

        self.assertEqual(CatalogItem.objects.count(), 0)
        self.assertEqual(DiscoveryEvidence.objects.count(), 0)

    def test_rolls_back_catalog_item_if_later_evidence_fails(self):
        valid_evidence = self.create_evidence(self.source)
        invalid_evidence = self.create_evidence(
            self.source,
            source_type="invalid_source_type",
        )

        with self.mock_no_match():
            with self.assertRaises(ValidationError):
                persist_candidate(
                    self.discovery_run,
                    self.candidate,
                    [valid_evidence, invalid_evidence],
                )

        self.assertEqual(CatalogItem.objects.count(), 0)
        self.assertEqual(DiscoveryEvidence.objects.count(), 0)

    def test_rejects_non_discovery_candidate_input(self):
        with self.assertRaises(TypeError):
            persist_candidate(
                self.discovery_run,
                {"name": "Galata Kulesi"},
                [self.evidence],
            )

        self.assertEqual(CatalogItem.objects.count(), 0)

    def test_rejects_non_discovery_run_input(self):
        with self.assertRaises(TypeError):
            persist_candidate(
                None,
                self.candidate,
                [self.evidence],
            )

        self.assertEqual(CatalogItem.objects.count(), 0)
