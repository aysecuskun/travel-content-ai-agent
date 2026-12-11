
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from datetime import date, datetime
from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.catalog.models import (
    CatalogItem,
    DiscoveryCandidateReview,
    DiscoveryEvidence,
    DiscoveryRun,
    DiscoverySourceResult,
)
from apps.catalog.services.candidate_validator import DiscoveryCandidate
from apps.catalog.services.duplicate_matcher import find_duplicate_match


@dataclass
class CandidatePersistenceResult:
    """Aday kaydetme işleminin sonucunu temsil eder."""

    status: str
    catalog_item: CatalogItem | None = None
    review: DiscoveryCandidateReview | None = None
    evidence_count: int = 0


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

ALLOWED_CONTENT_SOURCE_TYPES = {
    "official",
    "government",
    "academic",
    "encyclopedia",
    "news",
}


def _json_safe(value: Any):
    """JSONField içinde saklanabilecek değerler üretir."""

    if isinstance(value, Decimal):
        return str(value)

    if isinstance(value, (datetime, date)):
        return value.isoformat()

    if isinstance(value, dict):
        return {
            str(key): _json_safe(item)
            for key, item in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]

    return value


def _validate_inputs(discovery_run, candidate, evidences):
    """Persister girişlerini doğrular."""

    if not isinstance(discovery_run, DiscoveryRun):
        raise TypeError(
            "discovery_run bir DiscoveryRun nesnesi olmalıdır."
        )

    if not discovery_run.pk:
        raise ValueError(
            "Kaydedilmemiş bir DiscoveryRun kullanılamaz."
        )

    if not isinstance(candidate, DiscoveryCandidate):
        raise TypeError(
            "candidate bir DiscoveryCandidate nesnesi olmalıdır."
        )

    if not isinstance(evidences, (list, tuple)) or not evidences:
        raise ValueError(
            "En az bir kaynak kanıtı sağlanmalıdır."
        )

    if (
        discovery_run.item_type != DiscoveryRun.ItemType.ALL
        and discovery_run.item_type != candidate.item_type
    ):
        raise ValueError(
            "Aday türü, keşif çalışmasının türüyle uyuşmuyor."
        )

    for evidence in evidences:
        if not isinstance(evidence, dict):
            raise TypeError(
                "Her kanıt bir dict olmalıdır."
            )

        unknown_fields = set(evidence) - ALLOWED_EVIDENCE_FIELDS

        if unknown_fields:
            raise ValueError(
                "Bilinmeyen kanıt alanları: "
                + ", ".join(sorted(unknown_fields))
            )

        source_name = evidence.get("source_name")

        if not isinstance(source_name, str) or not source_name.strip():
            raise ValueError(
                "source_name boş olmayan bir metin olmalıdır."
            )

        source_result_id = evidence.get("source_result_id")

        # Kaynak ilişkisi mevcut aday kayıt akışında isteğe bağlıdır.
        if source_result_id is None:
            continue

        if (
            isinstance(source_result_id, bool)
            or not isinstance(source_result_id, int)
            or source_result_id <= 0
        ):
            raise ValueError(
                "source_result_id pozitif bir tam sayı olmalıdır."
            )

        source_exists = DiscoverySourceResult.objects.filter(
            pk=source_result_id,
            discovery_run=discovery_run,
        ).exists()

        if not source_exists:
            raise ValueError(
                "Kaynak bulunamadı veya başka bir keşif çalışmasına ait."
            )


def _prepare_evidence(discovery_run, catalog_item, evidence_data):
    """DiscoveryEvidence modelini hazırlar ve doğrular."""

    values = dict(evidence_data)

    source_result_id = values.pop("source_result_id", None)

    evidence = DiscoveryEvidence(
        discovery_run=discovery_run,
        catalog_item=catalog_item,
        source_result_id=source_result_id,
        **values,
    )

    evidence.full_clean()
    return evidence


