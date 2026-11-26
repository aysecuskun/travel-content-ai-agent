from decimal import Decimal
from unittest.mock import patch


from django.test import TestCase

from apps.catalog.models import (
    DiscoveryRun,
    DiscoverySourceResult,
)
from apps.catalog.services.research.source_collector import (
    collect_sources,
    normalize_provider_score,
    SourceCollectionError,
)
from apps.catalog.services.research.tavily_client import (
    TavilySearchError,
)


class SourceCollectorTests(TestCase):

    def setUp(self):
        self.discovery_run = DiscoveryRun.objects.create(
            name="Galata Kulesi Kaynak Araştırması",
            item_type=DiscoveryRun.ItemType.DESTINATION,
            country="Türkiye",
            city="İstanbul",
        )

    def create_tavily_result(self, **overrides):
        data = {
            "url": "https://example.com/galata",
            "title": "Galata Kulesi",
            "content": "Galata Kulesi İstanbul'un tarihî yapılarından biridir.",
            "score": 0.66366893,
        }

        data.update(overrides)
        return data

    @patch(
        "apps.catalog.services.research.source_collector.TavilySearchClient"
    )
    def test_successful_collection_saves_sources(self, mock_client_class):
        mock_client = mock_client_class.return_value
        mock_client.search.return_value = {
            "results": [
                self.create_tavily_result(),
                self.create_tavily_result(
                    url="https://example.com/galata-history",
                    title="Galata Kulesi Tarihi",
                    score=0.55287164,
                ),
            ]
        }

        result = collect_sources(
            discovery_run=self.discovery_run,
            query="Galata Kulesi İstanbul",
            max_results=5,
        )

        self.assertEqual(result.created_count, 2)
        self.assertEqual(result.skipped_count, 0)
        self.assertEqual(len(result.sources), 2)

        self.assertEqual(
            DiscoverySourceResult.objects.filter(
                discovery_run=self.discovery_run
            ).count(),
            2,
        )

        source = result.sources[0]

        self.assertEqual(source.provider, "tavily")
        self.assertEqual(source.source_title, "Galata Kulesi")
        self.assertEqual(source.provider_score, Decimal("0.66367"))
        self.assertEqual(source.status, "pending")

        mock_client.search.assert_called_once_with(
            query="Galata Kulesi İstanbul",
            max_results=5,
            search_depth="basic",
        )

    @patch(
        "apps.catalog.services.research.source_collector.TavilySearchClient"
    )
    def test_result_without_url_is_skipped(self, mock_client_class):
        mock_client = mock_client_class.return_value
        mock_client.search.return_value = {
            "results": [
                self.create_tavily_result(),
                self.create_tavily_result(url=None),
            ]
        }

        result = collect_sources(
            self.discovery_run,
            "Galata Kulesi",
        )

        self.assertEqual(result.created_count, 1)
        self.assertEqual(result.skipped_count, 1)
        self.assertEqual(DiscoverySourceResult.objects.count(), 1)

    @patch(
        "apps.catalog.services.research.source_collector.TavilySearchClient"
    )
    def test_empty_results_are_handled(self, mock_client_class):
        mock_client = mock_client_class.return_value
        mock_client.search.return_value = {"results": []}

        result = collect_sources(
            self.discovery_run,
            "Bulunamayan bir destinasyon",
        )

        self.assertEqual(result.created_count, 0)
        self.assertEqual(result.skipped_count, 0)
        self.assertEqual(result.sources, [])
        self.assertEqual(DiscoverySourceResult.objects.count(), 0)

    @patch(
        "apps.catalog.services.research.source_collector.TavilySearchClient"
    )
    def test_tavily_error_is_wrapped(self, mock_client_class):
        mock_client = mock_client_class.return_value
        mock_client.search.side_effect = TavilySearchError(
            "Test bağlantı hatası"
        )

        with self.assertRaises(SourceCollectionError):
            collect_sources(
                self.discovery_run,
                "Galata Kulesi",
            )

        self.assertEqual(DiscoverySourceResult.objects.count(), 0)

    @patch(
        "apps.catalog.services.research.source_collector.TavilySearchClient"
    )
    def test_invalid_url_rolls_back_all_saved_sources(
        self,
        mock_client_class,
    ):
        mock_client = mock_client_class.return_value
        mock_client.search.return_value = {
            "results": [
                self.create_tavily_result(),
                self.create_tavily_result(
                    url="gecersiz-url",
                    title="Geçersiz kaynak",
                ),
            ]
        }

        with self.assertRaises(SourceCollectionError):
            collect_sources(
                self.discovery_run,
                "Galata Kulesi",
            )

        self.assertEqual(DiscoverySourceResult.objects.count(), 0)


class ProviderScoreNormalizationTests(TestCase):

    def test_valid_score_is_normalized(self):
        result = normalize_provider_score(0.66366893)

        self.assertEqual(result, Decimal("0.66367"))

    def test_invalid_score_returns_none(self):
        invalid_scores = [
            "not-a-number",
            -0.5,
            1.5,
            float("inf"),
            None,
        ]

        for score in invalid_scores:
            with self.subTest(score=score):
                self.assertIsNone(
                    normalize_provider_score(score)
                )
