
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

from django.utils import timezone

from apps.catalog.models import CatalogItem, DiscoveryEvidence


SCORING_VERSION = "v1"

SCORING_WEIGHTS = {
    "popularity": Decimal("0.50"),
    "source_reliability": Decimal("0.25"),
    "content_value": Decimal("0.15"),
    "product_value": Decimal("0.10"),
}

CRITERION_SCORE_KEY = "criterion_score"

CRITERION_MAPPING = {
    "popularity": DiscoveryEvidence.SupportsCriterion.POPULARITY,
    "content_value": DiscoveryEvidence.SupportsCriterion.CONTENT_VALUE,
    "product_value": DiscoveryEvidence.SupportsCriterion.PRODUCT_VALUE,
}


@dataclass
class CatalogScoringResult:
    """Katalog puanlama işleminin sonucunu temsil eder."""

    status: str
    popularity_score: Decimal | None
    source_reliability_score: Decimal | None
    content_value_score: Decimal | None
    product_value_score: Decimal | None
    total_score: Decimal | None
    score_details: dict
    explanation: str


def to_decimal(value):
    """Değeri güvenli biçimde Decimal türüne dönüştürür."""

    try:
        return Decimal(str(value))
    except (TypeError, ValueError, ArithmeticError) as exc:
        raise ValueError(
            f"Geçersiz puan değeri: {value}"
        ) from exc


def normalize_score(value):
    """0-100 aralığındaki puanı iki ondalık basamağa yuvarlar."""

    score = to_decimal(value)

    if not Decimal("0") <= score <= Decimal("100"):
        raise ValueError(
            "Kriter puanı 0 ile 100 arasında olmalıdır."
        )

    return score.quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )


def weighted_average(evidences, value_getter):
    """
    Kanıt puanlarını evidence_confidence değerine göre
    ağırlıklı ortalama ile hesaplar.
    """

    weighted_total = Decimal("0")
    confidence_total = Decimal("0")

    for evidence in evidences:
        confidence = to_decimal(
            evidence.evidence_confidence
        )

        if not Decimal("0") <= confidence <= Decimal("1"):
            raise ValueError(
                "Kanıt güveni 0 ile 1 arasında olmalıdır."
            )

        if confidence == 0:
            continue

        value = value_getter(evidence)

        if value is None:
            continue

        weighted_total += value * confidence
        confidence_total += confidence

    if confidence_total == 0:
        return None

    return normalize_score(
        weighted_total / confidence_total
    )


def calculate_criterion_score(evidences, criterion):
    """Belirli bir kriteri destekleyen kanıtların puanını hesaplar."""

    criterion_evidences = [
        evidence
        for evidence in evidences
        if evidence.supports_criterion == criterion
    ]

    if not criterion_evidences:
        return None

    def get_criterion_score(evidence):
        observed_data = evidence.observed_data or {}

        if CRITERION_SCORE_KEY not in observed_data:
            return None

        return normalize_score(
            observed_data[CRITERION_SCORE_KEY]
        )

    return weighted_average(
        criterion_evidences,
        get_criterion_score,
    )


def calculate_source_reliability(evidences):
    """Kaynak güvenilirliğini tüm kanıtların güven puanlarından hesaplar."""

    def get_reliability(evidence):
        if evidence.reliability_score is None:
            return None

        reliability = to_decimal(
            evidence.reliability_score
        )

        if not Decimal("0") <= reliability <= Decimal("1"):
            raise ValueError(
                "Kaynak güvenilirliği 0 ile 1 arasında olmalıdır."
            )

        return reliability * Decimal("100")

    return weighted_average(
        evidences,
        get_reliability,
    )


