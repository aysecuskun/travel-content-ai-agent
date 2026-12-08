
import re
import unicodedata
from decimal import Decimal
from urllib.parse import urlparse

from apps.catalog.models import DiscoverySourceResult


RULES_VERSION = "1.1"

RELEVANCE_ACCEPT_THRESHOLD = Decimal("0.650")
RELEVANCE_REVIEW_THRESHOLD = Decimal("0.350")

# Only sources at or above this baseline may support automatic candidate generation.
# This is a source-type heuristic, not factual verification.
CANDIDATE_SOURCE_RELIABILITY_THRESHOLD = Decimal("0.650")


# Otomatik sınıflandırmada kullanılacak bilinen alan adları.
# Alt alan adları da güvenli eşleşme kontrolüyle desteklenir.
SOURCE_DOMAINS = {
    DiscoverySourceResult.SourceType.ENCYCLOPEDIA: (
        "wikipedia.org",
        "britannica.com",
    ),
    DiscoverySourceResult.SourceType.NEWS: (
        "reuters.com",
        "apnews.com",
        "bbc.com",
        "cnn.com",
        "nytimes.com",
        "theguardian.com",
        "aa.com.tr",
        "trthaber.com",
        "ntv.com.tr",
        "hurriyet.com.tr",
        "milliyet.com.tr",
        "sozcu.com.tr",
        "dailysabah.com",
    ),
    DiscoverySourceResult.SourceType.USER_GENERATED: (
        "pinterest.com",
        "reddit.com",
        "medium.com",
        "youtube.com",
    ),
    DiscoverySourceResult.SourceType.COMMERCIAL: (
        "yelp.com",
        "tripadvisor.com",
        "booking.com",
        "expedia.com",
        "foursquare.com",
    ),
}


RELIABILITY_SCORES = {
    DiscoverySourceResult.SourceType.OFFICIAL: Decimal("0.950"),
    DiscoverySourceResult.SourceType.GOVERNMENT: Decimal("0.950"),
    DiscoverySourceResult.SourceType.ACADEMIC: Decimal("0.900"),
    DiscoverySourceResult.SourceType.ENCYCLOPEDIA: Decimal("0.750"),
    DiscoverySourceResult.SourceType.NEWS: Decimal("0.750"),
    DiscoverySourceResult.SourceType.COMMERCIAL: Decimal("0.550"),
    DiscoverySourceResult.SourceType.USER_GENERATED: Decimal("0.300"),
    DiscoverySourceResult.SourceType.OTHER: Decimal("0.500"),
}


def is_candidate_source_eligible(source):
    """Return whether a processed source meets the candidate-generation baseline."""

    if not isinstance(source, DiscoverySourceResult):
        return False

    if source.status != DiscoverySourceResult.Status.PROCESSED:
        return False

    if not isinstance(source.content, str) or not source.content.strip():
        return False

    if not isinstance(source.source_url, str) or not source.source_url.strip():
        return False

    try:
        reliability = Decimal(str(source.reliability_score))
    except (TypeError, ValueError, ArithmeticError):
        return False

    return (
        reliability.is_finite()
        and CANDIDATE_SOURCE_RELIABILITY_THRESHOLD <= reliability <= Decimal("1")
    )


def normalize_text(value):
    """Türkçe karakterleri normalize ederek karşılaştırılabilir metin üretir."""

    if not isinstance(value, str):
        return ""

    value = value.casefold()

    value = value.translate(
        str.maketrans({
            "ı": "i",
            "ğ": "g",
            "ü": "u",
            "ş": "s",
            "ö": "o",
            "ç": "c",
        })
    )

    value = unicodedata.normalize("NFKD", value)

    value = "".join(
        char
        for char in value
        if not unicodedata.combining(char)
    )

    return " ".join(re.findall(r"[a-z0-9]+", value))


def extract_domain(source_url):
    """URL içerisinden güvenli biçimde alan adı çıkarır."""

    try:
        parsed = urlparse(source_url)
        hostname = parsed.hostname

        if not hostname:
            return ""

        return hostname.lower().removeprefix("www.")

    except (TypeError, ValueError):
        return ""


def domain_matches(hostname, domain):
    """Alan adının kendisi veya alt alan adı olup olmadığını kontrol eder."""

    return hostname == domain or hostname.endswith(f".{domain}")


def classify_source(source_url):
    """Kaynağı alan adı ve alan adı uzantısına göre sınıflandırır."""

    hostname = extract_domain(source_url)

    if not hostname:
        return DiscoverySourceResult.SourceType.OTHER

    # Kamu kurumları
    government_suffixes = (
        ".gov.tr",
        ".gov",
        ".gov.uk",
        ".gouv.fr",
        ".go.jp",
        ".go.kr",
    )

    if hostname.endswith(government_suffixes):
        return DiscoverySourceResult.SourceType.GOVERNMENT

    # Akademik kurumlar
    academic_suffixes = (
        ".edu.tr",
        ".edu",
        ".ac.uk",
        ".ac.jp",
        ".ac.kr",
    )

    if hostname.endswith(academic_suffixes):
        return DiscoverySourceResult.SourceType.ACADEMIC

    # Bilinen kaynak platformları
    for source_type, domains in SOURCE_DOMAINS.items():
        if any(
            domain_matches(hostname, domain)
            for domain in domains
        ):
            return source_type

    return DiscoverySourceResult.SourceType.OTHER


