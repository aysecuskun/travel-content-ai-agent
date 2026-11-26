
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.catalog.models import (
    DiscoveryRun,
    DiscoverySourceResult,
)

from .tavily_client import TavilySearchClient


@dataclass
class SourceCollectionResult:
    """Kaynak toplama işleminin sonucu."""

    created_count: int = 0
    skipped_count: int = 0
    sources: list = field(default_factory=list)


class SourceCollectionError(Exception):
    """Kaynak toplama veya kaydetme hatası."""


def normalize_provider_score(value):
    """Tavily skorunu güvenli Decimal değerine dönüştürür."""

    if value is None:
        return None

    try:
        score = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None

    if not score.is_finite() or not Decimal("0") <= score <= Decimal("1"):
        return None

    return score.quantize(Decimal("0.00001"))


def collect_sources(
    discovery_run,
    query,
    max_results=5,
    search_depth="basic",
):
    """
    Tavily ile web araması yapar ve sonuçları veritabanına kaydeder.

    Ham kaynaklar DiscoverySourceResult olarak saklanır.
    Bu aşamada aday veya DiscoveryEvidence oluşturulmaz.
    """

    if not isinstance(discovery_run, DiscoveryRun):
        raise TypeError("discovery_run bir DiscoveryRun nesnesi olmalıdır.")

    if discovery_run.pk is None:
        raise ValueError("DiscoveryRun önce veritabanına kaydedilmelidir.")

    if not query or not query.strip():
        raise ValueError("Arama sorgusu boş olamaz.")

    client = TavilySearchClient()

    try:
        response = client.search(
            query=query,
            max_results=max_results,
            search_depth=search_depth,
        )
    except Exception as exc:
        raise SourceCollectionError(
            "Tavily kaynak araması başarısız oldu."
        ) from exc

    results = response.get("results", [])

    if not isinstance(results, list):
        raise SourceCollectionError(
            "Tavily sonuçları beklenen liste formatında değil."
        )

    collection = SourceCollectionResult()

    with transaction.atomic():
        for item in results:
            if not isinstance(item, dict):
                collection.skipped_count += 1
                continue

            source_url = item.get("url")

            if not source_url or not isinstance(source_url, str):
                collection.skipped_count += 1
                continue

            source = DiscoverySourceResult(
                discovery_run=discovery_run,
                provider="tavily",
                search_query=query.strip(),
                source_url=source_url,
                source_title=(item.get("title") or "")[:500],
                content=item.get("content") or "",
                provider_score=normalize_provider_score(
                    item.get("score")
                ),
                raw_data=item,
                collected_at=timezone.now(),
            )

            try:
                source.full_clean()
                source.save()
            except ValidationError as exc:
                raise SourceCollectionError(
                    f"Kaynak doğrulanamadı: {source_url}"
                ) from exc

            collection.sources.append(source)
            collection.created_count += 1

    return collection
