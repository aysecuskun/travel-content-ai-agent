
"""Persist immutable Copyright Agent assessment records.

Consumes a validated ImageEvidencePackage and its CopyrightAssessment.
Does not collect evidence, repeat rights verification, perform human review
or authorize publication.
"""

import hashlib
import hmac
import json
import re

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.catalog.contracts.images.image_evidence_package import (
    ImageEvidencePackage,
)
from apps.catalog.contracts.copyright.copyright_assessment import (
    CopyrightAssessment as CopyrightAssessmentContract,
)
from apps.catalog.models import (
    CopyrightAssessment,
    ImageCandidate,
    ImageRightsEvidence,
    ImageRightsVerification,
)


class CopyrightAssessmentServiceError(ValidationError):
    """Raised when a Copyright Agent assessment cannot be persisted."""


def _canonical_json(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def _calculate_assessment_hash(payload):
    return hashlib.sha256(
        _canonical_json(payload).encode("utf-8")
    ).hexdigest()


def _validate_assessment_hash(assessment):
    if not re.fullmatch(
        r"[a-fA-F0-9]{64}",
        assessment.assessment_hash or "",
    ):
        raise CopyrightAssessmentServiceError(
            "Geçerli bir değerlendirme SHA-256 özeti gereklidir."
        )

    payload = {
        "candidate_id": assessment.candidate_id,
        "recommendation": assessment.recommendation,
        "risk_level": assessment.risk_level,
        "review_required": assessment.review_required,
        "publication_allowed": assessment.publication_allowed,
        "checks": [
            check.model_dump(mode="json")
            for check in assessment.checks
        ],
        "findings": [
            finding.model_dump(mode="json")
            for finding in assessment.findings
        ],
        "evidence_ids": assessment.evidence_ids,
        "agent_name": assessment.agent_name,
        "agent_version": assessment.agent_version,
        "policy_version": assessment.policy_version,
    }

    expected_hash = _calculate_assessment_hash(payload)

    if not hmac.compare_digest(
        assessment.assessment_hash,
        expected_hash,
    ):
        raise CopyrightAssessmentServiceError(
            "Değerlendirme hash değeri içerikle eşleşmiyor."
        )


def _get_latest_verification(candidate):
    return (
        ImageRightsVerification.objects
        .filter(image_candidate=candidate)
        .order_by("-verified_at", "-pk")
        .first()
    )


def _get_verification_snapshot_ids(verification):
    snapshot = verification.evidence_snapshot

    if not isinstance(snapshot, list):
        raise CopyrightAssessmentServiceError(
            "Teknik doğrulama evidence_snapshot alanı geçerli değil."
        )

    evidence_ids = set()

    for item in snapshot:
        if not isinstance(item, dict):
            raise CopyrightAssessmentServiceError(
                "Teknik doğrulama snapshot içerisinde geçersiz kayıt var."
            )

        evidence_id = item.get("evidence_id")

        if (
            not isinstance(evidence_id, int)
            or isinstance(evidence_id, bool)
            or evidence_id <= 0
        ):
            raise CopyrightAssessmentServiceError(
                "Teknik doğrulama snapshot içerisinde geçersiz kanıt kimliği var."
            )

        if evidence_id in evidence_ids:
            raise CopyrightAssessmentServiceError(
                "Teknik doğrulama snapshot içerisinde yinelenen kanıt kimliği var."
            )

        evidence_ids.add(evidence_id)

    return evidence_ids


def _validate_package_metadata(candidate, package):
    """Ensure package metadata still represents the current candidate."""

    expected = {
        "image_url": candidate.image_url,
        "file_hash_sha256": candidate.file_hash_sha256 or None,
        "width": candidate.width,
        "height": candidate.height,
        "file_format": candidate.file_format or None,
        "provider": candidate.search_run.provider,
        "provider_image_id": candidate.provider_image_id,
        "source_page_url": candidate.source_page_url,
        "title": candidate.title or "",
        "photographer_name": candidate.photographer_name or None,
        "rights_holder": candidate.rights_holder or None,
        "license_code": candidate.license_code or None,
        "license_name": candidate.license_name or None,
        "license_url": candidate.license_url or None,
        "attribution_required": candidate.attribution_required,
        "attribution_text": candidate.attribution_text or "",
        "commercial_use_allowed": candidate.commercial_use_allowed,
        "modification_allowed": candidate.modification_allowed,
        "permission_evidence_url": (
            candidate.permission_evidence_url or None
        ),
    }

    actual = {
        "image_url": package.image.image_url,
        "file_hash_sha256": package.image.file_hash_sha256,
        "width": package.image.width,
        "height": package.image.height,
        "file_format": package.image.file_format,
        "provider": package.source.provider,
        "provider_image_id": package.source.provider_image_id,
        "source_page_url": package.source.source_page_url,
        "title": package.source.title,
        "photographer_name": package.creator.photographer_name,
        "rights_holder": package.creator.rights_holder,
        "license_code": package.license.code,
        "license_name": package.license.name,
        "license_url": package.license.url,
        "attribution_required": package.attribution.required,
        "attribution_text": package.attribution.text,
        "commercial_use_allowed": (
            package.reported_permissions.commercial_use_allowed
        ),
        "modification_allowed": (
            package.reported_permissions.modification_allowed
        ),
        "permission_evidence_url": (
            package.reported_permissions.permission_evidence_url
        ),
    }

    if actual != expected:
        raise CopyrightAssessmentServiceError(
            "Kanıt paketi metadata bilgileri güncel görsel adayıyla "
            "eşleşmiyor. Yeni kanıt paketi oluşturulmalıdır."
        )


def _validate_package_against_verification(
    candidate,
    package,
    verification,
):
    """Ensure the package still represents the exact verification snapshot."""

    if package.candidate_id != candidate.pk:
        raise CopyrightAssessmentServiceError(
            "Kanıt paketi farklı bir görsel adayına ait."
        )

    _validate_package_metadata(candidate, package)

    try:
        current_metadata = candidate.get_rights_metadata_snapshot()
    except (AttributeError, TypeError, ValueError) as exc:
        raise CopyrightAssessmentServiceError(
            "Görsel metadata snapshot bilgisi alınamadı."
        ) from exc

    if verification.metadata_snapshot != current_metadata:
        raise CopyrightAssessmentServiceError(
            "Teknik doğrulama güncel görsel metadata bilgisiyle eşleşmiyor."
        )

    if package.preliminary_assessment.decision != verification.decision:
        raise CopyrightAssessmentServiceError(
            "Paketin ön doğrulama kararı teknik doğrulama kaydıyla eşleşmiyor."
        )

    if (
        package.preliminary_assessment.verifier_version
        != verification.verifier_version
    ):
        raise CopyrightAssessmentServiceError(
            "Paketin doğrulayıcı sürümü teknik doğrulama kaydıyla eşleşmiyor."
        )

    if (
        package.preliminary_assessment.policy_version
        != verification.policy_version
    ):
        raise CopyrightAssessmentServiceError(
            "Paketin politika sürümü teknik doğrulama kaydıyla eşleşmiyor."
        )

    if package.preliminary_assessment.reasons != verification.reasons:
        raise CopyrightAssessmentServiceError(
            "Paketin ön doğrulama gerekçeleri teknik doğrulama kaydıyla eşleşmiyor."
        )

    snapshot_ids = _get_verification_snapshot_ids(verification)

    package_ids = [
        record.evidence_id
        for record in package.evidence.records
    ]

    if len(package_ids) != len(set(package_ids)):
        raise CopyrightAssessmentServiceError(
            "Kanıt paketinde yinelenen kanıt kimliği bulundu."
        )

    if set(package_ids) != snapshot_ids:
        raise CopyrightAssessmentServiceError(
            "Kanıt paketi teknik doğrulama snapshot'ıyla eşleşmiyor."
        )

    current_evidence_ids = set(
        ImageRightsEvidence.objects
        .filter(image_candidate=candidate)
        .values_list("pk", flat=True)
    )

    if current_evidence_ids != snapshot_ids:
        raise CopyrightAssessmentServiceError(
            "Güncel kanıt kayıtları son teknik doğrulama snapshot'ıyla eşleşmiyor. "
            "Önce hak doğrulaması ve kanıt paketi yeniden oluşturulmalıdır."
        )

    snapshot_by_id = {
        item["evidence_id"]: item
        for item in verification.evidence_snapshot
    }

    for record in package.evidence.records:
        snapshot_record = snapshot_by_id[record.evidence_id]

        expected_values = {
            "evidence_type": snapshot_record.get("evidence_type"),
            "source_url": snapshot_record.get("source_url") or "",
            "source_name": snapshot_record.get("source_name") or "",
            "collection_status": snapshot_record.get("collection_status"),
            "content_sha256": (
                snapshot_record.get("content_sha256") or None
            ),
            "evidence_sha256": snapshot_record.get("evidence_sha256"),
            "integrity_valid": snapshot_record.get("integrity_valid"),
            "usable_for_verification": (
                snapshot_record.get("usable_for_verification")
            ),
            "claims": snapshot_record.get("claims") or {},
        }

        actual_values = {
            "evidence_type": record.evidence_type,
            "source_url": record.source_url or "",
            "source_name": record.source_name or "",
            "collection_status": record.collection_status,
            "content_sha256": record.content_sha256 or None,
            "evidence_sha256": record.evidence_sha256,
            "integrity_valid": record.integrity_valid,
            "usable_for_verification": record.usable_for_verification,
            "claims": record.claims or {},
        }

        if actual_values != expected_values:
            raise CopyrightAssessmentServiceError(
                "Kanıt paketi içeriği teknik doğrulama snapshot'ıyla eşleşmiyor."
            )


@transaction.atomic
def persist_copyright_assessment(package, assessment):
    """Persist one immutable assessment for the current candidate state.

    This service records an agent recommendation only.
    Human review remains separate and publication is never authorized.
    """

    if not isinstance(package, ImageEvidencePackage):
        raise CopyrightAssessmentServiceError(
            "Geçerli bir ImageEvidencePackage nesnesi gereklidir."
        )

    if not isinstance(assessment, CopyrightAssessmentContract):
        raise CopyrightAssessmentServiceError(
            "Geçerli bir CopyrightAssessment sözleşmesi gereklidir."
        )

    if package.candidate_id != assessment.candidate_id:
        raise CopyrightAssessmentServiceError(
            "Kanıt paketi ile değerlendirme farklı görsel adaylarına ait."
        )

    if assessment.review_required is not True:
        raise CopyrightAssessmentServiceError(
            "Copyright Agent değerlendirmesinde insan incelemesi zorunludur."
        )

    if assessment.publication_allowed is not False:
        raise CopyrightAssessmentServiceError(
            "Copyright Agent yayın izni veremez."
        )

    _validate_assessment_hash(assessment)

    try:
        candidate = (
            ImageCandidate.objects
            .select_for_update()
            .select_related("search_run")
            .get(pk=assessment.candidate_id)
        )
    except ImageCandidate.DoesNotExist as exc:
        raise CopyrightAssessmentServiceError(
            "Değerlendirilecek görsel adayı bulunamadı."
        ) from exc

    verification = _get_latest_verification(candidate)

    if verification is None:
        raise CopyrightAssessmentServiceError(
            "Değerlendirme için teknik hak doğrulama kaydı bulunamadı."
        )

    _validate_package_against_verification(
        candidate,
        package,
        verification,
    )

    record = CopyrightAssessment(
        image_candidate=candidate,
        preliminary_verification=verification,
        recommendation=assessment.recommendation,
        risk_level=assessment.risk_level,
        review_required=True,
        publication_allowed=False,
        checks=[
            check.model_dump(mode="json")
            for check in assessment.checks
        ],
        findings=[
            finding.model_dump(mode="json")
            for finding in assessment.findings
        ],
        evidence_ids=assessment.evidence_ids,
        metadata_snapshot=verification.metadata_snapshot,
        evidence_snapshot=verification.evidence_snapshot,
        agent_name=assessment.agent_name,
        agent_version=assessment.agent_version,
        policy_version=assessment.policy_version,
        assessment_hash=assessment.assessment_hash,
    )

    try:
        record.full_clean()
        record.save()
    except (ValidationError, ValueError) as exc:
        raise CopyrightAssessmentServiceError(
            "Copyright Agent değerlendirme kaydı doğrulanamadı."
        ) from exc

    return record
