
"""Persist image candidates returned by image providers.

This service stores provider metadata only. It never approves copyright,
commercial use, modification rights, or publication eligibility.
"""

from copy import deepcopy

from django.db import transaction
from django.utils import timezone

from apps.catalog.models import ImageCandidate, ImageSearchRun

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

# Changes to these fields require a new copyright review.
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
    """
    merged = (
        deepcopy(existing)
        if isinstance(existing, dict)
        else {}
    )

    previous_reviews = merged.get("previous_reviews")

    incoming_data = (
        deepcopy(incoming)
        if isinstance(incoming, dict)
        else {}
    )

    # This field is internal audit history.
    # Providers must never create or overwrite it.
    incoming_data.pop("previous_reviews", None)

    merged.update(incoming_data)

    if isinstance(previous_reviews, list):
        merged["previous_reviews"] = previous_reviews
    else:
        merged.pop("previous_reviews", None)

    return merged


def _rights_metadata_changed(image_candidate, defaults, incoming_evidence):
    """Check whether provider updates affect previously reviewed rights."""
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
            existing_snapshot = existing_evidence.get(
                "metadata_snapshot"
            )
            incoming_snapshot = incoming_evidence.get(
                "metadata_snapshot"
            )

            if existing_snapshot != incoming_snapshot:
                return True

    return False


def _archive_previous_rights_review(image_candidate):
    """Archive the previous rights decision before invalidating it."""
    evidence = (
        deepcopy(image_candidate.rights_evidence)
        if isinstance(image_candidate.rights_evidence, dict)
        else {}
    )

    history = evidence.get("previous_reviews", [])
    if not isinstance(history, list):
        history = []
    else:
        history = deepcopy(history)

    # Do not include the history list inside its own archived snapshot.
    provider_evidence = deepcopy(evidence)
    provider_evidence.pop("previous_reviews", None)

    previous_review = {
        "archived_at": timezone.now().isoformat(),
        "copyright_status": image_candidate.copyright_status,
        "commercial_use_allowed": (
            image_candidate.commercial_use_allowed
        ),
        "modification_allowed": image_candidate.modification_allowed,
        "permission_evidence_url": (
            image_candidate.permission_evidence_url
        ),
        "rights_checked_at": (
            image_candidate.rights_checked_at.isoformat()
            if image_candidate.rights_checked_at
            else None
        ),
        "copyright_reviewed_at": (
            image_candidate.copyright_reviewed_at.isoformat()
            if image_candidate.copyright_reviewed_at
            else None
        ),
        "copyright_review_note": image_candidate.copyright_review_note,
        "metadata_snapshot": deepcopy(
            evidence.get("metadata_snapshot")
        ),
        "provider_evidence": provider_evidence,
    }

    history.append(previous_review)
    evidence["previous_reviews"] = history

    image_candidate.rights_evidence = evidence


def _invalidate_copyright_review(image_candidate, image_url_changed):
    """Invalidate previous rights decisions after relevant metadata changes."""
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
        "Önceki telif onayı geçersiz kılındı; yeniden inceleme gerekiyor. "
        "Önceki inceleme ve kanıt bilgileri rights_evidence geçmişinde "
        "saklanmıştır."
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

    Existing editorial decisions are preserved unless the actual image
    or rights-related provider metadata changes.

    Previous rights decisions and evidence are archived before invalidation.
    Provider metadata can never approve copyright or usage rights.
    """
    if not isinstance(search_run, ImageSearchRun):
        raise TypeError("search_run bir ImageSearchRun nesnesi olmalıdır.")

    if not search_run.pk:
        raise ValueError("search_run önce veritabanına kaydedilmelidir.")

    if search_run.provider != ImageSearchRun.Provider.WIKIMEDIA:
        raise ValueError(
            "Bu kayıt servisi yalnızca Wikimedia arama çalışmaları içindir."
        )

    created_count = 0
    updated_count = 0

    for candidate in candidates:
        if not isinstance(candidate, WikimediaImageCandidate):
            raise TypeError(
                "Adaylar WikimediaImageCandidate nesnesi olmalıdır."
            )

        if not candidate.provider_image_id:
            raise ValueError("Sağlayıcı görsel kimliği boş olamaz.")

        if not candidate.image_url:
            raise ValueError("Görsel URL bilgisi boş olamaz.")

        defaults = _candidate_defaults(candidate)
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
            # Provider metadata cannot create internal audit history.
            image_candidate.rights_evidence = _merge_rights_evidence(
                {},
                incoming_evidence,
            )
            image_candidate.save(
                update_fields=["rights_evidence", "updated_at"]
            )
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

        if rights_changed:
            _archive_previous_rights_review(image_candidate)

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
        updated_count += 1

    return {
        "created": created_count,
        "updated": updated_count,
        "total": created_count + updated_count,
    }
