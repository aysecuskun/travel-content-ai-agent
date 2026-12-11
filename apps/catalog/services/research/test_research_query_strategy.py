"""Tests for diversified destination research query generation."""

from django.test import SimpleTestCase

from .research_query_strategy import build_research_queries


class ResearchQueryStrategyTests(SimpleTestCase):
    def test_builds_broad_official_and_academic_queries(self):
        queries = build_research_queries(
            subject_name="Galata Kulesi",
            city="İstanbul",
            country="Türkiye",
        )

        self.assertEqual(len(queries), 3)
        self.assertIn("Galata Kulesi", queries[0])
        self.assertIn("site:gov.tr", queries[1])
        self.assertIn("site:muze.gov.tr", queries[1])
        self.assertIn("site:edu.tr", queries[2])
        self.assertIn("site:ac.tr", queries[2])
        self.assertTrue(all("İstanbul Türkiye" in query for query in queries))

    def test_includes_alternative_names_without_duplicates(self):
        queries = build_research_queries(
            subject_name="Galata Kulesi",
            alternative_names=["Galata Tower", "Galata Kulesi"],
        )

        self.assertIn('"Galata Tower"', queries[0])
        self.assertEqual(queries[0].count('"Galata Kulesi"'), 1)

    def test_rejects_empty_subject(self):
        with self.assertRaises(ValueError):
            build_research_queries(" ")
