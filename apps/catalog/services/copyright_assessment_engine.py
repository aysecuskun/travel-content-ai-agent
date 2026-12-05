
"""Deterministic Copyright Agent assessment engine.

Consumes the validated ImageEvidencePackage produced by Image Agent.
Does not collect evidence, repeat rights verification or authorize publication.
"""

import hashlib
import json

from apps.catalog.contracts.images.image_evidence_package import (
    ImageEvidencePackage,
)
from apps.catalog.contracts.copyright.copyright_assessment import (
    AssessmentCheck,
    AssessmentFinding,
    CopyrightAssessment,
)
from apps.catalog.services.images.license_policy import (
    LicenseDecision,
    evaluate_license,
)


COPYRIGHT_AGENT_NAME = "copyright_agent"
COPYRIGHT_AGENT_VERSION = "0.1.0"
COPYRIGHT_POLICY_VERSION = "1.0.0"

REQUIRED_EVIDENCE_TYPES = {
    "explicit_permission",
    "author_profile",
    "license_terms",
}


class CopyrightAssessmentEngineError(Exception):
    """Raised when a Copyright Agent assessment cannot be completed."""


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


def _add_check(checks, name, status, reason, evidence_ids=None):
    checks.append(
        AssessmentCheck(
            check_name=name,
            status=status,
            reason=reason,
            evidence_ids=evidence_ids or [],
        )
    )


def _add_finding(
    findings,
    code,
    severity,
    description,
    evidence_ids=None,
):
    findings.append(
        AssessmentFinding(
            finding_code=code,
            severity=severity,
            description=description,
            evidence_ids=evidence_ids or [],
        )
    )


def _get_usable_evidence(package):
    return [
        record
        for record in package.evidence.records
        if (
            record.collection_status == "collected"
            and record.integrity_valid is True
            and record.usable_for_verification is True
        )
    ]


def _evaluate_evidence(package, checks, findings):
    records = package.evidence.records
    usable_records = _get_usable_evidence(package)

    usable_ids = [
        record.evidence_id
        for record in usable_records
    ]

    collected_records = [
        record
        for record in records
        if record.collection_status == "collected"
    ]

    invalid_records = [
        record
        for record in collected_records
        if (
            record.integrity_valid is not True
            or record.usable_for_verification is not True
        )
    ]

    # The integrity summary is authoritative too. A failed summary
    # must not be ignored merely because no individual invalid record
    # was identified in the package.
    integrity_failed = (
    bool(invalid_records)
    or bool(package.integrity.failed_record_ids)
    or (
        bool(collected_records)
        and package.integrity.all_collected_records_valid is not True
    )
)

    if integrity_failed:
        invalid_ids = [
            record.evidence_id
            for record in invalid_records
        ]

        _add_check(
            checks,
            "evidence_integrity",
            "FAIL",
            "Toplanan kanıt kayıtlarının bütünlük kontrolü başarısız.",
            invalid_ids,
        )

        _add_finding(
            findings,
            "EVIDENCE_INTEGRITY_FAILURE",
            "CRITICAL",
            "Kanıt bütünlüğü doğrulanamadı. Değerlendirme güvenilir biçimde tamamlanamaz.",
            invalid_ids,
        )

    else:
        _add_check(
            checks,
            "evidence_integrity",
            "PASS",
            "Toplanan kanıt kayıtlarının bütünlük kontrolleri başarılı.",
            usable_ids,
        )

    evidence_types = {
        record.evidence_type
        for record in usable_records
    }

    missing_types = REQUIRED_EVIDENCE_TYPES - evidence_types

    if missing_types:
        _add_check(
            checks,
            "required_evidence",
            "UNKNOWN",
            "Gerekli kanıt kategorileri eksik: "
            + ", ".join(sorted(missing_types)),
            usable_ids,
        )

        _add_finding(
            findings,
            "REQUIRED_EVIDENCE_MISSING",
            "MEDIUM",
            "Olumlu değerlendirme için gerekli kanıt kategorilerinin tamamı mevcut değil: "
            + ", ".join(sorted(missing_types)),
            usable_ids,
        )

    else:
        _add_check(
            checks,
            "required_evidence",
            "PASS",
            "Gerekli izin, fotoğrafçı profili ve lisans kanıtları mevcut.",
            usable_ids,
        )

    if package.evidence.collection_status != "complete":
        _add_check(
            checks,
            "evidence_collection",
            "UNKNOWN",
            "Kanıt toplama işlemi tamamlanmamış.",
            usable_ids,
        )

        _add_finding(
            findings,
            "EVIDENCE_COLLECTION_INCOMPLETE",
            "MEDIUM",
            "Kanıt toplama işlemi tamamlanmadığı için değerlendirme insan incelemesi gerektiriyor.",
            usable_ids,
        )

    else:
        _add_check(
            checks,
            "evidence_collection",
            "PASS",
            "Kanıt toplama işlemi tamamlanmış.",
            usable_ids,
        )

    return usable_records, usable_ids, integrity_failed


