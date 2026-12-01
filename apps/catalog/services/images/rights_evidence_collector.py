
"""Collect and persist Wikimedia image-rights evidence.

This service records provider metadata and independently retrieved Commons
description-page content. It also extracts structured observations from
the archived HTML.

It does not determine legal ownership, approve licenses, or grant
publication eligibility.
"""

from urllib.parse import urlsplit

import requests

from django.utils import timezone

from apps.catalog.models import (
    ImageCandidate,
    ImageRightsEvidence,
)

from .rights_evidence_service import (
    record_image_rights_evidence,
)

from .wikimedia_metadata_extractor import (
    EXTRACTOR_NAME,
    EXTRACTOR_VERSION,
    WikimediaMetadataExtractionError,
    extract_wikimedia_metadata,
)


COLLECTOR_NAME = "wikimedia_rights_evidence_collector"
COLLECTOR_VERSION = "1.1.0"

SOURCE_PAGE_HOST = "commons.wikimedia.org"
SOURCE_PAGE_TIMEOUT = 15
MAX_SOURCE_PAGE_BYTES = 1_000_000

PROVIDER_EVIDENCE_TYPE = (
    ImageRightsEvidence.EvidenceType.PROVIDER_METADATA
)

SOURCE_PAGE_EVIDENCE_TYPE = (
    ImageRightsEvidence.EvidenceType.SOURCE_PAGE
)

COLLECTION_STATUS_COLLECTED = "collected"
COLLECTION_STATUS_FAILED = "failed"

SAFE_RESPONSE_HEADERS = (
    "Content-Type",
    "Content-Length",
    "Last-Modified",
    "ETag",
)


class RightsEvidenceCollectionError(Exception):
    """Raised when rights evidence cannot be safely collected."""


def _validate_commons_source_url(source_url):
    """Accept only HTTPS URLs hosted directly on Wikimedia Commons."""
    if not isinstance(source_url, str) or not source_url.strip():
        raise RightsEvidenceCollectionError(
            "Wikimedia kaynak sayfası URL bilgisi boş."
        )

    try:
        parsed = urlsplit(source_url)
        port = parsed.port
    except ValueError as exc:
        raise RightsEvidenceCollectionError(
            "Kaynak sayfası URL bilgisi geçersiz."
        ) from exc

    if (
        parsed.scheme.lower() != "https"
        or parsed.hostname != SOURCE_PAGE_HOST
        or parsed.username is not None
        or parsed.password is not None
        or port not in (None, 443)
        or not parsed.path.startswith("/wiki/File:")
    ):
        raise RightsEvidenceCollectionError(
            "Yalnızca Wikimedia Commons HTTPS görsel sayfaları "
            "kabul edilir."
        )

    return source_url


def _read_limited_response(response):
    """Read a streamed response without exceeding the configured limit."""
    chunks = []
    total_size = 0

    for chunk in response.iter_content(chunk_size=64 * 1024):
        if not chunk:
            continue

        total_size += len(chunk)

        if total_size > MAX_SOURCE_PAGE_BYTES:
            raise RightsEvidenceCollectionError(
                "Kaynak sayfası izin verilen boyut sınırını aştı."
            )

        chunks.append(chunk)

    return b"".join(chunks)


def _safe_response_headers(response):
    """Keep only a small allowlist of useful response headers."""
    return {
        name: response.headers.get(name, "")
        for name in SAFE_RESPONSE_HEADERS
        if response.headers.get(name)
    }


