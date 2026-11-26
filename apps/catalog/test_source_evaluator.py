
from decimal import Decimal
from unittest.mock import Mock

from django.test import SimpleTestCase

from apps.catalog.models import DiscoverySourceResult
from apps.catalog.services.research.source_evaluator import (
    calculate_relevance,
    classify_source,
    evaluate_source,
    extract_domain,
    normalize_text,
)


class SourceEvaluatorTests(SimpleTestCase):

    def create_source(
        self,
        url="https://galatakulesi.gov.tr",
        title="Galata Kulesi",
        content="Galata Kulesi İstanbul'un önemli tarihi yapılarındandır.",
    ):
        source = Mock(spec=DiscoverySourceResult)

        source.pk = 1
        source.source_url = url
        source.source_title = title
        source.content = content

        return source

    def test_normalize_turkish_text(self):
        self.assertEqual(
            normalize_text("İstanbul, ÇAĞLAYAN ve GÖZTEPE"),
            "istanbul caglayan ve goztepe",
        )

    def test_extract_domain(self):
        self.assertEqual(
            extract_domain("https://www.galatakulesi.gov.tr/"),
            "galatakulesi.gov.tr",
        )

    def test_classify_government_source(self):
        self.assertEqual(
            classify_source("https://www.galatakulesi.gov.tr"),
            DiscoverySourceResult.SourceType.GOVERNMENT,
        )

    def test_classify_encyclopedia_source(self):
        self.assertEqual(
            classify_source("https://tr.wikipedia.org/wiki/Galata_Kulesi"),
            DiscoverySourceResult.SourceType.ENCYCLOPEDIA,
        )

    def test_classify_user_generated_source(self):
        self.assertEqual(
            classify_source("https://www.pinterest.com/example"),
            DiscoverySourceResult.SourceType.USER_GENERATED,
        )

    def test_classify_commercial_source(self):
        self.assertEqual(
            classify_source("https://www.yelp.com/biz/example"),
            DiscoverySourceResult.SourceType.COMMERCIAL,
        )

    def test_unknown_domain_is_other(self):
        self.assertEqual(
            classify_source("https://example.com"),
            DiscoverySourceResult.SourceType.OTHER,
        )

    def test_domain_spoof_is_not_accepted(self):
        self.assertEqual(
            classify_source("https://wikipedia.org.example.com"),
            DiscoverySourceResult.SourceType.OTHER,
        )

    def test_relevance_matches_title(self):
        source = self.create_source()

        result = calculate_relevance(
            source,
            "Galata Kulesi",
        )

        self.assertEqual(result["score"], Decimal("1.000"))

    def test_relevance_matches_alternative_name(self):
        source = self.create_source(
            title="Galata Tower",
            content="Historical tower in Istanbul.",
        )

        result = calculate_relevance(
            source,
            "Galata Kulesi",
            alternative_names=["Galata Tower"],
        )

        self.assertEqual(result["score"], Decimal("1.000"))

    def test_unrelated_source_has_zero_relevance(self):
        source = self.create_source(
            url="https://example.com",
            title="Ankara restaurants",
            content="Restaurants and food recommendations in Ankara.",
        )

        result = calculate_relevance(
            source,
            "Galata Kulesi",
        )

        self.assertEqual(result["score"], Decimal("0.000"))

    def test_empty_subject_is_rejected(self):
        source = self.create_source()

        with self.assertRaises(ValueError):
            calculate_relevance(source, " ")

    def test_evaluate_source_saves_results(self):
        source = self.create_source()

        result = evaluate_source(
            source,
            "Galata Kulesi",
        )

        self.assertEqual(
            result.source_type,
            DiscoverySourceResult.SourceType.GOVERNMENT,
        )
        self.assertEqual(
            result.relevance_score,
            Decimal("1.000"),
        )
        self.assertEqual(
            result.reliability_score,
            Decimal("0.950"),
        )
        self.assertEqual(
            result.status,
            DiscoverySourceResult.Status.PROCESSED,
        )

        source.save.assert_called_once()

    def test_unrelated_source_is_rejected(self):
        source = self.create_source(
            url="https://example.com",
            title="Ankara restaurants",
            content="Food and restaurants in Ankara.",
        )

        result = evaluate_source(
            source,
            "Galata Kulesi",
        )

        self.assertEqual(
            result.status,
            DiscoverySourceResult.Status.REJECTED,
        )

    def test_partially_relevant_source_requires_review(self):
        source = self.create_source(
            url="https://example.com",
            title="Galata",
            content="A city guide.",
        )

        result = evaluate_source(
            source,
            "Galata Kulesi",
        )

        self.assertEqual(
            result.status,
            DiscoverySourceResult.Status.PENDING,
        )

    def test_save_false_does_not_write_to_database(self):
        source = self.create_source()

        evaluate_source(
            source,
            "Galata Kulesi",
            save=False,
        )

        source.save.assert_not_called()
