
from unittest import TestCase
from unittest.mock import Mock

import requests

from apps.catalog.services.images.wikimedia_client import (
    WikimediaClientError,
    WikimediaCommonsClient,
)


def make_page(
    pageid=123,
    title="File:Galata Tower.jpg",
    source_page_url="https://commons.wikimedia.org/wiki/File:Galata_Tower.jpg",
    extmetadata=None,
):
    if extmetadata is None:
        extmetadata = {
            "Artist": {
                "value": '<a href="/wiki/User:Example">Example Photographer</a>'
            },
            "Credit": {"value": "Example Photographer / Wikimedia"},
            "Attribution": {
                "value": "Example Photographer, Wikimedia Commons"
            },
            "LicenseShortName": {"value": "CC BY-SA 4.0"},
            "UsageTerms": {
                "value": "Creative Commons Attribution-Share Alike 4.0"
            },
            "LicenseUrl": {
                "value": "https://creativecommons.org/licenses/by-sa/4.0/"
            },
            "AttributionRequired": {"value": "true"},
        }

    return {
        "pageid": pageid,
        "title": title,
        "imageinfo": [
            {
                "url": "https://upload.wikimedia.org/example.jpg",
                "thumburl": "https://upload.wikimedia.org/thumb/example.jpg",
                "descriptionurl": source_page_url,
                "width": 1600,
                "height": 1200,
                "mime": "image/jpeg",
                "extmetadata": extmetadata,
            }
        ],
    }


