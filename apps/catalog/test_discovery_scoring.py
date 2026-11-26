
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase

from apps.catalog.models import (
    CatalogItem,
    DiscoveryEvidence,
    DiscoveryRun,
)
from apps.catalog.services.discovery_runner import (
    process_discovery_candidates,
)


class DiscoveryRunnerScoringTests(TestCase):
    """Discovery Runner ve puanlama entegrasyon testleri."""

    def setUp(self):
        self.discovery_run = DiscoveryRun.objects.create(
            name="İstanbul Puanlama Entegrasyon Testi",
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
            "source_url": "https://example.com/galata",
            "source_title": "Galata Kulesi",
            "evidence_type": (
                DiscoveryEvidence.EvidenceType.TOURISM_VALUE
            ),
            "supports_criterion": (
                DiscoveryEvidence.SupportsCriterion.POPULARITY
            ),
            "evidence_text": (
                "Kaynakta destinasyon hakkında bilgi bulunmaktadır."
            ),
            "observed_data": {
                "visitor_interest": "high",
            },
            "reliability_score": Decimal("0.90"),
            "evidence_confidence": Decimal("0.95"),
        }

    def create_candidate_entry(self, name="Galata Kulesi", **overrides):
        return {
            "candidate": self.create_candidate(
                name=name,
                **overrides,
            ),
            "evidences": [self.create_evidence()],
        }

    @patch(
        "apps.catalog.services.discovery_runner.score_catalog_item"
    )
    def test_new_candidate_is_scored(self, mock_score):
        """Yeni katalog kaydı oluşturulduğunda puanlama çağrılmalıdır."""

        result = process_discovery_candidates(
            self.discovery_run,
            [
                self.create_candidate_entry(),
            ],
        )

        self.assertEqual(result.candidates_created, 1)
        self.assertEqual(result.failed_candidates, 0)

        self.assertEqual(CatalogItem.objects.count(), 1)
        self.assertEqual(DiscoveryEvidence.objects.count(), 1)

        created_item = CatalogItem.objects.get()

        mock_score.assert_called_once_with(created_item)

    @patch(
        "apps.catalog.services.discovery_runner.score_catalog_item"
    )
    def test_confirmed_match_is_rescored(self, mock_score):
        """Kesin eşleşmede mevcut kayıt yeni kanıtlarla yeniden puanlanmalıdır."""

        existing_item = CatalogItem.objects.create(
            name="Galata Kulesi",
            item_type="destination",
            country="Türkiye",
            city="İstanbul",
            latitude=Decimal("41.025600"),
            longitude=Decimal("28.974100"),
        )

        result = process_discovery_candidates(
            self.discovery_run,
            [
                self.create_candidate_entry(),
            ],
        )

        self.assertEqual(result.duplicates_found, 1)
        self.assertEqual(result.failed_candidates, 0)

        self.assertEqual(CatalogItem.objects.count(), 1)
        self.assertEqual(DiscoveryEvidence.objects.count(), 1)

        mock_score.assert_called_once_with(existing_item)

    @patch(
        "apps.catalog.services.discovery_runner.score_catalog_item"
    )
    def test_possible_match_is_not_scored(self, mock_score):
        """Olası eşleşmede admin incelemesi öncesinde puanlama yapılmamalıdır."""

        existing_item = CatalogItem.objects.create(
            name="Galata Kulesi",
            item_type="destination",
            country="Türkiye",
            city="İstanbul",
        )

        result = process_discovery_candidates(
            self.discovery_run,
            [
                self.create_candidate_entry(
                    latitude=None,
                    longitude=None,
                ),
            ],
        )

        self.assertEqual(result.duplicates_found, 1)
        self.assertEqual(result.failed_candidates, 0)
        self.assertEqual(len(result.reviews), 1)

        self.assertEqual(CatalogItem.objects.count(), 1)
        self.assertEqual(DiscoveryEvidence.objects.count(), 0)

        mock_score.assert_not_called()

    @patch(
        "apps.catalog.services.discovery_runner.score_catalog_item",
        side_effect=RuntimeError("Test amaçlı puanlama hatası."),
    )
    def test_scoring_failure_rolls_back_candidate_persistence(
        self,
        mock_score,
    ):
        """Puanlama başarısız olursa aday ve kanıt kayıtları geri alınmalıdır."""

        result = process_discovery_candidates(
            self.discovery_run,
            [
                self.create_candidate_entry(),
            ],
        )

        self.assertEqual(result.candidates_found, 1)
        self.assertEqual(result.candidates_created, 0)
        self.assertEqual(result.failed_candidates, 1)

        self.assertEqual(len(result.errors), 1)

        self.assertEqual(CatalogItem.objects.count(), 0)
        self.assertEqual(DiscoveryEvidence.objects.count(), 0)

        mock_score.assert_called_once()

        self.discovery_run.refresh_from_db()

        self.assertEqual(
            self.discovery_run.failed_candidates,
            1,
        )