def _save_evidences(discovery_run, catalog_item, evidences):
    """Kanıtları doğrulayarak kaydeder."""

    saved_count = 0

    for evidence_data in evidences:
        evidence = _prepare_evidence(
            discovery_run,
            catalog_item,
            evidence_data,
        )
        evidence.save()
        saved_count += 1

    return saved_count


def _build_candidate_snapshot(candidate, evidences):
    """İnceleme için aday ve kanıtların anlık görüntüsünü oluşturur."""

    candidate_data = candidate.model_dump(mode="json")

    candidate_data["evidence"] = [
        _json_safe(dict(evidence))
        for evidence in evidences
    ]

    return candidate_data


def _create_review(
    discovery_run,
    candidate,
    evidences,
    match_result,
):
    """Muhtemel mükerrer aday için inceleme kaydı oluşturur."""

    confidence = match_result.confidence

    if confidence is None:
        confidence = Decimal("0")

    confidence = Decimal(str(confidence))
    confidence = max(
        Decimal("0"),
        min(Decimal("100"), confidence),
    )

    return DiscoveryCandidateReview.objects.create(
        discovery_run=discovery_run,
        matched_catalog_item=match_result.matched_item,
        candidate_snapshot=_build_candidate_snapshot(
            candidate,
            evidences,
        ),
        match_confidence=confidence,
        match_reason=str(match_result.reason or ""),
        status=DiscoveryCandidateReview.Status.PENDING,
    )


def _decimal_or_none(value, field_name):
    """Bir değeri güvenli Decimal değerine dönüştürür."""

    if value is None:
        return None

    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError(
            f"{field_name} geçerli bir sayısal değer olmalıdır."
        ) from exc

    if not result.is_finite():
        raise ValueError(
            f"{field_name} sonlu bir sayısal değer olmalıdır."
        )

    return result.quantize(Decimal("0.01"))


def _validated_review_evidence(review, evidence_data):
    """
    İnceleme snapshot'ındaki kanıtı doğrular.

    Kaynak metadata'sı snapshot'tan körü körüne alınmaz.
    DiscoverySourceResult kaydı esas alınır.
    """

    if not isinstance(evidence_data, dict):
        raise TypeError(
            "İnceleme snapshot'ındaki her kanıt bir dict olmalıdır."
        )

    unknown_fields = set(evidence_data) - ALLOWED_EVIDENCE_FIELDS

    if unknown_fields:
        raise ValueError(
            "Bilinmeyen kanıt alanları: "
            + ", ".join(sorted(unknown_fields))
        )

    source_result_id = evidence_data.get("source_result_id")

    if (
        isinstance(source_result_id, bool)
        or not isinstance(source_result_id, int)
        or source_result_id <= 0
    ):
        raise ValueError(
            "Onaylanan kanıt için geçerli source_result_id gereklidir."
        )

    source_result = DiscoverySourceResult.objects.filter(
        pk=source_result_id,
        discovery_run=review.discovery_run,
    ).first()

    if source_result is None:
        raise ValueError(
            "Kanıtın kaynak kaydı aynı keşif çalışmasında bulunamadı."
        )

    if source_result.status != DiscoverySourceResult.Status.PROCESSED:
        raise ValueError(
            "Onaylanan kanıtın kaynağı işlenmiş durumda değil."
        )

    if source_result.source_type not in ALLOWED_CONTENT_SOURCE_TYPES:
        raise ValueError(
            "Kanıt kaynağının türü içerik üretimi için uygun değil."
        )

    snapshot_source_type = evidence_data.get("source_type")

    if (
        snapshot_source_type is not None
        and snapshot_source_type != source_result.source_type
    ):
        raise ValueError(
            "Snapshot kaynak türü, doğrulanmış kaynak kaydıyla uyuşmuyor."
        )

    snapshot_source_url = evidence_data.get("source_url")

    if (
        snapshot_source_url
        and snapshot_source_url != source_result.source_url
    ):
        raise ValueError(
            "Snapshot kaynak URL'si, doğrulanmış kaynak kaydıyla uyuşmuyor."
        )

    snapshot_source_title = evidence_data.get("source_title")

    if (
        snapshot_source_title
        and snapshot_source_title != source_result.source_title
    ):
        raise ValueError(
            "Snapshot kaynak başlığı, doğrulanmış kaynak kaydıyla uyuşmuyor."
        )

    source_name = evidence_data.get("source_name")

    if not isinstance(source_name, str) or not source_name.strip():
        raise ValueError(
            "Kanıtın source_name alanı boş olamaz."
        )

    evidence_text = evidence_data.get("evidence_text")

    if not isinstance(evidence_text, str) or not evidence_text.strip():
        raise ValueError(
            "Kanıt metni boş olamaz."
        )

    observed_data = evidence_data.get("observed_data", {})

    if not isinstance(observed_data, dict):
        raise ValueError(
            "observed_data bir dict olmalıdır."
        )

    confidence = _decimal_or_none(
        evidence_data.get("evidence_confidence"),
        "evidence_confidence",
    )

    if confidence is not None and not Decimal("0") <= confidence <= Decimal("1"):
        raise ValueError(
            "evidence_confidence 0 ile 1 arasında olmalıdır."
        )

    reliability = _decimal_or_none(
        source_result.reliability_score,
        "reliability_score",
    )

    if reliability is not None and not Decimal("0") <= reliability <= Decimal("1"):
        raise ValueError(
            "Kaynak güvenilirlik puanı 0 ile 1 arasında olmalıdır."
        )

    # Kaynak metadata'sı ve güvenilirlik puanı doğrulanmış
    # DiscoverySourceResult kaydından alınır.
    return {
        "source_result_id": source_result.pk,
        "source_type": source_result.source_type,
        "source_name": source_name.strip(),
        "source_url": source_result.source_url,
        "source_title": source_result.source_title,
        "evidence_type": evidence_data.get("evidence_type"),
        "supports_criterion": evidence_data.get("supports_criterion"),
        "evidence_text": evidence_text.strip(),
        "observed_data": _json_safe(observed_data),
        "reliability_score": reliability,
        "evidence_confidence": confidence,
        "collected_at": source_result.collected_at,
    }


