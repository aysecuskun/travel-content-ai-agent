
from unittest.mock import Mock

from django.test import TestCase

from apps.catalog.models import (
    DiscoveryRun,
    ImageCandidate,
    ImageRightsEvidence,
    ImageSearchRun,
)

from apps.catalog.services.images.rights_evidence_collector import (
    collect_wikimedia_rights_evidence,
)


class FakeResponse:
    def __init__(self, url, body):
        self.status_code = 200
        self.url = url
        self.encoding = "utf-8"
        self.headers = {
            "Content-Type": "text/html; charset=utf-8",
            "Content-Length": str(len(body)),
        }
        self.body = body

    def iter_content(self, chunk_size=65536):
        yield self.body

    def close(self):
        pass


class WikimediaRightsEvidenceEnrichmentTests(TestCase):

    def setUp(self):
        discovery_run = DiscoveryRun.objects.create(
            name="Rights evidence enrichment test",
        )

        search_run = ImageSearchRun.objects.create(
            discovery_run=discovery_run,
            provider=ImageSearchRun.Provider.WIKIMEDIA,
            search_query="Galata Tower",
            requested_count=1,
        )

        self.candidate = ImageCandidate.objects.create(
            search_run=search_run,
            provider_image_id="rights-enrichment-001",
            image_url=(
                "https://upload.wikimedia.org/"
                "wikipedia/commons/example.jpg"
            ),
            source_page_url=(
                "https://commons.wikimedia.org/wiki/"
                "File:Galata_Tower.jpg"
            ),
            title="File:Galata Tower.jpg",
            photographer_name="Test Photographer",
            license_code="CC BY-SA 4.0",
            license_name="Creative Commons Attribution-ShareAlike 4.0",
            license_url=(
                "https://creativecommons.org/licenses/by-sa/4.0/"
            ),
            attribution_required=True,
            attribution_text="Test Photographer",
            raw_provider_data={"test": True},
            rights_evidence={"provider": "wikimedia"},
        )

    def _response(self, url):
        return FakeResponse(
            url,
            (
                "<html><head><title>Evidence page</title></head>"
                "<body>Archived test evidence page</body></html>"
            ).encode("utf-8"),
        )

    def _extractor_result(self):
        return {
            "extractor": "wikimedia_metadata_extractor",
            "extractor_version": "1.1.0",
            "extraction_status": "complete",
            "claims": {
                "claims_are_source_observations": True,
                "licenses": [
                    {
                        "name": "CC BY-SA 4.0",
                        "url": (
                            "https://creativecommons.org/"
                            "licenses/by-sa/4.0/"
                        ),
                    }
                ],
                "creators": [
                    {
                        "name_or_credit": "Test Photographer",
                        "links": [
                            {
                                "label": "Test Photographer",
                                "url": (
                                    "https://commons.wikimedia.org/"
                                    "wiki/User:Test_Photographer"
                                ),
                            }
                        ],
                    }
                ],
                "legal_ownership_verified": False,
                "license_validity_verified": False,
                "publication_approved": False,
            },
        }

    def test_license_and_author_pages_are_archived_separately(self):
        from unittest.mock import patch

        source_url = self.candidate.source_page_url
        license_url = (
            "https://creativecommons.org/licenses/by-sa/4.0/"
        )
        profile_url = (
            "https://commons.wikimedia.org/wiki/User:Test_Photographer"
        )

        session = Mock()
        session.get.side_effect = [
            self._response(source_url),
            self._response(license_url),
            self._response(profile_url),
        ]

        with patch(
            "apps.catalog.services.images.rights_evidence_collector."
            "extract_wikimedia_metadata",
            return_value=self._extractor_result(),
        ):
            result = collect_wikimedia_rights_evidence(
                self.candidate,
                session=session,
            )

        license_evidence = ImageRightsEvidence.objects.get(
            pk=result["license_terms_evidence_ids"][0]
        )
        profile_evidence = ImageRightsEvidence.objects.get(
            pk=result["author_profile_evidence_ids"][0]
        )

        self.assertEqual(
            license_evidence.evidence_type,
            ImageRightsEvidence.EvidenceType.LICENSE_TERMS,
        )
        self.assertEqual(
            license_evidence.collection_status,
            ImageRightsEvidence.CollectionStatus.COLLECTED,
        )
        self.assertEqual(
            license_evidence.source_url,
            license_url,
        )
        self.assertTrue(license_evidence.content_sha256)
        self.assertTrue(license_evidence.evidence_sha256)
        self.assertFalse(
            license_evidence.claims["license_validity_verified"]
        )

        self.assertEqual(
            profile_evidence.evidence_type,
            ImageRightsEvidence.EvidenceType.AUTHOR_PROFILE,
        )
        self.assertEqual(
            profile_evidence.collection_status,
            ImageRightsEvidence.CollectionStatus.COLLECTED,
        )
        self.assertEqual(
            profile_evidence.source_url,
            profile_url,
        )
        self.assertTrue(profile_evidence.content_sha256)
        self.assertTrue(profile_evidence.evidence_sha256)
        self.assertFalse(
            profile_evidence.claims["authority_verified"]
        )
        self.assertFalse(
            profile_evidence.claims["ownership_verified"]
        )

    def test_explicit_permission_is_not_invented(self):
        source_url = self.candidate.source_page_url

        session = Mock()
        session.get.return_value = self._response(source_url)

        result = collect_wikimedia_rights_evidence(
            self.candidate,
            session=session,
        )

        permission_evidence = ImageRightsEvidence.objects.get(
            pk=result["explicit_permission_evidence_id"]
        )

        self.assertEqual(
            permission_evidence.evidence_type,
            ImageRightsEvidence.EvidenceType.EXPLICIT_PERMISSION,
        )
        self.assertEqual(
            permission_evidence.collection_status,
            ImageRightsEvidence.CollectionStatus.UNAVAILABLE,
        )
        self.assertFalse(
            permission_evidence.claims["legal_permission_verified"]
        )
        self.assertFalse(
            permission_evidence.claims["availability_confirmed"]
        )


