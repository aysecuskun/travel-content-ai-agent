
"""Collect and persist immutable image-rights evidence records."""
from django.utils import timezone
import hashlib
import json
from urllib.parse import urlsplit

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.catalog.models import (
    ImageCandidate,
    ImageRightsEvidence,
)


class ImageRightsEvidenceError(ValidationError):
    """Raised when image-rights evidence cannot be recorded."""


def _calculate_sha256(content):
    """
    Calculate a deterministic SHA-256 hash.

    Dictionaries and lists are serialized as canonical JSON so that
    key ordering and whitespace do not affect the resulting hash.
    """
    if content is None:
        return ""

    if isinstance(content, bytes):
        raw_content = content

    elif isinstance(content, (dict, list)):
        try:
            serialized = json.dumps(
                content,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
                allow_nan=False,
            )
        except (TypeError, ValueError) as exc:
            raise ImageRightsEvidenceError(
                "Kanıt içeriği geçerli JSON biçiminde olmalıdır."
            ) from exc

        raw_content = serialized.encode("utf-8")

    else:
        raw_content = str(content).encode("utf-8")

    return hashlib.sha256(raw_content).hexdigest()


def _calculate_evidence_sha256(
    image_candidate_id,
    evidence_type,
    source_url,
    source_name,
    collection_status,
    http_status,
    content_sha256,
    content_snapshot,
    claims,
    collector_name,
    collector_version,
    collection_note,
    collected_at,
):
    """
    Calculate a canonical hash covering the complete evidence record.

    The hash includes provenance, collected content, extracted claims,
    collector information and collection metadata.
    """
    evidence_payload = {
        "image_candidate_id": image_candidate_id,
        "evidence_type": evidence_type,
        "source_url": source_url,
        "source_name": source_name,
        "collection_status": collection_status,
        "http_status": http_status,
        "content_sha256": content_sha256,
        "content_snapshot": content_snapshot,
        "claims": claims,
        "collector_name": collector_name,
        "collector_version": collector_version,
        "collection_note": collection_note,
        "collected_at": collected_at.isoformat(),
    }

    return _calculate_sha256(evidence_payload)


def _validate_source_url(source_url):
    """Validate the structure of an evidence source URL."""

    if not source_url:
        return

    if not isinstance(source_url, str):
        raise ImageRightsEvidenceError(
            "Kanıt kaynak adresi metin biçiminde olmalıdır."
        )

    if len(source_url) > 2000:
        raise ImageRightsEvidenceError(
            "Kanıt kaynak adresi 2000 karakterden uzun olamaz."
        )

    if any(
        character.isspace() or ord(character) < 32
        for character in source_url
    ):
        raise ImageRightsEvidenceError(
            "Kanıt kaynak adresi boşluk veya kontrol karakteri içeremez."
        )

    try:
        parsed = urlsplit(source_url)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError as exc:
        raise ImageRightsEvidenceError(
            "Kanıt kaynak adresi geçersiz."
        ) from exc

    if parsed.scheme.lower() not in {"http", "https"}:
        raise ImageRightsEvidenceError(
            "Kanıt kaynak adresi HTTP veya HTTPS olmalıdır."
        )

    if not parsed.netloc or not hostname:
        raise ImageRightsEvidenceError(
            "Kanıt kaynak adresinde geçerli bir sunucu adı bulunmalıdır."
        )

    if parsed.username is not None or parsed.password is not None:
        raise ImageRightsEvidenceError(
            "Kimlik bilgisi içeren kaynak adresleri kabul edilmez."
        )

    if port is not None and not 1 <= port <= 65535:
        raise ImageRightsEvidenceError(
            "Kanıt kaynak adresindeki port numarası geçersiz."
        )


@transaction.atomic
def record_image_rights_evidence(
    image_candidate,
    evidence_type,
    source_url="",
    source_name="",
    content_snapshot=None,
    claims=None,
    collection_status=ImageRightsEvidence.CollectionStatus.COLLECTED,
    http_status=None,
    collector_name="",
    collector_version="",
    collection_note="",
):
    """
    Persist one immutable evidence record.

    This service records evidence only. It does not verify ownership,
    establish legal permission, or approve an image for publication.
    """

    if not isinstance(image_candidate, ImageCandidate):
        raise ImageRightsEvidenceError(
            "Geçerli bir ImageCandidate nesnesi verilmelidir."
        )

    if image_candidate.pk is None:
        raise ImageRightsEvidenceError(
            "Kaydedilmemiş görsel için kanıt kaydedilemez."
        )

    if evidence_type not in ImageRightsEvidence.EvidenceType.values:
        raise ImageRightsEvidenceError(
            "Geçersiz kanıt türü."
        )

    if collection_status not in ImageRightsEvidence.CollectionStatus.values:
        raise ImageRightsEvidenceError(
            "Geçersiz kanıt toplama durumu."
        )

    if http_status is not None:
        if (
            isinstance(http_status, bool)
            or not isinstance(http_status, int)
            or not 100 <= http_status <= 599
        ):
            raise ImageRightsEvidenceError(
                "Geçersiz HTTP durum kodu."
            )

    _validate_source_url(source_url)

    try:
        candidate = (
            ImageCandidate.objects
            .select_for_update()
            .get(pk=image_candidate.pk)
        )
    except ImageCandidate.DoesNotExist as exc:
        raise ImageRightsEvidenceError(
            "Görsel adayı veritabanında bulunamadı."
        ) from exc

    snapshot = {} if content_snapshot is None else content_snapshot
    evidence_claims = {} if claims is None else claims

    if not isinstance(snapshot, dict):
        raise ImageRightsEvidenceError(
            "Kanıt içerik özeti sözlük biçiminde olmalıdır."
        )

    if not isinstance(evidence_claims, dict):
        raise ImageRightsEvidenceError(
            "Kanıt iddiaları sözlük biçiminde olmalıdır."
        )

    content_hash = (
        _calculate_sha256(snapshot)
        if snapshot
        else ""
    )

    collected_at = timezone.now()

    evidence_hash = _calculate_evidence_sha256(
        image_candidate_id=candidate.pk,
        evidence_type=evidence_type,
        source_url=source_url,
        source_name=source_name,
        collection_status=collection_status,
        http_status=http_status,
        content_sha256=content_hash,
        content_snapshot=snapshot,
        claims=evidence_claims,
        collector_name=collector_name,
        collector_version=collector_version,
        collection_note=collection_note,
        collected_at=collected_at,
    )

    return ImageRightsEvidence.objects.create(
        image_candidate=candidate,
        evidence_type=evidence_type,
        source_url=source_url,
        source_name=source_name,
        collection_status=collection_status,
        http_status=http_status,
        content_sha256=content_hash,
        evidence_sha256=evidence_hash,
        content_snapshot=snapshot,
        claims=evidence_claims,
        collector_name=collector_name,
        collector_version=collector_version,
        collection_note=collection_note,
        collected_at=collected_at,
    )