def _evidence_already_exists(
    discovery_run,
    catalog_item,
    evidence,
):
    """
    Aynı kanıtın tekrar kaydedilmesini engeller.

    Aynı kaynaktan gelen farklı kanıt metinleri ayrı kayıtlar
    olarak korunur.
    """

    return DiscoveryEvidence.objects.filter(
        discovery_run=discovery_run,
        catalog_item=catalog_item,
        source_result_id=evidence["source_result_id"],
        evidence_type=evidence["evidence_type"],
        supports_criterion=evidence["supports_criterion"],
        evidence_text=evidence["evidence_text"],
    ).exists()


@transaction.atomic
def persist_approved_review_evidence(review):
    """
    Onaylanmış CandidateReview snapshot'ındaki kanıtları katalog
    kaydına aktarır.

    İşlem idempotenttir. Aynı inceleme tekrar işlendiğinde mevcut
    kanıtlar çoğaltılmaz.

    Yalnızca APPROVED durumundaki incelemeler işlenebilir.
    """

    if not isinstance(review, DiscoveryCandidateReview):
        raise TypeError(
            "review bir DiscoveryCandidateReview nesnesi olmalıdır."
        )

    if not review.pk:
        raise ValueError(
            "Kaydedilmemiş bir CandidateReview kullanılamaz."
        )

    review = (
        DiscoveryCandidateReview.objects
        .select_for_update()
        .select_related(
            "discovery_run",
            "matched_catalog_item",
        )
        .get(pk=review.pk)
    )

    if review.status != DiscoveryCandidateReview.Status.APPROVED:
        raise ValueError(
            "Yalnızca onaylanmış CandidateReview kayıtları işlenebilir."
        )

    if review.matched_catalog_item_id is None:
        raise ValueError(
            "Onaylanan incelemede eşleşen katalog kaydı bulunamadı."
        )

    snapshot = review.candidate_snapshot

    if not isinstance(snapshot, dict):
        raise ValueError(
            "CandidateReview snapshot formatı geçersiz."
        )

    evidences = snapshot.get("evidence")

    if not isinstance(evidences, list) or not evidences:
        raise ValueError(
            "Onaylanan adayın snapshot'ında kanıt bulunamadı."
        )

    saved_count = 0

    for evidence_data in evidences:
        validated_data = _validated_review_evidence(
            review,
            evidence_data,
        )

        if _evidence_already_exists(
            review.discovery_run,
            review.matched_catalog_item,
            validated_data,
        ):
            continue

        evidence = _prepare_evidence(
            review.discovery_run,
            review.matched_catalog_item,
            validated_data,
        )
        evidence.save()
        saved_count += 1

    return saved_count


