
"""Wikimedia Commons API client.

This module discovers image candidates and collects the metadata needed for a
later, human-led copyright review. It does not approve licenses or persist data
to the database.
"""

from __future__ import annotations

import html
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from html.parser import HTMLParser
from typing import Any

import requests

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import validate_email


WIKIMEDIA_API_URL = "https://commons.wikimedia.org/w/api.php"
DEFAULT_TIMEOUT = 20
MAX_RESULTS_PER_REQUEST = 50


class WikimediaClientError(Exception):
    """Raised when Wikimedia Commons cannot return usable search results."""


class _VisibleTextParser(HTMLParser):
    """Extract readable text while ignoring script and style contents."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._ignored_tags: list[str] = []

    def handle_starttag(
        self,
        tag: str,
        attrs: list[tuple[str, str | None]],
    ) -> None:
        if tag.lower() in {"script", "style"}:
            self._ignored_tags.append(tag.lower())

    def handle_endtag(self, tag: str) -> None:
        normalized_tag = tag.lower()

        if normalized_tag in self._ignored_tags:
            self._ignored_tags.remove(normalized_tag)

    def handle_data(self, data: str) -> None:
        if not self._ignored_tags:
            cleaned = data.strip()
            if cleaned:
                self.parts.append(cleaned)


@dataclass(frozen=True)
class WikimediaImageCandidate:
    """Normalized candidate data, ready to be reviewed and persisted."""

    provider_image_id: str
    image_url: str
    thumbnail_url: str
    source_page_url: str
    title: str
    photographer_name: str
    rights_holder: str
    license_code: str
    license_name: str
    license_url: str
    attribution_required: bool | None
    attribution_text: str
    width: int | None
    height: int | None
    file_format: str
    raw_provider_data: dict[str, Any]
    rights_evidence: dict[str, Any]

    def to_model_defaults(self) -> dict[str, Any]:
        """Return fields that can be passed to ImageCandidate.objects.create.

        Legal-use decisions intentionally remain unset. Wikimedia metadata is
        evidence for review, not proof that the uploader owned the rights.
        """
        data = asdict(self)
        data.update(
            commercial_use_allowed=None,
            modification_allowed=None,
            copyright_status="unverified",
            selected_for_use=False,
        )
        return data


class WikimediaCommonsClient:
    """Small, read-only client for Wikimedia Commons image search."""

    def __init__(
        self,
        *,
        timeout: int = DEFAULT_TIMEOUT,
        user_agent: str | None = None,
        session: requests.Session | None = None,
    ) -> None:
        if timeout <= 0:
            raise ValueError("timeout pozitif bir sayı olmalıdır.")

        self.timeout = timeout
        self.session = session or requests.Session()

        resolved_user_agent = (
            user_agent
            if user_agent is not None
            else self._build_user_agent()
        )

        if not resolved_user_agent.strip():
            raise WikimediaClientError(
                "Wikimedia User-Agent boş olamaz."
            )

        self.session.headers.update(
            {
                "User-Agent": resolved_user_agent,
                "Accept": "application/json",
            }
        )

    @staticmethod
    def _build_user_agent() -> str:
        """Build a descriptive User-Agent from the configured contact email.

        Live requests are blocked when the contact address is missing or
        invalid. Tests can inject an explicit User-Agent without requiring
        production contact settings.
        """
        contact_email = getattr(
            settings,
            "WIKIMEDIA_CONTACT_EMAIL",
            "",
        )

        if not isinstance(contact_email, str):
            contact_email = ""

        contact_email = contact_email.strip()

        if not contact_email:
            raise WikimediaClientError(
                "Wikimedia bağlantısı için WIKIMEDIA_CONTACT_EMAIL "
                "ayarını .env dosyasında tanımlamalısınız."
            )

        try:
            validate_email(contact_email)
        except ValidationError as exc:
            raise WikimediaClientError(
                "WIKIMEDIA_CONTACT_EMAIL geçerli bir e-posta adresi "
                "olmalıdır."
            ) from exc

        return (
            "TravelContentAIAgent/1.0 "
            f"(image metadata research; contact: {contact_email})"
        )

    def search_images(
        self,
        query: str,
        *,
        limit: int = 20,
    ) -> list[WikimediaImageCandidate]:
        """Search Commons and return normalized, unapproved candidates.

        A single API request is made. `limit` is restricted to 1..50, which
        matches the normal API limit for unauthenticated clients.
        """
        normalized_query = (query or "").strip()
        if not normalized_query:
            raise ValueError("Görsel arama sorgusu boş olamaz.")

        if not isinstance(limit, int) or isinstance(limit, bool):
            raise ValueError("limit tam sayı olmalıdır.")

        if not 1 <= limit <= MAX_RESULTS_PER_REQUEST:
            raise ValueError(
                f"limit 1 ile {MAX_RESULTS_PER_REQUEST} arasında olmalıdır."
            )

        params = {
            "action": "query",
            "format": "json",
            "formatversion": 2,
            "generator": "search",
            "gsrsearch": f"filetype:bitmap {normalized_query}",
            "gsrnamespace": 6,
            "gsrlimit": limit,
            "prop": "imageinfo",
            "iiprop": "url|size|mime|extmetadata",
            "iiurlwidth": 640,
        }

        payload = self._get_json(params)
        pages = payload.get("query", {}).get("pages", [])

        candidates: list[WikimediaImageCandidate] = []

        for page in pages:
            candidate = self._normalize_page(page)
            if candidate is not None:
                candidates.append(candidate)

        return candidates

    def _get_json(self, params: dict[str, Any]) -> dict[str, Any]:
        try:
            response = self.session.get(
                WIKIMEDIA_API_URL,
                params=params,
                timeout=self.timeout,
            )
            response.raise_for_status()
            payload = response.json()
        except requests.RequestException as exc:
            raise WikimediaClientError(
                f"Wikimedia Commons isteği başarısız: {exc}"
            ) from exc
        except ValueError as exc:
            raise WikimediaClientError(
                "Wikimedia Commons geçerli JSON yanıtı döndürmedi."
            ) from exc

        if not isinstance(payload, dict):
            raise WikimediaClientError(
                "Wikimedia Commons yanıt biçimi beklenenden farklı."
            )

        if "error" in payload:
            error = payload["error"]

            if not isinstance(error, dict):
                raise WikimediaClientError(
                    "Wikimedia Commons beklenmeyen bir API hatası döndürdü."
                )

            code = error.get("code", "unknown")
            info = error.get("info", "Bilinmeyen API hatası")

            raise WikimediaClientError(
                f"Wikimedia Commons API hatası ({code}): {info}"
            )

        return payload

    def _normalize_page(
        self,
        page: dict[str, Any],
    ) -> WikimediaImageCandidate | None:
        imageinfo_list = page.get("imageinfo") or []

        if not imageinfo_list:
            return None

        imageinfo = imageinfo_list[0]
        image_url = imageinfo.get("url")
        source_page_url = imageinfo.get("descriptionurl")

        # Without the original file and its Commons description page, the
        # candidate cannot enter the copyright-review workflow.
        if not image_url or not source_page_url:
            return None

        extmetadata = imageinfo.get("extmetadata") or {}

        artist = self._metadata_value(extmetadata, "Artist")
        credit = self._metadata_value(extmetadata, "Credit")

        # Attribution is intentionally read from its own metadata field.
        # Credit may contain generic values such as "Own work" and must not
        # be treated as an attribution instruction.
        attribution = self._metadata_value(
            extmetadata,
            "Attribution",
        )

        permission = self._metadata_value(
            extmetadata,
            "Permission",
        )

        license_code = self._metadata_value(
            extmetadata,
            "LicenseShortName",
        )

        license_name = self._metadata_value(
            extmetadata,
            "UsageTerms",
        ) or license_code

        license_url = self._metadata_value(
            extmetadata,
            "LicenseUrl",
        )

        attribution_required = self._parse_optional_bool(
            self._metadata_value(
                extmetadata,
                "AttributionRequired",
            )
        )

        title = page.get("title", "")
        mime_type = imageinfo.get("mime", "")

        file_format = (
            mime_type.split("/", 1)[1].lower()
            if "/" in mime_type
            else ""
        )

        raw_provider_data = {
            "page": page,
            "imageinfo": imageinfo,
        }

        rights_evidence = {
            "provider": "wikimedia",
            "source_page_url": source_page_url,
            "license_code_reported_by_provider": license_code,
            "license_name_reported_by_provider": license_name,
            "license_url_reported_by_provider": license_url,
            "attribution_required_reported_by_provider": (
                attribution_required
            ),
            "artist_reported_by_provider": artist,
            "credit_reported_by_provider": credit,
            "attribution_reported_by_provider": attribution,
            "permission_reported_by_provider": permission,
            "metadata_snapshot": extmetadata,
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "review_note": (
                "Sağlayıcı metaverisi otomatik hukuki onay değildir. "
                "Hak sahipliği ve lisans koşulları ayrıca doğrulanmalıdır. "
                "Credit alanı tek başına atıf metni kabul edilmez."
            ),
        }

        return WikimediaImageCandidate(
            provider_image_id=str(page.get("pageid") or title),
            image_url=image_url,
            thumbnail_url=imageinfo.get("thumburl", ""),
            source_page_url=source_page_url,
            title=self._clean_text(title),
            photographer_name=self._clean_text(artist),
            rights_holder="",
            license_code=self._clean_text(license_code),
            license_name=self._clean_text(license_name),
            license_url=license_url,
            attribution_required=attribution_required,
            attribution_text=self._clean_text(attribution),
            width=imageinfo.get("width"),
            height=imageinfo.get("height"),
            file_format=file_format,
            raw_provider_data=raw_provider_data,
            rights_evidence=rights_evidence,
        )

    @staticmethod
    def _metadata_value(
        metadata: dict[str, Any],
        key: str,
    ) -> str:
        value = metadata.get(key)

        if isinstance(value, dict):
            value = value.get("value", "")

        if value is None:
            return ""

        return str(value)

    @staticmethod
    def _clean_text(value: str) -> str:
        """Remove HTML markup and non-visible script/style content."""
        if not value:
            return ""

        unescaped = html.unescape(str(value))

        parser = _VisibleTextParser()

        try:
            parser.feed(unescaped)
            parser.close()
            visible_text = " ".join(parser.parts)
        except Exception:
            # Preserve a safe plain-text fallback if malformed provider HTML
            # cannot be parsed.
            visible_text = re.sub(
                r"<[^>]*>",
                " ",
                unescaped,
            )

        return re.sub(r"\s+", " ", visible_text).strip()

    @staticmethod
    def _parse_optional_bool(value: str) -> bool | None:
        normalized = (value or "").strip().lower()

        if normalized in {"true", "1", "yes"}:
            return True

        if normalized in {"false", "0", "no"}:
            return False

        return None
