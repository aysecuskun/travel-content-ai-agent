
"""
Extract structured rights metadata from Wikimedia Commons file pages.

This module parses already-collected HTML. It does not make network
requests, determine legal ownership, validate license compatibility,
or approve image candidates.
"""

import json
import re
from datetime import date, datetime
from html import unescape
from html.parser import HTMLParser
from urllib.parse import parse_qs, urljoin, urlsplit


EXTRACTOR_NAME = "wikimedia_metadata_extractor"
EXTRACTOR_VERSION = "1.3.0"

COMMONS_BASE_URL = "https://commons.wikimedia.org"

MAX_HTML_LENGTH = 1_000_000
MAX_FIELD_LENGTH = 10_000

ALLOWED_HOSTS = {
    "commons.wikimedia.org",
    "upload.wikimedia.org",
    "creativecommons.org",
    "www.creativecommons.org",
    "gnu.org",
    "www.gnu.org",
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
    "licensetpl_link_req": "license_link_required",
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

FILE_FIELD_IDS = {
    "fileinfotpl_desc": "description",
    "fileinfotpl_src": "source",
    "fileinfotpl_date": "creation_date",
    "fileinfotpl_aut": "creator",
    "fileinfotpl_artist": "creator",
    "fileinfotpl_creator": "creator",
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
        self.content = []

    @property
    def classes(self):
        return set(self.attrs.get("class", "").split())

    @property
    def text(self):
        """Return descendant text in original HTML document order."""

        if self.content:
            parts = []

            for item in self.content:
                if isinstance(item, str):
                    parts.append(item)
                else:
                    parts.append(item.text)

            return _clean_text(" ".join(parts))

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
        parent.content.append(element)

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
        parent.content.append(element)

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
            current = self.stack[-1]
            current.text_parts.append(data)
            current.content.append(data)


def _clean_text(value):
    if value is None:
        return ""

    value = unescape(str(value))
    return " ".join(value.split()).strip()[:MAX_FIELD_LENGTH]


def _is_plausible_creation_date(value):
    """Accept recognizable dates and reject arbitrary historical numbers."""

    value = _clean_text(value)

    if not value:
        return False

    normalized = re.sub(
        r"^(?:taken|created|published)\s+on\s+",
        "",
        value,
        flags=re.IGNORECASE,
    )

    iso_match = re.fullmatch(
        r"(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?(?:[T ](.+))?",
        normalized,
    )

    if iso_match:
        year_text, month_text, day_text, time_text = iso_match.groups()
        year = int(year_text)

        if not 1800 <= year <= 2100:
            return False

        month = int(month_text) if month_text else 1
        day = int(day_text) if day_text else 1

        try:
            date(year, month, day)
        except ValueError:
            return False

        if time_text:
            if not month_text or not day_text:
                return False

            iso_datetime = f"{year:04d}-{month:02d}-{day:02d}T{time_text}"
            iso_datetime = iso_datetime.replace("Z", "+00:00")

            try:
                datetime.fromisoformat(iso_datetime)
            except ValueError:
                return False

        return True

    formats = (
        "%d %B %Y",
        "%d %b %Y",
        "%B %d, %Y",
        "%b %d, %Y",
        "%Y",
    )

    for date_format in formats:
        try:
            parsed = datetime.strptime(normalized, date_format)
            return 1800 <= parsed.year <= 2100
        except ValueError:
            continue

    return False


def _normalize_url(value, base_url=COMMONS_BASE_URL):
    """Normalize URLs only when their host and scheme are allowed."""

    value = _clean_text(value)

    if not value or any(character.isspace() for character in value):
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


def _is_commons_redlink_or_edit_url(value):
    """Identify Commons URLs that are not usable creator profile pages."""

    normalized = _normalize_url(value)

    if not normalized:
        return False

    parsed = urlsplit(normalized)

    if parsed.hostname.lower() != "commons.wikimedia.org":
        return False

    query = parse_qs(parsed.query)

    if query.get("redlink") == ["1"]:
        return True

    return (
        parsed.path.rstrip("/") == "/w/index.php"
        and query.get("action") == ["edit"]
    )


def _normalize_creator_profile_url(value):
    """Return a usable creator profile URL, excluding Commons redlinks."""

    normalized = _normalize_url(value)

    if not normalized or _is_commons_redlink_or_edit_url(normalized):
        return ""

    return normalized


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


def _find_elements_by_id(root, element_id):
    return [
        element
        for element in root.descendants()
        if element.attrs.get("id") == element_id
    ]


def _get_next_element_sibling(element):
    """Return the next element sibling, ignoring text nodes."""

    parent = element.parent

    if parent is None:
        return None

    try:
        index = parent.children.index(element)
    except ValueError:
        return None

    for sibling in parent.children[index + 1:]:
        return sibling

    return None


def _get_element_value(element):
    """Prefer machine-readable date values when available."""

    if element is None:
        return ""

    if element.tag == "time":
        datetime_value = _clean_text(element.attrs.get("datetime"))

        if datetime_value:
            return datetime_value

    for child in element.descendants():
        if child.tag == "time":
            datetime_value = _clean_text(
                child.attrs.get("datetime")
            )

            if datetime_value:
                return datetime_value

    return element.text


def _extract_file_information(root):
    """Extract file fields from legacy classes and Commons table IDs."""

    result = {}

    for element in root.descendants():
        for class_name, field_name in FILE_FIELD_CLASSES.items():
            if class_name not in element.classes:
                continue

            if field_name in result:
                continue

            value = (
                _get_element_value(element)
                if field_name == "creation_date"
                else element.text
            )

            if value:
                result[field_name] = value

    for field_id, field_name in FILE_FIELD_IDS.items():
        if field_name in result:
            continue

        for label_element in _find_elements_by_id(root, field_id):
            value_element = _get_next_element_sibling(label_element)
            value = _get_element_value(value_element)

            if value:
                result[field_name] = value
                break

    if (
        result.get("creation_date")
        and not _is_plausible_creation_date(result["creation_date"])
    ):
        result.pop("creation_date", None)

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


def _has_nested_license_container(element):
    """Avoid treating an outer wrapper as an additional license."""

    for child in element.descendants():
        if (
            child.classes & LICENSE_CONTAINER_CLASSES
            and "licensetpl_short" in {
                descendant_class
                for descendant in child.descendants()
                for descendant_class in descendant.classes
            }
        ):
            return True

    return False


def _extract_license_link(element):
    """Prefer the explicit license-link field and its actual URL."""

    for child in [element, *element.descendants()]:
        if "licensetpl_link" not in child.classes:
            continue

        if child.tag == "a":
            value = _normalize_url(child.attrs.get("href"))

            if value:
                return value

        value = _normalize_url(child.text)

        if value:
            return value

    for child in [element, *element.descendants()]:
        if child.tag != "a":
            continue

        normalized = _normalize_url(child.attrs.get("href"))

        if not normalized:
            continue

        host = (urlsplit(normalized).hostname or "").lower()

        if host in {
            "creativecommons.org",
            "www.creativecommons.org",
            "gnu.org",
            "www.gnu.org",
        }:
            return normalized

    return ""


def _extract_license_blocks(root):
    """Extract each individual license template separately."""

    licenses = []

    for element in root.descendants():
        if not (element.classes & LICENSE_CONTAINER_CLASSES):
            continue

        if _has_nested_license_container(element):
            continue

        fields = _find_class_values(
            element,
            LICENSE_FIELD_CLASSES,
        )

        license_url = _extract_license_link(element)

        if not fields and not license_url:
            continue

        declaration_text = ""
        terms_text = ""

        for child in element.descendants():
            if (
                "rlicense-declaration" in child.classes
                and not declaration_text
            ):
                declaration_text = child.text

            if (
                "rlicense-desc" in child.classes
                and not terms_text
            ):
                terms_text = child.text

        normalized = {
            "name": fields.get("license_name", ""),
            "description": fields.get("license_description", ""),
            "url": license_url,
            "attribution_required_text": fields.get(
                "attribution_required", ""
            ),
            "license_link_required_text": fields.get(
                "license_link_required", ""
            ),
            "declaration_text": declaration_text,
            "terms_text": terms_text,
        }

        if normalized not in licenses:
            licenses.append(normalized)

    return licenses


def _extract_license_template_fields(root):
    """Fallback for pages without a recognizable license wrapper."""

    fields = _find_class_values(
        root,
        LICENSE_FIELD_CLASSES,
    )

    if not fields:
        return {}

    license_url = ""

    for element in root.descendants():
        if "licensetpl_link" not in element.classes:
            continue

        if element.tag == "a":
            license_url = _normalize_url(
                element.attrs.get("href")
            )

        if not license_url:
            license_url = _normalize_url(element.text)

        if license_url:
            break

    return {
        "name": fields.get("license_name", ""),
        "description": fields.get("license_description", ""),
        "url": license_url,
        "attribution_required_text": fields.get(
            "attribution_required", ""
        ),
        "license_link_required_text": fields.get(
            "license_link_required", ""
        ),
        "declaration_text": "",
        "terms_text": "",
    }


def _walk_json_dicts(value):
    """Yield dictionaries recursively from decoded JSON data."""

    if isinstance(value, dict):
        yield value

        for child in value.values():
            yield from _walk_json_dicts(child)

    elif isinstance(value, list):
        for child in value:
            yield from _walk_json_dicts(child)


def _decode_embedded_json(value):
    """Decode JSON documents embedded in supported Wikimedia JS wrappers."""

    if not isinstance(value, str):
        return []

    value = value.strip()

    if not value:
        return []

    try:
        return [json.loads(value)]
    except (json.JSONDecodeError, ValueError):
        pass

    markers = (
        "mw.config.set(",
        "mw.config.values =",
    )

    decoder = json.JSONDecoder()
    decoded = []
    marker_positions = []

    for marker in markers:
        start = 0

        while True:
            position = value.find(marker, start)

            if position < 0:
                break

            object_start = value.find(
                "{",
                position + len(marker),
            )

            if object_start >= 0:
                marker_positions.append(object_start)

            start = position + len(marker)

    # Wikimedia Commons may embed MediaInfo in RLCONF={...}.
    for match in re.finditer(r"\bRLCONF\s*=", value):
        object_start = value.find("{", match.end())

        if object_start >= 0:
            marker_positions.append(object_start)

    for object_start in sorted(set(marker_positions)):
        try:
            payload, _ = decoder.raw_decode(value[object_start:])
        except (json.JSONDecodeError, ValueError):
            continue

        if isinstance(payload, (dict, list)):
            decoded.append(payload)

    return decoded


def _extract_embedded_json(root):
    """Read JSON payloads from script elements and JSON-bearing attributes."""

    payloads = []

    for element in root.descendants():
        if element.tag == "script":
            script_type = (
                element.attrs.get("type", "")
                .split(";")[0]
                .strip()
                .lower()
            )

            script_text = "".join(element.text_parts).strip()

            contains_supported_wrapper = (
                "mw.config.set(" in script_text
                or "mw.config.values =" in script_text
                or re.search(r"\bRLCONF\s*=", script_text) is not None
            )

            if (
                script_type in {
                    "application/json",
                    "application/ld+json",
                }
                or contains_supported_wrapper
            ):
                payloads.extend(
                    _decode_embedded_json(script_text)
                )

        for attribute_value in element.attrs.values():
            if not isinstance(attribute_value, str):
                continue

            candidate = attribute_value.strip()

            if candidate.startswith(("{", "[")):
                payloads.extend(
                    _decode_embedded_json(candidate)
                )

    return payloads


def _extract_sdc_creator_records(root):
    """Extract creator-name observations from Wikimedia SDC statements.

    Supports:
    - Legacy claims.P2093 statements.
    - MediaInfo wbEntity.statements.P170 qualifiers.P2093.

    P2699 profile URLs are retained only when allowed by the existing
    URL validation policy.

    These values are source observations, not proof of ownership.
    """

    creators = []

    def extract_profile_links(qualifiers, creator_name):
        links = []

        if not isinstance(qualifiers, dict):
            return links

        profile_statements = qualifiers.get("P2699", [])

        if not isinstance(profile_statements, list):
            return links

        for profile_statement in profile_statements:
            if not isinstance(profile_statement, dict):
                continue

            profile_datavalue = profile_statement.get(
                "datavalue",
                {},
            )

            if not isinstance(profile_datavalue, dict):
                continue

            profile_url = _normalize_creator_profile_url(
                profile_datavalue.get("value")
            )

            if not profile_url:
                continue

            link = {
                "label": creator_name,
                "url": profile_url,
            }

            if link not in links:
                links.append(link)

        return links

    def add_creator(datavalue, qualifiers=None):
        if not isinstance(datavalue, dict):
            return

        creator_name = _clean_text(
            datavalue.get("value")
        )

        if not creator_name:
            return

        creators.append({
            "name_or_credit": creator_name,
            "links": extract_profile_links(
                qualifiers,
                creator_name,
            ),
        })

    for payload in _extract_embedded_json(root):
        for item in _walk_json_dicts(payload):

            # Legacy Wikibase claims representation.
            claims = item.get("claims")

            if isinstance(claims, dict):
                legacy_statements = claims.get("P2093", [])

                if isinstance(legacy_statements, list):
                    for statement in legacy_statements:
                        if not isinstance(statement, dict):
                            continue

                        mainsnak = statement.get("mainsnak", {})

                        if not isinstance(mainsnak, dict):
                            continue

                        add_creator(
                            mainsnak.get("datavalue"),
                            statement.get("qualifiers"),
                        )

            # Current Wikimedia MediaInfo representation.
            statements = item.get("statements")

            if not isinstance(statements, dict):
                continue

            creator_statements = statements.get("P170", [])

            if not isinstance(creator_statements, list):
                continue

            for statement in creator_statements:
                if not isinstance(statement, dict):
                    continue

                qualifiers = statement.get("qualifiers", {})

                if not isinstance(qualifiers, dict):
                    continue

                name_statements = qualifiers.get("P2093", [])

                if not isinstance(name_statements, list):
                    continue

                for name_statement in name_statements:
                    if not isinstance(name_statement, dict):
                        continue

                    add_creator(
                        name_statement.get("datavalue"),
                        qualifiers,
                    )

    return _merge_creator_records(creators)


def _merge_creator_records(*creator_groups):
    """Merge creator observations by normalized creator name."""

    merged = {}
    order = []

    for group in creator_groups:
        for creator in group:
            name = _clean_text(
                creator.get("name_or_credit")
            )

            if not name:
                continue

            identity = name.casefold()

            if identity not in merged:
                merged[identity] = {
                    "name_or_credit": name,
                    "links": [],
                }
                order.append(identity)

            for link in creator.get("links", []):
                if (
                    isinstance(link, dict)
                    and link.get("url")
                    and link not in merged[identity]["links"]
                ):
                    merged[identity]["links"].append(link)

    return [merged[key] for key in order]


def _extract_creator_links(root, file_information=None):
    """Extract creator claims separately from the validity of profile URLs.

    A Commons redlink is not a usable profile URL, but its visible creator
    name remains a source observation. A link to an untrusted external host
    is not accepted as a creator claim.
    """

    creators = []
    creator_elements = []
    rejected_untrusted_creator = False

    for element in root.descendants():
        if (
            "fileinfotpl_artist" in element.classes
            or "fileinfotpl_creator" in element.classes
        ):
            creator_elements.append(element)

    for field_id in (
        "fileinfotpl_aut",
        "fileinfotpl_artist",
        "fileinfotpl_creator",
    ):
        for label_element in _find_elements_by_id(root, field_id):
            value_element = _get_next_element_sibling(label_element)

            if value_element is not None:
                creator_elements.append(value_element)

    seen_elements = set()

    for element in creator_elements:
        identity = id(element)

        if identity in seen_elements:
            continue

        seen_elements.add(identity)

        creator_text = element.text
        creator_links = []
        has_untrusted_external_link = False

        for child in element.descendants():
            if child.tag != "a":
                continue

            raw_href = _clean_text(child.attrs.get("href"))

            # An anchor without an href does not invalidate its visible text.
            if not raw_href:
                continue

            normalized = _normalize_url(raw_href)

            if not normalized:
                has_untrusted_external_link = True
                continue

            profile_url = _normalize_creator_profile_url(normalized)

            if profile_url:
                creator_links.append({
                    "label": child.text,
                    "url": profile_url,
                })
            elif not _is_commons_redlink_or_edit_url(normalized):
                has_untrusted_external_link = True

        # Preserve the existing security rule: a creator element linked
        # only to an untrusted external host is not accepted.
        if has_untrusted_external_link and not creator_links:
            rejected_untrusted_creator = True
            continue

        if creator_text:
            item = {
                "name_or_credit": creator_text,
                "links": creator_links,
            }

            if item not in creators:
                creators.append(item)

    fallback_creator = _clean_text(
        (file_information or {}).get("creator", "")
    )

    if (
        fallback_creator
        and not creators
        and not rejected_untrusted_creator
    ):
        creators.append({
            "name_or_credit": fallback_creator,
            "links": [],
        })

    return creators


def _extract_media_url(root):
    for element in root.descendants():
        if element.tag != "a":
            continue

        normalized = _normalize_url(element.attrs.get("href"))

        if not normalized:
            continue

        if urlsplit(normalized).hostname == "upload.wikimedia.org":
            return normalized

    for element in root.descendants():
        if element.tag != "img":
            continue

        normalized = _normalize_url(element.attrs.get("src"))

        if (
            normalized
            and urlsplit(normalized).hostname == "upload.wikimedia.org"
        ):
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
    file_fields = _extract_file_information(root)

    licenses = _extract_license_blocks(root)

    if not licenses:
        fallback_license = _extract_license_template_fields(root)

        if fallback_license:
            licenses.append(fallback_license)

    html_creators = _extract_creator_links(
        root,
        file_information=file_fields,
    )

    sdc_creators = _extract_sdc_creator_records(root)

    creators = _merge_creator_records(
        html_creators,
        sdc_creators,
    )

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
