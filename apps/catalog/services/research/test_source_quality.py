"""Tests for conservative research source eligibility."""

from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from apps.catalog.models import DiscoveryRun, DiscoverySourceResult
from apps.catalog.services.research.candidate_generator import _prepare_source_data
from apps.catalog.services.research.source_evaluator import (
    CANDIDATE_SOURCE_RELIABILITY_THRESHOLD,
    classify_source,
    evaluate_source,
    is_candidate_source_eligible,
)
from apps.catalog.services.research.research_pipeline import run_research_pipeline


class ResearchSourceQualityTests(TestCase):
    def setUp(self):
        self.run = DiscoveryRun.objects.create(
            name="Source quality tests",
            item_type=DiscoveryRun.ItemType.DESTINATION,
            country="Türkiye",
            city="İstanbul",
        )

    def make_source(self, url, reliability=None, status=None):
        return DiscoverySourceResult.objects.create(
            discovery_run=self.run,
            provider="test",
            search_query="Galata Tower",
            source_url=url,
            source_title="Galata Tower",
            content="Galata Tower is a landmark in Istanbul.",
            reliability_score=reliability,
            status=status or DiscoverySourceResult.Status.PROCESSED,
            collected_at=timezone.now(),
        )

    def test_government_domain_is_classified(self):
        self.assertEqual(
            classify_source("https://ktb.gov.tr/example"),
            DiscoverySourceResult.SourceType.GOVERNMENT,
        )

    def test_subdomain_of_known_news_domain_is_classified(self):
        self.assertEqual(
            classify_source("https://www.bbc.com/travel/example"),
            DiscoverySourceResult.SourceType.NEWS,
        )

    def test_lookalike_domain_is_not_misclassified(self):
        self.assertEqual(
            classify_source("https://notbbc.com/example"),
            DiscoverySourceResult.SourceType.OTHER,
        )

    def test_other_source_is_not_candidate_eligible(self):
        source = self.make_source("https://independent-blog.example/page", "0.500")
        self.assertFalse(is_candidate_source_eligible(source))

    def test_source_at_threshold_is_candidate_eligible(self):
        source = self.make_source(
            "https://trusted.example/page",
            str(CANDIDATE_SOURCE_RELIABILITY_THRESHOLD),
        )
        self.assertTrue(is_candidate_source_eligible(source))

    def test_source_below_threshold_is_not_candidate_eligible(self):
        source = self.make_source("https://trusted.example/page", "0.649")
        self.assertFalse(is_candidate_source_eligible(source))

    def test_missing_or_invalid_reliability_is_not_eligible(self):
        missing = self.make_source("https://missing.example/page")
        invalid = self.make_source("https://invalid.example/page", "0.700")
        invalid.reliability_score = "not-a-score"
        self.assertFalse(is_candidate_source_eligible(missing))
        self.assertFalse(is_candidate_source_eligible(invalid))

    def test_non_processed_source_is_not_eligible_even_with_high_score(self):
        source = self.make_source(
            "https://trusted.example/page",
            "0.950",
            DiscoverySourceResult.Status.PENDING,
        )
        self.assertFalse(is_candidate_source_eligible(source))

    def test_empty_content_is_not_eligible(self):
        source = self.make_source("https://trusted.example/page", "0.950")
        source.content = "  "
        self.assertFalse(is_candidate_source_eligible(source))

    def test_evaluation_records_candidate_eligibility_separately(self):
        source = self.make_source("https://travel-blog.example/galata")
        evaluated = evaluate_source(
            source,
            subject_name="Galata Tower",
            save=False,
        )
        self.assertEqual(evaluated.reliability_score, Decimal("0.500"))
        self.assertEqual(evaluated.status, DiscoverySourceResult.Status.PROCESSED)
        self.assertFalse(
            evaluated.evaluation_details["reliability"]["candidate_eligible"]
        )
        self.assertEqual(
            evaluated.evaluation_details["reliability"]["candidate_eligibility_threshold"],
            "0.650",
        )

    def test_candidate_generator_receives_only_eligible_sources(self):
        weak = self.make_source("https://blog.example/galata", "0.500")
        strong = self.make_source("https://institution.example/galata", "0.950")
        data, source_map = _prepare_source_data([weak, strong])
        self.assertEqual([item["url"] for item in data], [strong.source_url])
        self.assertEqual(set(source_map), {strong.source_url})

    @patch("apps.catalog.services.research.research_pipeline.TavilySearchClient")
    @patch("apps.catalog.services.research.research_pipeline.collect_sources")
    def test_candidate_generation_source_pool_includes_prior_run_sources(
        self,
        mock_collect,
        mock_tavily_client,
    ):
        prior_source = self.make_source(
            "https://ktb.gov.tr/galata-kulesi",
            "0.950",
        )
        mock_collect.return_value = SimpleNamespace(
            sources=[],
            created_count=0,
            skipped_count=0,
        )
        mock_tavily_client.return_value.extract.return_value = {
            "results": [],
            "failed_results": [{
                "url": prior_source.source_url,
                "error": "Extract unavailable in test",
            }],
        }

        result = run_research_pipeline(
            discovery_run=self.run,
            query="Galata Kulesi İstanbul",
            subject_name="Galata Kulesi",
            max_content_length=5000,
        )

        self.assertEqual(
            [source.pk for source in result.sources],
            [prior_source.pk],
        )
        self.assertEqual(result.collected_count, 0)
        self.assertEqual(result.reused_source_count, 1)
        self.assertEqual(result.evaluated_count, 1)
        self.assertEqual(result.processed_count, 1)
        self.assertEqual(result.extract_eligible_count, 1)
        self.assertEqual(mock_collect.call_count, 3)
        mock_tavily_client.return_value.extract.assert_called_once()

    @patch("apps.catalog.services.research.research_pipeline.TavilySearchClient")
    @patch("apps.catalog.services.research.research_pipeline.collect_sources")
    def test_extract_is_skipped_for_low_reliability_source(
        self,
        mock_collect,
        mock_tavily_client,
    ):
        source = self.make_source(
            "https://travel-blog.example/galata",
            "0.500",
        )
        mock_collect.return_value = SimpleNamespace(
            sources=[source],
            created_count=1,
            skipped_count=0,
        )

        result = run_research_pipeline(
            discovery_run=self.run,
            query="Galata Tower",
            subject_name="Galata Tower",
            max_content_length=5000,
        )

        self.assertEqual(result.processed_count, 1)
        self.assertEqual(result.extract_eligible_count, 0)
        self.assertEqual(result.extract_attempted_count, 0)
        mock_tavily_client.assert_not_called()
