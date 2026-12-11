
from decimal import Decimal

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
from apps.catalog.services.candidate_review_service import (
    approve_candidate_review,
    reject_candidate_review,
)


class CandidateReviewServiceTests(TestCase):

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
            content="Galata Kulesi İstanbul'da bulunan tarihi bir kuledir.",
            source_type=DiscoverySourceResult.SourceType.GOVERNMENT,
            relevance_score=Decimal("0.950"),
            reliability_score=Decimal("0.950"),
            status=DiscoverySourceResult.Status.PROCESSED,
            collected_at=timezone.now(),
        )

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

        self.review = self.create_review()

    def create_evidence(self, **overrides):
        data = {
            "source_result_id": self.source.pk,
            "source_type": "government",
            "source_name": "Resmî kaynak",
            "source_url": self.source.source_url,
            "source_title": self.source.source_title,
            "evidence_type": "tourism_value",
            "supports_criterion": "product_value",
            "evidence_text": (
                "Galata Kulesi İstanbul'da bulunan tarihi bir kuledir."
            ),
            "observed_data": {"criterion_score": 90},
            "reliability_score": "0.95",
            "evidence_confidence": "0.90",
            "collected_at": timezone.now().isoformat(),
        }
        data.update(overrides)
        return data

    def create_review(self, evidences=None, **overrides):
        if evidences is None:
            evidences = [self.create_evidence()]

        snapshot = {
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
            "evidence": evidences,
        }

        data = {
            "discovery_run": self.discovery_run,
            "matched_catalog_item": self.catalog_item,
            "candidate_snapshot": snapshot,
            "match_confidence": Decimal("90.00"),
            "match_reason": "İsim eşleşiyor ancak koordinatlar karşılaştırılamıyor.",
            "status": DiscoveryCandidateReview.Status.PENDING,
        }
        data.update(overrides)

        return DiscoveryCandidateReview.objects.create(**data)

    def test_approval_persists_snapshot_evidence(self):
        result = approve_candidate_review(review=self.review)

        self.review.refresh_from_db()

        self.assertEqual(
            self.review.status,
            DiscoveryCandidateReview.Status.APPROVED,
        )
        self.assertIsNotNone(self.review.reviewed_at)
        self.assertEqual(result.evidence_created_count, 1)

        evidence = DiscoveryEvidence.objects.get()

        self.assertEqual(evidence.discovery_run, self.discovery_run)
        self.assertEqual(evidence.catalog_item, self.catalog_item)
        self.assertEqual(evidence.source_result, self.source)

    def test_approval_preserves_distinct_evidence_from_same_source(self):
        first = self.create_evidence(
            evidence_type="tourism_value",
            supports_criterion="product_value",
        )
        second = self.create_evidence(
            evidence_type="content_value",
            supports_criterion="content_value",
        )

        review = self.create_review(evidences=[first, second])

        result = approve_candidate_review(review=review)

        self.assertEqual(result.evidence_created_count, 2)
        self.assertEqual(DiscoveryEvidence.objects.count(), 2)

        saved = list(
            DiscoveryEvidence.objects.order_by("id").values_list(
                "evidence_type",
                "supports_criterion",
            )
        )

        self.assertEqual(
            saved,
            [
                ("tourism_value", "product_value"),
                ("content_value", "content_value"),
            ],
        )

    def test_approval_does_not_modify_catalog_item(self):
        original_name = self.catalog_item.name
        original_city = self.catalog_item.city
        original_latitude = self.catalog_item.latitude

        approve_candidate_review(review=self.review)

        self.catalog_item.refresh_from_db()

        self.assertEqual(self.catalog_item.name, original_name)
        self.assertEqual(self.catalog_item.city, original_city)
        self.assertEqual(self.catalog_item.latitude, original_latitude)

    def test_approval_saves_review_note(self):
        result = approve_candidate_review(
            review=self.review,
            review_note="Kanıtlar incelendi.",
        )

        self.assertEqual(
            result.review.review_note,
            "Kanıtlar incelendi.",
        )

    def test_approval_rejects_empty_evidence(self):
        review = self.create_review(evidences=[])

        with self.assertRaises(ValidationError):
            approve_candidate_review(review=review)

        review.refresh_from_db()

        self.assertEqual(
            review.status,
            DiscoveryCandidateReview.Status.PENDING,
        )
        self.assertEqual(DiscoveryEvidence.objects.count(), 0)

    def test_approval_rejects_source_from_another_run(self):
        another_run = DiscoveryRun.objects.create(
            name="Ankara keşfi",
            item_type=DiscoveryRun.ItemType.DESTINATION,
            country="Türkiye",
            city="Ankara",
        )

        another_source = DiscoverySourceResult.objects.create(
            discovery_run=another_run,
            provider="tavily",
            search_query="Ankara",
            source_url="https://example.com/ankara",
            source_title="Ankara",
            collected_at=timezone.now(),
        )

        review = self.create_review(
            evidences=[
                self.create_evidence(
                    source_result_id=another_source.pk,
                )
            ]
        )

        with self.assertRaises(ValidationError):
            approve_candidate_review(review=review)

        review.refresh_from_db()

        self.assertEqual(
            review.status,
            DiscoveryCandidateReview.Status.PENDING,
        )
        self.assertEqual(DiscoveryEvidence.objects.count(), 0)

    def test_approval_rejects_boolean_source_id(self):
        review = self.create_review(
            evidences=[
                self.create_evidence(source_result_id=True)
            ]
        )

        with self.assertRaises(ValidationError):
            approve_candidate_review(review=review)

        self.assertEqual(DiscoveryEvidence.objects.count(), 0)

    def test_approval_rejects_unknown_evidence_field(self):
        review = self.create_review(
            evidences=[
                self.create_evidence(unexpected_field="invalid")
            ]
        )

        with self.assertRaises(ValidationError):
            approve_candidate_review(review=review)

        self.assertEqual(DiscoveryEvidence.objects.count(), 0)

    def test_approval_rolls_back_all_evidence_if_later_evidence_is_invalid(self):
        valid = self.create_evidence()
        invalid = self.create_evidence(
            evidence_type="invalid_evidence_type",
        )

        review = self.create_review(evidences=[valid, invalid])

        with self.assertRaises(ValidationError):
            approve_candidate_review(review=review)

        review.refresh_from_db()

        self.assertEqual(
            review.status,
            DiscoveryCandidateReview.Status.PENDING,
        )
        self.assertEqual(DiscoveryEvidence.objects.count(), 0)

    def test_approval_does_not_create_exact_duplicate_evidence(self):
        evidence_data = self.create_evidence()
        review = self.create_review(evidences=[evidence_data])

        first_result = approve_candidate_review(review=review)

        self.assertEqual(first_result.evidence_created_count, 1)

        # A separate pending review can contain the same evidence.
        second_review = self.create_review(evidences=[evidence_data])

        second_result = approve_candidate_review(review=second_review)

        self.assertEqual(second_result.evidence_created_count, 0)
        self.assertEqual(DiscoveryEvidence.objects.count(), 1)

    def test_rejection_requires_reason(self):
        with self.assertRaises(ValidationError):
            reject_candidate_review(
                review=self.review,
                review_note="   ",
            )

        self.review.refresh_from_db()

        self.assertEqual(
            self.review.status,
            DiscoveryCandidateReview.Status.PENDING,
        )

    def test_rejection_records_reason_and_timestamp(self):
        result = reject_candidate_review(
            review=self.review,
            review_note="Aday mevcut kayıtla aynı değil.",
        )

        self.assertEqual(
            result.review.status,
            DiscoveryCandidateReview.Status.REJECTED,
        )
        self.assertEqual(
            result.review.review_note,
            "Aday mevcut kayıtla aynı değil.",
        )
        self.assertIsNotNone(result.review.reviewed_at)

    def test_rejection_does_not_create_evidence(self):
        reject_candidate_review(
            review=self.review,
            review_note="Aday reddedildi.",
        )

        self.assertEqual(DiscoveryEvidence.objects.count(), 0)

    def test_already_approved_review_cannot_be_processed_again(self):
        approve_candidate_review(review=self.review)

        with self.assertRaises(ValidationError):
            approve_candidate_review(review=self.review)

    def test_already_rejected_review_cannot_be_processed_again(self):
        reject_candidate_review(
            review=self.review,
            review_note="Reddedildi.",
        )

        with self.assertRaises(ValidationError):
            reject_candidate_review(
                review=self.review,
                review_note="Tekrar reddedildi.",
            )
