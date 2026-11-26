
import json

from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from django.core.serializers.json import DjangoJSONEncoder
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
    """Aday kayıt işleminin sonucunu temsil eder."""

    status: Literal["created", "matched", "review_required"]
    catalog_item: CatalogItem | None
    review: DiscoveryCandidateReview | None
    evidence_count: int
    message: str


ALLOWED_EVIDENCE_FIELDS = {
    "source_result_id",
    "source_type",
    "source_name",
    "source_url",
    "source_title",
    "evidence_type",
    "supports_criterion",
    "evidence_text",
    "observed_data",
    "reliability_score",
    "evidence_confidence",
    "collected_at",
}


def make_json_safe(value):
    """Decimal ve datetime gibi değerleri JSON uyumlu hale getirir."""

    return json.loads(
        json.dumps(
            value,
            cls=DjangoJSONEncoder,
        )
    )


def prepare_evidence(evidence_data):
    """Kaynak kanıtı verisini kontrol ederek hazırlar."""

    if not isinstance(evidence_data, dict):
        raise TypeError("Her kaynak kanıtı bir sözlük olmalıdır.")

    unknown_fields = set(evidence_data) - ALLOWED_EVIDENCE_FIELDS

    if unknown_fields:
        raise ValueError(
            f"Desteklenmeyen kanıt alanları: {unknown_fields}"
        )

    prepared_data = evidence_data.copy()

    if not prepared_data.get("source_name"):
        raise ValueError("Kaynak adı boş bırakılamaz.")

    source_result_id = prepared_data.get("source_result_id")

    if source_result_id is not None:
        if (
            isinstance(source_result_id, bool)
            or not isinstance(source_result_id, int)
            or source_result_id <= 0
        ):
            raise ValueError("Geçersiz araştırma kaynağı kimliği.")

    prepared_data["observed_data"] = make_json_safe(
        prepared_data.get("observed_data", {})
    )

    return prepared_data


def validate_evidence_sources(discovery_run, evidences):
    """Kanıtların aynı keşif çalışmasına ait kaynakları kullandığını doğrular."""

    source_ids = {
        evidence["source_result_id"]
        for evidence in evidences
        if evidence.get("source_result_id") is not None
    }

    if not source_ids:
        return

    valid_ids = set(
        DiscoverySourceResult.objects.filter(
            pk__in=source_ids,
            discovery_run=discovery_run,
        ).values_list("pk", flat=True)
    )

    invalid_ids = source_ids - valid_ids

    if invalid_ids:
        raise ValueError(
            "Kanıtlarda bu keşif çalışmasına ait olmayan kaynaklar var: "
            f"{invalid_ids}"
        )


def save_evidence(discovery_run, catalog_item, evidences):
    """Kaynak kanıtlarını mevcut katalog kaydına ekler."""

    saved_count = 0

    for evidence_data in evidences:
        prepared_data = prepare_evidence(evidence_data)

        evidence = DiscoveryEvidence(
            discovery_run=discovery_run,
            catalog_item=catalog_item,
            **prepared_data,
        )

        evidence.full_clean()
        evidence.save()

        saved_count += 1

    return saved_count


@transaction.atomic
def persist_candidate(
    discovery_run: DiscoveryRun,
    candidate: DiscoveryCandidate,
    evidences: list[dict],
) -> CandidatePersistenceResult:
    """
    Doğrulanmış adayı mükerrerlik kontrolünden geçirerek kaydeder.

    Sonuçlar:
    - created: Yeni katalog kaydı oluşturuldu.
    - matched: Kesin eşleşme bulundu.
    - review_required: Olası eşleşme yönetici incelemesine bırakıldı.
    """

    if not isinstance(candidate, DiscoveryCandidate):
        raise TypeError(
            "candidate, DiscoveryCandidate nesnesi olmalıdır."
        )

    if not isinstance(discovery_run, DiscoveryRun):
        raise TypeError(
            "discovery_run, DiscoveryRun nesnesi olmalıdır."
        )

    if discovery_run.pk is None:
        raise ValueError("Keşif çalışması önce kaydedilmelidir.")

    if (
        discovery_run.item_type != DiscoveryRun.ItemType.ALL
        and discovery_run.item_type != candidate.item_type
    ):
        raise ValueError(
            "Adayın içerik türü keşif çalışmasının türüyle uyuşmuyor."
        )

    if not evidences:
        raise ValueError(
            "Adayı kaydetmek için en az bir kaynak kanıtı gereklidir."
        )

    prepared_evidences = [
        prepare_evidence(evidence)
        for evidence in evidences
    ]

    validate_evidence_sources(
        discovery_run,
        prepared_evidences,
    )

    catalog_items = CatalogItem.objects.select_for_update().filter(
        item_type=candidate.item_type,
    )

    match_result = find_duplicate_match(
        candidate,
        catalog_items=catalog_items,
    )

    # 1. Kesin eşleşme bulundu.
    if (
        match_result.status
        == CatalogItem.DuplicateStatus.CONFIRMED_MATCH
    ):
        matched_item = match_result.matched_item

        if matched_item is None:
            raise RuntimeError(
                "Kesin eşleşme sonucu var ancak katalog kaydı bulunamadı."
            )

        evidence_count = save_evidence(
            discovery_run,
            matched_item,
            prepared_evidences,
        )

        return CandidatePersistenceResult(
            status="matched",
            catalog_item=matched_item,
            review=None,
            evidence_count=evidence_count,
            message="Mevcut katalog kaydıyla kesin eşleşme bulundu.",
        )

    # 2. Olası eşleşme bulundu.
    if (
        match_result.status
        == CatalogItem.DuplicateStatus.POSSIBLE_MATCH
    ):
        matched_item = match_result.matched_item

        if matched_item is None:
            raise RuntimeError(
                "Olası eşleşme sonucu var ancak katalog kaydı bulunamadı."
            )

        candidate_snapshot = candidate.model_dump(mode="json")

        candidate_snapshot["evidence"] = make_json_safe(
            prepared_evidences
        )

        review = DiscoveryCandidateReview.objects.create(
            discovery_run=discovery_run,
            matched_catalog_item=matched_item,
            candidate_snapshot=candidate_snapshot,
            match_confidence=Decimal(
                str(match_result.confidence)
            ),
            match_reason=match_result.reason,
            status=DiscoveryCandidateReview.Status.PENDING,
        )

        return CandidatePersistenceResult(
            status="review_required",
            catalog_item=None,
            review=review,
            evidence_count=0,
            message="Olası eşleşme bulundu. Yönetici incelemesi bekleniyor.",
        )

    # 3. Eşleşme bulunamadı. Yeni katalog kaydı oluştur.
    catalog_item = CatalogItem(
        name=candidate.name,
        alternative_names=candidate.alternative_names,
        item_type=candidate.item_type,
        country=candidate.country,
        city=candidate.city,
        district=candidate.district or "",
        latitude=candidate.latitude,
        longitude=candidate.longitude,
        discovery_summary=candidate.discovery_summary,
        status=CatalogItem.Status.DISCOVERED,
        duplicate_status=CatalogItem.DuplicateStatus.NO_MATCH,
    )

    catalog_item.full_clean()
    catalog_item.save()

    evidence_count = save_evidence(
        discovery_run,
        catalog_item,
        prepared_evidences,
    )

    return CandidatePersistenceResult(
        status="created",
        catalog_item=catalog_item,
        review=None,
        evidence_count=evidence_count,
        message="Yeni katalog kaydı ve kaynak kanıtları oluşturuldu.",
    )
