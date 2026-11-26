
from decimal import Decimal

from django.test import TestCase, SimpleTestCase
from pydantic import ValidationError

from apps.catalog.models import (
    CatalogItem,
    DiscoveryRun,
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
