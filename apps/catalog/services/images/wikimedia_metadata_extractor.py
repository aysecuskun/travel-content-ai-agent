
"""Extract structured rights metadata from Wikimedia Commons file pages.

This module parses already-collected HTML. It does not make network
requests, determine legal ownership, validate license compatibility,
or approve image candidates.
"""

from html import unescape
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit


EXTRACTOR_NAME = "wikimedia_metadata_extractor"
EXTRACTOR_VERSION = "1.0.1"

COMMONS_BASE_URL = "https://commons.wikimedia.org"

MAX_HTML_LENGTH = 1_000_000
MAX_FIELD_LENGTH = 10_000

ALLOWED_HOSTS = {
    "commons.wikimedia.org",
    "upload.wikimedia.org",
    "creativecommons.org",
    "www.creativecommons.org",
}

LICENSE_CONTAINER_CLASSES = {
    "licensetpl",
    "licensetpl_wrapper",
}

LICENSE_FIELD_CLASSES = {
    "licensetpl_short": "license_name",
    "licensetpl_long": "license_description",
    "licensetpl_attr": "attribution_required",
    "licensetpl_attr_req": "attribution_required",
}

FILE_FIELD_CLASSES = {
    "fileinfotpl_desc": "description",
    "fileinfotpl_src": "source",
    "fileinfotpl_date": "creation_date",
    "fileinfotpl_artist": "creator",
    "fileinfotpl_creator": "creator",
    "fileinfotpl_permission": "permission",
    "fileinfotpl_copyright": "copyright",
    "fileinfotpl_credit": "credit",
    "fileinfotpl_object_location": "location",
}


class WikimediaMetadataExtractionError(Exception):
    """Raised when Wikimedia metadata cannot be extracted."""


class _Element:
    """Small HTML element representation used by the parser."""

    def __init__(self, tag, attrs, parent=None):
        self.tag = tag
        self.attrs = dict(attrs)
        self.parent = parent
        self.children = []
        self.text_parts = []

    @property
    def classes(self):
        return set(self.attrs.get("class", "").split())

    @property
    def text(self):
        parts = list(self.text_parts)

        for child in self.children:
            parts.append(child.text)

        return _clean_text(" ".join(parts))

    def descendants(self):
        for child in self.children:
            yield child
            yield from child.descendants()