def test_untrusted_profile_url_is_not_requested(self):
    from unittest.mock import patch

    source_url = self.candidate.source_page_url

    session = Mock()
    session.get.side_effect = [
        self._response(source_url),
    ]

    extraction = self._extractor_result()

    # Bu testte yalnızca güvenilmeyen profil URL'sini kontrol ediyoruz.
    # Ek bir lisans sayfası isteği oluşturulmasını önlüyoruz.
    extraction["claims"]["licenses"] = []
    extraction["claims"]["creators"][0]["links"] = [
        {
            "label": "External profile",
            "url": "https://example.com/profile",
        }
    ]

    with patch(
        "apps.catalog.services.images.rights_evidence_collector."
        "extract_wikimedia_metadata",
        return_value=extraction,
    ):
        result = collect_wikimedia_rights_evidence(
            self.candidate,
            session=session,
        )

    profile_evidence = ImageRightsEvidence.objects.get(
        pk=result["author_profile_evidence_ids"][0]
    )

    self.assertEqual(
        profile_evidence.collection_status,
        ImageRightsEvidence.CollectionStatus.FAILED,
    )

    # Only the original Commons file page was requested.
    self.assertEqual(session.get.call_count, 1)

    def test_missing_license_and_creator_links_are_unavailable(self):
        source_url = self.candidate.source_page_url

        session = Mock()
        session.get.return_value = self._response(source_url)

        result = collect_wikimedia_rights_evidence(
            self.candidate,
            session=session,
        )

        license_evidence = ImageRightsEvidence.objects.get(
            pk=result["license_terms_evidence_ids"][0]
        )
        profile_evidence = ImageRightsEvidence.objects.get(
            pk=result["author_profile_evidence_ids"][0]
        )

        self.assertEqual(
            license_evidence.collection_status,
            ImageRightsEvidence.CollectionStatus.UNAVAILABLE,
        )
        self.assertEqual(
            profile_evidence.collection_status,
            ImageRightsEvidence.CollectionStatus.UNAVAILABLE,
        )
