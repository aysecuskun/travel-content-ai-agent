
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


def get_source_content(item):
    """
    Kaynak içeriğini belirler.

    Öncelik sırası:
    1. Tavily raw_content
    2. Tavily content

    İki alan da boşsa None döndürür.
    """

    raw_content = item.get("raw_content")

    if isinstance(raw_content, str) and raw_content.strip():
        return raw_content

    content = item.get("content")

    if isinstance(content, str) and content.strip():
        return content

    return None


def collect_sources(
    discovery_run,
    query,
    max_results=5,
    search_depth="basic",
):
    """
    Tavily ile web araması yapar ve sonuçları veritabanına kaydeder.

    Ham sayfa içeriği varsa öncelikli olarak raw_content saklanır.
    raw_content bulunamazsa standart content alanı kullanılır.

    Bu aşamada aday veya DiscoveryEvidence oluşturulmaz.
    """

    if not isinstance(discovery_run, DiscoveryRun):
        raise TypeError("discovery_run bir DiscoveryRun nesnesi olmalıdır.")

    if discovery_run.pk is None:
        raise ValueError("DiscoveryRun önce veritabanına kaydedilmelidir.")

    if not isinstance(query, str) or not query.strip():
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
        # Serialize source insertion for this DiscoveryRun on database
        # backends that support row-level locks. The Research Agent's
        # atomic run claim protects the normal pipeline path.
        locked_run = DiscoveryRun.objects.select_for_update().get(
            pk=discovery_run.pk
        )
        seen_sources = {}

        for item in results:
            if not isinstance(item, dict):
                collection.skipped_count += 1
                continue

            source_url = item.get("url")

            if not isinstance(source_url, str) or not source_url.strip():
                collection.skipped_count += 1
                continue

            source_url = source_url.strip()

            # A repeated URL in the same Tavily response is represented once.
            if source_url in seen_sources:
                collection.skipped_count += 1
                continue

            # Reuse a source saved by an earlier attempt of the same run,
            # even if the provider no longer returns content for that URL.
            existing_source = (
                DiscoverySourceResult.objects.filter(
                    discovery_run=locked_run,
                    source_url=source_url,
                )
                .order_by("pk")
                .first()
            )
            if existing_source is not None:
                seen_sources[source_url] = existing_source
                collection.sources.append(existing_source)
                collection.skipped_count += 1
                continue

            source_content = get_source_content(item)

            if source_content is None:
                collection.skipped_count += 1
                continue

            source = DiscoverySourceResult(
                discovery_run=locked_run,
                provider="tavily",
                search_query=query.strip(),
                source_url=source_url,
                source_title=(item.get("title") or "")[:500],
                content=source_content,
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
            seen_sources[source_url] = source
            collection.created_count += 1

    return collection
