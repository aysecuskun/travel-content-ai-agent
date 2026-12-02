
from unittest.mock import Mock, patch

import requests

from django.test import TestCase

from apps.catalog.models import (
    DiscoveryRun,
    ImageCandidate,
    ImageRightsEvidence,
    ImageSearchRun,
)

from apps.catalog.services.images.rights_evidence_collector import (
    MAX_SOURCE_PAGE_BYTES,
    RightsEvidenceCollectionError,
    _validate_commons_source_url,
    collect_wikimedia_rights_evidence,
)


class WikimediaRightsEvidenceCollectorTests(TestCase):
    """Tests for Wikimedia rights evidence collection."""

    def setUp(self):
        self.discovery_run = DiscoveryRun.objects.create(
            name="Galata Kulesi telif kanıtı testi",
        )

        self.search_run = ImageSearchRun.objects.create(
            discovery_run=self.discovery_run,
            provider=ImageSearchRun.Provider.WIKIMEDIA,
            search_query="Galata Tower",
            requested_count=10,
        )

        self.candidate = ImageCandidate.objects.create(
            search_run=self.search_run,
            provider_image_id="12345",
            image_url=(
                "https://upload.wikimedia.org/"
                "wikipedia/commons/example.jpg"
            ),
            thumbnail_url="",
            source_page_url=(
                "https://commons.wikimedia.org/wiki/"
                "File:Galata_Tower.jpg"
            ),
            title="File:Galata Tower.jpg",
            photographer_name="Test Photographer",
            rights_holder="",
            license_code="CC BY-SA 4.0",
            license_name="Creative Commons Attribution-ShareAlike 4.0",
            license_url="https://creativecommons.org/licenses/by-sa/4.0/",
            attribution_required=True,
            attribution_text="Test Photographer",
            width=1200,
            height=800,
            file_format="jpeg",
            raw_provider_data={"test": True},
            rights_evidence={
                "provider": "wikimedia",
                "license_code_reported_by_provider": "CC BY-SA 4.0",
            },
        )

    def _mock_response(
        self,
        *,
        status_code=200,
        content=b"<html><body>Wikimedia file page</body></html>",
        content_type="text/html; charset=utf-8",
        url=None,
        headers=None,
    ):
        response = Mock()
        response.status_code = status_code
        response.url = url or self.candidate.source_page_url
        response.encoding = "utf-8"
        response.headers = {
            "Content-Type": content_type,
            **(headers or {}),
        }
        response.iter_content.return_value = [content]
        response.close = Mock()
        return response

    def test_provider_metadata_is_recorded(self):
        response = self._mock_response()

        session = Mock()
        session.get.return_value = response

        result = collect_wikimedia_rights_evidence(
            self.candidate,
            session=session,
        )

        provider_evidence = ImageRightsEvidence.objects.get(
            pk=result["provider_evidence_id"]
        )

        self.assertEqual(
            provider_evidence.evidence_type,
            ImageRightsEvidence.EvidenceType.PROVIDER_METADATA,
        )
        self.assertEqual(
            provider_evidence.collection_status,
            "collected",
        )
        self.assertFalse(
            provider_evidence.claims["ownership_verified"]
        )
        self.assertFalse(
            provider_evidence.claims["legal_permission_verified"]
        )
        self.assertTrue(provider_evidence.evidence_sha256)

    def test_source_page_content_is_recorded(self):
        page_content = (
            b"<html><body>Creative Commons license information</body></html>"
        )

        response = self._mock_response(content=page_content)

        session = Mock()
        session.get.return_value = response

        result = collect_wikimedia_rights_evidence(
            self.candidate,
            session=session,
        )

        source_evidence = ImageRightsEvidence.objects.get(
            pk=result["source_page_evidence_id"]
        )

        self.assertEqual(
            source_evidence.evidence_type,
            ImageRightsEvidence.EvidenceType.SOURCE_PAGE,
        )
        self.assertEqual(
            source_evidence.collection_status,
            "collected",
        )
        self.assertEqual(source_evidence.http_status, 200)
        self.assertIn(
            "Creative Commons",
            source_evidence.content_snapshot["body"],
        )
        self.assertTrue(source_evidence.content_sha256)
        self.assertTrue(source_evidence.evidence_sha256)

    @patch(
        "apps.catalog.services.images.rights_evidence_collector."
        "extract_wikimedia_metadata"
    )
    def test_extracted_metadata_is_preserved_in_source_evidence(
        self,
        mock_extract,
    ):
        expected_observations = {
            "claims_are_source_observations": True,
            "licenses": [
                {
                    "name": "CC BY-SA 4.0",
                    "url": (
                        "https://creativecommons.org/licenses/"
                        "by-sa/4.0/"
                    ),
                }
            ],
            "creators": [
                {
                    "name": "Test Photographer",
                }
            ],
            "legal_ownership_verified": False,
            "license_validity_verified": False,
            "publication_approved": False,
        }

        mock_extract.return_value = {
            "extractor": "wikimedia_metadata_extractor",
            "extractor_version": "1.0.1",
            "extraction_status": "complete",
            "claims": expected_observations,
        }

        response = self._mock_response(
            content=b"<html><body>Commons file page</body></html>",
        )

        session = Mock()
        session.get.return_value = response

        result = collect_wikimedia_rights_evidence(
            self.candidate,
            session=session,
        )

        source_evidence = ImageRightsEvidence.objects.get(
            pk=result["source_page_evidence_id"]
        )

        self.assertEqual(
            source_evidence.collection_status,
            "collected",
        )

        self.assertEqual(
            source_evidence.claims["source_observations"],
            expected_observations,
        )

        self.assertEqual(
            source_evidence.claims["metadata_extraction_status"],
            "complete",
        )

        self.assertEqual(
            source_evidence.claims["metadata_extractor"],
            "wikimedia_metadata_extractor",
        )

        self.assertEqual(
            source_evidence.claims["metadata_extractor_version"],
            "1.0.1",
        )

        self.assertFalse(
            source_evidence.claims["ownership_verified"]
        )

        self.assertFalse(
            source_evidence.claims["legal_permission_verified"]
        )

        mock_extract.assert_called_once()

    def test_missing_license_does_not_confirm_license_absence(self):
        page_content = (
            b"<html><body>"
            b"<h1>File:Galata Tower.jpg</h1>"
            b"<p>Photograph of Galata Tower.</p>"
            b"</body></html>"
        )

        response = self._mock_response(content=page_content)

        session = Mock()
        session.get.return_value = response

        result = collect_wikimedia_rights_evidence(
            self.candidate,
            session=session,
        )

        source_evidence = ImageRightsEvidence.objects.get(
            pk=result["source_page_evidence_id"]
        )

        self.assertEqual(
            source_evidence.collection_status,
            "collected",
        )

        self.assertEqual(
            source_evidence.claims["metadata_extraction_status"],
            "incomplete",
        )

        observations = source_evidence.claims["source_observations"]

        self.assertEqual(
            observations.get("licenses", []),
            [],
        )

        self.assertNotIn("license_absent", observations)
        self.assertNotIn("absence_confirmed", observations)

        self.assertNotIn(
            "license_absent",
            source_evidence.claims,
        )

        self.assertNotIn(
            "absence_confirmed",
            source_evidence.claims,
        )

        self.assertFalse(
            source_evidence.claims["ownership_verified"]
        )

        self.assertFalse(
            source_evidence.claims["legal_permission_verified"]
        )

    def test_redirect_is_not_followed(self):
        response = self._mock_response(
            status_code=302,
            headers={
                "Location": "https://example.com/malicious",
            },
        )

        session = Mock()
        session.get.return_value = response

        result = collect_wikimedia_rights_evidence(
            self.candidate,
            session=session,
        )

        source_evidence = ImageRightsEvidence.objects.get(
            pk=result["source_page_evidence_id"]
        )

        self.assertEqual(
            source_evidence.collection_status,
            "failed",
        )
        self.assertEqual(source_evidence.http_status, 302)
        session.get.assert_called_once()

        self.assertFalse(
            session.get.call_args.kwargs["allow_redirects"]
        )

    def test_http_error_creates_failed_evidence(self):
        response = self._mock_response(status_code=503)

        session = Mock()
        session.get.return_value = response

        result = collect_wikimedia_rights_evidence(
            self.candidate,
            session=session,
        )

        source_evidence = ImageRightsEvidence.objects.get(
            pk=result["source_page_evidence_id"]
        )

        self.assertEqual(
            source_evidence.collection_status,
            "failed",
        )
        self.assertEqual(source_evidence.http_status, 503)

    def test_non_html_response_creates_failed_evidence(self):
        response = self._mock_response(
            content_type="application/json",
        )

        session = Mock()
        session.get.return_value = response

        result = collect_wikimedia_rights_evidence(
            self.candidate,
            session=session,
        )

        source_evidence = ImageRightsEvidence.objects.get(
            pk=result["source_page_evidence_id"]
        )

        self.assertEqual(
            source_evidence.collection_status,
            "failed",
        )
        self.assertEqual(source_evidence.http_status, 200)

    def test_invalid_source_url_is_not_requested(self):
        self.candidate.source_page_url = (
            "https://example.com/wiki/File:test.jpg"
        )
        self.candidate.save(
            update_fields=["source_page_url"]
        )

        session = Mock()

        result = collect_wikimedia_rights_evidence(
            self.candidate,
            session=session,
        )

        source_evidence = ImageRightsEvidence.objects.get(
            pk=result["source_page_evidence_id"]
        )

        self.assertEqual(
            source_evidence.collection_status,
            "failed",
        )
        session.get.assert_not_called()

    def test_source_page_size_limit_is_enforced(self):
        oversized_content = b"x" * (
            MAX_SOURCE_PAGE_BYTES + 1
        )

        response = self._mock_response(
            content=oversized_content,
        )

        session = Mock()
        session.get.return_value = response

        result = collect_wikimedia_rights_evidence(
            self.candidate,
            session=session,
        )

        source_evidence = ImageRightsEvidence.objects.get(
            pk=result["source_page_evidence_id"]
        )

        self.assertEqual(
            source_evidence.collection_status,
            "failed",
        )

    def test_network_error_creates_failed_evidence(self):
        session = Mock()
        session.get.side_effect = requests.ConnectionError(
            "Connection failed"
        )

        result = collect_wikimedia_rights_evidence(
            self.candidate,
            session=session,
        )

        source_evidence = ImageRightsEvidence.objects.get(
            pk=result["source_page_evidence_id"]
        )

        self.assertEqual(
            source_evidence.collection_status,
            "failed",
        )

        self.assertFalse(
            source_evidence.claims["collection_succeeded"]
        )

        self.assertEqual(
            ImageRightsEvidence.objects.filter(
                image_candidate=self.candidate,
                evidence_type=(
                    ImageRightsEvidence.EvidenceType.PROVIDER_METADATA
                ),
            ).count(),
            1,
        )

    def test_source_url_validator_rejects_untrusted_hosts(self):
        invalid_urls = [
            "http://commons.wikimedia.org/wiki/File:test.jpg",
            "https://example.com/wiki/File:test.jpg",
            "https://commons.wikimedia.org.evil.com/wiki/File:test.jpg",
            "https://user@commons.wikimedia.org/wiki/File:test.jpg",
            "https://commons.wikimedia.org:8443/wiki/File:test.jpg",
            "https://commons.wikimedia.org/wiki/Special:Redirect/file/test.jpg",
        ]

        for url in invalid_urls:
            with self.subTest(url=url):
                with self.assertRaises(
                    RightsEvidenceCollectionError
                ):
                    _validate_commons_source_url(url)

    def test_unsaved_candidate_is_rejected(self):
        candidate = ImageCandidate(
            search_run=self.search_run,
            provider_image_id="unsaved",
            image_url="https://upload.wikimedia.org/test.jpg",
            source_page_url=self.candidate.source_page_url,
        )

        with self.assertRaises(ValueError):
            collect_wikimedia_rights_evidence(candidate)

    def test_missing_candidate_is_rejected(self):
        with self.assertRaises(TypeError):
            collect_wikimedia_rights_evidence(None)

    def test_collected_evidence_does_not_approve_candidate(self):
        response = self._mock_response()

        session = Mock()
        session.get.return_value = response

        collect_wikimedia_rights_evidence(
            self.candidate,
            session=session,
        )

        self.candidate.refresh_from_db()

        self.assertFalse(self.candidate.selected_for_use)
        self.assertEqual(
            self.candidate.copyright_status,
            ImageCandidate.CopyrightStatus.UNVERIFIED,
        )
        self.assertIsNone(self.candidate.commercial_use_allowed)
        self.assertIsNone(self.candidate.modification_allowed)
