
from decimal import Decimal
from unittest.mock import patch

from django.db import OperationalError
from django.test import TestCase

from apps.catalog.models import (
    CatalogItem,
    DiscoveryEvidence,
    DiscoveryRun,
)
from apps.catalog.services.discovery_runner import (
    process_discovery_candidates,
)


class DiscoveryRunnerReliabilityTests(TestCase):
    """Discovery Runner güvenilirlik testleri."""

    def setUp(self):
        self.discovery_run = DiscoveryRun.objects.create(
            name="İstanbul Runner Güvenilirlik Testi",
            item_type=DiscoveryRun.ItemType.DESTINATION,
            country="Türkiye",
            city="İstanbul",
        )

    def create_candidate_entry(self, name="Galata Kulesi"):
        return {
            "candidate": {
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
            },
            "evidences": [
                {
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
            ],
        }

    def test_running_run_cannot_be_started_again(self):
        DiscoveryRun.objects.filter(
            pk=self.discovery_run.pk,
        ).update(
            status=DiscoveryRun.Status.RUNNING,
        )

        with self.assertRaises(ValueError):
            process_discovery_candidates(
                self.discovery_run,
                [],
            )

        self.discovery_run.refresh_from_db()

        self.assertEqual(
            self.discovery_run.status,
            DiscoveryRun.Status.RUNNING,
        )

        self.assertEqual(
            self.discovery_run.candidates_found,
            0,
        )

    def test_completed_run_cannot_be_started_again(self):
        DiscoveryRun.objects.filter(
            pk=self.discovery_run.pk,
        ).update(
            status=DiscoveryRun.Status.COMPLETED,
        )

        with self.assertRaises(ValueError):
            process_discovery_candidates(
                self.discovery_run,
                [],
            )

        self.discovery_run.refresh_from_db()

        self.assertEqual(
            self.discovery_run.status,
            DiscoveryRun.Status.COMPLETED,
        )

        self.assertEqual(
            self.discovery_run.candidates_found,
            0,
        )

    def test_unexpected_iterator_error_marks_run_failed(self):

        def candidate_generator():
            yield self.create_candidate_entry("Galata Kulesi")

            raise RuntimeError(
                "Test amaçlı beklenmeyen iterator hatası."
            )

        with self.assertRaisesRegex(
            RuntimeError,
            "beklenmeyen iterator hatası",
        ):
            process_discovery_candidates(
                self.discovery_run,
                candidate_generator(),
            )

        self.discovery_run.refresh_from_db()

        self.assertEqual(
            self.discovery_run.status,
            DiscoveryRun.Status.FAILED,
        )

        self.assertIsNotNone(
            self.discovery_run.completed_at,
        )

        self.assertEqual(
            self.discovery_run.candidates_found,
            1,
        )

        self.assertEqual(
            self.discovery_run.candidates_created,
            1,
        )

        self.assertEqual(
            self.discovery_run.duplicates_found,
            0,
        )

        self.assertEqual(
            self.discovery_run.failed_candidates,
            0,
        )

        self.assertEqual(CatalogItem.objects.count(), 1)
        self.assertEqual(DiscoveryEvidence.objects.count(), 1)

        self.assertIn(
            "beklenmeyen iterator hatası",
            self.discovery_run.summary,
        )

    @patch(
        "apps.catalog.services.discovery_runner._increment_run_counters",
        side_effect=OperationalError(
            "Test amaçlı veritabanı sayaç hatası."
        ),
    )
    def test_database_counter_error_marks_run_failed(
        self,
        mock_increment,
    ):
        with self.assertRaises(OperationalError):
            process_discovery_candidates(
                self.discovery_run,
                [
                    self.create_candidate_entry(),
                ],
            )

        self.discovery_run.refresh_from_db()

        self.assertEqual(
            self.discovery_run.status,
            DiscoveryRun.Status.FAILED,
        )

        self.assertIsNotNone(
            self.discovery_run.completed_at,
        )

        self.assertEqual(CatalogItem.objects.count(), 0)
        self.assertEqual(DiscoveryEvidence.objects.count(), 0)

        self.assertEqual(
            self.discovery_run.candidates_found,
            0,
        )

        self.assertEqual(
            self.discovery_run.candidates_created,
            0,
        )

        self.assertEqual(
            self.discovery_run.failed_candidates,
            0,
        )

        self.assertIn(
            "veritabanı sayaç hatası",
            self.discovery_run.summary,
        )

        mock_increment.assert_called_once()
