
from dataclasses import dataclass, field

from django.utils import timezone

from apps.catalog.models import DiscoverySourceResult

from .source_collector import collect_sources
from .source_evaluator import evaluate_source
from .source_evaluator import is_candidate_source_eligible
from .tavily_client import TavilySearchClient
from .research_query_strategy import build_research_queries


EXTRACT_CONTENT_LIMIT = 5000


class ResearchPipelineError(Exception):
    """Araştırma pipeline işlemi sırasında oluşan hata."""


@dataclass
class ResearchPipelineResult:
    """Araştırma pipeline işleminin sonuçları."""

    sources: list = field(default_factory=list)

    collected_count: int = 0
    collection_skipped_count: int = 0
    reused_source_count: int = 0

    evaluated_count: int = 0
    processed_count: int = 0
    pending_count: int = 0
    rejected_count: int = 0
    evaluation_error_count: int = 0
    evaluation_errors: list = field(default_factory=list)

    extract_eligible_count: int = 0
    extract_skipped_count: int = 0
    extract_attempted_count: int = 0
    extracted_count: int = 0
    extract_failed_count: int = 0
    extract_error: str = ""


def _normalize_url(url):
    """URL eşleştirmesi için basit normalizasyon yapar."""

    if not isinstance(url, str):
        return ""

    return url.strip().rstrip("/").casefold()


def _update_extract_metadata(source, status, error=None):
    """Extract işlem bilgisini mevcut raw_data alanına ekler."""

    raw_data = source.raw_data

    if not isinstance(raw_data, dict):
        raw_data = {}

    raw_data = dict(raw_data)

    extract_metadata = {
        "status": status,
        "processed_at": timezone.now().isoformat(),
    }

    if error:
        extract_metadata["error"] = str(error)[:1000]

    raw_data["extract"] = extract_metadata

    source.raw_data = raw_data
    source.save(update_fields=["raw_data"])


def _get_extract_content(item):
    """Extract yanıtından kullanılabilir sayfa içeriğini alır."""

    if not isinstance(item, dict):
        return None

    content = item.get("raw_content")

    if not isinstance(content, str) or not content.strip():
        return None

    return content


def _apply_extract_results(sources, response):
    """
    Extract sonuçlarını kaynak kayıtlarıyla eşleştirir.

    Yalnızca geçerli raw_content içeriği mevcut Search
    içeriğinin üzerine yazılır.
    """

    results = response.get("results", [])

    if not isinstance(results, list):
        raise ValueError(
            "Tavily Extract sonuçları beklenen liste formatında değil."
        )

    source_map = {
        _normalize_url(source.source_url): source
        for source in sources
    }

    extracted_urls = set()

    for item in results:
        if not isinstance(item, dict):
            continue

        url = _normalize_url(item.get("url"))
        content = _get_extract_content(item)

        if not url or not content:
            continue

        source = source_map.get(url)

        if source is None:
            continue

        source.content = content
        source.save(update_fields=["content"])

        _update_extract_metadata(
            source=source,
            status="success",
        )

        extracted_urls.add(url)

    failed_results = response.get("failed_results", [])

    failed_messages = {}

    if isinstance(failed_results, list):
        for item in failed_results:
            if not isinstance(item, dict):
                continue

            url = _normalize_url(item.get("url"))

            if url:
                failed_messages[url] = item.get(
                    "error",
                    "Tavily kaynağı çıkaramadı.",
                )

    failed_count = 0

    for source in sources:
        normalized_url = _normalize_url(source.source_url)

        if normalized_url in extracted_urls:
            continue

        error = failed_messages.get(
            normalized_url,
            "Extract yanıtında geçerli içerik bulunamadı.",
        )

        _update_extract_metadata(
            source=source,
            status="failed",
            error=error,
        )

        failed_count += 1

    return len(extracted_urls), failed_count


