
from django.test import TestCase
from django.utils import timezone

from apps.catalog.models import (
    DiscoveryRun,
    ImageCandidate,
    ImageSearchRun,
)


class ImageCandidateExportEligibilityTests(TestCase):

    def setUp(self):
        discovery_run = DiscoveryRun.objects.create(
            name="Galata Kulesi görsel pilotu",
        )

        search_run = ImageSearchRun.objects.create(
            discovery_run=discovery_run,
            provider=ImageSearchRun.Provider.WIKIMEDIA,
            search_query="Galata Tower",
        )

        self.candidate = ImageCandidate.objects.create(
            search_run=search_run,
            provider_image_id="galata-export-001",
            image_url="https://upload.wikimedia.org/example.jpg",
            source_page_url="https://commons.wikimedia.org/wiki/File:Example.jpg",
            title="Galata Tower",
            license_name="CC BY-SA 4.0",
            license_code="CC BY-SA 4.0",
            license_url="https://creativecommons.org/licenses/by-sa/4.0/",
            commercial_use_allowed=True,
            modification_allowed=True,
            attribution_required=True,
            attribution_text="Example Photographer / Wikimedia",
            copyright_status=ImageCandidate.CopyrightStatus.APPROVED,
            rights_checked_at=timezone.now(),
            copyright_reviewed_at=timezone.now(),
            selected_for_use=True,
        )

    def test_fully_reviewed_candidate_is_eligible(self):
        self.assertTrue(self.candidate.is_eligible_for_export)

    def test_unselected_candidate_is_not_eligible(self):
        self.candidate.selected_for_use = False

        self.assertFalse(self.candidate.is_eligible_for_export)

    def test_unapproved_candidate_is_not_eligible(self):
        self.candidate.copyright_status = (
            ImageCandidate.CopyrightStatus.PENDING
        )

        self.assertFalse(self.candidate.is_eligible_for_export)

    def test_commercial_permission_must_be_true(self):
        self.candidate.commercial_use_allowed = None

        self.assertFalse(self.candidate.is_eligible_for_export)

        self.candidate.commercial_use_allowed = False

        self.assertFalse(self.candidate.is_eligible_for_export)

    def test_source_page_is_required(self):
        self.candidate.source_page_url = ""

        self.assertFalse(self.candidate.is_eligible_for_export)

    def test_license_name_and_evidence_are_required(self):
        self.candidate.license_name = ""
        self.candidate.license_url = ""
        self.candidate.permission_evidence_url = ""

        self.assertFalse(self.candidate.is_eligible_for_export)

    def test_rights_check_date_is_required(self):
        self.candidate.rights_checked_at = None

        self.assertFalse(self.candidate.is_eligible_for_export)

    def test_copyright_review_date_is_required(self):
        self.candidate.copyright_reviewed_at = None

        self.assertFalse(self.candidate.is_eligible_for_export)

    def test_attribution_text_is_required_when_attribution_is_required(self):
        self.candidate.attribution_text = ""

        self.assertFalse(self.candidate.is_eligible_for_export)

    def test_attribution_text_is_optional_when_not_required(self):
        self.candidate.attribution_required = False
        self.candidate.attribution_text = ""

        self.assertTrue(self.candidate.is_eligible_for_export)

    def test_permission_evidence_can_replace_license_details(self):
        self.candidate.license_name = ""
        self.candidate.license_url = ""
        self.candidate.permission_evidence_url = (
            "https://example.com/permission-document"
        )

        self.assertTrue(self.candidate.is_eligible_for_export)