def _evaluate_source_and_creator(package, checks, findings, evidence_ids):
    source_valid = bool(
        package.source.source_page_url
        and package.source.provider
        and package.source.provider_image_id
    )

    if source_valid:
        _add_check(
            checks,
            "source_information",
            "PASS",
            "Kaynak ve sağlayıcı bilgileri mevcut.",
            evidence_ids,
        )
    else:
        _add_check(
            checks,
            "source_information",
            "UNKNOWN",
            "Kaynak veya sağlayıcı bilgileri eksik.",
            evidence_ids,
        )

        _add_finding(
            findings,
            "SOURCE_INFORMATION_INCOMPLETE",
            "MEDIUM",
            "Görselin orijinal kaynak bilgileri yeterli değil.",
            evidence_ids,
        )

    creator_known = bool(
        package.creator.photographer_name
        or package.creator.rights_holder
    )

    if creator_known:
        _add_check(
            checks,
            "creator_information",
            "PASS",
            "Fotoğrafçı veya hak sahibi bilgisi mevcut.",
            evidence_ids,
        )
    else:
        _add_check(
            checks,
            "creator_information",
            "UNKNOWN",
            "Fotoğrafçı veya hak sahibi bilgisi bulunamadı.",
            evidence_ids,
        )

        _add_finding(
            findings,
            "CREATOR_INFORMATION_MISSING",
            "MEDIUM",
            "Fotoğrafçı veya hak sahibi bilgisi doğrulanabilir biçimde mevcut değil.",
            evidence_ids,
        )

    return source_valid, creator_known


def _evaluate_license(package, checks, findings, evidence_ids):
    license_code = (
        package.license.code
        or package.license.name
        or ""
    )

    permissions = package.reported_permissions

    result = evaluate_license(
        license_code=license_code,
        commercial_use_allowed=permissions.commercial_use_allowed,
        modification_allowed=permissions.modification_allowed,
        attribution_required=package.attribution.required,
        permission_evidence_url=(
            permissions.permission_evidence_url or ""
        ),
    )

    if result.decision == LicenseDecision.REJECT:
        _add_check(
            checks,
            "license_compatibility",
            "FAIL",
            "Lisans koşulları projenin kullanım politikasıyla uyumlu değil.",
            evidence_ids,
        )

        _add_finding(
            findings,
            "LICENSE_INCOMPATIBLE",
            "CRITICAL",
            "Mevcut lisans veya izin bilgileri amaçlanan kullanımla uyumlu değil.",
            evidence_ids,
        )

    elif result.decision == LicenseDecision.REVIEW:
        _add_check(
            checks,
            "license_compatibility",
            "UNKNOWN",
            "Lisans koşulları kesin olarak değerlendirilemiyor.",
            evidence_ids,
        )

        _add_finding(
            findings,
            "LICENSE_REQUIRES_REVIEW",
            "MEDIUM",
            "Lisans türü veya izin koşulları ek inceleme gerektiriyor.",
            evidence_ids,
        )

    else:
        _add_check(
            checks,
            "license_compatibility",
            "PASS",
            "Bilinen lisans koşulları kullanım politikasıyla uyumlu.",
            evidence_ids,
        )

    conflicts = []

    if (
        result.commercial_use_allowed is not None
        and permissions.commercial_use_allowed is not None
        and result.commercial_use_allowed
        != permissions.commercial_use_allowed
    ):
        conflicts.append("commercial_use_allowed")

    if (
        result.modification_allowed is not None
        and permissions.modification_allowed is not None
        and result.modification_allowed
        != permissions.modification_allowed
    ):
        conflicts.append("modification_allowed")

    if conflicts:
        _add_check(
            checks,
            "permission_consistency",
            "CONFLICT",
            "Lisans koşulları ile bildirilen izinler çelişiyor: "
            + ", ".join(conflicts),
            evidence_ids,
        )

        _add_finding(
            findings,
            "PERMISSION_CLAIM_CONFLICT",
            "HIGH",
            "Lisans bilgileri ile bildirilen izinler arasında çelişki var.",
            evidence_ids,
        )

    else:
        _add_check(
            checks,
            "permission_consistency",
            "PASS",
            "Bilinen lisans koşulları ile bildirilen izinler arasında tespit edilmiş çelişki yok.",
            evidence_ids,
        )

    return result, bool(conflicts)