class WikimediaCommonsClientTests(TestCase):

    def setUp(self):
        self.session = Mock()
        self.client = WikimediaCommonsClient(
            session=self.session,
            user_agent=(
                "TravelContentAIAgent/1.0 "
                "(automated tests; contact: test@example.com)"
            ),
        )

    def set_json_response(self, payload):
        response = Mock()
        response.json.return_value = payload
        response.raise_for_status.return_value = None
        self.session.get.return_value = response

    def test_search_returns_normalized_candidate(self):
        self.set_json_response({"query": {"pages": [make_page()]}})

        results = self.client.search_images("Galata Tower", limit=7)

        self.assertEqual(len(results), 1)

        candidate = results[0]

        self.assertEqual(candidate.provider_image_id, "123")
        self.assertEqual(
            candidate.photographer_name,
            "Example Photographer",
        )
        self.assertEqual(
            candidate.attribution_text,
            "Example Photographer, Wikimedia Commons",
        )
        self.assertEqual(candidate.license_code, "CC BY-SA 4.0")
        self.assertTrue(candidate.attribution_required)
        self.assertEqual(candidate.width, 1600)
        self.assertEqual(candidate.height, 1200)
        self.assertEqual(candidate.file_format, "jpeg")

        params = self.session.get.call_args.kwargs["params"]
        self.assertEqual(params["gsrlimit"], 7)
        self.assertEqual(params["gsrnamespace"], 6)

    def test_candidate_is_not_automatically_approved(self):
        self.set_json_response({"query": {"pages": [make_page()]}})

        candidate = self.client.search_images("Galata Tower")[0]
        defaults = candidate.to_model_defaults()

        self.assertIsNone(defaults["commercial_use_allowed"])
        self.assertIsNone(defaults["modification_allowed"])
        self.assertEqual(defaults["copyright_status"], "unverified")
        self.assertFalse(defaults["selected_for_use"])
        self.assertEqual(defaults["rights_holder"], "")

    def test_rights_evidence_is_preserved(self):
        page = make_page()
        self.set_json_response({"query": {"pages": [page]}})

        candidate = self.client.search_images("Galata Tower")[0]

        self.assertEqual(
            candidate.rights_evidence["provider"],
            "wikimedia",
        )
        self.assertIn("metadata_snapshot", candidate.rights_evidence)
        self.assertTrue(candidate.rights_evidence["retrieved_at"])

        snapshot = candidate.rights_evidence["metadata_snapshot"]
        self.assertEqual(snapshot, page["imageinfo"][0]["extmetadata"])

    def test_credit_is_not_used_as_attribution_text(self):
        extmetadata = {
            "Artist": {"value": "Example Photographer"},
            "Credit": {"value": "Own work"},
            "LicenseShortName": {"value": "CC BY-SA 4.0"},
        }
        self.set_json_response({
            "query": {
                "pages": [make_page(extmetadata=extmetadata)]
            }
        })

        candidate = self.client.search_images("Galata Tower")[0]

        self.assertEqual(candidate.photographer_name, "Example Photographer")
        self.assertEqual(candidate.attribution_text, "")
        self.assertEqual(
            candidate.rights_evidence["credit_reported_by_provider"],
            "Own work",
        )

    def test_attribution_is_read_from_its_own_metadata_field(self):
        extmetadata = {
            "Artist": {"value": "Example Photographer"},
            "Credit": {"value": "Own work"},
            "Attribution": {
                "value": "Example Photographer / Wikimedia Commons"
            },
        }
        self.set_json_response({
            "query": {
                "pages": [make_page(extmetadata=extmetadata)]
            }
        })

        candidate = self.client.search_images("Galata Tower")[0]

        self.assertEqual(
            candidate.attribution_text,
            "Example Photographer / Wikimedia Commons",
        )
        self.assertEqual(
            candidate.rights_evidence["attribution_reported_by_provider"],
            "Example Photographer / Wikimedia Commons",
        )

    def test_missing_attribution_is_not_invented(self):
        extmetadata = {
            "Artist": {"value": "Example Photographer"},
            "Credit": {"value": "Own work"},
        }
        self.set_json_response({
            "query": {
                "pages": [make_page(extmetadata=extmetadata)]
            }
        })

        candidate = self.client.search_images("Galata Tower")[0]

        self.assertEqual(candidate.photographer_name, "Example Photographer")
        self.assertEqual(candidate.attribution_text, "")

    def test_html_cleaning_ignores_script_and_style_content(self):
        raw_html = (
            "<div>Galata Tower</div>"
            "<script>alert('unwanted')</script>"
            "<style>.box { display: none; }</style>"
            "<p>Historical building</p>"
        )

        cleaned = WikimediaCommonsClient._clean_text(raw_html)

        self.assertIn("Galata Tower", cleaned)
        self.assertIn("Historical building", cleaned)
        self.assertNotIn("script", cleaned)
        self.assertNotIn("alert", cleaned)
        self.assertNotIn("display", cleaned)
        self.assertNotIn("<div>", cleaned)

    def test_page_without_imageinfo_is_skipped(self):
        self.set_json_response({
            "query": {
                "pages": [
                    {"pageid": 1, "title": "File:No info.jpg"},
                    make_page(pageid=2),
                ]
            }
        })

        results = self.client.search_images("Galata Tower")

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].provider_image_id, "2")

    def test_page_without_source_url_is_skipped(self):
        self.set_json_response({
            "query": {
                "pages": [make_page(source_page_url="")]
            }
        })

        self.assertEqual(self.client.search_images("Galata Tower"), [])

    def test_missing_license_metadata_is_not_invented(self):
        self.set_json_response({
            "query": {
                "pages": [make_page(extmetadata={})]
            }
        })

        candidate = self.client.search_images("Galata Tower")[0]

        self.assertEqual(candidate.license_code, "")
        self.assertEqual(candidate.license_name, "")
        self.assertEqual(candidate.license_url, "")
        self.assertIsNone(candidate.attribution_required)
        self.assertIsNone(
            candidate.to_model_defaults()["commercial_use_allowed"]
        )

    def test_empty_query_is_rejected(self):
        with self.assertRaises(ValueError):
            self.client.search_images("   ")

        self.session.get.assert_not_called()

    def test_invalid_limit_is_rejected(self):
        for invalid_limit in (0, 51, 1.5, True):
            with self.subTest(limit=invalid_limit):
                with self.assertRaises(ValueError):
                    self.client.search_images(
                        "Galata Tower",
                        limit=invalid_limit,
                    )

        self.session.get.assert_not_called()

    def test_api_error_is_wrapped(self):
        self.set_json_response({
            "error": {
                "code": "badvalue",
                "info": "Invalid search parameter",
            }
        })

        with self.assertRaisesRegex(WikimediaClientError, "badvalue"):
            self.client.search_images("Galata Tower")

    def test_http_error_is_wrapped(self):
        response = Mock()
        response.raise_for_status.side_effect = requests.HTTPError("503")
        self.session.get.return_value = response

        with self.assertRaises(WikimediaClientError):
            self.client.search_images("Galata Tower")

    def test_invalid_json_is_wrapped(self):
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.side_effect = ValueError("Invalid JSON")
        self.session.get.return_value = response

        with self.assertRaises(WikimediaClientError):
            self.client.search_images("Galata Tower")

    def test_non_dictionary_response_is_rejected(self):
        self.set_json_response(["unexpected"])

        with self.assertRaises(WikimediaClientError):
            self.client.search_images("Galata Tower")

    def test_non_positive_timeout_is_rejected(self):
        with self.assertRaises(ValueError):
            WikimediaCommonsClient(
                timeout=0,
                user_agent="TravelContentAIAgent/1.0 (automated tests)",
            )
