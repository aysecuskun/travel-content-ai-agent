
from types import SimpleNamespace
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from apps.catalog.models import (
    CatalogItem,
    DiscoveryCandidateReview,
    DiscoveryEvidence,
    DiscoveryRun,
    DiscoverySourceResult,
)
from apps.catalog.services.candidate_review_service import (
    approve_candidate_review,
)
from apps.catalog.services.research.research_agent import (
    run_research_agent,
)


class FakeLLMClient:
    """Harici API çağrısı yapmadan geçerli aday ve kanıt üretir."""

    def generate_json(self, system_prompt, user_prompt):
        return {
            "candidates": [
                {
                    "candidate": {
                        "name": "Galata Kulesi",
                        "alternative_names": ["Galata Tower"],
                        "item_type": "destination",
                        "country": "Türkiye",
                        "city": "İstanbul",
                        "district": "Beyoğlu",
                        "latitude": None,
                        "longitude": None,
                        "discovery_summary": (
                            "İstanbul'un tarihi ve turistik "
                            "simgelerinden biridir."
                        ),
                    },
                    "evidences": [
                        {
                            "source_url": "https://example.com/galata",
                            "evidence_type": "tourism_value",
                            "supports_criterion": "product_value",
                            "evidence_text": (
                                "Galata Kulesi İstanbul'da bulunan "
                                "tarihi bir kuledir."
                            ),
                            "criterion_score": 90,
                            "evidence_confidence": 0.90,
                        }
                    ],
                }
            ]
        }


