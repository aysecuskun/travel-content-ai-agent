
import re
import unicodedata

from dataclasses import dataclass
from difflib import SequenceMatcher
from math import asin, cos, radians, sin, sqrt

from apps.catalog.models import CatalogItem


CONFIRMED_DISTANCE_METERS = 100
POSSIBLE_NAME_SIMILARITY = 0.88
POSSIBLE_DISTANCE_NAME_SIMILARITY = 0.75


@dataclass
class DuplicateMatchResult:
    status: str
    matched_item: CatalogItem | None
    confidence: float
    reason: str


def normalize_name(value: str) -> str:
    """İsimleri karşılaştırmaya uygun standart formata getirir."""

    value = value.casefold().strip()

    turkish_chars = str.maketrans({
        "ı": "i",
        "ş": "s",
        "ğ": "g",
        "ü": "u",
        "ö": "o",
        "ç": "c",
    })

    value = value.translate(turkish_chars)
    value = unicodedata.normalize("NFKD", value)
    value = "".join(
        char for char in value
        if not unicodedata.combining(char)
    )

    value = re.sub(r"[^a-z0-9]+", " ", value)

    return " ".join(value.split())


def calculate_distance_meters(item_a, item_b) -> float | None:
    """İki kayıt arasındaki koordinat mesafesini hesaplar."""

    coordinates_a = (item_a.latitude, item_a.longitude)
    coordinates_b = (item_b.latitude, item_b.longitude)

    if any(value is None for value in coordinates_a + coordinates_b):
        return None

    lat1, lon1 = map(float, coordinates_a)
    lat2, lon2 = map(float, coordinates_b)

    lat1, lon1, lat2, lon2 = map(
        radians,
        (lat1, lon1, lat2, lon2),
    )

    delta_lat = lat2 - lat1
    delta_lon = lon2 - lon1

    a = (
        sin(delta_lat / 2) ** 2
        + cos(lat1) * cos(lat2) * sin(delta_lon / 2) ** 2
    )

    distance = 2 * asin(sqrt(a))

    return 6_371_000 * distance


def get_candidate_names(candidate) -> set[str]:
    names = [candidate.name, *candidate.alternative_names]

    return {
        normalize_name(name)
        for name in names
        if name and normalize_name(name)
    }


def get_catalog_item_names(item) -> set[str]:
    names = [item.name]

    if isinstance(item.alternative_names, list):
        names.extend(item.alternative_names)

    return {
        normalize_name(name)
        for name in names
        if isinstance(name, str) and normalize_name(name)
    }


def compare_names(candidate_names, item_names) -> float:
    """İki kayıt arasındaki en yüksek isim benzerliğini döndürür."""

    highest_similarity = 0.0

    for candidate_name in candidate_names:
        for item_name in item_names:
            similarity = SequenceMatcher(
                None,
                candidate_name,
                item_name,
            ).ratio()

            highest_similarity = max(
                highest_similarity,
                similarity,
            )

    return highest_similarity


def find_duplicate_match(candidate, catalog_items=None):
    """
    Bir adayın mevcut katalog kayıtlarıyla eşleşmesini kontrol eder.

    Bu fonksiyon veritabanında hiçbir kayıt oluşturmaz veya değiştirmez.
    """

    if catalog_items is None:
        catalog_items = CatalogItem.objects.filter(
            item_type=candidate.item_type,
        )

    candidate_names = get_candidate_names(candidate)

    best_match = None
    best_confidence = 0.0
    best_reason = ""
    best_status = CatalogItem.DuplicateStatus.NO_MATCH

    candidate_country = normalize_name(candidate.country)
    candidate_city = normalize_name(candidate.city)

    for item in catalog_items:

        if item.item_type != candidate.item_type:
            continue

        if normalize_name(item.country) != candidate_country:
            continue

        if normalize_name(item.city) != candidate_city:
            continue

        item_names = get_catalog_item_names(item)

        similarity = compare_names(
            candidate_names,
            item_names,
        )

        if similarity == 0:
            continue

        distance = calculate_distance_meters(candidate, item)

        status = CatalogItem.DuplicateStatus.NO_MATCH
        confidence = 0.0
        reason = ""

        exact_name_match = similarity == 1.0

        if exact_name_match and distance is not None:
            if distance <= CONFIRMED_DISTANCE_METERS:
                status = CatalogItem.DuplicateStatus.CONFIRMED_MATCH
                confidence = 100.0
                reason = (
                    "İsim eşleşiyor ve koordinatlar "
                    "100 metre içerisinde."
                )
            else:
                status = CatalogItem.DuplicateStatus.POSSIBLE_MATCH
                confidence = 90.0
                reason = (
                    "İsim eşleşiyor ancak koordinatlar "
                    "100 metreden daha uzak."
                )

        elif exact_name_match:
            status = CatalogItem.DuplicateStatus.POSSIBLE_MATCH
            confidence = 90.0
            reason = (
                "İsim eşleşiyor ancak koordinat bilgisi "
                "karşılaştırılamıyor."
            )

        elif similarity >= POSSIBLE_NAME_SIMILARITY:
            status = CatalogItem.DuplicateStatus.POSSIBLE_MATCH
            confidence = round(similarity * 100, 2)
            reason = "İsimler arasında yüksek benzerlik bulundu."

        elif (
            distance is not None
            and distance <= CONFIRMED_DISTANCE_METERS
            and similarity >= POSSIBLE_DISTANCE_NAME_SIMILARITY
        ):
            status = CatalogItem.DuplicateStatus.POSSIBLE_MATCH
            confidence = round(similarity * 100, 2)
            reason = (
                "Koordinatlar yakın ve isimler arasında "
                "benzerlik bulundu."
            )

        if confidence > best_confidence:
            best_match = item
            best_confidence = confidence
            best_reason = reason
            best_status = status

    return DuplicateMatchResult(
        status=best_status,
        matched_item=best_match,
        confidence=best_confidence,
        reason=best_reason or "Eşleşen katalog kaydı bulunamadı.",
    )
