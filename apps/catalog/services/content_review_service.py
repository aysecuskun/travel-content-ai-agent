"""Controlled, auditable human review for generated content drafts."""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.catalog.models import ContentDraft, ContentDraftReview


class ContentDraftReviewError(ValidationError):
    """Raised when a content-draft review cannot be completed."""


def _validate_reviewer(reviewer):
    if (
        reviewer is None
        or not getattr(reviewer, "is_authenticated", False)
        or not getattr(reviewer, "is_active", False)
        or not getattr(reviewer, "is_staff", False)
    ):
        raise ContentDraftReviewError(
            "İçerik incelemesi için aktif ve yönetici yetkisine sahip bir kullanıcı gereklidir."
        )


def _content_snapshot(draft):
    return {
        "version": draft.version,
        "story": draft.story,
        "legends": draft.legends,
        "why_visit": draft.why_visit,
        "visitor_tips": draft.visitor_tips,
        "source_references": draft.source_references,
        "generation_model": draft.generation_model,
        "prompt_version": draft.prompt_version,
    }


@transaction.atomic
def review_content_draft(*, content_draft, reviewed_by, decision, review_note=""):
    """Record a human decision without granting publication permission."""
    _validate_reviewer(reviewed_by)
    allowed = {
        ContentDraftReview.Decision.APPROVED,
        ContentDraftReview.Decision.REJECTED,
        ContentDraftReview.Decision.CHANGES_REQUESTED,
    }
    if decision not in allowed:
        raise ContentDraftReviewError("Geçersiz içerik inceleme kararı.")

    note = (review_note or "").strip()
    if decision in {
        ContentDraftReview.Decision.REJECTED,
        ContentDraftReview.Decision.CHANGES_REQUESTED,
    } and not note:
        raise ContentDraftReviewError("Ret ve revizyon kararları için gerekçe zorunludur.")

    draft_pk = getattr(content_draft, "pk", None)
    if not draft_pk:
        raise ContentDraftReviewError("Kaydedilmiş bir içerik taslağı gereklidir.")

    try:
        draft = ContentDraft.objects.select_for_update().get(pk=draft_pk)
    except ContentDraft.DoesNotExist:
        raise ContentDraftReviewError("İncelenecek içerik taslağı bulunamadı.")

    if draft.status != ContentDraft.Status.PENDING_REVIEW:
        raise ContentDraftReviewError("Yalnızca insan incelemesi bekleyen taslaklar karara bağlanabilir.")

    review = ContentDraftReview.objects.create(
        content_draft=draft,
        reviewed_by=reviewed_by,
        decision=decision,
        review_note=note,
        content_snapshot=_content_snapshot(draft),
    )
    status_by_decision = {
        ContentDraftReview.Decision.APPROVED: ContentDraft.Status.APPROVED,
        ContentDraftReview.Decision.REJECTED: ContentDraft.Status.REJECTED,
        ContentDraftReview.Decision.CHANGES_REQUESTED: ContentDraft.Status.NEEDS_REVISION,
    }
    draft.status = status_by_decision[decision]
    draft.review_note = note
    draft.reviewed_at = timezone.now()
    draft.save(update_fields=["status", "review_note", "reviewed_at", "updated_at"])
    return review