@transaction.atomic
def persist_approved_review_evidences(discovery_run):
    """
    Bir DiscoveryRun içindeki onaylanmış incelemelerin kanıtlarını
    katalog kayıtlarına aktarır.

    Workflow yeniden başlatıldığında güvenle çağrılabilir.
    """

    if not isinstance(discovery_run, DiscoveryRun):
        raise TypeError(
            "discovery_run bir DiscoveryRun nesnesi olmalıdır."
        )

    if not discovery_run.pk:
        raise ValueError(
            "Kaydedilmemiş bir DiscoveryRun kullanılamaz."
        )

    reviews = (
        DiscoveryCandidateReview.objects
        .filter(
            discovery_run=discovery_run,
            status=DiscoveryCandidateReview.Status.APPROVED,
        )
        .select_related(
            "discovery_run",
            "matched_catalog_item",
        )
        .order_by("pk")
    )

    saved_count = 0

    for review in reviews:
        saved_count += persist_approved_review_evidence(review)

    return saved_count


@transaction.atomic
def persist_candidate(discovery_run, candidate, evidences=None):
    """
    Keşif adayını katalogda oluşturur, mevcut kayıtla eşleştirir
    veya insan incelemesine gönderir.
    """

    _validate_inputs(
        discovery_run,
        candidate,
        evidences,
    )

    match_result = find_duplicate_match(candidate)

    if match_result.status == CatalogItem.DuplicateStatus.POSSIBLE_MATCH:
        review = _create_review(
            discovery_run,
            candidate,
            evidences,
            match_result,
        )

        return CandidatePersistenceResult(
            status="review_required",
            review=review,
            evidence_count=0,
        )

    if match_result.status == CatalogItem.DuplicateStatus.CONFIRMED_MATCH:
        matched_item = match_result.matched_item

        if matched_item is None:
            raise ValueError(
                "Kesin eşleşme sonucunda katalog kaydı bulunamadı."
            )

        evidence_count = _save_evidences(
            discovery_run,
            matched_item,
            evidences,
        )

        return CandidatePersistenceResult(
            status="matched",
            catalog_item=matched_item,
            evidence_count=evidence_count,
        )

    if match_result.status != CatalogItem.DuplicateStatus.NO_MATCH:
        raise ValueError(
            "Beklenmeyen mükerrer eşleşme durumu: "
            f"{match_result.status}"
        )

    candidate_data = candidate.model_dump(mode="python")

    catalog_item = CatalogItem(
        name=candidate_data["name"],
        alternative_names=candidate_data["alternative_names"],
        item_type=candidate_data["item_type"],
        country=candidate_data["country"],
        city=candidate_data["city"],
        district=candidate_data["district"],
        latitude=candidate_data["latitude"],
        longitude=candidate_data["longitude"],
        discovery_summary=candidate_data["discovery_summary"],
        status=CatalogItem.Status.DISCOVERED,
        duplicate_status=CatalogItem.DuplicateStatus.NO_MATCH,
    )

    catalog_item.full_clean()
    catalog_item.save()

    evidence_count = _save_evidences(
        discovery_run,
        catalog_item,
        evidences,
    )

    return CandidatePersistenceResult(
        status="created",
        catalog_item=catalog_item,
        evidence_count=evidence_count,
    )
