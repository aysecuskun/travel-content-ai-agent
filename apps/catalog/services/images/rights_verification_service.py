
"""Evidence-based image-rights verification service.

This service evaluates immutable evidence records and current image metadata.
Provider metadata, extracted observations and self-asserted claims are not
treated as independent proof of ownership or legal permission.

Automatic ACCEPT is intentionally disabled.
"""

import hashlib
import hmac
import json
import re
from urllib.parse import urlsplit


VERIFIER_NAME = "image_rights_verifier"
VERIFIER_VERSION = "1.5.2"
RIGHTS_POLICY_VERSION = "1.2.0"


class ImageRightsVerificationError(Exception):
    """Raised when an image-rights verification cannot be performed."""


def _canonical_json(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def _calculate_sha256(value):
    if isinstance(value, bytes):
        content = value
    elif isinstance(value, (dict, list)):
        content = _canonical_json(value).encode("utf-8")
    else:
        content = str(value).encode("utf-8")

    return hashlib.sha256(content).hexdigest()


def _calculate_evidence_sha256(evidence):
    collected_at = evidence.collected_at

    envelope = {
        "image_candidate_id": evidence.image_candidate_id,
        "evidence_type": evidence.evidence_type,
        "source_url": evidence.source_url,
        "source_name": evidence.source_name,
        "collection_status": evidence.collection_status,
        "http_status": evidence.http_status,
        "content_sha256": evidence.content_sha256,
        "content_snapshot": evidence.content_snapshot,
        "claims": evidence.claims,
        "collector_name": evidence.collector_name,
        "collector_version": evidence.collector_version,
        "collection_note": evidence.collection_note,
        "collected_at": (
            collected_at.isoformat() if collected_at else None
        ),
    }

    return _calculate_sha256(envelope)


def _normalize_license_identifier(value):
    """Normalize known Creative Commons names and URLs."""
    if not isinstance(value, str):
        return None

    value = value.strip()

    if not value:
        return None

    candidate = value.casefold()

    version_match = re.search(
        r"(?<![a-z0-9])(\d+\.\d+|\d+)(?!\d)",
        candidate,
    )
    version = version_match.group(1) if version_match else None

    if candidate.startswith(("https://", "http://")):
        try:
            parsed = urlsplit(candidate)
        except ValueError:
            return None

        host = (parsed.hostname or "").lower()

        if host in {
            "creativecommons.org",
            "www.creativecommons.org",
        }:
            parts = [
                part for part in parsed.path.strip("/").split("/")
                if part
            ]

            if len(parts) >= 2 and parts[0] == "licenses":
                license_type = parts[1]
                url_version = parts[2] if len(parts) >= 3 else ""

                allowed_types = {
                    "by",
                    "by-sa",
                    "by-nd",
                    "by-nc",
                    "by-nc-sa",
                    "by-nc-nd",
                }

                if license_type in allowed_types:
                    if url_version and re.fullmatch(
                        r"\d+(?:\.\d+)?",
                        url_version,
                    ):
                        return f"cc-{license_type}-{url_version}"

                    if not url_version:
                        return f"cc-{license_type}"

            if parts[:2] == ["publicdomain", "zero"]:
                url_version = parts[2] if len(parts) >= 3 else ""

                if url_version and re.fullmatch(
                    r"\d+(?:\.\d+)?",
                    url_version,
                ):
                    return f"cc0-{url_version}"

                if not url_version:
                    return "cc0"

        return f"url:{host}/{parsed.path.strip('/')}".rstrip("/")

    normalized = re.sub(
        r"[^a-z0-9]+",
        " ",
        candidate,
    )
    tokens = normalized.split()

    if not tokens:
        return None

    if "cc0" in tokens or (
        "creative" in tokens
        and "commons" in tokens
        and "zero" in tokens
    ):
        return f"cc0-{version}" if version else "cc0"

    ignored = {
        "creative",
        "commons",
        "license",
        "licence",
        "international",
        "the",
        "version",
        "v",
    }
    tokens = [token for token in tokens if token not in ignored]

    has_noncommercial = (
        "nc" in tokens or "noncommercial" in tokens
    )
    has_sharealike = (
        "sa" in tokens or "sharealike" in tokens
    )
    has_noderivatives = (
        "nd" in tokens or "noderivatives" in tokens
    )
    has_attribution = (
        "by" in tokens or "attribution" in tokens
    )

    if not has_attribution:
        return " ".join(tokens) or None

    if has_noncommercial and has_sharealike:
        license_type = "by-nc-sa"
    elif has_noncommercial and has_noderivatives:
        license_type = "by-nc-nd"
    elif has_noncommercial:
        license_type = "by-nc"
    elif has_sharealike:
        license_type = "by-sa"
    elif has_noderivatives:
        license_type = "by-nd"
    else:
        license_type = "by"

    if version:
        return f"cc-{license_type}-{version}"

    return f"cc-{license_type}"


def _normalize_text(value):
    if not isinstance(value, str):
        return None

    value = value.strip().casefold()
    return value or None


def _normalize_person_name(value):
    if not isinstance(value, str):
        return None

    value = value.strip().casefold()

    value = re.sub(
        r"^(user|creator|author|photographer)\s*:\s*",
        "",
        value,
    )

    value = re.sub(
        r"[^a-z0-9çğıöşüâîû]+",
        " ",
        value,
    )

    value = " ".join(value.split())
    return value or None


def _is_valid_source_url(value):
    if not isinstance(value, str) or not value.strip():
        return False

    if len(value) > 2000:
        return False

    if any(character.isspace() for character in value):
        return False

    if any(ord(character) < 32 for character in value):
        return False

    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError:
        return False

    if parsed.scheme not in {"http", "https"}:
        return False

    if not parsed.hostname:
        return False

    if parsed.username or parsed.password:
        return False

    if port is not None and not 1 <= port <= 65535:
        return False

    return True


def _verify_evidence_integrity(evidence):
    """Verify record integrity without treating failed collection as evidence."""
    failures = []
    is_collected = evidence.collection_status == "collected"

    if is_collected and not _is_valid_source_url(evidence.source_url):
        failures.append({
            "evidence_id": evidence.pk,
            "reason": "Toplanan kanıtın geçerli kaynak URL'si yok.",
        })

    # A successful collection must have a content hash.
    # Failed collection attempts may legitimately have no content snapshot.
    if is_collected and not evidence.content_sha256:
        failures.append({
            "evidence_id": evidence.pk,
            "reason": "Toplanan kanıtın içerik hash değeri bulunamadı.",
        })

    # If a content hash exists, verify it regardless of collection status.
    elif evidence.content_sha256:
        try:
            expected_content_hash = _calculate_sha256(
                evidence.content_snapshot
            )
        except (TypeError, ValueError, OverflowError):
            expected_content_hash = None

        if (
            expected_content_hash is None
            or not hmac.compare_digest(
                str(evidence.content_sha256),
                expected_content_hash,
            )
        ):
            failures.append({
                "evidence_id": evidence.pk,
                "reason": "İçerik hash değeri uyuşmuyor.",
            })

    # Every record, including failed attempts, must have a valid envelope hash.
    if not evidence.evidence_sha256:
        failures.append({
            "evidence_id": evidence.pk,
            "reason": "Kanıt bütünlük hash değeri bulunamadı.",
        })
    else:
        try:
            expected_evidence_hash = _calculate_evidence_sha256(
                evidence
            )
        except (TypeError, ValueError, OverflowError):
            expected_evidence_hash = None

        if (
            expected_evidence_hash is None
            or not hmac.compare_digest(
                str(evidence.evidence_sha256),
                expected_evidence_hash,
            )
        ):
            failures.append({
                "evidence_id": evidence.pk,
                "reason": "Kanıt bütünlük hash değeri uyuşmuyor.",
            })

    return not failures, failures


def _get_claims(evidence):
    return evidence.claims if isinstance(evidence.claims, dict) else {}


def _get_snapshot(evidence):
    return (
        evidence.content_snapshot
        if isinstance(evidence.content_snapshot, dict)
        else {}
    )


def _extract_license_values_from_provider(evidence):
    snapshot = _get_snapshot(evidence)
    values = set()

    for key in ("license_url", "license_code", "license_name"):
        normalized = _normalize_license_identifier(snapshot.get(key))
        if normalized:
            values.add(normalized)

    return values


def _extract_license_values_from_observations(evidence):
    claims = _get_claims(evidence)
    observations = claims.get("source_observations")

    if not isinstance(observations, dict):
        return set()

    licenses = observations.get("licenses")
    if not isinstance(licenses, list):
        return set()

    values = set()

    for item in licenses:
        if not isinstance(item, dict):
            continue

        normalized = _normalize_license_identifier(item.get("url"))

        if not normalized:
            normalized = _normalize_license_identifier(item.get("name"))

        if normalized:
            values.add(normalized)

    return values


def _extract_provider_creator_names(evidence):
    snapshot = _get_snapshot(evidence)
    names = set()

    for key in ("photographer_name", "author", "creator"):
        normalized = _normalize_person_name(snapshot.get(key))
        if normalized:
            names.add(normalized)

    return names


def _extract_source_creator_names(evidence):
    claims = _get_claims(evidence)
    observations = claims.get("source_observations")

    if not isinstance(observations, dict):
        return set()

    creators = observations.get("creators")
    if not isinstance(creators, list):
        return set()

    names = set()

    for creator in creators:
        if not isinstance(creator, dict):
            continue

        normalized = _normalize_person_name(
            creator.get("name_or_credit")
        )

        if normalized:
            names.add(normalized)

    return names


def _get_source_extraction_status(evidence):
    claims = _get_claims(evidence)
    status = claims.get("metadata_extraction_status")

    if isinstance(status, str) and status.strip():
        return status.strip().casefold()

    return "not_available"


def _find_evidence_conflicts(evidence_records, valid_evidence_ids):
    conflicts = []

    valid_records = [
        evidence
        for evidence in evidence_records
        if evidence.pk in valid_evidence_ids
    ]

    permission_claims = (
        "commercial_use_allowed",
        "modification_allowed",
    )

    for claim_name in permission_claims:
        observations = []

        for evidence in valid_records:
            if evidence.evidence_type not in {
                "license_terms",
                "explicit_permission",
            }:
                continue

            value = _get_claims(evidence).get(claim_name)

            if isinstance(value, bool):
                observations.append({
                    "evidence_id": evidence.pk,
                    "value": value,
                })

        distinct_values = {
            item["value"] for item in observations
        }

        if len(distinct_values) > 1:
            conflicts.append({
                "type": "permission_claim_conflict",
                "claim": claim_name,
                "observations": observations,
            })

    license_observations = []

    for evidence in valid_records:
        if evidence.evidence_type != "license_terms":
            continue

        claims = _get_claims(evidence)
        values = set()

        for key in (
            "license_url",
            "license_code",
            "license_name",
            "license",
        ):
            normalized = _normalize_license_identifier(
                claims.get(key)
            )
            if normalized:
                values.add(normalized)

        if values:
            license_observations.append({
                "evidence_id": evidence.pk,
                "values": values,
            })

    for index, first in enumerate(license_observations):
        for second in license_observations[index + 1:]:
            if first["values"].isdisjoint(second["values"]):
                conflicts.append({
                    "type": "license_terms_mismatch",
                    "claim": "license",
                    "evidence_ids": [
                        first["evidence_id"],
                        second["evidence_id"],
                    ],
                })

    provider_records = [
        evidence
        for evidence in valid_records
        if evidence.evidence_type == "provider_metadata"
    ]

    source_records = [
        evidence
        for evidence in valid_records
        if (
            evidence.evidence_type == "source_page"
            and _get_source_extraction_status(evidence) == "complete"
        )
    ]

    for provider in provider_records:
        provider_licenses = _extract_license_values_from_provider(
            provider
        )
        provider_creators = _extract_provider_creator_names(provider)

        for source in source_records:
            source_licenses = _extract_license_values_from_observations(
                source
            )
            source_creators = _extract_source_creator_names(source)

            if (
                provider_licenses
                and source_licenses
                and provider_licenses.isdisjoint(source_licenses)
            ):
                conflicts.append({
                    "type": "provider_source_license_mismatch",
                    "claim": "license",
                    "provider_evidence_id": provider.pk,
                    "source_evidence_id": source.pk,
                })

            if (
                provider_creators
                and source_creators
                and provider_creators.isdisjoint(source_creators)
            ):
                conflicts.append({
                    "type": "provider_source_creator_mismatch",
                    "claim": "creator",
                    "provider_evidence_id": provider.pk,
                    "source_evidence_id": source.pk,
                })

    # A license-absence assertion conflicts with license terms evidence
    # even when the source extraction is incomplete. This detects a
    # contradiction; it does NOT confirm that the license is absent.
    absence_assertion_records = [
        evidence
        for evidence in valid_records
        if (
            evidence.evidence_type == "source_page"
            and _get_claims(evidence).get("license_absent") is True
            and _get_claims(evidence).get("absence_confirmed") is True
        )
    ]

    license_terms_records = [
        evidence
        for evidence in valid_records
        if (
            evidence.evidence_type == "license_terms"
            and any(
                _normalize_license_identifier(
                    _get_claims(evidence).get(key)
                )
                for key in (
                    "license_url",
                    "license_code",
                    "license_name",
                    "license",
                )
            )
        )
    ]

    for absence in absence_assertion_records:
        for license_record in license_terms_records:
            conflicts.append({
                "type": "license_absence_conflict",
                "claim": "license",
                "evidence_ids": [
                    absence.pk,
                    license_record.pk,
                ],
            })

    return conflicts


def _has_confirmed_license_absence(
    evidence_records,
    valid_evidence_ids,
):
    for evidence in evidence_records:
        if evidence.pk not in valid_evidence_ids:
            continue

        if evidence.evidence_type != "source_page":
            continue

        claims = _get_claims(evidence)
        snapshot = _get_snapshot(evidence)

        if claims.get("license_absent") is not True:
            continue

        if claims.get("absence_confirmed") is not True:
            continue

        if claims.get("collection_succeeded") is not True:
            continue

        if evidence.collection_status != "collected":
            continue

        if not _is_valid_source_url(evidence.source_url):
            continue

        if _get_source_extraction_status(evidence) != "complete":
            continue

        if not claims.get("metadata_extractor"):
            continue

        if not claims.get("metadata_extractor_version"):
            continue

        observations = claims.get("source_observations")

        if not isinstance(observations, dict):
            continue

        if observations.get("claims_are_source_observations") is not True:
            continue

        licenses = observations.get("licenses")

        if not isinstance(licenses, list) or licenses:
            continue

        if snapshot.get("http_status") != 200:
            continue

        if not isinstance(snapshot.get("body"), str):
            continue

        if not snapshot.get("body").strip():
            continue

        return True

    return False


def _has_evidence_backed_prohibited_usage(
    evidence_records,
    valid_evidence_ids,
):
    for evidence in evidence_records:
        if evidence.pk not in valid_evidence_ids:
            continue

        if evidence.evidence_type not in {
            "license_terms",
            "explicit_permission",
        }:
            continue

        claims = _get_claims(evidence)

        if evidence.collection_status != "collected":
            continue

        if not _is_valid_source_url(evidence.source_url):
            continue

        if (
            claims.get("commercial_use_allowed") is False
            or claims.get("modification_allowed") is False
        ):
            return True

    return False


def _has_complete_evidence_categories(
    evidence_records,
    valid_evidence_ids,
):
    required_types = {
        "explicit_permission",
        "author_profile",
        "license_terms",
    }

    available_types = {
        evidence.evidence_type
        for evidence in evidence_records
        if (
            evidence.pk in valid_evidence_ids
            and evidence.collection_status == "collected"
            and _is_valid_source_url(evidence.source_url)
        )
    }

    return required_types.issubset(available_types)


def _has_author_authority_evidence(
    evidence_records,
    valid_evidence_ids,
):
    for evidence in evidence_records:
        if evidence.pk not in valid_evidence_ids:
            continue

        if evidence.evidence_type != "author_profile":
            continue

        claims = _get_claims(evidence)

        if (
            claims.get("authority_verified") is True
            or claims.get("ownership_verified") is True
        ):
            return True

    return False


def _get_candidate_metadata_snapshot(candidate):
    try:
        snapshot = candidate.get_rights_metadata_snapshot()
    except (AttributeError, TypeError, ValueError) as exc:
        raise ImageRightsVerificationError(
            "Görsel hak metadata snapshot bilgisi alınamadı."
        ) from exc

    if not isinstance(snapshot, dict):
        raise ImageRightsVerificationError(
            "Görsel hak metadata snapshot geçerli bir sözlük olmalıdır."
        )

    try:
        _canonical_json(snapshot)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ImageRightsVerificationError(
            "Görsel hak metadata snapshot JSON olarak serileştirilemiyor."
        ) from exc

    return snapshot


def verify_image_rights(image_candidate):
    """Evaluate evidence and persist a new immutable verification record."""
    from django.db import transaction

    from apps.catalog.models import (
        ImageCandidate,
        ImageRightsEvidence,
        ImageRightsVerification,
    )

    if not isinstance(image_candidate, ImageCandidate):
        raise ImageRightsVerificationError(
            "Geçerli bir ImageCandidate nesnesi gereklidir."
        )

    if image_candidate.pk is None:
        raise ImageRightsVerificationError(
            "Kaydedilmemiş görsel için hak doğrulaması yapılamaz."
        )

    try:
        with transaction.atomic():
            candidate = (
                ImageCandidate.objects
                .select_for_update()
                .get(pk=image_candidate.pk)
            )

            evidence_records = list(
                ImageRightsEvidence.objects
                .filter(image_candidate=candidate)
                .order_by("collected_at", "pk")
            )

            metadata_snapshot = _get_candidate_metadata_snapshot(
                candidate
            )

            evidence_snapshot = []
            integrity_failures = []
            valid_evidence_ids = set()

            for evidence in evidence_records:
                integrity_valid, failures = (
                    _verify_evidence_integrity(evidence)
                )

                if not integrity_valid:
                    integrity_failures.extend(failures)
                elif evidence.collection_status == "collected":
                    valid_evidence_ids.add(evidence.pk)

                evidence_snapshot.append({
                    "evidence_id": evidence.pk,
                    "evidence_type": evidence.evidence_type,
                    "source_url": evidence.source_url,
                    "source_name": evidence.source_name,
                    "collection_status": evidence.collection_status,
                    "http_status": evidence.http_status,
                    "content_sha256": evidence.content_sha256,
                    "evidence_sha256": evidence.evidence_sha256,
                    "integrity_valid": integrity_valid,
                    "usable_for_verification": (
                        integrity_valid
                        and evidence.collection_status == "collected"
                    ),
                    "claims": _get_claims(evidence),
                    "collected_at": (
                        evidence.collected_at.isoformat()
                        if evidence.collected_at
                        else None
                    ),
                })

            conflicts = _find_evidence_conflicts(
                evidence_records,
                valid_evidence_ids,
            )

            confirmed_license_absence = (
                _has_confirmed_license_absence(
                    evidence_records,
                    valid_evidence_ids,
                )
            )

            evidence_backed_prohibited_usage = (
                _has_evidence_backed_prohibited_usage(
                    evidence_records,
                    valid_evidence_ids,
                )
            )

            independent_rights_evidence_complete = (
                _has_complete_evidence_categories(
                    evidence_records,
                    valid_evidence_ids,
                )
            )

            author_authority_evidence_available = (
                _has_author_authority_evidence(
                    evidence_records,
                    valid_evidence_ids,
                )
            )

            source_page_records = [
                evidence
                for evidence in evidence_records
                if evidence.evidence_type == "source_page"
            ]

            extraction_statuses = [
                _get_source_extraction_status(evidence)
                for evidence in source_page_records
            ]

            source_page_metadata_extraction_status = (
                extraction_statuses[-1]
                if extraction_statuses
                else "not_available"
            )

            unverified_prohibition_metadata = (
                candidate.commercial_use_allowed is False
                or candidate.modification_allowed is False
            )

            missing_commercial_permission = (
                candidate.commercial_use_allowed is None
            )

            missing_modification_permission = (
                candidate.modification_allowed is None
            )

            evidence_integrity_valid = not integrity_failures
            evidence_conflicts_detected = bool(conflicts)

            checks = {
                "evidence_integrity_valid": evidence_integrity_valid,
                "evidence_integrity_failures": integrity_failures,
                "evidence_conflicts_detected": evidence_conflicts_detected,
                "evidence_conflicts": conflicts,
                "confirmed_license_absence": confirmed_license_absence,
                "evidence_backed_prohibited_usage": (
                    evidence_backed_prohibited_usage
                ),
                "unverified_prohibition_metadata": (
                    unverified_prohibition_metadata
                ),
                "missing_commercial_permission": (
                    missing_commercial_permission
                ),
                "missing_modification_permission": (
                    missing_modification_permission
                ),
                "independent_rights_evidence_complete": (
                    independent_rights_evidence_complete
                ),
                "author_authority_evidence_available": (
                    author_authority_evidence_available
                ),
                "source_page_metadata_extraction_status": (
                    source_page_metadata_extraction_status
                ),
                "evidence_count": len(evidence_records),
                "valid_evidence_count": len(valid_evidence_ids),
                "automatic_accept_enabled": False,
            }

            reasons = []

            if not evidence_records:
                reasons.append(
                    "Hak doğrulaması için henüz kanıt kaydı bulunmuyor."
                )

            if integrity_failures:
                reasons.append(
                    "Bir veya daha fazla kanıt kaydının bütünlüğü doğrulanamadı."
                )

            if evidence_conflicts_detected:
                reasons.append(
                    "Hak kanıtları arasında birbiriyle çelişen bilgiler bulundu."
                )

            if confirmed_license_absence:
                reasons.append(
                    "Tamamlanmış kaynak incelemesi lisans bilgisinin bulunmadığını doğruladı."
                )

            if evidence_backed_prohibited_usage:
                reasons.append(
                    "Toplanmış lisans veya izin kanıtında kullanım kısıtlaması bulundu."
                )

            if unverified_prohibition_metadata:
                reasons.append(
                    "Sağlayıcı metadata bilgisi kullanım yasağı gösteriyor ancak bu bilgi bağımsız kanıtla doğrulanmadı."
                )

            if missing_commercial_permission:
                reasons.append(
                    "Ticari kullanım izni bilgisi eksik."
                )

            if missing_modification_permission:
                reasons.append(
                    "Değişiklik yapma izni bilgisi eksik."
                )

            if not independent_rights_evidence_complete:
                reasons.append(
                    "Bağımsız hak kanıtı kategorileri henüz tamamlanmadı."
                )

            if not author_authority_evidence_available:
                reasons.append(
                    "Eser sahibinin hak sahipliği veya yetkisi bağımsız kanıtla doğrulanmadı."
                )

            if source_page_metadata_extraction_status != "complete":
                reasons.append(
                    "Kaynak sayfası metadata çıkarımı tamamlanmış değil."
                )

            if evidence_conflicts_detected:
                decision = ImageRightsVerification.Decision.REVIEW

            elif confirmed_license_absence:
                decision = ImageRightsVerification.Decision.REJECT

            elif evidence_backed_prohibited_usage:
                decision = ImageRightsVerification.Decision.REJECT

            else:
                decision = ImageRightsVerification.Decision.REVIEW

                reasons.append(
                    "Mevcut doğrulama politikası otomatik ACCEPT kararına izin vermiyor."
                )

            return ImageRightsVerification.objects.create(
                image_candidate=candidate,
                decision=decision,
                verifier_name=VERIFIER_NAME,
                verifier_version=VERIFIER_VERSION,
                policy_version=RIGHTS_POLICY_VERSION,
                metadata_snapshot=metadata_snapshot,
                evidence_snapshot=evidence_snapshot,
                checks=checks,
                reasons=reasons,
            )

    except ImageRightsVerificationError:
        raise
    except ImageCandidate.DoesNotExist as exc:
        raise ImageRightsVerificationError(
            "Doğrulanacak görsel kaydı bulunamadı."
        ) from exc
    except Exception as exc:
        raise ImageRightsVerificationError(
            "Görsel hak doğrulaması sırasında beklenmeyen bir hata oluştu."
        ) from exc
