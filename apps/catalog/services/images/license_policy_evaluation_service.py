
"""Persist immutable image license policy evaluations."""

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.catalog.models import (
    ImageCandidate,
    ImageLicensePolicyEvaluation,
)

from apps.catalog.services.images.license_policy import (
    evaluate_license,
)


class ImageLicensePolicyEvaluationError(ValidationError):
    """Raised when a license policy evaluation cannot be recorded."""


def _build_metadata_snapshot(candidate):
    """Use the candidate's canonical rights metadata snapshot."""
    return candidate.get_rights_metadata_snapshot()


@transaction.atomic
def evaluate_and_record_license_policy(image_candidate):
    """
    Evaluate an image candidate and persist the policy result.

    This function does not approve or reject the image's human
    copyright review status. It only records the policy evaluation.
    Every invocation creates a new immutable evaluation record.
    """
    if not isinstance(image_candidate, ImageCandidate):
        raise ImageLicensePolicyEvaluationError(
            "Geçerli bir ImageCandidate nesnesi verilmelidir."
        )

    if image_candidate.pk is None:
        raise ImageLicensePolicyEvaluationError(
            "Kaydedilmemiş görsel adayı değerlendirilemez."
        )

    try:
        candidate = (
            ImageCandidate.objects
            .select_for_update()
            .get(pk=image_candidate.pk)
        )
    except ImageCandidate.DoesNotExist as exc:
        raise ImageLicensePolicyEvaluationError(
            "Görsel adayı veritabanında bulunamadı."
        ) from exc

    result = evaluate_license(
        license_code=candidate.license_code,
        commercial_use_allowed=candidate.commercial_use_allowed,
        modification_allowed=candidate.modification_allowed,
        attribution_required=candidate.attribution_required,
        permission_evidence_url=candidate.permission_evidence_url,
    )

    evaluation = ImageLicensePolicyEvaluation.objects.create(
        image_candidate=candidate,
        policy_code=result.policy_code,
        policy_version=result.policy_version,
        decision=result.decision,
        commercial_use_allowed=result.commercial_use_allowed,
        modification_allowed=result.modification_allowed,
        attribution_required=result.attribution_required,
        reasons=list(result.reasons),
        metadata_snapshot=_build_metadata_snapshot(candidate),
    )

    return evaluation