def _record_provider_metadata(candidate):
    """Persist Wikimedia metadata as provider-reported evidence only."""
    evidence = candidate.rights_evidence

    if not isinstance(evidence, dict):
        evidence = {}

    snapshot = {
        "provider": "wikimedia",
        "provider_image_id": candidate.provider_image_id,
        "source_page_url": candidate.source_page_url,
        "image_url": candidate.image_url,
        "license_code": candidate.license_code,
        "license_name": candidate.license_name,
        "license_url": candidate.license_url,
        "photographer_name": candidate.photographer_name,
        "attribution_required": candidate.attribution_required,
        "attribution_text": candidate.attribution_text,
        "raw_provider_data": candidate.raw_provider_data,
        "provider_rights_evidence": evidence,
    }

    claims = {
        "evidence_origin": "provider_metadata",
        "provider": "wikimedia",
        "license_is_provider_reported": True,
        "ownership_verified": False,
        "legal_permission_verified": False,
    }

    return record_image_rights_evidence(
        image_candidate=candidate,
        evidence_type=PROVIDER_EVIDENCE_TYPE,
        source_url=candidate.source_page_url,
        source_name="Wikimedia Commons API",
        collection_status=COLLECTION_STATUS_COLLECTED,
        http_status=None,
        content_snapshot=snapshot,
        claims=claims,
        collector_name=COLLECTOR_NAME,
        collector_version=COLLECTOR_VERSION,
        collection_note=(
            "Wikimedia API metaverisi kaydedildi. Bu kayıt sağlayıcı "
            "beyanıdır; hak sahipliğini veya kullanım iznini kanıtlamaz."
        ),
    )


def _record_source_page_failure(
    candidate,
    *,
    reason,
    http_status=None,
):
    """Persist a failed collection attempt without treating it as evidence."""
    source_url = candidate.source_page_url or ""

    try:
        _validate_commons_source_url(source_url)
    except RightsEvidenceCollectionError:
        original_url = source_url
        source_url = ""
    else:
        original_url = source_url

    return record_image_rights_evidence(
        image_candidate=candidate,
        evidence_type=SOURCE_PAGE_EVIDENCE_TYPE,
        source_url=source_url,
        source_name="Wikimedia Commons description page",
        collection_status=COLLECTION_STATUS_FAILED,
        http_status=http_status,
        content_snapshot={},
        claims={
            "evidence_origin": "source_page",
            "requested_url": original_url,
            "collection_succeeded": False,
        },
        collector_name=COLLECTOR_NAME,
        collector_version=COLLECTOR_VERSION,
        collection_note=str(reason)[:2000],
    )


def _extract_source_page_metadata(snapshot):
    """Extract structured observations without changing the archived HTML."""

    try:
        extraction = extract_wikimedia_metadata(snapshot)

        return {
            "extractor": extraction["extractor"],
            "extractor_version": extraction["extractor_version"],
            "metadata_extraction_status": extraction["extraction_status"],
            "source_observations": extraction["claims"],
            "metadata_extraction_error": "",
        }

    except WikimediaMetadataExtractionError as exc:
        return {
            "extractor": EXTRACTOR_NAME,
            "extractor_version": EXTRACTOR_VERSION,
            "metadata_extraction_status": "failed",
            "source_observations": {},
            "metadata_extraction_error": str(exc)[:2000],
        }