def calculate_relevance(
    source,
    subject_name,
    alternative_names=None,
):
    """
    Kaynağın araştırılan konu ile alakasını 0-1 arasında hesaplar.

    Başlık, URL ve içerik ayrı ayrı incelenir.
    En güçlü eşleşme sonucu belirler.
    """

    if not isinstance(subject_name, str) or not subject_name.strip():
        raise ValueError("Araştırma konusu boş olamaz.")

    terms = [subject_name]

    if alternative_names:
        terms.extend(alternative_names)

    normalized_terms = list(dict.fromkeys(
        normalize_text(term)
        for term in terms
        if isinstance(term, str) and normalize_text(term)
    ))

    if not normalized_terms:
        raise ValueError("Geçerli araştırma terimi bulunamadı.")

    fields = {
        "title": normalize_text(source.source_title),
        "url": normalize_text(source.source_url),
        "content": normalize_text(source.content),
    }

    field_weights = {
        "title": Decimal("1.000"),
        "url": Decimal("0.900"),
        "content": Decimal("0.800"),
    }

    matched_terms = []
    field_scores = {}

    for field_name, field_value in fields.items():
        best_score = Decimal("0")

        for term in normalized_terms:
            if not field_value:
                continue

            if term in field_value:
                score = field_weights[field_name]
            else:
                term_tokens = set(term.split())
                field_tokens = set(field_value.split())

                if not term_tokens:
                    continue

                coverage = (
                    Decimal(len(term_tokens & field_tokens))
                    / Decimal(len(term_tokens))
                )

                score = (
                    coverage
                    * Decimal("0.750")
                    * field_weights[field_name]
                )

            if score > best_score:
                best_score = score

            if score > 0 and term not in matched_terms:
                matched_terms.append(term)

        field_scores[field_name] = best_score

    relevance_score = max(field_scores.values()).quantize(
        Decimal("0.001")
    )

    return {
        "score": relevance_score,
        "matched_terms": matched_terms,
        "field_scores": {
            key: str(value)
            for key, value in field_scores.items()
        },
    }


def evaluate_source(
    source,
    subject_name,
    alternative_names=None,
    save=True,
):
    """
    Bir araştırma kaynağını sınıflandırır ve değerlendirir.

    Sonuçları DiscoverySourceResult alanlarına kaydeder.
    """

    if not isinstance(source, DiscoverySourceResult):
        raise TypeError(
            "source bir DiscoverySourceResult nesnesi olmalıdır."
        )

    if source.pk is None:
        raise ValueError(
            "Kaynak değerlendirilmeden önce veritabanına kaydedilmelidir."
        )

    source_type = classify_source(source.source_url)

    relevance = calculate_relevance(
        source=source,
        subject_name=subject_name,
        alternative_names=alternative_names,
    )

    reliability_score = RELIABILITY_SCORES[source_type]
    relevance_score = relevance["score"]

    if relevance_score >= RELEVANCE_ACCEPT_THRESHOLD:
        status = DiscoverySourceResult.Status.PROCESSED
        status_note = "Kaynak araştırma konusuyla yeterli düzeyde ilişkili."
    elif relevance_score >= RELEVANCE_REVIEW_THRESHOLD:
        status = DiscoverySourceResult.Status.PENDING
        status_note = "Kaynak manuel inceleme gerektiriyor."
    else:
        status = DiscoverySourceResult.Status.REJECTED
        status_note = "Kaynak araştırma konusuyla yeterince ilişkili değil."

    domain = extract_domain(source.source_url)

    evaluation_details = {
        "rules_version": RULES_VERSION,
        "source_type": {
            "value": source_type,
            "reason": (
                "Alan adı ve alan adı uzantısına göre sınıflandırıldı."
            ),
        },
        "relevance": {
            "score": str(relevance_score),
            "matched_terms": relevance["matched_terms"],
            "field_scores": relevance["field_scores"],
        },
        "reliability": {
            "score": str(reliability_score),
            "reason": (
                "Kaynak türü için tanımlanmış başlangıç puanı kullanıldı."
            ),
            "is_verified_fact": False,
            "candidate_eligible": (
                reliability_score >= CANDIDATE_SOURCE_RELIABILITY_THRESHOLD
            ),
            "candidate_eligibility_threshold": str(
                CANDIDATE_SOURCE_RELIABILITY_THRESHOLD
            ),
        },
        "domain": domain,
        "provider_score_note": (
            "Arama sağlayıcısının puanı güvenilirlik puanı olarak kullanılmadı."
        ),
        "status_reason": status_note,
    }

    source.source_type = source_type
    source.relevance_score = relevance_score
    source.reliability_score = reliability_score
    source.evaluation_details = evaluation_details
    source.status = status
    source.processing_note = status_note

    if save:
        source.save(
            update_fields=[
                "source_type",
                "relevance_score",
                "reliability_score",
                "evaluation_details",
                "status",
                "processing_note",
            ]
        )

    return source
