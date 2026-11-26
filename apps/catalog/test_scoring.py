
from decimal import Decimal

from django.test import TestCase

from apps.catalog.models import (
    CatalogItem,
    DiscoveryEvidence,
)
from apps.catalog.services.scoring import (
    calculate_catalog_score,
    score_catalog_item,
)


class CatalogScoringTests(TestCase):

    def setUp(self):
        self.catalog_item = CatalogItem.objects.create(
            name="Galata Kulesi",
            item_type="destination",
            country="Türkiye",
            city="İstanbul",
        )

    def create_evidence(
        self,
        criterion,
        criterion_score=None,
        reliability_score="0.90",
        confidence="1.00",
    ):
        observed_data = {}

        if criterion_score is not None:
            observed_data["criterion_score"] = criterion_score

        return DiscoveryEvidence.objects.create(
            discovery_run_id=self.create_discovery_run().pk,
            catalog_item=self.catalog_item,
            source_type=DiscoveryEvidence.SourceType.OFFICIAL,
            source_name="Test Kaynağı",
            source_url="https://example.com/source",
            source_title="Test Kaynak Başlığı",
            evidence_type=DiscoveryEvidence.EvidenceType.TOURISM_VALUE,
            supports_criterion=criterion,
            evidence_text="Test amaçlı kaynak kanıtı.",
            observed_data=observed_data,
            reliability_score=Decimal(reliability_score),
            evidence_confidence=Decimal(confidence),
        )

    def create_discovery_run(self):
        from apps.catalog.models import DiscoveryRun

        return DiscoveryRun.objects.create(
            name="Puanlama Test Keşfi",
            item_type=DiscoveryRun.ItemType.DESTINATION,
            country="Türkiye",
            city="İstanbul",
        )

    def create_complete_evidence_set(self):
        self.create_evidence(
            DiscoveryEvidence.SupportsCriterion.POPULARITY,
            criterion_score=80,
            reliability_score="0.90",
        )

        self.create_evidence(
            DiscoveryEvidence.SupportsCriterion.CONTENT_VALUE,
            criterion_score=90,
            reliability_score="0.80",
        )

        self.create_evidence(
            DiscoveryEvidence.SupportsCriterion.PRODUCT_VALUE,
            criterion_score=70,
            reliability_score="0.95",
        )

    def test_calculate_complete_score(self):
        self.create_complete_evidence_set()

        result = calculate_catalog_score(self.catalog_item)

        self.assertEqual(
            result.status,
            CatalogItem.ScoreStatus.COMPLETE,
        )

        self.assertEqual(
            result.popularity_score,
            Decimal("80.00"),
        )

        self.assertEqual(
            result.content_value_score,
            Decimal("90.00"),
        )

        self.assertEqual(
            result.product_value_score,
            Decimal("70.00"),
        )

        self.assertEqual(
            result.source_reliability_score,
            Decimal("88.33"),
        )

        self.assertEqual(
            result.total_score,
            Decimal("82.58"),
        )

    def test_missing_criterion_prevents_total_score(self):
        self.create_evidence(
            DiscoveryEvidence.SupportsCriterion.POPULARITY,
            criterion_score=80,
        )

        result = calculate_catalog_score(self.catalog_item)

        self.assertEqual(
            result.status,
            CatalogItem.ScoreStatus.INSUFFICIENT_EVIDENCE,
        )

        self.assertIsNone(result.total_score)

        self.assertIn(
            "content_value",
            result.score_details["missing_criteria"],
        )

        self.assertIn(
            "product_value",
            result.score_details["missing_criteria"],
        )

    def test_confidence_weighted_average(self):
        self.create_evidence(
            DiscoveryEvidence.SupportsCriterion.POPULARITY,
            criterion_score=80,
            confidence="1.00",
        )

        self.create_evidence(
            DiscoveryEvidence.SupportsCriterion.POPULARITY,
            criterion_score=100,
            confidence="0.50",
        )

        result = calculate_catalog_score(self.catalog_item)

        self.assertEqual(
            result.popularity_score,
            Decimal("86.67"),
        )

    def test_zero_confidence_evidence_is_not_used(self):
        self.create_evidence(
            DiscoveryEvidence.SupportsCriterion.POPULARITY,
            criterion_score=80,
            confidence="0.00",
        )

        result = calculate_catalog_score(self.catalog_item)

        self.assertIsNone(result.popularity_score)

    def test_invalid_criterion_score_is_rejected(self):
        self.create_evidence(
            DiscoveryEvidence.SupportsCriterion.POPULARITY,
            criterion_score=120,
        )

        with self.assertRaises(ValueError):
            calculate_catalog_score(self.catalog_item)

    def test_score_is_saved_to_catalog_item(self):
        self.create_complete_evidence_set()

        result = score_catalog_item(self.catalog_item)

        self.catalog_item.refresh_from_db()

        self.assertEqual(
            self.catalog_item.total_score,
            result.total_score,
        )

        self.assertEqual(
            self.catalog_item.score_status,
            CatalogItem.ScoreStatus.COMPLETE,
        )

        self.assertEqual(
            self.catalog_item.score_version,
            "v1",
        )

        self.assertIsNotNone(
            self.catalog_item.score_calculated_at
        )

    def test_insufficient_score_is_saved_without_total(self):
        self.create_evidence(
            DiscoveryEvidence.SupportsCriterion.POPULARITY,
            criterion_score=80,
        )

        result = score_catalog_item(self.catalog_item)

        self.catalog_item.refresh_from_db()

        self.assertEqual(
            result.status,
            CatalogItem.ScoreStatus.INSUFFICIENT_EVIDENCE,
        )

        self.assertIsNone(self.catalog_item.total_score)

        self.assertEqual(
            self.catalog_item.score_status,
            CatalogItem.ScoreStatus.INSUFFICIENT_EVIDENCE,
        )

    def test_unsaved_catalog_item_is_rejected(self):
        unsaved_item = CatalogItem(
            name="Test Destinasyonu",
            item_type="destination",
            country="Türkiye",
            city="İstanbul",
        )

        with self.assertRaises(ValueError):
            calculate_catalog_score(unsaved_item)
