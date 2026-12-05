
"""Build ImageEvidencePackage objects from persisted image-rights records.

This service does not collect evidence, modify records or make legal
decisions. It creates a validated handoff package for the Copyright Agent.
"""

from apps.catalog.models import (
    ImageCandidate,
    ImageRightsEvidence,
    ImageRightsVerification,
)

from apps.catalog.contracts.images.image_evidence_package import (
    AttributionData,
    CreatorData,
    EvidenceData,
    EvidenceRecordReference,
    ImageData,
    ImageEvidencePackage,
    IntegrityData,
    LicenseData,
    PermissionClaims,
    PreliminaryAssessment,
    SourceData,
)

from apps.catalog.services.images.rights_verification_service import (
    _verify_evidence_integrity,
)


class ImageEvidencePackageBuilderError(Exception):
    """Raised when an evidence package cannot be built."""


def _get_latest_verification(candidate):
    return (
        ImageRightsVerification.objects
        .filter(image_candidate=candidate)
        .order_by("-verified_at", "-pk")
        .first()
    )


def _get_evidence_snapshot(verification):
    snapshot = verification.evidence_snapshot

    if not isinstance(snapshot, list):
        raise ImageEvidencePackageBuilderError(
            "Doğrulama kaydındaki evidence_snapshot geçerli değil."
        )

    result = {}

    for item in snapshot:
        if not isinstance(item, dict):
            raise ImageEvidencePackageBuilderError(
                "Kanıt snapshot içerisinde geçersiz kayıt bulundu."
            )

        evidence_id = item.get("evidence_id")

        if (
            not isinstance(evidence_id, int)
            or isinstance(evidence_id, bool)
            or evidence_id <= 0
        ):
            raise ImageEvidencePackageBuilderError(
                "Kanıt snapshot içerisinde geçerli evidence_id bulunamadı."
            )

        if evidence_id in result:
            raise ImageEvidencePackageBuilderError(
                "Kanıt snapshot içerisinde yinelenen evidence_id bulundu."
            )

        result[evidence_id] = item

    return result


def _validate_evidence_snapshot_record(record, snapshot_record):
    """Compare all evidence fields captured by the verification snapshot."""

    snapshot_fields = {
        "evidence_type": record.evidence_type,
        "source_url": record.source_url,
        "source_name": record.source_name,
        "collection_status": record.collection_status,
        "http_status": record.http_status,
        "content_sha256": record.content_sha256,
        "evidence_sha256": record.evidence_sha256,
        "claims": record.claims,
        "collected_at": (
            record.collected_at.isoformat()
            if record.collected_at
            else None
        ),
    }

    for field, current_value in snapshot_fields.items():
        if snapshot_record.get(field) != current_value:
            raise ImageEvidencePackageBuilderError(
                "Kanıt kaydı son doğrulama snapshot'ıyla eşleşmiyor. "
                "Önce hak doğrulaması yeniden çalıştırılmalıdır."
            )

    integrity_valid, _ = _verify_evidence_integrity(record)

    snapshot_integrity_valid = (
        snapshot_record.get("integrity_valid")
    )

    snapshot_usable = (
        snapshot_record.get("usable_for_verification")
    )

    expected_usable = (
        integrity_valid
        and record.collection_status
        == ImageRightsEvidence.CollectionStatus.COLLECTED
    )

    if (
        not isinstance(snapshot_integrity_valid, bool)
        or snapshot_integrity_valid != integrity_valid
    ):
        raise ImageEvidencePackageBuilderError(
            "Kanıt kaydının güncel bütünlük durumu doğrulama "
            "snapshot'ıyla eşleşmiyor."
        )

    if (
        not isinstance(snapshot_usable, bool)
        or snapshot_usable != expected_usable
    ):
        raise ImageEvidencePackageBuilderError(
            "Kanıt kaydının kullanılabilirlik durumu doğrulama "
            "snapshot'ıyla eşleşmiyor."
        )


def _validate_verification_is_current(candidate, verification, records):
    try:
        current_metadata = candidate.get_rights_metadata_snapshot()
    except (AttributeError, TypeError, ValueError) as exc:
        raise ImageEvidencePackageBuilderError(
            "Görsel metadata snapshot bilgisi alınamadı."
        ) from exc

    if verification.metadata_snapshot != current_metadata:
        raise ImageEvidencePackageBuilderError(
            "Son hak doğrulaması güncel görsel metadata bilgisiyle eşleşmiyor. "
            "Önce hak doğrulaması yeniden çalıştırılmalıdır."
        )

    snapshot = _get_evidence_snapshot(verification)

    current_ids = {record.pk for record in records}
    snapshot_ids = set(snapshot)

    if current_ids != snapshot_ids:
        raise ImageEvidencePackageBuilderError(
            "Son hak doğrulaması güncel kanıt kayıtlarıyla eşleşmiyor. "
            "Önce hak doğrulaması yeniden çalıştırılmalıdır."
        )

    for record in records:
        snapshot_record = snapshot[record.pk]

        _validate_evidence_snapshot_record(
            record,
            snapshot_record,
        )

    return snapshot