def calculate_catalog_score(catalog_item):
    """
    Katalog kaydının dört kriter puanını ve toplam puanını hesaplar.

    Bu fonksiyon veritabanında değişiklik yapmaz.
    """

    if not isinstance(catalog_item, CatalogItem):
        raise TypeError(
            "catalog_item, CatalogItem nesnesi olmalıdır."
        )

    if catalog_item.pk is None:
        raise ValueError(
            "Puanlanacak katalog kaydı önce kaydedilmelidir."
        )

    evidences = list(
        DiscoveryEvidence.objects.filter(
            catalog_item=catalog_item
        )
    )

    popularity_score = calculate_criterion_score(
        evidences,
        CRITERION_MAPPING["popularity"],
    )

    source_reliability_score = calculate_source_reliability(
        evidences
    )

    content_value_score = calculate_criterion_score(
        evidences,
        CRITERION_MAPPING["content_value"],
    )

    product_value_score = calculate_criterion_score(
        evidences,
        CRITERION_MAPPING["product_value"],
    )

    criterion_scores = {
        "popularity": popularity_score,
        "source_reliability": source_reliability_score,
        "content_value": content_value_score,
        "product_value": product_value_score,
    }

    missing_criteria = [
        criterion
        for criterion, score in criterion_scores.items()
        if score is None
    ]

    score_details = {
        "scoring_version": SCORING_VERSION,
        "weights": {
            key: float(value)
            for key, value in SCORING_WEIGHTS.items()
        },
        "scores": {
            key: float(value) if value is not None else None
            for key, value in criterion_scores.items()
        },
        "evidence_counts": {
            "total": len(evidences),
            "popularity": sum(
                evidence.supports_criterion
                == CRITERION_MAPPING["popularity"]
                for evidence in evidences
            ),
            "content_value": sum(
                evidence.supports_criterion
                == CRITERION_MAPPING["content_value"]
                for evidence in evidences
            ),
            "product_value": sum(
                evidence.supports_criterion
                == CRITERION_MAPPING["product_value"]
                for evidence in evidences
            ),
        },
        "missing_criteria": missing_criteria,
    }

    if missing_criteria:
        explanation = (
            "Toplam puan hesaplanmadı. "
            "Eksik kriterler: "
            + ", ".join(missing_criteria)
        )

        return CatalogScoringResult(
            status=CatalogItem.ScoreStatus.INSUFFICIENT_EVIDENCE,
            popularity_score=popularity_score,
            source_reliability_score=source_reliability_score,
            content_value_score=content_value_score,
            product_value_score=product_value_score,
            total_score=None,
            score_details=score_details,
            explanation=explanation,
        )

    total_score = sum(
        criterion_scores[key] * SCORING_WEIGHTS[key]
        for key in SCORING_WEIGHTS
    )

    total_score = normalize_score(total_score)

    score_details["total_score"] = float(total_score)

    explanation = (
        f"Toplam puan {total_score}/100 olarak hesaplandı. "
        f"Puanlama sürümü: {SCORING_VERSION}."
    )

    return CatalogScoringResult(
        status=CatalogItem.ScoreStatus.COMPLETE,
        popularity_score=popularity_score,
        source_reliability_score=source_reliability_score,
        content_value_score=content_value_score,
        product_value_score=product_value_score,
        total_score=total_score,
        score_details=score_details,
        explanation=explanation,
    )


def score_catalog_item(catalog_item):
    """
    Katalog kaydını puanlar ve hesaplama sonuçlarını kaydeder.
    """

    result = calculate_catalog_score(catalog_item)

    catalog_item.popularity_score = result.popularity_score
    catalog_item.source_reliability_score = (
        result.source_reliability_score
    )
    catalog_item.content_value_score = result.content_value_score
    catalog_item.product_value_score = result.product_value_score
    catalog_item.total_score = result.total_score
    catalog_item.score_status = result.status
    catalog_item.score_version = SCORING_VERSION
    catalog_item.score_details = result.score_details
    catalog_item.score_explanation = result.explanation
    catalog_item.score_calculated_at = timezone.now()

    catalog_item.save(
        update_fields=[
            "popularity_score",
            "source_reliability_score",
            "content_value_score",
            "product_value_score",
            "total_score",
            "score_status",
            "score_version",
            "score_details",
            "score_explanation",
            "score_calculated_at",
            "updated_at",
        ]
    )

    return result
