from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.catalog.models import ContentDraft, ContentDraftReview, DiscoveryRun
from apps.catalog.services.content_review_service import (
    ContentDraftReviewError, review_content_draft,
)


class ContentDraftHumanReviewTests(TestCase):
    def setUp(self):
        run = DiscoveryRun.objects.create(name="Review test")
        self.draft = ContentDraft.objects.create(
            discovery_run=run, story="Test story",
            status=ContentDraft.Status.PENDING_REVIEW,
        )
        self.reviewer = get_user_model().objects.create_user(
            username="content-reviewer", password="test-password",
            is_active=True, is_staff=True,
        )

    def review(self, decision, note=""):
        return review_content_draft(
            content_draft=self.draft, reviewed_by=self.reviewer,
            decision=decision, review_note=note,
        )

    def test_approval_is_recorded_with_snapshot_and_reviewer(self):
        review = self.review(ContentDraftReview.Decision.APPROVED, "Kontrol edildi.")
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.status, ContentDraft.Status.APPROVED)
        self.assertEqual(review.reviewed_by, self.reviewer)
        self.assertEqual(review.content_snapshot["story"], "Test story")

    def test_rejection_requires_reason(self):
        with self.assertRaises(ContentDraftReviewError):
            self.review(ContentDraftReview.Decision.REJECTED)
        self.assertFalse(ContentDraftReview.objects.exists())

    def test_revision_request_requires_reason(self):
        with self.assertRaises(ContentDraftReviewError):
            self.review(ContentDraftReview.Decision.CHANGES_REQUESTED)

    def test_revision_request_is_recorded(self):
        self.review(ContentDraftReview.Decision.CHANGES_REQUESTED, "Kaynak eklenmeli.")
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.status, ContentDraft.Status.NEEDS_REVISION)

    def test_non_staff_user_cannot_review(self):
        user = get_user_model().objects.create_user(
            username="ordinary", password="test-password",
            is_active=True, is_staff=False,
        )
        with self.assertRaises(ContentDraftReviewError):
            review_content_draft(
                content_draft=self.draft, reviewed_by=user,
                decision=ContentDraftReview.Decision.APPROVED,
            )

    def test_inactive_staff_user_cannot_review(self):
        user = get_user_model().objects.create_user(
            username="inactive", password="test-password",
            is_active=False, is_staff=True,
        )
        with self.assertRaises(ContentDraftReviewError):
            review_content_draft(
                content_draft=self.draft, reviewed_by=user,
                decision=ContentDraftReview.Decision.APPROVED,
            )

    def test_decision_cannot_be_repeated_on_resolved_draft(self):
        self.review(ContentDraftReview.Decision.APPROVED)
        with self.assertRaises(ContentDraftReviewError):
            self.review(ContentDraftReview.Decision.REJECTED, "Late rejection")
        self.assertEqual(ContentDraftReview.objects.count(), 1)

    def test_review_history_is_immutable(self):
        review = self.review(ContentDraftReview.Decision.APPROVED)
        review.review_note = "tampered"
        with self.assertRaises(ValueError):
            review.save()
        with self.assertRaises(ValueError):
            review.delete()
