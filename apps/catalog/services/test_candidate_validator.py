
from decimal import Decimal

from pydantic import ValidationError

from .candidate_validator import DiscoveryCandidate


def test_valid_candidate():
    candidate = DiscoveryCandidate(
        name="Galata Kulesi",
        alternative_names=["Galata Tower", "Galata Tower"],
        item_type="destination",
        country="Türkiye",
        city="İstanbul",
        district="Beyoğlu",
        latitude=Decimal("41.025600"),
        longitude=Decimal("28.974100"),
        discovery_summary=(
            "İstanbul'un tarihî simgelerinden biri "
            "olan önemli bir turistik yapıdır."
        ),
    )

    assert candidate.name == "Galata Kulesi"
    assert candidate.item_type == "destination"
    assert candidate.alternative_names == ["Galata Tower"]


def test_missing_coordinate_pair():
    try:
        DiscoveryCandidate(
            name="Galata Kulesi",
            item_type="destination",
            country="Türkiye",
            city="İstanbul",
            discovery_summary="İstanbul'da bulunan tarihî bir yapıdır.",
            latitude=Decimal("41.025600"),
        )
    except ValidationError:
        return

    raise AssertionError("Eksik boylam kabul edilmemeliydi.")


def test_invalid_item_type():
    try:
        DiscoveryCandidate(
            name="Galata Kulesi",
            item_type="hotel",
            country="Türkiye",
            city="İstanbul",
            discovery_summary="İstanbul'da bulunan tarihî bir yapıdır.",
        )
    except ValidationError:
        return

    raise AssertionError("Geçersiz içerik türü kabul edilmemeliydi.")


if __name__ == "__main__":
    test_valid_candidate()
    test_missing_coordinate_pair()
    test_invalid_item_type()

    print("Tüm aday doğrulama testleri başarılı.")