class _CommonsHTMLParser(HTMLParser):
    """Parse HTML into a lightweight tree without external dependencies."""

    VOID_TAGS = {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = _Element("document", {})
        self.stack = [self.root]
        self.meta_tags = []
        self.links = []

    def handle_starttag(self, tag, attrs):
        parent = self.stack[-1]
        element = _Element(tag, attrs, parent)
        parent.children.append(element)

        if tag == "meta":
            self.meta_tags.append(element)

        if tag == "link":
            self.links.append(element)

        if tag not in self.VOID_TAGS:
            self.stack.append(element)

    def handle_startendtag(self, tag, attrs):
        parent = self.stack[-1]
        element = _Element(tag, attrs, parent)
        parent.children.append(element)

        if tag == "meta":
            self.meta_tags.append(element)

        if tag == "link":
            self.links.append(element)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                return

    def handle_data(self, data):
        if self.stack:
            self.stack[-1].text_parts.append(data)


def _clean_text(value):
    if value is None:
        return ""

    value = unescape(str(value))
    return " ".join(value.split()).strip()[:MAX_FIELD_LENGTH]


def _normalize_url(value, base_url=COMMONS_BASE_URL):
    """Normalize only URLs from explicitly allowed hosts."""

    value = _clean_text(value)

    if not value:
        return ""

    if any(character.isspace() for character in value):
        return ""

    absolute_url = urljoin(base_url, value)

    try:
        parsed = urlsplit(absolute_url)
        port = parsed.port
    except ValueError:
        return ""

    if parsed.scheme not in {"http", "https"}:
        return ""

    if not parsed.hostname:
        return ""

    if parsed.hostname.lower() not in ALLOWED_HOSTS:
        return ""

    if parsed.username or parsed.password:
        return ""

    if port not in {None, 80, 443}:
        return ""

    return absolute_url


def _get_meta_value(parser, *names):
    accepted_names = {name.lower() for name in names}

    for element in parser.meta_tags:
        name = (
            element.attrs.get("property")
            or element.attrs.get("name")
            or element.attrs.get("itemprop")
            or ""
        ).lower()

        if name in accepted_names:
            value = _clean_text(element.attrs.get("content"))

            if value:
                return value

    return ""


def _get_canonical_url(parser):
    for element in parser.links:
        rel = element.attrs.get("rel", "").lower().split()

        if "canonical" in rel:
            return _normalize_url(element.attrs.get("href"))

    return ""


def _find_class_values(root, class_mapping):
    result = {}

    for element in root.descendants():
        for class_name, field_name in class_mapping.items():
            if class_name not in element.classes:
                continue

            value = element.text

            if value and field_name not in result:
                result[field_name] = value

    return result


def _extract_links(root):
    links = []

    for element in root.descendants():
        if element.tag != "a":
            continue

        href = _normalize_url(element.attrs.get("href"))

        if not href:
            continue

        item = {
            "label": element.text,
            "url": href,
        }

        if item not in links:
            links.append(item)

    return links


def _extract_license_blocks(root):
    licenses = []

    for element in root.descendants():
        if not (element.classes & LICENSE_CONTAINER_CLASSES):
            continue

        fields = _find_class_values(
            element,
            LICENSE_FIELD_CLASSES,
        )

        license_url = ""

        # Include the container itself because the license link may
        # carry the licensetpl_link class directly.
        elements_to_check = [element, *element.descendants()]

        for child in elements_to_check:
            if child.tag != "a":
                continue

            candidate_url = _normalize_url(
                child.attrs.get("href")
            )

            if candidate_url:
                license_url = candidate_url
                break

        if not fields and not license_url:
            continue

        normalized = {
            "name": fields.get("license_name", ""),
            "description": fields.get("license_description", ""),
            "url": license_url,
            "attribution_required_text": fields.get(
                "attribution_required", ""
            ),
        }

        if normalized not in licenses:
            licenses.append(normalized)

    return licenses


def _extract_license_template_fields(root):
    """Extract license fields when the wrapper class is absent."""

    fields = _find_class_values(
        root,
        LICENSE_FIELD_CLASSES,
    )

    if not fields:
        return {}

    license_url = ""

    for element in root.descendants():
        if element.tag != "a":
            continue

        if "licensetpl_link" in element.classes:
            license_url = _normalize_url(
                element.attrs.get("href")
            )

            if license_url:
                break

    return {
        "name": fields.get("license_name", ""),
        "description": fields.get("license_description", ""),
        "url": license_url,
        "attribution_required_text": fields.get(
            "attribution_required", ""
        ),
    }


def _extract_creator_links(root):
    creators = []

    for element in root.descendants():
        if not (
            "fileinfotpl_artist" in element.classes
            or "fileinfotpl_creator" in element.classes
        ):
            continue

        creator_text = element.text

        creator_links = []
        contains_anchor = False

        for child in element.descendants():
            if child.tag != "a":
                continue

            contains_anchor = True

            href = _normalize_url(child.attrs.get("href"))

            if href:
                creator_links.append({
                    "label": child.text,
                    "url": href,
                })

        # If an anchor was present but its URL was not trusted,
        # do not promote its visible text into a creator claim.
        if contains_anchor and not creator_links:
            continue

        if creator_text:
            item = {
                "name_or_credit": creator_text,
                "links": creator_links,
            }

            if item not in creators:
                creators.append(item)

    return creators


def _extract_media_url(root):
    for element in root.descendants():
        if element.tag != "a":
            continue

        href = element.attrs.get("href", "")

        if "upload.wikimedia.org/" not in href:
            continue

        normalized = _normalize_url(href)

        if normalized:
            return normalized

    for element in root.descendants():
        if element.tag != "img":
            continue

        src = element.attrs.get("src", "")
        normalized = _normalize_url(src)

        if normalized and "upload.wikimedia.org/" in normalized:
            return normalized

    return ""


def _extract_html(content_snapshot):
    """Accept raw HTML or a collector-style snapshot dictionary."""

    if isinstance(content_snapshot, str):
        html = content_snapshot

    elif isinstance(content_snapshot, bytes):
        try:
            html = content_snapshot.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise WikimediaMetadataExtractionError(
                "HTML content is not valid UTF-8."
            ) from exc

    elif isinstance(content_snapshot, dict):
        html = ""

        for key in (
            "html",
            "body",
            "content",
            "raw_html",
            "response_body",
        ):
            value = content_snapshot.get(key)

            if isinstance(value, str) and value.strip():
                html = value
                break

            if isinstance(value, bytes) and value:
                try:
                    html = value.decode("utf-8")
                except UnicodeDecodeError as exc:
                    raise WikimediaMetadataExtractionError(
                        "HTML content is not valid UTF-8."
                    ) from exc
                break

    else:
        raise WikimediaMetadataExtractionError(
            "Expected HTML text, bytes, or a snapshot dictionary."
        )

    if not isinstance(html, str) or not html.strip():
        raise WikimediaMetadataExtractionError(
            "No HTML content was found in the supplied snapshot."
        )

    if len(html) > MAX_HTML_LENGTH:
        raise WikimediaMetadataExtractionError(
            "HTML content exceeds the maximum allowed size."
        )

    return html


def extract_wikimedia_metadata(content_snapshot):
    """Extract observed metadata from a previously collected Commons page.

    This function does not establish that the claims are true.
    It does not decide whether the license permits a particular use.
    """

    html = _extract_html(content_snapshot)

    parser = _CommonsHTMLParser()

    try:
        parser.feed(html)
        parser.close()
    except Exception as exc:
        raise WikimediaMetadataExtractionError(
            "Unable to parse Wikimedia Commons HTML."
        ) from exc

    root = parser.root

    page_title = (
        _get_meta_value(
            parser,
            "og:title",
            "twitter:title",
        )
        or next(
            (
                element.text
                for element in root.descendants()
                if element.tag == "title" and element.text
            ),
            "",
        )
    )

    description = _get_meta_value(
        parser,
        "og:description",
        "description",
    )

    canonical_url = _get_canonical_url(parser)

    file_fields = _find_class_values(
        root,
        FILE_FIELD_CLASSES,
    )

    licenses = _extract_license_blocks(root)

    if not licenses:
        fallback_license = _extract_license_template_fields(root)

        if fallback_license:
            licenses.append(fallback_license)

    creators = _extract_creator_links(root)

    media_url = _extract_media_url(root)
    all_links = _extract_links(root)

    missing_fields = []

    if not licenses:
        missing_fields.append("license")

    if not creators:
        missing_fields.append("creator")

    if not file_fields.get("source"):
        missing_fields.append("source")

    if not file_fields.get("creation_date"):
        missing_fields.append("creation_date")

    if not file_fields.get("description") and not description:
        missing_fields.append("description")

    if not canonical_url:
        missing_fields.append("canonical_url")

    extracted_claims = {
        "page_title": page_title,
        "page_description": description,
        "canonical_url": canonical_url,
        "media_url": media_url,
        "licenses": licenses,
        "creators": creators,
        "file_information": file_fields,
        "links": all_links,
        "missing_fields": missing_fields,
        "extraction_status": (
            "complete"
            if not missing_fields
            else "incomplete"
        ),
        "source_representation": "wikimedia_commons_html",
        "claims_are_source_observations": True,
        "legal_ownership_verified": False,
        "license_validity_verified": False,
        "publication_approved": False,
    }

    return {
        "extractor": EXTRACTOR_NAME,
        "extractor_version": EXTRACTOR_VERSION,
        "extraction_status": extracted_claims["extraction_status"],
        "claims": extracted_claims,
    }