def _build_evidence_records(records, snapshot):
    references = []
    invalid_record_ids = []
    collected_record_ids = []

    for record in records:
        verification_data = snapshot[record.pk]

        integrity_valid = (
            verification_data["integrity_valid"]
        )

        usable_for_verification = (
            verification_data["usable_for_verification"]
        )

        if (
            record.collection_status
            == ImageRightsEvidence.CollectionStatus.COLLECTED
        ):
            collected_record_ids.append(record.pk)

            if not integrity_valid:
                invalid_record_ids.append(record.pk)

        references.append(
            EvidenceRecordReference(
                claims=verification_data["claims"],
                evidence_id=record.pk,
                evidence_type=record.evidence_type,
                source_url=record.source_url or "",
                source_name=record.source_name or "",
                collection_status=record.collection_status,
                content_sha256=record.content_sha256 or None,
                evidence_sha256=record.evidence_sha256,
                integrity_valid=integrity_valid,
                usable_for_verification=usable_for_verification,
            )
        )

    if not records:
        collection_status = "not_started"
    elif not collected_record_ids:
        collection_status = "failed"
    elif len(collected_record_ids) == len(records):
        collection_status = "complete"
    else:
        collection_status = "partial"

    all_collected_records_valid = (
        bool(collected_record_ids)
        and not invalid_record_ids
    )

    return (
        EvidenceData(
            records=references,
            total_count=len(references),
            collection_status=collection_status,
        ),
        IntegrityData(
            all_collected_records_valid=all_collected_records_valid,
            failed_record_ids=invalid_record_ids,
        ),
    )


def build_image_evidence_package(image_candidate):
    """Build a validated package for the Copyright Agent."""

    if not isinstance(image_candidate, ImageCandidate):
        raise ImageEvidencePackageBuilderError(
            "Geçerli bir ImageCandidate nesnesi gereklidir."
        )

    if image_candidate.pk is None:
        raise ImageEvidencePackageBuilderError(
            "Kaydedilmemiş görsel için kanıt paketi oluşturulamaz."
        )

    try:
        candidate = (
            ImageCandidate.objects
            .select_related("search_run")
            .get(pk=image_candidate.pk)
        )

        records = list(
            ImageRightsEvidence.objects
            .filter(image_candidate=candidate)
            .order_by("collected_at", "pk")
        )

        verification = _get_latest_verification(candidate)

        if verification is None:
            raise ImageEvidencePackageBuilderError(
                "Kanıt paketi için ön hak doğrulaması bulunamadı."
            )

        snapshot = _validate_verification_is_current(
            candidate,
            verification,
            records,
        )

        evidence_data, integrity_data = _build_evidence_records(
            records,
            snapshot,
        )

        return ImageEvidencePackage(
            candidate_id=candidate.pk,

            image=ImageData(
                image_url=candidate.image_url,
                file_hash_sha256=candidate.file_hash_sha256 or None,
                width=candidate.width,
                height=candidate.height,
                file_format=candidate.file_format or None,
            ),

            source=SourceData(
                provider=candidate.search_run.provider,
                provider_image_id=candidate.provider_image_id,
                source_page_url=candidate.source_page_url,
                title=candidate.title or "",
            ),

            creator=CreatorData(
                photographer_name=candidate.photographer_name or None,
                rights_holder=candidate.rights_holder or None,
            ),

            license=LicenseData(
                code=candidate.license_code or None,
                name=candidate.license_name or None,
                url=candidate.license_url or None,
            ),

            attribution=AttributionData(
                required=candidate.attribution_required,
                text=candidate.attribution_text or "",
            ),

            reported_permissions=PermissionClaims(
                commercial_use_allowed=candidate.commercial_use_allowed,
                modification_allowed=candidate.modification_allowed,
                permission_evidence_url=(
                    candidate.permission_evidence_url or None
                ),
            ),

            evidence=evidence_data,
            integrity=integrity_data,

            preliminary_assessment=PreliminaryAssessment(
                decision=verification.decision,
                verifier_version=verification.verifier_version,
                policy_version=verification.policy_version,
                reasons=verification.reasons or [],
            ),
        )

    except ImageEvidencePackageBuilderError:
        raise
    except ImageCandidate.DoesNotExist as exc:
        raise ImageEvidencePackageBuilderError(
            "Kanıt paketi oluşturulacak görsel kaydı bulunamadı."
        ) from exc
    except Exception as exc:
        raise ImageEvidencePackageBuilderError(
            "ImageEvidencePackage oluşturulurken beklenmeyen bir hata oluştu."
        ) from exc