def _evaluate_attribution(package, checks, findings, evidence_ids):
    attribution = package.attribution

    if attribution.required is None:
        _add_check(
            checks,
            "attribution",
            "UNKNOWN",
            "Atıf gerekip gerekmediği belirlenemedi.",
            evidence_ids,
        )

        _add_finding(
            findings,
            "ATTRIBUTION_REQUIREMENT_UNKNOWN",
            "MEDIUM",
            "Atıf koşulu netleştirilmeli.",
            evidence_ids,
        )

        return False

    if attribution.required and not attribution.text.strip():
        _add_check(
            checks,
            "attribution",
            "FAIL",
            "Atıf gerekiyor ancak atıf metni bulunmuyor.",
            evidence_ids,
        )

        _add_finding(
            findings,
            "ATTRIBUTION_TEXT_MISSING",
            "HIGH",
            "Lisansın gerektirdiği atıf metni mevcut değil.",
            evidence_ids,
        )

        return False

    _add_check(
        checks,
        "attribution",
        "PASS",
        "Atıf gerekliliği ve mevcut atıf bilgileri kontrol edildi.",
        evidence_ids,
    )

    return True


def assess_image_evidence_package(package):
    """Evaluate an ImageEvidencePackage and return a strict assessment contract.

    ACCEPT is a recommendation only. Human review remains mandatory and
    publication_allowed is always false.
    """

    if not isinstance(package, ImageEvidencePackage):
        raise CopyrightAssessmentEngineError(
            "Geçerli bir ImageEvidencePackage nesnesi gereklidir."
        )

    checks = []
    findings = []

    (
        usable_records,
        evidence_ids,
        integrity_failed,
    ) = _evaluate_evidence(package, checks, findings)

    source_valid, creator_known = _evaluate_source_and_creator(
        package,
        checks,
        findings,
        evidence_ids,
    )

    license_result, permission_conflict = _evaluate_license(
        package,
        checks,
        findings,
        evidence_ids,
    )

    attribution_valid = _evaluate_attribution(
        package,
        checks,
        findings,
        evidence_ids,
    )

    preliminary_decision = package.preliminary_assessment.decision

    if preliminary_decision == "reject":
        _add_check(
            checks,
            "preliminary_verification",
            "FAIL",
            "Image Agent ön hak doğrulaması REJECT sonucu verdi.",
            evidence_ids,
        )

        _add_finding(
            findings,
            "PRELIMINARY_VERIFICATION_REJECTED",
            "CRITICAL",
            "Ön hak doğrulaması görselin reddedilmesini öneriyor.",
            evidence_ids,
        )

    elif preliminary_decision == "review":
        _add_check(
            checks,
            "preliminary_verification",
            "UNKNOWN",
            "Image Agent ön hak doğrulaması insan incelemesi gerektiriyor.",
            evidence_ids,
        )

    else:
        _add_check(
            checks,
            "preliminary_verification",
            "PASS",
            "Image Agent ön hak doğrulaması olumlu sonuç verdi.",
            evidence_ids,
        )

    hard_rejection = (
        preliminary_decision == "reject"
        or integrity_failed
        or license_result.decision == LicenseDecision.REJECT
        or permission_conflict
    )

    required_evidence_complete = (
        REQUIRED_EVIDENCE_TYPES.issubset(
            {
                record.evidence_type
                for record in usable_records
            }
        )
    )

    collection_complete = (
        package.evidence.collection_status == "complete"
        and package.integrity.all_collected_records_valid is True
    )

    license_compatible = (
        license_result.decision == LicenseDecision.ACCEPT
    )

    all_checks_passed = all(
        check.status == "PASS"
        for check in checks
    )

    if hard_rejection:
        recommendation = "REJECT"
        risk_level = "CRITICAL"

    elif (
        required_evidence_complete
        and collection_complete
        and source_valid
        and creator_known
        and license_compatible
        and attribution_valid
        and preliminary_decision == "accept"
        and all_checks_passed
    ):
        recommendation = "ACCEPT"
        risk_level = "LOW"

    else:
        recommendation = "REVIEW"

        if any(
            finding.severity in {"HIGH", "CRITICAL"}
            for finding in findings
        ):
            risk_level = "HIGH"
        else:
            risk_level = "MEDIUM"

    payload = {
        "candidate_id": package.candidate_id,
        "recommendation": recommendation,
        "risk_level": risk_level,
        "review_required": True,
        "publication_allowed": False,
        "checks": [
            check.model_dump(mode="json")
            for check in checks
        ],
        "findings": [
            finding.model_dump(mode="json")
            for finding in findings
        ],
        "evidence_ids": evidence_ids,
        "agent_name": COPYRIGHT_AGENT_NAME,
        "agent_version": COPYRIGHT_AGENT_VERSION,
        "policy_version": COPYRIGHT_POLICY_VERSION,
    }

    assessment_hash = _calculate_assessment_hash(payload)

    try:
        return CopyrightAssessment(
            **payload,
            assessment_hash=assessment_hash,
        )
    except Exception as exc:
        raise CopyrightAssessmentEngineError(
            "Copyright değerlendirme sözleşmesi oluşturulamadı."
        ) from exc
