
from django.utils import timezone
import os
from decimal import Decimal
from types import SimpleNamespace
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
    TavilyConfigurationError,
    TavilySearchClient,
    TavilySearchError,
)
from apps.catalog.services.research.research_pipeline import (
    run_research_pipeline,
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
    def test_duplicate_urls_in_one_response_are_saved_once(
        self,
        mock_client_class,
    ):
        mock_client = mock_client_class.return_value
        mock_client.search.return_value = {
            "results": [
                self.create_tavily_result(),
                self.create_tavily_result(
                    title="Aynı URL için ikinci sonuç",
                    content="İkinci sonuç içeriği.",
                ),
            ]
        }

        result = collect_sources(
            self.discovery_run,
            "Galata Kulesi",
        )

        self.assertEqual(result.created_count, 1)
        self.assertEqual(result.skipped_count, 1)
        self.assertEqual(len(result.sources), 1)
        self.assertEqual(
            DiscoverySourceResult.objects.filter(
                discovery_run=self.discovery_run,
            ).count(),
            1,
        )

    @patch(
        "apps.catalog.services.research.source_collector.TavilySearchClient"
    )
    def test_retry_reuses_existing_source_for_same_run_and_url(
        self,
        mock_client_class,
    ):
        mock_client = mock_client_class.return_value
        mock_client.search.side_effect = [
            {
                "results": [self.create_tavily_result()]
            },
            {
                "results": [
                    self.create_tavily_result(
                        content="",
                        raw_content="",
                    )
                ]
            },
        ]

        first_result = collect_sources(
            self.discovery_run,
            "Galata Kulesi",
        )
        second_result = collect_sources(
            self.discovery_run,
            "Galata Kulesi",
        )

        self.assertEqual(first_result.created_count, 1)
        self.assertEqual(second_result.created_count, 0)
        self.assertEqual(second_result.skipped_count, 1)
        self.assertEqual(len(second_result.sources), 1)
        self.assertEqual(
            second_result.sources[0].pk,
            first_result.sources[0].pk,
        )
        self.assertEqual(
            DiscoverySourceResult.objects.filter(
                discovery_run=self.discovery_run,
            ).count(),
            1,
        )

    @patch(
        "apps.catalog.services.research.source_collector.TavilySearchClient"
    )
    def test_same_url_is_allowed_in_a_different_discovery_run(
        self,
        mock_client_class,
    ):
        another_run = DiscoveryRun.objects.create(
            name="İkinci Galata Araştırması",
            item_type=DiscoveryRun.ItemType.DESTINATION,
            country="Türkiye",
            city="İstanbul",
        )
        mock_client = mock_client_class.return_value
        mock_client.search.return_value = {
            "results": [self.create_tavily_result()]
        }

        first_result = collect_sources(
            self.discovery_run,
            "Galata Kulesi",
        )
        second_result = collect_sources(
            another_run,
            "Galata Kulesi",
        )

        self.assertEqual(first_result.created_count, 1)
        self.assertEqual(second_result.created_count, 1)
        self.assertNotEqual(
            first_result.sources[0].pk,
            second_result.sources[0].pk,
        )
        self.assertEqual(
            DiscoverySourceResult.objects.filter(
                source_url="https://example.com/galata",
            ).count(),
            2,
        )

    @patch(
        "apps.catalog.services.research.source_collector.TavilySearchClient"
    )
    def test_raw_content_is_preferred_over_content(
        self,
        mock_client_class,
    ):
        raw_content = (
            "Galata Kulesi'nin tarihçesi hakkında daha kapsamlı "
            "ve ayrıntılı kaynak metni."
        )

        mock_client = mock_client_class.return_value
        mock_client.search.return_value = {
            "results": [
                self.create_tavily_result(
                    content="Kısa arama sonucu özeti.",
                    raw_content=raw_content,
                )
            ]
        }

        result = collect_sources(
            self.discovery_run,
            "Galata Kulesi",
        )

        self.assertEqual(result.created_count, 1)

        source = result.sources[0]

        self.assertEqual(source.content, raw_content)
        self.assertEqual(
            source.raw_data["raw_content"],
            raw_content,
        )

    @patch(
        "apps.catalog.services.research.source_collector.TavilySearchClient"
    )
    def test_content_is_used_when_raw_content_is_empty(
        self,
        mock_client_class,
    ):
        fallback_content = (
            "Galata Kulesi İstanbul'un tarihî yapılarından biridir."
        )

        mock_client = mock_client_class.return_value
        mock_client.search.return_value = {
            "results": [
                self.create_tavily_result(
                    content=fallback_content,
                    raw_content="",
                )
            ]
        }

        result = collect_sources(
            self.discovery_run,
            "Galata Kulesi",
        )

        self.assertEqual(result.created_count, 1)
        self.assertEqual(result.skipped_count, 0)
        self.assertEqual(result.sources[0].content, fallback_content)

    @patch(
        "apps.catalog.services.research.source_collector.TavilySearchClient"
    )
    def test_result_without_any_content_is_skipped(
        self,
        mock_client_class,
    ):
        mock_client = mock_client_class.return_value
        mock_client.search.return_value = {
            "results": [
                self.create_tavily_result(
                    content="",
                    raw_content="",
                )
            ]
        }

        result = collect_sources(
            self.discovery_run,
            "Galata Kulesi",
        )

        self.assertEqual(result.created_count, 0)
        self.assertEqual(result.skipped_count, 1)
        self.assertEqual(result.sources, [])
        self.assertEqual(DiscoverySourceResult.objects.count(), 0)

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


class TavilyExtractClientTests(TestCase):

    def setUp(self):
        self.environment_patcher = patch.dict(
            os.environ,
            {"TAVILY_API_KEY": "test-api-key"},
        )
        self.environment_patcher.start()
        self.addCleanup(self.environment_patcher.stop)

        self.client_patcher = patch(
            "apps.catalog.services.research.tavily_client.TavilyClient"
        )
        self.mock_tavily_class = self.client_patcher.start()
        self.addCleanup(self.client_patcher.stop)

        self.client = TavilySearchClient()
        self.mock_tavily = self.mock_tavily_class.return_value

    def test_extract_accepts_single_url(self):
        expected_response = {
            "results": [
                {
                    "url": "https://example.com/galata",
                    "raw_content": "Galata Kulesi hakkında tam metin.",
                }
            ],
            "failed_results": [],
        }

        self.mock_tavily.extract.return_value = expected_response

        result = self.client.extract(
            "https://example.com/galata"
        )

        self.assertEqual(result, expected_response)

        self.mock_tavily.extract.assert_called_once_with(
            urls=["https://example.com/galata"],
            extract_depth="basic",
            format="markdown",
            timeout=30,
            query=None,
        )

    def test_extract_accepts_multiple_urls_and_custom_options(self):
        urls = [
            "https://example.com/galata",
            "https://example.com/history",
        ]

        self.mock_tavily.extract.return_value = {
            "results": [],
            "failed_results": [],
        }

        result = self.client.extract(
            urls=urls,
            extract_depth="advanced",
            output_format="text",
            timeout=45,
            query="Galata Kulesi tarihçesi",
        )

        self.assertEqual(result["results"], [])

        self.mock_tavily.extract.assert_called_once_with(
            urls=urls,
            extract_depth="advanced",
            format="text",
            timeout=45,
            query="Galata Kulesi tarihçesi",
        )

    def test_extract_normalizes_and_strips_urls(self):
        self.mock_tavily.extract.return_value = {
            "results": [],
            "failed_results": [],
        }

        self.client.extract("  https://example.com/galata  ")

        self.mock_tavily.extract.assert_called_once_with(
            urls=["https://example.com/galata"],
            extract_depth="basic",
            format="markdown",
            timeout=30,
            query=None,
        )

    def test_extract_rejects_invalid_parameters(self):
        invalid_cases = [
            {"urls": []},
            {"urls": ""},
            {"urls": [""]},
            {"urls": ["https://example.com/galata"] * 21},
            {
                "urls": ["https://example.com/galata"],
                "extract_depth": "invalid",
            },
            {
                "urls": ["https://example.com/galata"],
                "output_format": "html",
            },
            {
                "urls": ["https://example.com/galata"],
                "timeout": 0,
            },
            {
                "urls": ["https://example.com/galata"],
                "query": "   ",
            },
        ]

        for kwargs in invalid_cases:
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    self.client.extract(**kwargs)

        self.mock_tavily.extract.assert_not_called()

    def test_extract_rejects_non_dictionary_response(self):
        self.mock_tavily.extract.return_value = "invalid response"

        with self.assertRaises(TavilySearchError):
            self.client.extract("https://example.com/galata")

    def test_extract_wraps_provider_errors(self):
        self.mock_tavily.extract.side_effect = Exception(
            "Test provider error"
        )

        with self.assertRaises(TavilySearchError):
            self.client.extract("https://example.com/galata")

    def test_missing_api_key_raises_configuration_error(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(TavilyConfigurationError):
                TavilySearchClient()


class ResearchPipelineTests(TestCase):

    def setUp(self):
        self.discovery_run = DiscoveryRun.objects.create(
            name="Galata Kulesi Pipeline Testi",
            item_type=DiscoveryRun.ItemType.DESTINATION,
            country="Türkiye",
            city="İstanbul",
        )

    def create_source(self, **overrides):
        data = {
            "discovery_run": self.discovery_run,
            "provider": "tavily",
            "search_query": "Galata Kulesi",
            "source_url": "https://galatakulesi.gov.tr",
            "source_title": "Galata Kulesi",
            "content": (
                "Galata Kulesi İstanbul'un önemli tarihî yapılarından biridir."
            ),
            "provider_score": Decimal("0.75000"),
            "raw_data": {},
            "collected_at": timezone.now(),
        }

        data.update(overrides)

        return DiscoverySourceResult.objects.create(**data)

    def create_collection(self, sources):
        return SimpleNamespace(
            sources=sources,
            created_count=len(sources),
            skipped_count=0,
        )

    @patch(
        "apps.catalog.services.research.research_pipeline.TavilySearchClient"
    )
    @patch(
        "apps.catalog.services.research.research_pipeline.collect_sources"
    )
    def test_successful_pipeline_extracts_eligible_sources_in_one_request(
        self,
        mock_collect_sources,
        mock_client_class,
    ):
        first_source = self.create_source()
        second_source = self.create_source(
            source_url="https://kultur.gov.tr/galata-history",
            source_title="Galata Kulesi Tarihi",
            content="Galata Kulesi'nin tarihçesi.",
        )

        mock_collect_sources.side_effect = [
            self.create_collection([
                first_source,
                second_source,
            ]),
            SimpleNamespace(
                sources=[first_source, second_source],
                created_count=0,
                skipped_count=2,
            ),
            SimpleNamespace(
                sources=[first_source, second_source],
                created_count=0,
                skipped_count=2,
            ),
        ]

        mock_client = mock_client_class.return_value
        mock_client.extract.return_value = {
            "results": [
                {
                    "url": first_source.source_url,
                    "raw_content": "Galata Kulesi tam sayfa içeriği.",
                },
                {
                    "url": second_source.source_url,
                    "raw_content": "Galata Kulesi tarihçesinin tam metni.",
                },
            ],
            "failed_results": [],
        }

        result = run_research_pipeline(
            discovery_run=self.discovery_run,
            query="Galata Kulesi İstanbul",
            subject_name="Galata Kulesi",
        )

        self.assertEqual(result.collected_count, 2)
        self.assertEqual(result.evaluated_count, 2)
        self.assertEqual(result.processed_count, 2)
        self.assertEqual(result.extract_eligible_count, 2)
        self.assertEqual(result.extract_attempted_count, 2)
        self.assertEqual(result.extracted_count, 2)
        self.assertEqual(result.extract_failed_count, 0)

        mock_client.extract.assert_called_once_with(
            urls=[
                first_source.source_url,
                second_source.source_url,
            ],
            extract_depth="basic",
            output_format="markdown",
            timeout=30,
        )

        first_source.refresh_from_db()
        second_source.refresh_from_db()

        self.assertEqual(
            first_source.content,
            "Galata Kulesi tam sayfa içeriği.",
        )
        self.assertEqual(
            second_source.content,
            "Galata Kulesi tarihçesinin tam metni.",
        )

        self.assertEqual(
            first_source.raw_data["extract"]["status"],
            "success",
        )

    @patch(
        "apps.catalog.services.research.research_pipeline.TavilySearchClient"
    )
    @patch(
        "apps.catalog.services.research.research_pipeline.collect_sources"
    )
    def test_long_content_is_not_sent_to_extract(
        self,
        mock_collect_sources,
        mock_client_class,
    ):
        long_content = (
            "Galata Kulesi hakkında bilgi. " * 200
        )

        source = self.create_source(content=long_content)

        mock_collect_sources.return_value = self.create_collection([
            source,
        ])

        result = run_research_pipeline(
            discovery_run=self.discovery_run,
            query="Galata Kulesi",
            subject_name="Galata Kulesi",
        )

        self.assertEqual(result.processed_count, 1)
        self.assertEqual(result.extract_eligible_count, 0)
        self.assertEqual(result.extract_skipped_count, 1)
        self.assertEqual(result.extract_attempted_count, 0)

        mock_client_class.assert_not_called()

        source.refresh_from_db()
        self.assertEqual(source.content, long_content)

    @patch(
        "apps.catalog.services.research.research_pipeline.TavilySearchClient"
    )
    @patch(
        "apps.catalog.services.research.research_pipeline.collect_sources"
    )
    def test_pending_and_rejected_sources_are_not_extracted(
        self,
        mock_collect_sources,
        mock_client_class,
    ):
        pending_source = self.create_source(
            source_url="https://example.com/galata-partial",
            source_title="İstanbul tarihi",
            content="İstanbul tarihi hakkında genel bilgiler.",
        )

        rejected_source = self.create_source(
            source_url="https://example.com/unrelated",
            source_title="Başka bir konu",
            content="Bu içerik araştırma konusuyla ilişkili değildir.",
        )

        mock_collect_sources.return_value = self.create_collection([
            pending_source,
            rejected_source,
        ])

        result = run_research_pipeline(
            discovery_run=self.discovery_run,
            query="Galata Kulesi",
            subject_name="Galata Kulesi",
        )

        self.assertEqual(result.evaluated_count, 2)
        self.assertEqual(result.extract_eligible_count, 0)
        self.assertEqual(result.extract_attempted_count, 0)

        mock_client_class.assert_not_called()

    @patch(
        "apps.catalog.services.research.research_pipeline.TavilySearchClient"
    )
    @patch(
        "apps.catalog.services.research.research_pipeline.collect_sources"
    )
    def test_extract_error_preserves_search_content(
        self,
        mock_collect_sources,
        mock_client_class,
    ):
        search_content = (
            "Galata Kulesi hakkında Search tarafından getirilen içerik."
        )

        source = self.create_source(content=search_content)

        mock_collect_sources.return_value = self.create_collection([
            source,
        ])

        mock_client = mock_client_class.return_value
        mock_client.extract.side_effect = TavilySearchError(
            "Test Extract bağlantı hatası"
        )

        result = run_research_pipeline(
            discovery_run=self.discovery_run,
            query="Galata Kulesi",
            subject_name="Galata Kulesi",
        )

        self.assertEqual(result.extract_attempted_count, 1)
        self.assertEqual(result.extracted_count, 0)
        self.assertEqual(result.extract_failed_count, 1)
        self.assertTrue(result.extract_error)

        source.refresh_from_db()

        self.assertEqual(source.content, search_content)
        self.assertEqual(
            source.raw_data["extract"]["status"],
            "failed",
        )

        self.assertEqual(
            source.status,
            DiscoverySourceResult.Status.PROCESSED,
        )
