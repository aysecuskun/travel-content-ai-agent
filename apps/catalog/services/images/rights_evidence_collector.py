
"""Collect and persist Wikimedia image-rights evidence.

The collector archives:
- Wikimedia provider metadata.
- The original Commons file page.
- Linked Creative Commons license terms pages.
- Linked Wikimedia Commons creator profile pages.
- The explicit-permission evidence availability state.

Collected observations are not legal conclusions. Creator profiles do not
prove ownership, license pages do not prove that a specific image is
distributed under that license, and missing permission is never inferred.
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
COLLECTOR_VERSION = "1.2.0"

SOURCE_PAGE_HOST = "commons.wikimedia.org"
CREATIVE_COMMONS_HOSTS = {
    "creativecommons.org",
    "www.creativecommons.org",
}

SOURCE_PAGE_TIMEOUT = 15
MAX_SOURCE_PAGE_BYTES = 1_000_000

PROVIDER_EVIDENCE_TYPE = (
    ImageRightsEvidence.EvidenceType.PROVIDER_METADATA
)
SOURCE_PAGE_EVIDENCE_TYPE = (
    ImageRightsEvidence.EvidenceType.SOURCE_PAGE
)
AUTHOR_PROFILE_EVIDENCE_TYPE = (
    ImageRightsEvidence.EvidenceType.AUTHOR_PROFILE
)
LICENSE_TERMS_EVIDENCE_TYPE = (
    ImageRightsEvidence.EvidenceType.LICENSE_TERMS
)
EXPLICIT_PERMISSION_EVIDENCE_TYPE = (
    ImageRightsEvidence.EvidenceType.EXPLICIT_PERMISSION
)

COLLECTION_STATUS_COLLECTED = "collected"
COLLECTION_STATUS_FAILED = "failed"
COLLECTION_STATUS_UNAVAILABLE = "unavailable"

SAFE_RESPONSE_HEADERS = (
    "Content-Type",
    "Content-Length",
    "Last-Modified",
    "ETag",
)

REQUEST_HEADERS = {
    "Accept": "text/html",
    "User-Agent": (
        "TravelContentAIAgent/1.0 "
        "(Wikimedia rights evidence collection)"
    ),
}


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


def _validate_author_profile_url(profile_url):
    """Accept only Wikimedia Commons User or Creator profile pages."""
    if not isinstance(profile_url, str) or not profile_url.strip():
        raise RightsEvidenceCollectionError(
            "Fotoğrafçı profil URL bilgisi boş."
        )

    try:
        parsed = urlsplit(profile_url)
        port = parsed.port
    except ValueError as exc:
        raise RightsEvidenceCollectionError(
            "Fotoğrafçı profil URL bilgisi geçersiz."
        ) from exc

    valid_path = (
        parsed.path.startswith("/wiki/User:")
        or parsed.path.startswith("/wiki/Creator:")
    )

    if (
        parsed.scheme.lower() != "https"
        or parsed.hostname != SOURCE_PAGE_HOST
        or parsed.username is not None
        or parsed.password is not None
        or port not in (None, 443)
        or not valid_path
    ):
        raise RightsEvidenceCollectionError(
            "Yalnızca Wikimedia Commons User veya Creator "
            "profil sayfaları kabul edilir."
        )

    return profile_url


def _validate_license_terms_url(license_url):
    """Accept official HTTPS Creative Commons license pages only."""
    if not isinstance(license_url, str) or not license_url.strip():
        raise RightsEvidenceCollectionError(
            "Lisans koşulları URL bilgisi boş."
        )

    try:
        parsed = urlsplit(license_url)
        port = parsed.port
    except ValueError as exc:
        raise RightsEvidenceCollectionError(
            "Lisans koşulları URL bilgisi geçersiz."
        ) from exc

    path = parsed.path.rstrip("/")

    valid_path = (
        path.startswith("/licenses/")
        or path.startswith("/publicdomain/zero/")
    )

    if (
        parsed.scheme.lower() != "https"
        or parsed.hostname not in CREATIVE_COMMONS_HOSTS
        or parsed.username is not None
        or parsed.password is not None
        or port not in (None, 443)
        or not valid_path
    ):
        raise RightsEvidenceCollectionError(
            "Yalnızca resmi Creative Commons lisans sayfaları "
            "kabul edilir."
        )

    return license_url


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


def _record_failed_evidence(
    candidate,
    *,
    evidence_type,
    source_name,
    requested_url,
    reason,
    http_status=None,
):
    """Persist a failed collection attempt without treating it as evidence."""
    return record_image_rights_evidence(
        image_candidate=candidate,
        evidence_type=evidence_type,
        source_url=requested_url or "",
        source_name=source_name,
        collection_status=COLLECTION_STATUS_FAILED,
        http_status=http_status,
        content_snapshot={},
        claims={
            "evidence_origin": "linked_source",
            "requested_url": requested_url or "",
            "collection_succeeded": False,
            "ownership_verified": False,
            "legal_permission_verified": False,
        },
        collector_name=COLLECTOR_NAME,
        collector_version=COLLECTOR_VERSION,
        collection_note=str(reason)[:2000],
    )


def _record_unavailable_evidence(
    candidate,
    *,
    evidence_type,
    source_name,
    reason,
    requested_url="",
):
    """Record that a required evidence category was not available."""
    return record_image_rights_evidence(
        image_candidate=candidate,
        evidence_type=evidence_type,
        source_url="",
        source_name=source_name,
        collection_status=COLLECTION_STATUS_UNAVAILABLE,
        http_status=None,
        content_snapshot={},
        claims={
            "evidence_origin": "availability_check",
            "requested_url": requested_url or "",
            "collection_succeeded": False,
            "availability_confirmed": False,
            "ownership_verified": False,
            "authority_verified": False,
            "legal_permission_verified": False,
        },
        collector_name=COLLECTOR_NAME,
        collector_version=COLLECTOR_VERSION,
        collection_note=str(reason)[:2000],
    )


def _extract_source_page_metadata(snapshot):
    """Extract structured observations without changing archived HTML."""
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
        return _record_failed_evidence(
            candidate,
            evidence_type=SOURCE_PAGE_EVIDENCE_TYPE,
            source_name="Wikimedia Commons description page",
            requested_url="",
            reason=str(exc),
        )

    response = None

    try:
        response = session.get(
            source_url,
            timeout=SOURCE_PAGE_TIMEOUT,
            allow_redirects=False,
            stream=True,
            headers=REQUEST_HEADERS,
        )

        status_code = response.status_code

        if 300 <= status_code < 400:
            return _record_failed_evidence(
                candidate,
                evidence_type=SOURCE_PAGE_EVIDENCE_TYPE,
                source_name="Wikimedia Commons description page",
                requested_url=source_url,
                reason="Kaynak sayfası yönlendirme yanıtı döndürdü.",
                http_status=status_code,
            )

        if status_code != 200:
            return _record_failed_evidence(
                candidate,
                evidence_type=SOURCE_PAGE_EVIDENCE_TYPE,
                source_name="Wikimedia Commons description page",
                requested_url=source_url,
                reason=f"Kaynak sayfası HTTP {status_code} döndürdü.",
                http_status=status_code,
            )

        content_type = response.headers.get(
            "Content-Type",
            "",
        ).lower()

        if "text/html" not in content_type:
            return _record_failed_evidence(
                candidate,
                evidence_type=SOURCE_PAGE_EVIDENCE_TYPE,
                source_name="Wikimedia Commons description page",
                requested_url=source_url,
                reason="Kaynak sayfası HTML içerik döndürmedi.",
                http_status=status_code,
            )

        body = _read_limited_response(response)

        if not body:
            return _record_failed_evidence(
                candidate,
                evidence_type=SOURCE_PAGE_EVIDENCE_TYPE,
                source_name="Wikimedia Commons description page",
                requested_url=source_url,
                reason="Kaynak sayfası boş içerik döndürdü.",
                http_status=status_code,
            )

        encoding = response.encoding or "utf-8"
        body_text = body.decode(encoding, errors="replace")

        final_url = response.url
        _validate_commons_source_url(final_url)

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
        return _record_failed_evidence(
            candidate,
            evidence_type=SOURCE_PAGE_EVIDENCE_TYPE,
            source_name="Wikimedia Commons description page",
            requested_url=source_url,
            reason=f"Kaynak sayfası toplanamadı: {exc}",
        )

    finally:
        if response is not None:
            response.close()


def _collect_linked_html_evidence(
    candidate,
    session,
    *,
    evidence_type,
    source_name,
    source_url,
    validator,
    claims,
):
    """Fetch one allowlisted linked page and preserve its response."""
    try:
        validator(source_url)
    except RightsEvidenceCollectionError as exc:
        return _record_failed_evidence(
            candidate,
            evidence_type=evidence_type,
            source_name=source_name,
            requested_url="",
            reason=str(exc),
        )

    response = None

    try:
        response = session.get(
            source_url,
            timeout=SOURCE_PAGE_TIMEOUT,
            allow_redirects=False,
            stream=True,
            headers=REQUEST_HEADERS,
        )

        status_code = response.status_code

        if 300 <= status_code < 400:
            return _record_failed_evidence(
                candidate,
                evidence_type=evidence_type,
                source_name=source_name,
                requested_url=source_url,
                reason="Bağlantılı sayfa yönlendirme yanıtı döndürdü.",
                http_status=status_code,
            )

        if status_code != 200:
            return _record_failed_evidence(
                candidate,
                evidence_type=evidence_type,
                source_name=source_name,
                requested_url=source_url,
                reason=f"Bağlantılı sayfa HTTP {status_code} döndürdü.",
                http_status=status_code,
            )

        content_type = response.headers.get(
            "Content-Type",
            "",
        ).lower()

        if "text/html" not in content_type:
            return _record_failed_evidence(
                candidate,
                evidence_type=evidence_type,
                source_name=source_name,
                requested_url=source_url,
                reason="Bağlantılı sayfa HTML içerik döndürmedi.",
                http_status=status_code,
            )

        body = _read_limited_response(response)

        if not body:
            return _record_failed_evidence(
                candidate,
                evidence_type=evidence_type,
                source_name=source_name,
                requested_url=source_url,
                reason="Bağlantılı sayfa boş içerik döndürdü.",
                http_status=status_code,
            )

        final_url = response.url
        validator(final_url)

        if final_url != source_url:
            return _record_failed_evidence(
                candidate,
                evidence_type=evidence_type,
                source_name=source_name,
                requested_url=source_url,
                reason="Bağlantılı sayfanın son URL'si istenen URL ile eşleşmiyor.",
                http_status=status_code,
            )

        body_text = body.decode(
            response.encoding or "utf-8",
            errors="replace",
        )

        snapshot = {
            "requested_url": source_url,
            "final_url": final_url,
            "http_status": status_code,
            "response_headers": _safe_response_headers(response),
            "body": body_text,
            "body_byte_length": len(body),
        }

        evidence_claims = {
            **claims,
            "collection_succeeded": True,
            "http_status": status_code,
            "content_type": content_type,
            "redirects_followed": False,
            "ownership_verified": False,
            "authority_verified": False,
            "legal_permission_verified": False,
        }

        return record_image_rights_evidence(
            image_candidate=candidate,
            evidence_type=evidence_type,
            source_url=source_url,
            source_name=source_name,
            collection_status=COLLECTION_STATUS_COLLECTED,
            http_status=status_code,
            content_snapshot=snapshot,
            claims=evidence_claims,
            collector_name=COLLECTOR_NAME,
            collector_version=COLLECTOR_VERSION,
            collection_note=(
                f"{source_name} sayfasının HTTP yanıtı arşivlendi. "
                "Bu kayıt sayfa içeriğinin toplandığını gösterir; "
                "hak sahipliğini veya lisansın görsele uygulanabilirliğini "
                "doğrulamaz."
            ),
        )

    except (
        requests.RequestException,
        RightsEvidenceCollectionError,
        UnicodeError,
    ) as exc:
        return _record_failed_evidence(
            candidate,
            evidence_type=evidence_type,
            source_name=source_name,
            requested_url=source_url,
            reason=f"Bağlantılı sayfa toplanamadı: {exc}",
        )

    finally:
        if response is not None:
            response.close()


def _get_source_observations(source_page_evidence):
    if source_page_evidence is None:
        return {}

    claims = source_page_evidence.claims

    if not isinstance(claims, dict):
        return {}

    observations = claims.get("source_observations")

    return observations if isinstance(observations, dict) else {}


def _collect_license_terms(candidate, session, observations):
    """Archive official license pages observed on the Commons file page."""
    licenses = observations.get("licenses", [])

    if not isinstance(licenses, list):
        licenses = []

    results = []
    seen_urls = set()

    for license_item in licenses:
        if not isinstance(license_item, dict):
            continue

        license_url = license_item.get("url")

        if not isinstance(license_url, str) or not license_url:
            continue

        if license_url in seen_urls:
            continue

        seen_urls.add(license_url)

        result = _collect_linked_html_evidence(
            candidate,
            session,
            evidence_type=LICENSE_TERMS_EVIDENCE_TYPE,
            source_name="Creative Commons license terms",
            source_url=license_url,
            validator=_validate_license_terms_url,
            claims={
                "evidence_origin": "linked_license_terms_page",
                "license_name": license_item.get("name", ""),
                "license_url": license_url,
                "license_description": license_item.get(
                    "description",
                    "",
                ),
                "license_terms_page_collected": True,
                "license_validity_verified": False,
            },
        )
        results.append(result)

    if not results:
        results.append(
            _record_unavailable_evidence(
                candidate,
                evidence_type=LICENSE_TERMS_EVIDENCE_TYPE,
                source_name="Creative Commons license terms",
                reason=(
                    "Kaynak sayfasından doğrulanabilir bir Creative "
                    "Commons lisans koşulları bağlantısı çıkarılamadı."
                ),
            )
        )

    return results


def _collect_author_profiles(candidate, session, observations):
    """Archive Wikimedia Commons creator profile pages."""
    creators = observations.get("creators", [])

    if not isinstance(creators, list):
        creators = []

    results = []
    seen_urls = set()

    for creator in creators:
        if not isinstance(creator, dict):
            continue

        creator_name = creator.get("name_or_credit", "")
        links = creator.get("links", [])

        if not isinstance(links, list):
            continue

        for link in links:
            if not isinstance(link, dict):
                continue

            profile_url = link.get("url")

            if not isinstance(profile_url, str) or not profile_url:
                continue

            if profile_url in seen_urls:
                continue

            seen_urls.add(profile_url)

            results.append(
                _collect_linked_html_evidence(
                    candidate,
                    session,
                    evidence_type=AUTHOR_PROFILE_EVIDENCE_TYPE,
                    source_name="Wikimedia Commons creator profile",
                    source_url=profile_url,
                    validator=_validate_author_profile_url,
                    claims={
                        "evidence_origin": "linked_creator_profile",
                        "creator_name": creator_name,
                        "profile_url": profile_url,
                        "authority_verified": False,
                        "ownership_verified": False,
                    },
                )
            )

    if not results:
        results.append(
            _record_unavailable_evidence(
                candidate,
                evidence_type=AUTHOR_PROFILE_EVIDENCE_TYPE,
                source_name="Wikimedia Commons creator profile",
                reason=(
                    "Kaynak sayfasından kullanılabilir bir Wikimedia "
                    "Commons User veya Creator profil bağlantısı çıkarılamadı."
                ),
            )
        )

    return results


def _record_explicit_permission_unavailable(candidate):
    """Do not infer explicit permission from a license or creator profile."""
    return _record_unavailable_evidence(
        candidate,
        evidence_type=EXPLICIT_PERMISSION_EVIDENCE_TYPE,
        source_name="Explicit permission evidence",
        requested_url=candidate.permission_evidence_url or "",
        reason=(
            "Bağımsız olarak doğrulanabilir açık izin belgesi bu "
            "Collector tarafından elde edilmedi. Lisans sayfası veya "
            "fotoğrafçı profili açık izin belgesi yerine geçmez."
        ),
    )


def collect_wikimedia_rights_evidence(
    candidate,
    *,
    session=None,
):
    """
    Collect and persist evidence for a saved Wikimedia image candidate.

    The collector never treats provider metadata, creator profiles or
    license pages as proof of legal ownership or permission.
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

        observations = _get_source_observations(
            source_page_evidence
        )

        license_evidence = _collect_license_terms(
            candidate,
            active_session,
            observations,
        )

        author_profile_evidence = _collect_author_profiles(
            candidate,
            active_session,
            observations,
        )

        explicit_permission_evidence = (
            _record_explicit_permission_unavailable(candidate)
        )

        return {
            "candidate_id": candidate.pk,
            "provider_evidence_id": provider_evidence.pk,
            "source_page_evidence_id": source_page_evidence.pk,
            "source_page_status": source_page_evidence.collection_status,
            "license_terms_evidence_ids": [
                item.pk for item in license_evidence
            ],
            "author_profile_evidence_ids": [
                item.pk for item in author_profile_evidence
            ],
            "explicit_permission_evidence_id": (
                explicit_permission_evidence.pk
            ),
            "collected_at": timezone.now(),
        }

    finally:
        if owns_session:
            active_session.close()
