
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.catalog.models import (
    ImageCandidate,
    ImageCopyrightReview,
)


class ImageCopyrightReviewError(ValidationError):
    """Raised when an image copyright review cannot be completed."""


def _validate_reviewer(reviewed_by):
    """
    Only active, authenticated staff users may review image rights.

    Being logged in alone is not sufficient authorization.
    """
    if (
        reviewed_by is None
        or not getattr(reviewed_by, "is_authenticated", False)
        or not getattr(reviewed_by, "is_active", False)
        or not getattr(reviewed_by, "is_staff", False)
    ):
        raise ImageCopyrightReviewError(
            "Telif incelemesi için aktif ve yönetici yetkisine sahip "
            "bir kullanıcı gereklidir."
        )


def _validate_approval(candidate):
    """Validate the minimum metadata required for an approval decision."""
    errors = []

    if candidate.commercial_use_allowed is not True:
        errors.append(
            "Ticari kullanım izni açıkça doğrulanmalıdır."
        )

    if candidate.modification_allowed is not True:
        errors.append(
            "Görseli değiştirme izni açıkça doğrulanmalıdır."
        )

    if candidate.attribution_required is None:
        errors.append(
            "Atıf gerekip gerekmediği belirlenmelidir."
        )

    attribution_text = (
        candidate.attribution_text or ""
    ).strip()

    if (
        candidate.attribution_required is True
        and not attribution_text
    ):
        errors.append(
            "Atıf gerekiyorsa atıf metni girilmelidir."
        )

    if not candidate.source_page_url:
        errors.append(
            "Orijinal kaynak sayfası bulunmalıdır."
        )

    has_license_evidence = bool(
        candidate.license_name
        and candidate.license_url
    )

    has_permission_evidence = bool(
        candidate.permission_evidence_url
    )

    if not (
        has_license_evidence
        or has_permission_evidence
    ):
        errors.append(
            "Lisans adı ve bağlantısı veya izin kanıtı bağlantısı "
            "bulunmalıdır."
        )

    if errors:
        raise ImageCopyrightReviewError(errors)


@transaction.atomic
def review_image_copyright(
    image_candidate,
    reviewed_by,
    decision,
    review_note="",
):
    """
    Create an immutable copyright review record.

    Approval and rejection decisions:
    - Require an active staff reviewer.
    - Preserve previous ImageCopyrightReview records.
    - Snapshot the current rights metadata.
    - Do not change image selection.
    - Update the candidate's current review status.
    """

    _validate_reviewer(reviewed_by)

    if decision not in (
        ImageCopyrightReview.Decision.APPROVED,
        ImageCopyrightReview.Decision.REJECTED,
    ):
        raise ImageCopyrightReviewError(
            "Geçersiz telif inceleme kararı."
        )

    review_note = (review_note or "").strip()

    if (
        decision == ImageCopyrightReview.Decision.REJECTED
        and not review_note
    ):
        raise ImageCopyrightReviewError(
            "Ret kararı için inceleme gerekçesi zorunludur."
        )

    candidate_pk = getattr(image_candidate, "pk", None)

    if not candidate_pk:
        raise ImageCopyrightReviewError(
            "Kaydedilmiş bir görsel adayı gereklidir."
        )

    try:
        candidate = (
            ImageCandidate.objects
            .select_for_update()
            .get(pk=candidate_pk)
        )
    except ImageCandidate.DoesNotExist:
        raise ImageCopyrightReviewError(
            "İncelenecek görsel adayı artık mevcut değil."
        )

    if decision == ImageCopyrightReview.Decision.APPROVED:
        _validate_approval(candidate)

    reviewed_at = timezone.now()

    # Capture the exact metadata state used for this decision.
    metadata_snapshot = candidate.get_rights_metadata_snapshot()

    review = ImageCopyrightReview.objects.create(
        image_candidate=candidate,
        reviewed_by=reviewed_by,
        decision=decision,
        commercial_use_allowed=(
            candidate.commercial_use_allowed is True
        ),
        modification_allowed=(
            candidate.modification_allowed is True
        ),
        attribution_required=(
            candidate.attribution_required is True
        ),
        attribution_text=candidate.attribution_text or "",
        license_code=candidate.license_code,
        license_name=candidate.license_name,
        license_url=candidate.license_url,
        source_page_url=candidate.source_page_url,
        permission_evidence_url=(
            candidate.permission_evidence_url
        ),
        metadata_snapshot=metadata_snapshot,
        review_note=review_note,
    )

    candidate.copyright_status = decision
    candidate.copyright_review_note = review_note
    candidate.copyright_reviewed_at = reviewed_at
    candidate.rights_checked_at = reviewed_at

    candidate.save(
        update_fields=[
            "copyright_status",
            "copyright_review_note",
            "copyright_reviewed_at",
            "rights_checked_at",
            "updated_at",
        ]
    )

    return review