def run_research_pipeline(
    discovery_run,
    query,
    subject_name,
    alternative_names=None,
    max_results=5,
    search_depth="basic",
    max_content_length=EXTRACT_CONTENT_LIMIT,
    extract_depth="basic",
    extract_timeout=30,
):
    """
    Search → Evaluate → Extract araştırma akışını çalıştırır.

    İşlem sırası:

    1. Tavily Search ile yeni kaynakları toplar.
    2. DiscoveryRun içinde birikmiş tüm kaynakları konuya göre yeniden değerlendirir.
    3. PROCESSED durumundaki ve içerikleri belirlenen
       karakter sınırının altında olan kaynakları seçer.
    4. Seçilen URL'leri tek Extract isteğinde gönderir.
    5. Başarılı Extract içeriklerini mevcut kayıtlara yazar.
    6. Başarısız işlemlerde Search içeriğini korur.

    Bu fonksiyon DiscoveryRun durumunu değiştirmez.
    """

    if (
        isinstance(max_content_length, bool)
        or not isinstance(max_content_length, int)
        or max_content_length <= 0
    ):
        raise ValueError(
            "max_content_length pozitif bir tam sayı olmalıdır."
        )

    queries = build_research_queries(
        subject_name=subject_name,
        city=getattr(discovery_run, "city", None),
        country=getattr(discovery_run, "country", None),
        alternative_names=alternative_names,
    )
    # Keep the caller's contextual query for the broad search while adding
    # independent official and academic discovery tracks.
    queries[0] = query.strip() if isinstance(query, str) and query.strip() else queries[0]

    collection = type("AggregatedCollection", (), {
        "created_count": 0,
        "skipped_count": 0,
        "sources": [],
    })()
    collection_errors = []

    for search_query in queries:
        try:
            partial = collect_sources(
                discovery_run=discovery_run,
                query=search_query,
                max_results=max_results,
                search_depth=search_depth,
            )
            collection.created_count += partial.created_count
            collection.skipped_count += partial.skipped_count
            collection.sources.extend(partial.sources)
        except Exception as exc:
            collection_errors.append({
                "query": search_query,
                "error": str(exc),
            })

    if (
        not collection.sources
        and collection.created_count == 0
        and not discovery_run.source_results.exists()
    ):
        raise ResearchPipelineError(
            "Araştırma kaynakları hiçbir arama kanalından toplanamadı."
        ) from (RuntimeError(str(collection_errors)) if collection_errors else None)

    # Candidate generation must consider the complete source set accumulated
    # by this DiscoveryRun, not only URLs returned by the latest Search call.
    # Re-evaluate every source against the explicit subject so stale relevance
    # decisions from an earlier query cannot silently survive.
    all_sources = list(
        discovery_run.source_results.order_by("pk")
    )

    result = ResearchPipelineResult(
        sources=all_sources,
        collected_count=collection.created_count,
        collection_skipped_count=collection.skipped_count,
        reused_source_count=max(
            0,
            len(all_sources) - collection.created_count,
        ),
        evaluation_errors=list(collection_errors),
        evaluation_error_count=len(collection_errors),
    )

    eligible_sources = []

    for source in result.sources:
        try:
            evaluated_source = evaluate_source(
                source=source,
                subject_name=subject_name,
                alternative_names=alternative_names,
            )

            result.evaluated_count += 1

            if (
                evaluated_source.status
                == DiscoverySourceResult.Status.PROCESSED
            ):
                result.processed_count += 1

                content = evaluated_source.content or ""

                if (
                    is_candidate_source_eligible(evaluated_source)
                    and len(content) < max_content_length
                ):
                    eligible_sources.append(evaluated_source)

            elif (
                evaluated_source.status
                == DiscoverySourceResult.Status.PENDING
            ):
                result.pending_count += 1

            elif (
                evaluated_source.status
                == DiscoverySourceResult.Status.REJECTED
            ):
                result.rejected_count += 1

        except Exception as exc:
            result.evaluation_error_count += 1

            result.evaluation_errors.append({
                "source_id": source.pk,
                "source_url": source.source_url,
                "error": str(exc),
            })

    result.extract_eligible_count = len(eligible_sources)
    result.extract_skipped_count = (
        len(result.sources) - len(eligible_sources)
    )

    if not eligible_sources:
        return result

    urls = [
        source.source_url
        for source in eligible_sources
    ]

    result.extract_attempted_count = len(urls)

    try:
        client = TavilySearchClient()

        response = client.extract(
            urls=urls,
            extract_depth=extract_depth,
            output_format="markdown",
            timeout=extract_timeout,
        )

        if not isinstance(response, dict):
            raise ValueError(
                "Tavily Extract yanıtı beklenen sözlük formatında değil."
            )

        extracted_count, failed_count = _apply_extract_results(
            sources=eligible_sources,
            response=response,
        )

        result.extracted_count = extracted_count
        result.extract_failed_count = failed_count

    except Exception as exc:
        result.extract_error = str(exc)
        result.extract_failed_count = len(eligible_sources)

        # Extract başarısız olsa bile Search içeriği korunur.
        for source in eligible_sources:
            try:
                _update_extract_metadata(
                    source=source,
                    status="failed",
                    error=exc,
                )
            except Exception:
                # Bir kaydın metadata güncellemesi başarısız olsa da
                # diğer kaynakların Search içerikleri korunur.
                pass

    return result
