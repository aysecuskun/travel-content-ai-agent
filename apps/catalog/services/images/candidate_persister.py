
"""Persist image candidates returned by image providers.

This service stores provider metadata only. It never approves copyright,
commercial use, modification rights, or publication eligibility.

ImageCopyrightReview records are the canonical, immutable audit history.
ImageLicensePolicyEvaluation records the versioned policy evaluation history.
Provider evidence is stored separately in rights_evidence.
"""

from copy import deepcopy

from django.db import transaction

from apps.catalog.models import (
    ImageCandidate,
    ImageLicensePolicyEvaluation,
    ImageSearchRun,
)

from apps.catalog.services.images.license_policy_evaluation_service import (
    evaluate_and_record_license_policy,
)

from .wikimedia_client import WikimediaImageCandidate


PROVIDER_METADATA_FIELDS = (
    "image_url",
    "thumbnail_url",
    "source_page_url",
    "title",
    "photographer_name",
    "rights_holder",
    "license_code",
    "license_name",
    "license_url",
    "attribution_required",
    "attribution_text",
    "width",
    "height",
    "file_format",
    "raw_provider_data",
)

RIGHTS_REVIEW_TRIGGER_FIELDS = (
    "image_url",
    "source_page_url",
    "photographer_name",
    "rights_holder",
    "license_code",
    "license_name",
    "license_url",
    "attribution_required",
    "attribution_text",
)


def _candidate_defaults(candidate):
    """Build safe model defaults from a normalized provider candidate."""
    data = candidate.to_model_defaults()

    return {
        field: data[field]
        for field in PROVIDER_METADATA_FIELDS
        if field in data
    }


def _merge_rights_evidence(existing, incoming):
    """
    Merge provider evidence without accepting provider-supplied audit history.

    Existing legacy previous_reviews data is preserved for backward
    compatibility, but new review history must be stored in
    ImageCopyrightReview records.
    """
    merged = deepcopy(existing) if isinstance(existing, dict) else {}

    incoming_data = (
        deepcopy(incoming)
        if isinstance(incoming, dict)
        else {}
    )

    incoming_data.pop("previous_reviews", None)

    merged.update(incoming_data)

    return merged


def _rights_metadata_changed(image_candidate, defaults, incoming_evidence):
    """Check whether provider updates affect rights-related metadata."""
    for field in RIGHTS_REVIEW_TRIGGER_FIELDS:
        if (
            field in defaults
            and getattr(image_candidate, field) != defaults[field]
        ):
            return True

    if isinstance(incoming_evidence, dict):
        existing_evidence = (
            image_candidate.rights_evidence
            if isinstance(image_candidate.rights_evidence, dict)
            else {}
        )

        existing_has_snapshot = (
            "metadata_snapshot" in existing_evidence
        )
        incoming_has_snapshot = (
            "metadata_snapshot" in incoming_evidence
        )

        if existing_has_snapshot or incoming_has_snapshot:
            if (
                existing_evidence.get("metadata_snapshot")
                != incoming_evidence.get("metadata_snapshot")
            ):
                return True

    return False


def _build_license_policy_snapshot(image_candidate):
    """Build the same metadata snapshot used by the policy evaluation service."""
    return {
        "image_url": image_candidate.image_url,
        "file_hash_sha256": image_candidate.file_hash_sha256,
        "source_page_url": image_candidate.source_page_url,
        "photographer_name": image_candidate.photographer_name,
        "rights_holder": image_candidate.rights_holder,
        "license_code": image_candidate.license_code,
        "license_name": image_candidate.license_name,
        "license_url": image_candidate.license_url,
        "commercial_use_allowed": (
            image_candidate.commercial_use_allowed
        ),
        "modification_allowed": image_candidate.modification_allowed,
        "attribution_required": image_candidate.attribution_required,
        "attribution_text": image_candidate.attribution_text,
        "permission_evidence_url": (
            image_candidate.permission_evidence_url
        ),
        "rights_evidence": image_candidate.rights_evidence,
    }


def _has_current_license_policy_evaluation(image_candidate):
    """
    Return whether the latest policy evaluation matches current metadata.

    A missing or outdated evaluation must be recorded again.
    """
    latest_evaluation = (
        ImageLicensePolicyEvaluation.objects
        .filter(image_candidate=image_candidate)
        .order_by("-created_at", "-pk")
        .first()
    )

    if latest_evaluation is None:
        return False

    current_snapshot = _build_license_policy_snapshot(
        image_candidate
    )

    return (
        latest_evaluation.metadata_snapshot == current_snapshot
    )


def _ensure_license_policy_evaluation(image_candidate):
    """
    Create a policy evaluation only when no current evaluation exists.

    This does not approve or reject the human copyright review.
    """
    if _has_current_license_policy_evaluation(image_candidate):
        return None

    return evaluate_and_record_license_policy(image_candidate)


