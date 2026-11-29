
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from apps.catalog.models import (
    DiscoveryRun,
    ImageCandidate,
    ImageCopyrightReview,
    ImageSearchRun,
)
from apps.catalog.services.images.candidate_persister import (
    persist_wikimedia_candidates,
)
from apps.catalog.services.images.copyright_review_service import (
    review_image_copyright,
)
from apps.catalog.services.images.wikimedia_client import (
    WikimediaImageCandidate,
)


class CandidatePersisterTests(TestCase):

    def setUp(self):
        self.discovery_run = DiscoveryRun.objects.create(
            name="Galata Kulesi görsel pilotu",
        )

        self.search_run = ImageSearchRun.objects.create(
            discovery_run=self.discovery_run,
            provider=ImageSearchRun.Provider.WIKIMEDIA,
            search_query="Galata Tower",
            requested_count=10,
        )

        self.user_model = get_user_model()
        self.reviewer = self.user_model.objects.create_user(
            username="image-reviewer",
            email="reviewer@example.com",
            password="test-password",
            is_staff=True,
        )

    def make_candidate(
        self,
        provider_image_id="123",
        license_name="Creative Commons Attribution-Share Alike 4.0",
        license_code="CC BY-SA 4.0",
    ):
        return WikimediaImageCandidate(
            provider_image_id=provider_image_id,
            image_url="https://upload.wikimedia.org/example.jpg",
            thumbnail_url="https://upload.wikimedia.org/thumb/example.jpg",
            source_page_url="https://commons.wikimedia.org/wiki/File:Example.jpg",
            title="File:Galata Tower.jpg",
            photographer_name="Example Photographer",
            rights_holder="",
            license_code=license_code,
            license_name=license_name,
            license_url="https://creativecommons.org/licenses/by-sa/4.0/",
            attribution_required=True,
            attribution_text="Example Photographer / Wikimedia",
            width=1600,
            height=1200,
            file_format="jpeg",
            raw_provider_data={"pageid": 123},
            rights_evidence={
                "provider": "wikimedia",
                "retrieved_at": "2026-11-28T10:00:00+00:00",
                "metadata_snapshot": {
                    "LicenseShortName": license_code,
                },
            },
        )

    def create_real_review(self, candidate, note="Önceki telif incelemesi."):
        """
        Create a real review through the application review service.

        The review service is responsible for validating the decision
        and persisting its immutable metadata snapshot.
        """
        candidate.commercial_use_allowed = True
        candidate.modification_allowed = True
        candidate.rights_checked_at = timezone.now()
        candidate.permission_evidence_url = (
            "https://example.com/permission-evidence"
        )
        candidate.save(
            update_fields=[
                "commercial_use_allowed",
                "modification_allowed",
                "rights_checked_at",
                "permission_evidence_url",
                "updated_at",
            ]
        )

        review_image_copyright(
            candidate,
            self.reviewer,
            ImageCopyrightReview.Decision.APPROVED,
            note,
        )

        candidate.refresh_from_db()

        return ImageCopyrightReview.objects.get(
            image_candidate=candidate,
        )

    def test_new_candidate_is_created(self):
        result = persist_wikimedia_candidates(
            self.search_run,
            [self.make_candidate()],
        )

        self.assertEqual(result["created"], 1)
        self.assertEqual(result["updated"], 0)
        self.assertEqual(result["total"], 1)

        candidate = ImageCandidate.objects.get(
            search_run=self.search_run,
            provider_image_id="123",
        )

        self.assertEqual(candidate.title, "File:Galata Tower.jpg")
        self.assertEqual(candidate.license_code, "CC BY-SA 4.0")
        self.assertEqual(
            candidate.photographer_name,
            "Example Photographer",
        )

    def test_new_candidate_is_never_automatically_approved(self):
        persist_wikimedia_candidates(
            self.search_run,
            [self.make_candidate()],
        )

        candidate = ImageCandidate.objects.get(
            search_run=self.search_run,
            provider_image_id="123",
        )

        self.assertEqual(
            candidate.copyright_status,
            ImageCandidate.CopyrightStatus.UNVERIFIED,
        )
        self.assertIsNone(candidate.commercial_use_allowed)
        self.assertIsNone(candidate.modification_allowed)
        self.assertFalse(candidate.selected_for_use)

    def test_new_candidate_rejects_provider_supplied_review_history(self):
        incoming_candidate = self.make_candidate()
        incoming_candidate.rights_evidence["previous_reviews"] = [
            {
                "copyright_status": "approved",
                "permission_evidence_url": "https://example.com/fake",
            }
        ]

        persist_wikimedia_candidates(
            self.search_run,
            [incoming_candidate],
        )

        candidate = ImageCandidate.objects.get(
            search_run=self.search_run,
            provider_image_id="123",
        )

        self.assertNotIn(
            "previous_reviews",
            candidate.rights_evidence,
        )
        self.assertEqual(
            candidate.copyright_status,
            ImageCandidate.CopyrightStatus.UNVERIFIED,
        )
        self.assertIsNone(candidate.commercial_use_allowed)
        self.assertIsNone(candidate.modification_allowed)

    def test_duplicate_candidate_is_not_created_twice(self):
        first = self.make_candidate()
        second = self.make_candidate()

        result = persist_wikimedia_candidates(
            self.search_run,
            [first, second],
        )

        self.assertEqual(result["created"], 1)
        self.assertEqual(result["updated"], 1)
        self.assertEqual(
            ImageCandidate.objects.filter(
                search_run=self.search_run,
                provider_image_id="123",
            ).count(),
            1,
        )

    def test_changed_license_invalidates_existing_copyright_decision(self):
        persist_wikimedia_candidates(
            self.search_run,
            [self.make_candidate()],
        )

        candidate = ImageCandidate.objects.get(
            search_run=self.search_run,
            provider_image_id="123",
        )

        review = self.create_real_review(
            candidate,
            "Önceki yönetici incelemesi.",
        )

        candidate.selected_for_use = True
        candidate.save(update_fields=["selected_for_use", "updated_at"])

        original_snapshot = review.metadata_snapshot.copy()

        persist_wikimedia_candidates(
            self.search_run,
            [
                self.make_candidate(
                    license_name="Updated license metadata",
                    license_code="UPDATED",
                )
            ],
        )

        candidate.refresh_from_db()
        review.refresh_from_db()

        self.assertEqual(
            candidate.copyright_status,
            ImageCandidate.CopyrightStatus.PENDING,
        )
        self.assertIsNone(candidate.commercial_use_allowed)
        self.assertIsNone(candidate.modification_allowed)
        self.assertIsNone(candidate.rights_checked_at)
        self.assertIsNone(candidate.copyright_reviewed_at)
        self.assertEqual(candidate.permission_evidence_url, "")

        # License changed, but image URL did not change.
        self.assertTrue(candidate.selected_for_use)

        self.assertIn(
            "yeniden inceleme gerekiyor",
            candidate.copyright_review_note,
        )
        self.assertEqual(candidate.license_code, "UPDATED")

        # The immutable review remains unchanged.
        self.assertEqual(
            ImageCopyrightReview.objects.filter(
                pk=review.pk,
            ).count(),
            1,
        )
        self.assertEqual(review.metadata_snapshot, original_snapshot)

    def test_previous_license_metadata_snapshot_is_preserved(self):
        persist_wikimedia_candidates(
            self.search_run,
            [self.make_candidate()],
        )

        candidate = ImageCandidate.objects.get(
            search_run=self.search_run,
            provider_image_id="123",
        )

        review = self.create_real_review(candidate)

        original_snapshot = review.metadata_snapshot.copy()

        self.assertEqual(
            original_snapshot["license_code"],
            "CC BY-SA 4.0",
        )

        persist_wikimedia_candidates(
            self.search_run,
            [
                self.make_candidate(
                    license_name="Updated license metadata",
                    license_code="UPDATED",
                )
            ],
        )

        candidate.refresh_from_db()
        review.refresh_from_db()

        self.assertEqual(
            review.metadata_snapshot,
            original_snapshot,
        )
        self.assertEqual(
            candidate.rights_evidence["metadata_snapshot"],
            {"LicenseShortName": "UPDATED"},
        )

        self.assertEqual(
            ImageCopyrightReview.objects.filter(
                image_candidate=candidate,
            ).count(),
            1,
        )

    def test_unreviewed_candidate_update_does_not_create_review_history(self):
        persist_wikimedia_candidates(
            self.search_run,
            [self.make_candidate()],
        )

        candidate = ImageCandidate.objects.get(
            search_run=self.search_run,
            provider_image_id="123",
        )

        self.assertEqual(
            candidate.copyright_status,
            ImageCandidate.CopyrightStatus.UNVERIFIED,
        )

        persist_wikimedia_candidates(
            self.search_run,
            [
                self.make_candidate(
                    license_name="Updated license metadata",
                    license_code="UPDATED",
                )
            ],
        )

        candidate.refresh_from_db()

        self.assertEqual(
            candidate.copyright_status,
            ImageCandidate.CopyrightStatus.PENDING,
        )
        self.assertEqual(
            ImageCopyrightReview.objects.filter(
                image_candidate=candidate,
            ).count(),
            0,
        )
        self.assertNotIn(
            "previous_reviews",
            candidate.rights_evidence,
        )

    def test_reviewed_candidate_update_preserves_previous_review(self):
        persist_wikimedia_candidates(
            self.search_run,
            [self.make_candidate()],
        )

        candidate = ImageCandidate.objects.get(
            search_run=self.search_run,
            provider_image_id="123",
        )

        review = self.create_real_review(
            candidate,
            "Önceki telif incelemesi.",
        )

        original_snapshot = review.metadata_snapshot.copy()
        original_note = review.review_note

        persist_wikimedia_candidates(
            self.search_run,
            [
                self.make_candidate(
                    license_name="Updated license metadata",
                    license_code="UPDATED",
                )
            ],
        )

        candidate.refresh_from_db()
        review.refresh_from_db()

        self.assertEqual(
            candidate.copyright_status,
            ImageCandidate.CopyrightStatus.PENDING,
        )
        self.assertEqual(
            ImageCopyrightReview.objects.filter(
                image_candidate=candidate,
            ).count(),
            1,
        )
        self.assertEqual(review.metadata_snapshot, original_snapshot)
        self.assertEqual(review.review_note, original_note)

    def test_provider_cannot_overwrite_legacy_review_history(self):
        persist_wikimedia_candidates(
            self.search_run,
            [self.make_candidate()],
        )

        candidate = ImageCandidate.objects.get(
            search_run=self.search_run,
            provider_image_id="123",
        )

        original_history = [
            {
                "archived_at": "2026-11-27T10:00:00+00:00",
                "copyright_status": "approved",
                "permission_evidence_url": (
                    "https://example.com/archived-permission"
                ),
            }
        ]

        candidate.rights_evidence["previous_reviews"] = original_history
        candidate.save(update_fields=["rights_evidence", "updated_at"])

        incoming_candidate = self.make_candidate()
        incoming_candidate.rights_evidence["previous_reviews"] = [
            {
                "copyright_status": "rejected",
                "permission_evidence_url": "https://example.com/fake",
            }
        ]

        persist_wikimedia_candidates(
            self.search_run,
            [incoming_candidate],
        )

        candidate.refresh_from_db()

        self.assertEqual(
            candidate.rights_evidence["previous_reviews"],
            original_history,
        )

    def test_provider_cannot_inject_review_history_when_none_exists(self):
        persist_wikimedia_candidates(
            self.search_run,
            [self.make_candidate()],
        )

        candidate = ImageCandidate.objects.get(
            search_run=self.search_run,
            provider_image_id="123",
        )

        self.assertNotIn(
            "previous_reviews",
            candidate.rights_evidence,
        )

        incoming_candidate = self.make_candidate()
        incoming_candidate.rights_evidence["previous_reviews"] = [
            {
                "copyright_status": "approved",
                "permission_evidence_url": "https://example.com/fake",
            }
        ]

        persist_wikimedia_candidates(
            self.search_run,
            [incoming_candidate],
        )

        candidate.refresh_from_db()

        self.assertNotIn(
            "previous_reviews",
            candidate.rights_evidence,
        )

    def test_rights_evidence_is_preserved_when_updated(self):
        persist_wikimedia_candidates(
            self.search_run,
            [self.make_candidate()],
        )

        candidate = ImageCandidate.objects.get(
            search_run=self.search_run,
            provider_image_id="123",
        )

        candidate.rights_evidence["manual_review"] = {
            "reviewer": "admin",
            "note": "Manuel kanıt kaydı",
        }
        candidate.save(
            update_fields=["rights_evidence", "updated_at"]
        )

        persist_wikimedia_candidates(
            self.search_run,
            [self.make_candidate()],
        )

        candidate.refresh_from_db()

        self.assertIn("manual_review", candidate.rights_evidence)
        self.assertIn("metadata_snapshot", candidate.rights_evidence)

    def test_image_url_change_invalidates_selection_and_review(self):
        persist_wikimedia_candidates(
            self.search_run,
            [self.make_candidate()],
        )

        candidate = ImageCandidate.objects.get(
            search_run=self.search_run,
            provider_image_id="123",
        )

        review = self.create_real_review(candidate)

        candidate.selected_for_use = True
        candidate.image_role = "cover"
        candidate.display_order = 1
        candidate.save(
            update_fields=[
                "selected_for_use",
                "image_role",
                "display_order",
                "updated_at",
            ]
        )

        original_snapshot = review.metadata_snapshot.copy()

        updated_candidate = WikimediaImageCandidate(
            **{
                **self.make_candidate().__dict__,
                "image_url": "https://upload.wikimedia.org/changed.jpg",
            }
        )

        persist_wikimedia_candidates(
            self.search_run,
            [updated_candidate],
        )

        candidate.refresh_from_db()
        review.refresh_from_db()

        self.assertEqual(
            candidate.copyright_status,
            ImageCandidate.CopyrightStatus.PENDING,
        )
        self.assertFalse(candidate.selected_for_use)
        self.assertEqual(candidate.image_role, "")
        self.assertIsNone(candidate.display_order)
        self.assertIsNone(candidate.commercial_use_allowed)
        self.assertIsNone(candidate.modification_allowed)

        self.assertEqual(
            ImageCopyrightReview.objects.filter(
                image_candidate=candidate,
            ).count(),
            1,
        )
        self.assertEqual(review.metadata_snapshot, original_snapshot)

    def test_wrong_provider_search_run_is_rejected(self):
        self.search_run.provider = ImageSearchRun.Provider.PIXABAY
        self.search_run.save()

        with self.assertRaises(ValueError):
            persist_wikimedia_candidates(
                self.search_run,
                [self.make_candidate()],
            )

        self.assertEqual(ImageCandidate.objects.count(), 0)

    def test_invalid_candidate_type_is_rejected(self):
        with self.assertRaises(TypeError):
            persist_wikimedia_candidates(
                self.search_run,
                [{"provider_image_id": "123"}],
            )

    def test_empty_provider_image_id_is_rejected(self):
        with self.assertRaises(ValueError):
            persist_wikimedia_candidates(
                self.search_run,
                [self.make_candidate(provider_image_id="")],
            )

        self.assertEqual(ImageCandidate.objects.count(), 0)

    def test_missing_image_url_is_rejected(self):
        candidate = self.make_candidate()
        candidate = WikimediaImageCandidate(
            **{
                **candidate.__dict__,
                "image_url": "",
            }
        )

        with self.assertRaises(ValueError):
            persist_wikimedia_candidates(
                self.search_run,
                [candidate],
            )

        self.assertEqual(ImageCandidate.objects.count(), 0)

    def test_wrong_search_run_type_is_rejected(self):
        with self.assertRaises(TypeError):
            persist_wikimedia_candidates(
                object(),
                [self.make_candidate()],
            )
