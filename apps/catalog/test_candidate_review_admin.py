
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib import admin
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import ValidationError
from django.test import RequestFactory, TestCase
from django.utils import timezone

from apps.catalog.admin import DiscoveryCandidateReviewAdmin
from apps.catalog.models import (
    CatalogItem,
    DiscoveryCandidateReview,
    DiscoveryRun,
    DiscoverySourceResult,
)


class CandidateReviewAdminTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()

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

        self.review = DiscoveryCandidateReview.objects.create(
            discovery_run=self.discovery_run,
            matched_catalog_item=self.catalog_item,
            candidate_snapshot={
                "name": "Galata Kulesi",
                "alternative_names": ["Galata Tower"],
                "item_type": "destination",
                "country": "Türkiye",
                "city": "İstanbul",
                "district": "Beyoğlu",
                "latitude": None,
                "longitude": None,
                "discovery_summary": "İstanbul'un tarihi simgelerinden biridir.",
                "evidence": [
                    {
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
                ],
            },
            match_confidence=Decimal("90.00"),
            match_reason="İsim eşleşiyor ancak koordinatlar karşılaştırılamıyor.",
            status=DiscoveryCandidateReview.Status.PENDING,
        )

        self.model_admin = DiscoveryCandidateReviewAdmin(
            DiscoveryCandidateReview,
            admin.site,
        )

    def create_request(self, review_note=""):
        request = self.factory.post(
            "/admin/catalog/discoverycandidatereview/",
            {"review_note": review_note},
        )
        request.user = AnonymousUser()
        return request

    def get_queryset(self):
        return DiscoveryCandidateReview.objects.filter(
            pk=self.review.pk
        )

    @patch("apps.catalog.admin.approve_candidate_review")
    def test_approve_action_calls_approval_service(self, mock_approve):
        mock_approve.return_value = SimpleNamespace(
            evidence_created_count=1,
        )

        request = self.create_request(
            review_note="Kanıtlar incelendi."
        )

        with patch.object(self.model_admin, "message_user"):
            self.model_admin.approve_candidate_reviews(
                request,
                self.get_queryset(),
            )

        mock_approve.assert_called_once()

        call_kwargs = mock_approve.call_args.kwargs

        self.assertEqual(
            call_kwargs["review"].pk,
            self.review.pk,
        )
        self.assertEqual(
            call_kwargs["review_note"],
            "Kanıtlar incelendi.",
        )

    @patch("apps.catalog.admin.reject_candidate_review")
    def test_reject_action_calls_rejection_service(self, mock_reject):
        mock_reject.return_value = SimpleNamespace(
            evidence_created_count=0,
        )

        request = self.create_request(
            review_note="Aday mevcut kayıtla aynı değil."
        )

        with patch.object(self.model_admin, "message_user"):
            self.model_admin.reject_candidate_reviews(
                request,
                self.get_queryset(),
            )

        mock_reject.assert_called_once()

        call_kwargs = mock_reject.call_args.kwargs

        self.assertEqual(
            call_kwargs["review"].pk,
            self.review.pk,
        )
        self.assertEqual(
            call_kwargs["review_note"],
            "Aday mevcut kayıtla aynı değil.",
        )

    @patch("apps.catalog.admin.reject_candidate_review")
    def test_reject_action_without_reason_does_not_call_service(
        self,
        mock_reject,
    ):
        request = self.create_request(review_note="   ")

        with patch.object(self.model_admin, "message_user") as message_user:
            self.model_admin.reject_candidate_reviews(
                request,
                self.get_queryset(),
            )

        mock_reject.assert_not_called()
        message_user.assert_called()

    @patch("apps.catalog.admin.approve_candidate_review")
    def test_approval_validation_error_is_handled_by_admin(
        self,
        mock_approve,
    ):
        mock_approve.side_effect = ValidationError(
            "Bu inceleme artık beklemede değil."
        )

        request = self.create_request()

        with patch.object(self.model_admin, "message_user") as message_user:
            self.model_admin.approve_candidate_reviews(
                request,
                self.get_queryset(),
            )

        mock_approve.assert_called_once()
        message_user.assert_called()

    @patch("apps.catalog.admin.reject_candidate_review")
    def test_rejection_validation_error_is_handled_by_admin(
        self,
        mock_reject,
    ):
        mock_reject.side_effect = ValidationError(
            "Bu inceleme artık beklemede değil."
        )

        request = self.create_request(
            review_note="Reddedildi."
        )

        with patch.object(self.model_admin, "message_user") as message_user:
            self.model_admin.reject_candidate_reviews(
                request,
                self.get_queryset(),
            )

        mock_reject.assert_called_once()
        message_user.assert_called()

    def test_admin_does_not_allow_adding_candidate_reviews(self):
        request = self.create_request()

        self.assertFalse(
            self.model_admin.has_add_permission(request)
        )

    def test_admin_does_not_allow_deleting_candidate_reviews(self):
        request = self.create_request()

        self.assertFalse(
            self.model_admin.has_delete_permission(
                request,
                self.review,
            )
        )

    def test_review_fields_are_readonly(self):
        request = self.create_request()

        readonly_fields = set(
            self.model_admin.get_readonly_fields(
                request,
                self.review,
            )
        )

        expected_fields = {
            "discovery_run",
            "matched_catalog_item",
            "candidate_snapshot",
            "match_confidence",
            "match_reason",
            "status",
            "review_note",
            "reviewed_at",
            "created_at",
        }

        self.assertTrue(
            expected_fields.issubset(readonly_fields)
        )
