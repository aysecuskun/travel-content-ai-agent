
"""Human review workflow for possible duplicate discovery candidates."""

from dataclasses import dataclass

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.catalog.models import (
    DiscoveryCandidateReview,
    DiscoveryEvidence,
    DiscoverySourceResult,
)


ALLOWED_EVIDENCE_FIELDS = {
    "source_result_id",
    "source_type",
    "evidence_type",
    "supports_criterion",
    "source_name",
    "source_url",
    "source_title",
    "evidence_text",
    "observed_data",
    "reliability_score",
    "evidence_confidence",
    "collected_at",
}


@dataclass(frozen=True)
class CandidateReviewResult:
    """Result of a candidate review decision."""

    review: DiscoveryCandidateReview
    evidence_created_count: int = 0


def _load_pending_review(review):
    """Load and lock a pending review record."""

    if not isinstance(review, DiscoveryCandidateReview):
        raise TypeError(
            "review bir DiscoveryCandidateReview nesnesi olmalıdır."
        )

    if not review.pk:
        raise ValidationError(
            "Kaydedilmemiş bir inceleme kaydı kullanılamaz."
        )

    try:
        locked_review = (
            DiscoveryCandidateReview.objects
            .select_for_update()
            .select_related(
                "discovery_run",
                "matched_catalog_item",
            )
            .get(pk=review.pk)
        )
    except DiscoveryCandidateReview.DoesNotExist:
        raise ValidationError(
            "Aday inceleme kaydı bulunamadı."
        )

    if locked_review.status != DiscoveryCandidateReview.Status.PENDING:
        raise ValidationError(
            "Yalnızca bekleyen aday incelemeleri karara bağlanabilir."
        )

    return locked_review


def _prepare_snapshot_evidence(review, evidence_data):
    """Validate snapshot evidence and build a DiscoveryEvidence instance."""

    if not isinstance(evidence_data, dict):
        raise ValidationError(
            "Aday snapshot içindeki her kanıt bir nesne olmalıdır."
        )

    unknown_fields = set(evidence_data) - ALLOWED_EVIDENCE_FIELDS

    if unknown_fields:
        raise ValidationError(
            "Bilinmeyen kanıt alanları: "
            + ", ".join(sorted(unknown_fields))
        )

    values = dict(evidence_data)
    source_result_id = values.pop("source_result_id", None)

    source_result = None

    if source_result_id is not None:
        if (
            isinstance(source_result_id, bool)
            or not isinstance(source_result_id, int)
            or source_result_id <= 0
        ):
            raise ValidationError(
                "source_result_id pozitif bir tam sayı olmalıdır."
            )

        source_result = (
            DiscoverySourceResult.objects
            .select_for_update()
            .filter(
                pk=source_result_id,
                discovery_run=review.discovery_run,
            )
            .first()
        )

        if source_result is None:
            raise ValidationError(
                "Kanıt kaynağı bulunamadı veya başka bir keşif "
                "çalışmasına ait."
            )

    source_name = values.get("source_name")

    if not isinstance(source_name, str) or not source_name.strip():
        raise ValidationError(
            "Kanıtın source_name alanı boş olamaz."
        )

    evidence = DiscoveryEvidence(
        discovery_run=review.discovery_run,
        catalog_item=review.matched_catalog_item,
        source_result=source_result,
        **values,
    )

    evidence.full_clean()
    return evidence


def _evidence_already_exists(evidence):
    """Prevent an exact duplicate evidence record."""

    lookup = {
        "discovery_run": evidence.discovery_run,
        "catalog_item": evidence.catalog_item,
        "source_result": evidence.source_result,
        "source_type": evidence.source_type,
        "source_name": evidence.source_name,
        "source_url": evidence.source_url,
        "source_title": evidence.source_title,
        "evidence_type": evidence.evidence_type,
        "supports_criterion": evidence.supports_criterion,
        "evidence_text": evidence.evidence_text,
        "observed_data": evidence.observed_data,
        "reliability_score": evidence.reliability_score,
        "evidence_confidence": evidence.evidence_confidence,
        "collected_at": evidence.collected_at,
    }

    return DiscoveryEvidence.objects.filter(**lookup).exists()