class CandidateReviewIntegrationTests(TestCase):

    def setUp(self):
        self.discovery_run = DiscoveryRun.objects.create(
            name="İstanbul destinasyon keşfi",
            item_type=DiscoveryRun.ItemType.DESTINATION,
            country="Türkiye",
            city="İstanbul",
        )

        self.source = DiscoverySourceResult.objects.create(
            discovery_run=self.discovery_run,
            provider="tavily",
            search_query="Galata Kulesi",
            source_url="https://example.com/galata",
            source_title="Galata Kulesi hakkında bilgi",
            content=(
                "Galata Kulesi İstanbul'da bulunan "
                "tarihi bir kuledir."
            ),
            source_type=DiscoverySourceResult.SourceType.GOVERNMENT,
            relevance_score="0.950",
            reliability_score="0.950",
            status=DiscoverySourceResult.Status.PROCESSED,
            collected_at=timezone.now(),
        )

        # Aynı isimde, koordinatları bilinmeyen mevcut kayıt.
        # Gerçek duplicate matcher bu durumu POSSIBLE_MATCH
        # olarak değerlendirmelidir.
        self.catalog_item = CatalogItem.objects.create(
            name="Galata Kulesi",
            alternative_names=["Galata Tower"],
            item_type=CatalogItem.ItemType.DESTINATION,
            country="Türkiye",
            city="İstanbul",
            district="Beyoğlu",
            status=CatalogItem.Status.DISCOVERED,
            duplicate_status=CatalogItem.DuplicateStatus.NO_MATCH,
        )

        self.llm_client = FakeLLMClient()

    @patch(
        "apps.catalog.services.discovery_runner.score_catalog_item"
    )
    @patch(
        "apps.catalog.services.research.research_agent."
        "run_research_pipeline"
    )
    def test_research_agent_creates_pending_candidate_review_and_approval(
        self,
        mock_pipeline,
        mock_score,
    ):
        """
        Research Agent → Candidate Generator → Discovery Runner →
        Candidate Persister → Candidate Review → Approval zincirini
        gerçek servislerle doğrular.
        """

        mock_pipeline.return_value = SimpleNamespace(
            sources=[self.source],
            evaluation_errors=[],
            extract_error="",
        )

        # Research Agent çalıştırılır.
        # process_discovery_candidates ve generate_candidates
        # mock değildir; gerçek implementasyonları çalışır.
        result = run_research_agent(
            discovery_run=self.discovery_run,
            query="Galata Kulesi İstanbul",
            subject_name="Galata Kulesi",
            llm_client=self.llm_client,
        )

        # ----------------------------------------------------
        # 1. RESEARCH AGENT SONUCU
        # ----------------------------------------------------

        self.assertEqual(result.status, "completed")
        self.assertEqual(result.discovery_run_id, self.discovery_run.pk)

        self.assertEqual(result.candidates_found, 1)
        self.assertEqual(result.candidates_created, 0)
        self.assertEqual(result.duplicates_found, 1)
        self.assertEqual(result.failed_candidates, 0)

        self.assertEqual(result.created_items, [])
        self.assertEqual(result.matched_items, [])
        self.assertEqual(len(result.reviews), 1)

        # ----------------------------------------------------
        # 2. DISCOVERY RUN DURUMU VE SAYAÇLARI
        # ----------------------------------------------------

        self.discovery_run.refresh_from_db()

        self.assertEqual(
            self.discovery_run.status,
            DiscoveryRun.Status.COMPLETED,
        )
        self.assertEqual(self.discovery_run.candidates_found, 1)
        self.assertEqual(self.discovery_run.candidates_created, 0)
        self.assertEqual(self.discovery_run.duplicates_found, 1)
        self.assertEqual(self.discovery_run.failed_candidates, 0)
        self.assertIsNotNone(self.discovery_run.completed_at)

        # ----------------------------------------------------
        # 3. CANDIDATE REVIEW OLUŞUMU
        # ----------------------------------------------------

        self.assertEqual(
            DiscoveryCandidateReview.objects.count(),
            1,
        )

        review = result.reviews[0]
        review.refresh_from_db()

        self.assertEqual(
            review.status,
            DiscoveryCandidateReview.Status.PENDING,
        )
        self.assertEqual(
            review.discovery_run,
            self.discovery_run,
        )
        self.assertEqual(
            review.matched_catalog_item,
            self.catalog_item,
        )
        self.assertEqual(review.match_confidence, 90)

        self.assertIn(
            "koordinat",
            review.match_reason.casefold(),
        )

        # Aday ve kanıt bilgileri review snapshot'ında saklanır.
        snapshot = review.candidate_snapshot

        self.assertEqual(snapshot["name"], "Galata Kulesi")
        self.assertEqual(snapshot["item_type"], "destination")
        self.assertEqual(len(snapshot["evidence"]), 1)

        # ----------------------------------------------------
        # 4. ONAY ÖNCESİ KANIT VE KATALOG KONTROLLERİ
        # ----------------------------------------------------

        # Pending review aşamasında kanıt henüz katalogya
        # aktarılmamalıdır.
        self.assertEqual(DiscoveryEvidence.objects.count(), 0)

        # Yeni CatalogItem oluşturulmamalıdır.
        self.assertEqual(CatalogItem.objects.count(), 1)

        # Mevcut katalog kaydı değiştirilmemelidir.
        self.catalog_item.refresh_from_db()

        self.assertEqual(
            self.catalog_item.name,
            "Galata Kulesi",
        )
        self.assertEqual(
            self.catalog_item.duplicate_status,
            CatalogItem.DuplicateStatus.NO_MATCH,
        )

        # ----------------------------------------------------
        # 5. İNSAN ONAYI
        # ----------------------------------------------------

        approval_result = approve_candidate_review(
            review=review,
            review_note="Kanıtlar incelendi ve onaylandı.",
        )

        review.refresh_from_db()

        self.assertEqual(
            review.status,
            DiscoveryCandidateReview.Status.APPROVED,
        )
        self.assertEqual(
            review.review_note,
            "Kanıtlar incelendi ve onaylandı.",
        )
        self.assertIsNotNone(review.reviewed_at)

        self.assertEqual(
            approval_result.evidence_created_count,
            1,
        )

        # ----------------------------------------------------
        # 6. ONAY SONRASI KANIT İLİŞKİLERİ
        # ----------------------------------------------------

        self.assertEqual(DiscoveryEvidence.objects.count(), 1)

        evidence = DiscoveryEvidence.objects.get()

        self.assertEqual(
            evidence.discovery_run,
            self.discovery_run,
        )
        self.assertEqual(
            evidence.catalog_item,
            self.catalog_item,
        )
        self.assertEqual(
            evidence.source_result,
            self.source,
        )
        self.assertEqual(
            evidence.evidence_type,
            "tourism_value",
        )
        self.assertEqual(
            evidence.supports_criterion,
            "product_value",
        )

        self.assertEqual(CatalogItem.objects.count(), 1)

        # Puanlama yalnızca eşleşen kayıt için çağrılmış olmalıdır.
        mock_score.assert_not_called()

        # Araştırma servisi bir kez çalıştırılmış olmalıdır.
        mock_pipeline.assert_called_once()