def _invalidate_copyright_review(image_candidate, image_url_changed):
    """
    Invalidate the current rights decision after relevant metadata changes.

    Historical ImageCopyrightReview records are not modified or deleted.
    """
    image_candidate.copyright_status = (
        ImageCandidate.CopyrightStatus.PENDING
    )
    image_candidate.commercial_use_allowed = None
    image_candidate.modification_allowed = None
    image_candidate.rights_checked_at = None
    image_candidate.copyright_reviewed_at = None
    image_candidate.permission_evidence_url = ""

    warning = (
        "Sağlayıcıdan gelen telif veya kaynak metadata bilgileri değişti. "
        "Önceki telif kararı geçersiz kılındı; yeniden inceleme gerekiyor."
    )

    if image_candidate.copyright_review_note:
        image_candidate.copyright_review_note += f"\n\n{warning}"
    else:
        image_candidate.copyright_review_note = warning

    if image_url_changed:
        image_candidate.selected_for_use = False
        image_candidate.image_role = ""
        image_candidate.display_order = None


@transaction.atomic
def persist_wikimedia_candidates(search_run, candidates):
    """
    Persist Wikimedia candidates for one ImageSearchRun.

    Provider metadata never approves copyright or usage rights.

    When rights-related metadata changes:
    - The current copyright decision is invalidated.
    - Existing ImageCopyrightReview records remain untouched.
    - New provider evidence is stored separately.
    - A changed image URL also clears selection and display settings.
    - A new license policy evaluation is recorded.

    Every new candidate also receives an initial policy evaluation.
    """
    if not isinstance(search_run, ImageSearchRun):
        raise TypeError(
            "search_run bir ImageSearchRun nesnesi olmalıdır."
        )

    if not search_run.pk:
        raise ValueError(
            "search_run önce veritabanına kaydedilmelidir."
        )

    if search_run.provider != ImageSearchRun.Provider.WIKIMEDIA:
        raise ValueError(
            "Bu kayıt servisi yalnızca Wikimedia arama çalışmaları içindir."
        )

    created_count = 0
    updated_count = 0
    evaluated_count = 0

    for candidate in candidates:
        if not isinstance(candidate, WikimediaImageCandidate):
            raise TypeError(
                "Adaylar WikimediaImageCandidate nesnesi olmalıdır."
            )

        if not candidate.provider_image_id:
            raise ValueError(
                "Sağlayıcı görsel kimliği boş olamaz."
            )

        if not candidate.image_url:
            raise ValueError(
                "Görsel URL bilgisi boş olamaz."
            )

        defaults = _candidate_defaults(candidate)

        if not defaults.get("image_url"):
            raise ValueError(
                "Normalize edilmiş görsel URL bilgisi boş olamaz."
            )

        incoming_evidence = (
            candidate.rights_evidence
            if isinstance(candidate.rights_evidence, dict)
            else {}
        )

        image_candidate, created = ImageCandidate.objects.get_or_create(
            search_run=search_run,
            provider_image_id=candidate.provider_image_id,
            defaults=defaults,
        )

        if created:
            image_candidate.rights_evidence = _merge_rights_evidence(
                {},
                incoming_evidence,
            )
            image_candidate.save(
                update_fields=[
                    "rights_evidence",
                    "updated_at",
                ]
            )

            _ensure_license_policy_evaluation(image_candidate)
            evaluated_count += 1
            created_count += 1
            continue

        image_url_changed = (
            image_candidate.image_url != defaults["image_url"]
        )

        rights_changed = _rights_metadata_changed(
            image_candidate,
            defaults,
            incoming_evidence,
        )

        # Apply the latest provider metadata.
        for field, value in defaults.items():
            setattr(image_candidate, field, value)

        image_candidate.rights_evidence = _merge_rights_evidence(
            image_candidate.rights_evidence,
            incoming_evidence,
        )

        update_fields = [
            *defaults.keys(),
            "rights_evidence",
            "updated_at",
        ]

        if rights_changed:
            _invalidate_copyright_review(
                image_candidate,
                image_url_changed,
            )

            update_fields.extend([
                "copyright_status",
                "commercial_use_allowed",
                "modification_allowed",
                "rights_checked_at",
                "copyright_reviewed_at",
                "permission_evidence_url",
                "copyright_review_note",
            ])

            if image_url_changed:
                update_fields.extend([
                    "selected_for_use",
                    "image_role",
                    "display_order",
                ])

        image_candidate.save(
            update_fields=list(dict.fromkeys(update_fields))
        )

        # New metadata, missing evaluations, or stale snapshots
        # trigger a fresh immutable policy evaluation.
        evaluation = _ensure_license_policy_evaluation(
            image_candidate
        )

        if evaluation is not None:
            evaluated_count += 1

        updated_count += 1

    return {
        "created": created_count,
        "updated": updated_count,
        "total": created_count + updated_count,
        "evaluated": evaluated_count,
    }