def _persist_snapshot_evidence(review):
    """Validate and persist all evidence stored in the candidate snapshot."""

    snapshot = review.candidate_snapshot

    if not isinstance(snapshot, dict):
        raise ValidationError(
            "Aday snapshot verisi geçerli bir nesne olmalıdır."
        )

    candidate_item_type = snapshot.get("item_type")

    if candidate_item_type != review.matched_catalog_item.item_type:
        raise ValidationError(
            "Aday türü ile eşleşen katalog kaydının türü uyuşmuyor."
        )

    run_item_type = review.discovery_run.item_type

    if (
        run_item_type != review.discovery_run.ItemType.ALL
        and run_item_type != candidate_item_type
    ):
        raise ValidationError(
            "Aday türü keşif çalışmasının türüyle uyuşmuyor."
        )

    evidences = snapshot.get("evidence")

    if not isinstance(evidences, list) or not evidences:
        raise ValidationError(
            "Onay için snapshot içinde en az bir kanıt bulunmalıdır."
        )

    created_count = 0

    for evidence_data in evidences:
        evidence = _prepare_snapshot_evidence(
            review,
            evidence_data,
        )

        if _evidence_already_exists(evidence):
            continue

        evidence.save()
        created_count += 1

    return created_count

@transaction.atomic
def ensure_approved_candidate_review_evidence(*, discovery_run):
    """
    Materialize evidence for already-approved candidate reviews.

    This also repairs approved reviews whose status was changed directly
    without going through approve_candidate_review().
    Existing evidence is not duplicated.
    """

    from apps.catalog.models import DiscoveryRun

    if not isinstance(discovery_run, DiscoveryRun):
        raise TypeError(
            "discovery_run bir DiscoveryRun nesnesi olmalıdır."
        )

    if not discovery_run.pk:
        raise ValidationError(
            "Kaydedilmemiş bir DiscoveryRun kullanılamaz."
        )

    reviews = (
        DiscoveryCandidateReview.objects
        .select_for_update()
        .select_related(
            "discovery_run",
            "matched_catalog_item",
        )
        .filter(
            discovery_run=discovery_run,
            status=DiscoveryCandidateReview.Status.APPROVED,
        )
        .order_by("pk")
    )

    created_count = 0

    for review in reviews:
        created_count += _persist_snapshot_evidence(review)

    return created_count


@transaction.atomic
def approve_candidate_review(*, review, review_note=""):
    """
    Approve a possible duplicate candidate.

    Snapshot evidence is validated and attached to the matched catalog item.
    Existing catalog item attributes are not modified.
    """

    if not isinstance(review_note, str):
        raise ValidationError(
            "İnceleme notu metin olmalıdır."
        )

    locked_review = _load_pending_review(review)

    evidence_created_count = _persist_snapshot_evidence(
        locked_review
    )

    locked_review.status = DiscoveryCandidateReview.Status.APPROVED
    locked_review.review_note = review_note.strip()
    locked_review.reviewed_at = timezone.now()

    locked_review.save(
        update_fields=[
            "status",
            "review_note",
            "reviewed_at",
        ]
    )

    return CandidateReviewResult(
        review=locked_review,
        evidence_created_count=evidence_created_count,
    )


@transaction.atomic
def reject_candidate_review(*, review, review_note):
    """
    Reject a possible duplicate candidate.

    Rejection preserves the candidate snapshot and does not create evidence.
    """

    if not isinstance(review_note, str) or not review_note.strip():
        raise ValidationError(
            "Adayı reddetmek için inceleme gerekçesi zorunludur."
        )

    locked_review = _load_pending_review(review)

    locked_review.status = DiscoveryCandidateReview.Status.REJECTED
    locked_review.review_note = review_note.strip()
    locked_review.reviewed_at = timezone.now()

    locked_review.save(
        update_fields=[
            "status",
            "review_note",
            "reviewed_at",
        ]
    )

    return CandidateReviewResult(
        review=locked_review,
        evidence_created_count=0,
    )
