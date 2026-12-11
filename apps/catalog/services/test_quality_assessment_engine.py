
"""Tests for the deterministic Quality Assessment Engine."""

from django.test import TestCase
from django.utils import timezone

from apps.catalog.models import (
    ContentDraft,
    DiscoveryRun,
    DiscoverySourceResult,
)
from apps.catalog.services.quality_assessment_engine import (
    INSUFFICIENT_EVIDENCE_PHRASES,
    QualityAssessmentEngineError,
    assess_destination_content,
)


class QualityAssessmentEngineTests(TestCase):
    def setUp(self):
        self.run = DiscoveryRun.objects.create(
            name="Galata Tower Research",
        )

        self.source_one = self._create_source(
            source_url="https://example.com/galata-history",
            source_title="Galata Tower History",
            content=(
                "Galata Tower was built in the fourteenth century. "
                "The tower has served several historical purposes."
            ),
        )

        self.source_two = self._create_source(
            source_url="https://example.org/galata-architecture",
            source_title="Galata Tower Architecture",
            content=(
                "The tower is a prominent example of medieval architecture. "
                "Its upper section offers views across Istanbul."
            ),
        )

        self.valid_references = {
            "story": [
                self._citation(
                    self.source_one,
                    "Galata Tower was built in the fourteenth century.",
                )
            ],
            "why_visit": [
                self._citation(
                    self.source_one,
                    "The tower has served several historical purposes.",
                )
            ],
            "visitor_tips": [
                self._citation(
                    self.source_two,
                    "Its upper section offers views across Istanbul.",
                )
            ],
        }

        self.valid_content = {
            "story": (
                "Galata Tower is one of Istanbul's important historical "
                "landmarks, with a long and distinctive architectural past."
            ),
            "why_visit": (
                "Visitors can explore the tower's historical character and "
                "enjoy its distinctive position in the Istanbul skyline."
            ),
            "visitor_tips": (
                "Visitors should check current opening information before "
                "planning their visit and allow enough time for the experience."
            ),
        }

    def _create_source(self, source_url, source_title, content):
        return DiscoverySourceResult.objects.create(
            discovery_run=self.run,
            search_query="Galata Tower Istanbul",
            source_url=source_url,
            source_title=source_title,
            source_type="official",
            content=content,
            status="processed",
            relevance_score="0.900",
            reliability_score="0.900",
            collected_at=timezone.now(),
        )

    @staticmethod
    def _citation(source, quote):
        return {
            "source_result_id": source.pk,
            "source_title": source.source_title,
            "source_url": source.source_url,
            "source_type": source.source_type,
            "evidence_quote": quote,
        }

    def _create_draft(
        self,
        *,
        content=None,
        references=None,
        status="pending_review",
        discovery_run=None,
    ):
        content = content or self.valid_content
        references = (
            self.valid_references if references is None else references
        )

        return ContentDraft.objects.create(
            discovery_run=discovery_run or self.run,
            version=1,
            story=content["story"],
            legends="",
            why_visit=content["why_visit"],
            visitor_tips=content["visitor_tips"],
            source_references=references,
            status=status,
        )

    def _assess(self, draft, *, discovery_run=None, iteration=0):
        return assess_destination_content(
            discovery_run=discovery_run or self.run,
            content_draft=draft,
            workflow_id="quality-engine-test-workflow",
            iteration=iteration,
        )

    def test_valid_content_returns_pass(self):
        draft = self._create_draft()

        assessment = self._assess(draft)

        self.assertEqual(
            assessment.decision,
            "PASS",
            msg=(
                f"Findings: "
                f"{[(f.finding_code, f.description) for f in assessment.findings]}\n"
                f"Checks: "
                f"{[(c.check_name, c.status, c.reason) for c in assessment.checks]}"
            ),
        )
        self.assertEqual(assessment.risk_level, "LOW")
        self.assertEqual(assessment.findings, [])
        self.assertTrue(assessment.review_required)
        self.assertFalse(assessment.publication_allowed)

    def test_valid_content_has_passing_citation_checks(self):
        draft = self._create_draft()

        assessment = self._assess(draft)

        citation_checks = [
            check
            for check in assessment.checks
            if check.category == "CONTENT"
            and "citation" in check.check_name.lower()
        ]

        self.assertTrue(citation_checks)
        self.assertTrue(
            all(check.status == "PASS" for check in citation_checks)
        )

    def test_invalid_quote_returns_rework(self):
        references = {
            key: list(value)
            for key, value in self.valid_references.items()
        }
        references["story"] = [
            self._citation(
                self.source_one,
                "This statement does not exist in the source.",
            )
        ]

        draft = self._create_draft(references=references)

        assessment = self._assess(draft)

        self.assertEqual(assessment.decision, "REWORK")
        self.assertIn(
            "CONTENT_CITATION_INTEGRITY_STORY",
            [finding.finding_code for finding in assessment.findings],
        )
        self.assertTrue(assessment.feedback)
        self.assertEqual(
            assessment.feedback[0].target_agent,
            "content_agent",
        )

    def test_unknown_source_id_returns_rework(self):
        references = {
            key: list(value)
            for key, value in self.valid_references.items()
        }
        references["story"] = [
            {
                **references["story"][0],
                "source_result_id": 99999999,
            }
        ]

        draft = self._create_draft(references=references)

        assessment = self._assess(draft)

        self.assertEqual(assessment.decision, "REWORK")

    def test_source_from_another_research_run_is_not_accepted(self):
        another_run = DiscoveryRun.objects.create(
            name="Another Research Run",
        )
        external_source = DiscoverySourceResult.objects.create(
            discovery_run=another_run,
            search_query="Galata Tower",
            source_url="https://external.example.com/galata",
            source_title="External Source",
            source_type="official",
            content="This source belongs to another research run.",
            status="processed",
            relevance_score="0.900",
            reliability_score="0.900",
            collected_at=timezone.now(),
        )

        references = {
            key: list(value)
            for key, value in self.valid_references.items()
        }
        references["story"] = [
            self._citation(
                external_source,
                "This source belongs to another research run.",
            )
        ]

        draft = self._create_draft(references=references)

        assessment = self._assess(draft)

        self.assertEqual(assessment.decision, "REWORK")

    def test_short_content_section_returns_rework(self):
        content = dict(self.valid_content)
        content["story"] = "This is too short."

        draft = self._create_draft(content=content)

        assessment = self._assess(draft)

        self.assertEqual(assessment.decision, "REWORK")
        self.assertIn(
            "CONTENT_SECTION_INCOMPLETE_STORY",
            [finding.finding_code for finding in assessment.findings],
        )

    def test_insufficient_evidence_statement_returns_review(self):
        content = dict(self.valid_content)
        phrase = INSUFFICIENT_EVIDENCE_PHRASES[0]
        content["visitor_tips"] = (
            f"This section explains that {phrase}. "
            "Additional details cannot be established from the available sources."
        )

        references = {
            key: list(value)
            for key, value in self.valid_references.items()
        }
        references["visitor_tips"] = []

        draft = self._create_draft(
            content=content,
            references=references,
        )

        assessment = self._assess(draft)

        self.assertEqual(assessment.decision, "REVIEW")
        self.assertIn(
            "CONTENT_EVIDENCE_GAP_VISITOR_TIPS",
            [finding.finding_code for finding in assessment.findings],
        )
        self.assertTrue(assessment.review_required)

    def test_unsupported_section_without_citation_returns_rework(self):
        references = {
            key: list(value)
            for key, value in self.valid_references.items()
        }
        references["visitor_tips"] = []

        draft = self._create_draft(references=references)

        assessment = self._assess(draft)

        self.assertEqual(assessment.decision, "REWORK")
        self.assertIn(
            "CONTENT_UNSUPPORTED_SECTION_VISITOR_TIPS",
            [finding.finding_code for finding in assessment.findings],
        )

    def test_draft_not_pending_review_returns_rework(self):
        draft = self._create_draft(status="draft")

        assessment = self._assess(draft)

        self.assertEqual(assessment.decision, "REWORK")

    def test_no_processed_sources_returns_rework(self):
        DiscoverySourceResult.objects.filter(
            discovery_run=self.run,
        ).delete()

        draft = self._create_draft(references={})

        assessment = self._assess(draft)

        self.assertEqual(assessment.decision, "REWORK")
        self.assertIn(
            "RESEARCH_NO_PROCESSED_SOURCES",
            [finding.finding_code for finding in assessment.findings],
        )

    def test_single_source_does_not_fail_for_source_diversity(self):
        references = {
            "story": [
                self._citation(
                    self.source_one,
                    "Galata Tower was built in the fourteenth century.",
                )
            ],
            "why_visit": [
                self._citation(
                    self.source_one,
                    "The tower has served several historical purposes.",
                )
            ],
            "visitor_tips": [
                self._citation(
                    self.source_one,
                    "The tower has served several historical purposes.",
                )
            ],
        }

        draft = self._create_draft(references=references)

        assessment = self._assess(draft)

        self.assertEqual(
            assessment.decision,
            "PASS",
            msg=(
                f"Findings: "
                f"{[(f.finding_code, f.description) for f in assessment.findings]}"
            ),
        )
        self.assertNotIn(
            "RESEARCH_INSUFFICIENT_SOURCE_DIVERSITY",
            [finding.finding_code for finding in assessment.findings],
        )

        diversity_check = next(
            check
            for check in assessment.checks
            if check.check_name == "research_source_diversity"
        )
        self.assertEqual(diversity_check.status, "NOT_APPLICABLE")
        self.assertFalse(assessment.publication_allowed)

    def test_discovery_run_mismatch_raises_error(self):
        another_run = DiscoveryRun.objects.create(
            name="Different Research Run",
        )
        draft = self._create_draft()

        with self.assertRaises(QualityAssessmentEngineError):
            self._assess(
                draft,
                discovery_run=another_run,
            )

    def test_negative_iteration_raises_error(self):
        draft = self._create_draft()

        with self.assertRaises(QualityAssessmentEngineError):
            self._assess(draft, iteration=-1)

    def test_invalid_source_references_type_raises_error(self):
        draft = self._create_draft(references=[])

        with self.assertRaises(QualityAssessmentEngineError):
            self._assess(draft)