def _collect_source_page(candidate, session):
    """Fetch and preserve the Commons description page safely."""
    source_url = candidate.source_page_url

    try:
        _validate_commons_source_url(source_url)
    except RightsEvidenceCollectionError as exc:
        return _record_source_page_failure(
            candidate,
            reason=str(exc),
        )

    response = None

    try:
        response = session.get(
            source_url,
            timeout=SOURCE_PAGE_TIMEOUT,
            allow_redirects=False,
            stream=True,
            headers={
                "Accept": "text/html",
                "User-Agent": (
                    "TravelContentAIAgent/1.0 "
                    "(Wikimedia rights evidence collection)"
                ),
            },
        )

        status_code = response.status_code

        if 300 <= status_code < 400:
            return _record_source_page_failure(
                candidate,
                reason="Kaynak sayfası yönlendirme yanıtı döndürdü.",
                http_status=status_code,
            )

        if status_code != 200:
            return _record_source_page_failure(
                candidate,
                reason=f"Kaynak sayfası HTTP {status_code} döndürdü.",
                http_status=status_code,
            )

        content_type = response.headers.get(
            "Content-Type",
            "",
        ).lower()

        if "text/html" not in content_type:
            return _record_source_page_failure(
                candidate,
                reason="Kaynak sayfası HTML içerik döndürmedi.",
                http_status=status_code,
            )

        body = _read_limited_response(response)

        if not body:
            return _record_source_page_failure(
                candidate,
                reason="Kaynak sayfası boş içerik döndürdü.",
                http_status=status_code,
            )

        encoding = response.encoding or "utf-8"
        body_text = body.decode(
            encoding,
            errors="replace",
        )

        final_url = response.url
        _validate_commons_source_url(final_url)

        # Preserve the original HTTP response body.
        # Extracted metadata is stored separately in the evidence claims.
        snapshot = {
            "requested_url": source_url,
            "final_url": final_url,
            "http_status": status_code,
            "response_headers": _safe_response_headers(response),
            "body": body_text,
            "body_byte_length": len(body),
        }

        metadata_result = _extract_source_page_metadata(snapshot)

        claims = {
            "evidence_origin": "source_page_http_response",
            "collection_succeeded": True,
            "http_status": status_code,
            "content_type": content_type,
            "redirects_followed": False,
            "ownership_verified": False,
            "legal_permission_verified": False,

            # These are extracted observations, not verified legal facts.
            "metadata_extraction_status": (
                metadata_result["metadata_extraction_status"]
            ),
            "metadata_extractor": metadata_result["extractor"],
            "metadata_extractor_version": (
                metadata_result["extractor_version"]
            ),
            "source_observations": (
                metadata_result["source_observations"]
            ),
            "metadata_extraction_error": (
                metadata_result["metadata_extraction_error"]
            ),
        }

        return record_image_rights_evidence(
            image_candidate=candidate,
            evidence_type=SOURCE_PAGE_EVIDENCE_TYPE,
            source_url=source_url,
            source_name="Wikimedia Commons description page",
            collection_status=COLLECTION_STATUS_COLLECTED,
            http_status=status_code,
            content_snapshot=snapshot,
            claims=claims,
            collector_name=COLLECTOR_NAME,
            collector_version=COLLECTOR_VERSION,
            collection_note=(
                "Wikimedia Commons kaynak sayfasının HTTP yanıtı "
                "arşivlendi. Yapılandırılmış metadata çıkarımı "
                f"durumu: {metadata_result['metadata_extraction_status']}. "
                "Çıkarılan bilgiler kaynak sayfası gözlemleridir; "
                "hukuki doğrulama veya yayın onayı değildir."
            ),
        )

    except (
        requests.RequestException,
        RightsEvidenceCollectionError,
        UnicodeError,
    ) as exc:
        return _record_source_page_failure(
            candidate,
            reason=f"Kaynak sayfası toplanamadı: {exc}",
        )

    finally:
        if response is not None:
            response.close()


def collect_wikimedia_rights_evidence(
    candidate,
    *,
    session=None,
):
    """
    Collect provider metadata and Commons page evidence for a saved candidate.

    Network collection happens before evidence records are written. Each
    evidence record is independently persisted by the evidence service.

    This function never grants copyright approval or export eligibility.
    """
    if not isinstance(candidate, ImageCandidate):
        raise TypeError(
            "candidate bir ImageCandidate nesnesi olmalıdır."
        )

    if candidate.pk is None:
        raise ValueError(
            "Kanıt toplanacak görsel adayı önce kaydedilmelidir."
        )

    owns_session = session is None
    active_session = session or requests.Session()

    try:
        provider_evidence = _record_provider_metadata(candidate)

        source_page_evidence = _collect_source_page(
            candidate,
            active_session,
        )

        return {
            "candidate_id": candidate.pk,
            "provider_evidence_id": provider_evidence.pk,
            "source_page_evidence_id": source_page_evidence.pk,
            "source_page_status": source_page_evidence.collection_status,
            "collected_at": timezone.now(),
        }

    finally:
        if owns_session:
            active_session.close()
