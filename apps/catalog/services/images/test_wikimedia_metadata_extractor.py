
from django.test import SimpleTestCase

from apps.catalog.services.images.wikimedia_metadata_extractor import (
    EXTRACTOR_NAME,
    EXTRACTOR_VERSION,
    WikimediaMetadataExtractionError,
    extract_wikimedia_metadata,
)


class WikimediaMetadataExtractorTests(SimpleTestCase):

    def setUp(self):
        self.html = """
        <!DOCTYPE html>
        <html>
        <head>
            <title>Example photograph - Wikimedia Commons</title>
            <meta property="og:title"
                  content="Example photograph">
            <meta property="og:description"
                  content="A photograph of a historic building.">
            <link rel="canonical"
                  href="https://commons.wikimedia.org/wiki/File:Example.jpg">
        </head>
        <body>
            <div class="fileinfotpl_desc">
                A photograph of a historic building.
            </div>

            <div class="fileinfotpl_src">
                Own work
            </div>

            <div class="fileinfotpl_date">
                2024-05-12
            </div>

            <div class="fileinfotpl_artist">
                <a href="/wiki/User:ExamplePhotographer">
                    Example Photographer
                </a>
            </div>

            <div class="licensetpl_wrapper licensetpl">
                <span class="licensetpl_short">
                    Creative Commons Attribution 4.0
                </span>

                <span class="licensetpl_long">
                    You are free to share and adapt this work.
                </span>

                <a class="licensetpl_link"
                   href="https://creativecommons.org/licenses/by/4.0/">
                    License
                </a>
            </div>

            <a href="https://upload.wikimedia.org/wikipedia/commons/a/a1/Example.jpg">
                Original file
            </a>
        </body>
        </html>
        """

    def test_extracts_basic_page_metadata(self):
        result = extract_wikimedia_metadata(self.html)

        claims = result["claims"]

        self.assertEqual(
            claims["page_title"],
            "Example photograph",
        )

        self.assertEqual(
            claims["page_description"],
            "A photograph of a historic building.",
        )

        self.assertEqual(
            claims["canonical_url"],
            "https://commons.wikimedia.org/wiki/File:Example.jpg",
        )

    def test_extracts_license_name_and_url(self):
        result = extract_wikimedia_metadata(self.html)

        licenses = result["claims"]["licenses"]

        self.assertEqual(len(licenses), 1)

        self.assertEqual(
            licenses[0]["name"],
            "Creative Commons Attribution 4.0",
        )

        self.assertEqual(
            licenses[0]["url"],
            "https://creativecommons.org/licenses/by/4.0/",
        )

    def test_extracts_license_description(self):
        result = extract_wikimedia_metadata(self.html)

        license_data = result["claims"]["licenses"][0]

        self.assertEqual(
            license_data["description"],
            "You are free to share and adapt this work.",
        )

    def test_extracts_creator_information(self):
        result = extract_wikimedia_metadata(self.html)

        creators = result["claims"]["creators"]

        self.assertEqual(len(creators), 1)

        self.assertEqual(
            creators[0]["name_or_credit"],
            "Example Photographer",
        )

        self.assertEqual(
            creators[0]["links"][0]["url"],
            "https://commons.wikimedia.org/wiki/User:ExamplePhotographer",
        )

    def test_extracts_file_information(self):
        result = extract_wikimedia_metadata(self.html)

        information = result["claims"]["file_information"]

        self.assertEqual(
            information["description"],
            "A photograph of a historic building.",
        )

        self.assertEqual(
            information["source"],
            "Own work",
        )

        self.assertEqual(
            information["creation_date"],
            "2024-05-12",
        )

    def test_extracts_original_media_url(self):
        result = extract_wikimedia_metadata(self.html)

        self.assertEqual(
            result["claims"]["media_url"],
            "https://upload.wikimedia.org/wikipedia/commons/a/a1/Example.jpg",
        )

    def test_relative_commons_urls_are_normalized(self):
        html = """
        <html>
        <head>
            <link rel="canonical" href="/wiki/File:Example.jpg">
        </head>
        <body>
            <div class="fileinfotpl_artist">
                <a href="/wiki/User:Photographer">Photographer</a>
            </div>
        </body>
        </html>
        """

        result = extract_wikimedia_metadata(html)

        self.assertEqual(
            result["claims"]["canonical_url"],
            "https://commons.wikimedia.org/wiki/File:Example.jpg",
        )

        self.assertEqual(
            result["claims"]["creators"][0]["links"][0]["url"],
            "https://commons.wikimedia.org/wiki/User:Photographer",
        )

    def test_untrusted_urls_are_not_returned(self):
        html = """
        <html>
        <head>
            <link rel="canonical"
                  href="https://evil.example/file">
        </head>
        <body>
            <div class="fileinfotpl_artist">
                <a href="https://evil.example/user">
                    Photographer
                </a>
            </div>
            <a href="https://evil.example/image.jpg">
                Original file
            </a>
        </body>
        </html>
        """

        result = extract_wikimedia_metadata(html)

        claims = result["claims"]

        self.assertEqual(claims["canonical_url"], "")
        self.assertEqual(claims["media_url"], "")
        self.assertEqual(claims["creators"], [])

        returned_urls = [
            item["url"]
            for item in claims["links"]
        ]

        self.assertNotIn(
            "https://evil.example/image.jpg",
            returned_urls,
        )

    def test_missing_license_is_reported_as_incomplete(self):
        html = """
        <html>
        <head>
            <link rel="canonical"
                  href="https://commons.wikimedia.org/wiki/File:Example.jpg">
        </head>
        <body>
            <div class="fileinfotpl_artist">
                Photographer
            </div>
        </body>
        </html>
        """

        result = extract_wikimedia_metadata(html)

        self.assertEqual(
            result["extraction_status"],
            "incomplete",
        )

        self.assertIn(
            "license",
            result["claims"]["missing_fields"],
        )

        self.assertEqual(
            result["claims"]["licenses"],
            [],
        )

    def test_empty_html_raises_error(self):
        with self.assertRaises(WikimediaMetadataExtractionError):
            extract_wikimedia_metadata("")

    def test_invalid_input_type_raises_error(self):
        with self.assertRaises(WikimediaMetadataExtractionError):
            extract_wikimedia_metadata(123)

    def test_unsupported_bytes_encoding_raises_error(self):
        with self.assertRaises(WikimediaMetadataExtractionError):
            extract_wikimedia_metadata(b"\xff\xfe")

    def test_oversized_html_raises_error(self):
        html = " " * 1_000_001

        with self.assertRaises(WikimediaMetadataExtractionError):
            extract_wikimedia_metadata(html)

    def test_supports_collector_snapshot_dictionary(self):
        snapshot = {
            "content": self.html,
        }

        result = extract_wikimedia_metadata(snapshot)

        self.assertEqual(
            result["claims"]["licenses"][0]["name"],
            "Creative Commons Attribution 4.0",
        )

    def test_returns_extractor_version(self):
        result = extract_wikimedia_metadata(self.html)

        self.assertEqual(
            result["extractor"],
            EXTRACTOR_NAME,
        )

        self.assertEqual(
            result["extractor_version"],
            EXTRACTOR_VERSION,
        )

    def test_extraction_does_not_claim_legal_approval(self):
        result = extract_wikimedia_metadata(self.html)

        claims = result["claims"]

        self.assertFalse(claims["legal_ownership_verified"])
        self.assertFalse(claims["license_validity_verified"])
        self.assertFalse(claims["publication_approved"])

    def test_complete_fixture_has_complete_extraction_status(self):
        result = extract_wikimedia_metadata(self.html)

        self.assertEqual(
            result["extraction_status"],
            "complete",
        )

        self.assertEqual(
            result["claims"]["missing_fields"],
            [],
        )

    # Regression tests for real Wikimedia metadata issues.

    def test_commons_redlink_preserves_creator_name_without_profile_url(self):
        html = """
        <html>
        <body>
            <div class="fileinfotpl_artist">
                <a href="/w/index.php?title=User:Berk.izer&action=edit&redlink=1">
                    User:Berk.izer
                </a>
            </div>
        </body>
        </html>
        """

        result = extract_wikimedia_metadata(html)

        creators = result["claims"]["creators"]

        self.assertEqual(len(creators), 1)
        self.assertEqual(
            creators[0]["name_or_credit"],
            "User:Berk.izer",
        )
        self.assertEqual(creators[0]["links"], [])

        self.assertEqual(
            result["claims"]["file_information"]["creator"],
            "User:Berk.izer",
        )

    def test_commons_edit_url_preserves_creator_name_without_profile_url(self):
        html = """
        <html>
        <body>
            <div class="fileinfotpl_artist">
                <a href="/w/index.php?title=User:Photographer&action=edit">
                    Photographer
                </a>
            </div>
        </body>
        </html>
        """

        result = extract_wikimedia_metadata(html)

        creators = result["claims"]["creators"]

        self.assertEqual(len(creators), 1)
        self.assertEqual(
            creators[0]["name_or_credit"],
            "Photographer",
        )
        self.assertEqual(creators[0]["links"], [])

    def test_extracts_creator_from_commons_table_id(self):
        html = """
        <html>
        <body>
            <table>
                <tr>
                    <td id="fileinfotpl_aut">Author</td>
                    <td>Vadim Zhivotovsky</td>
                </tr>
            </table>
        </body>
        </html>
        """

        result = extract_wikimedia_metadata(html)

        self.assertEqual(
            result["claims"]["file_information"]["creator"],
            "Vadim Zhivotovsky",
        )

        self.assertEqual(
            result["claims"]["creators"],
            [{
                "name_or_credit": "Vadim Zhivotovsky",
                "links": [],
            }],
        )

    def test_machine_readable_creation_date_is_preferred(self):
        html = """
        <html>
        <body>
            <div class="fileinfotpl_date">
                <time datetime="2008-09-16">
                    16 September 2008
                </time>
            </div>
        </body>
        </html>
        """

        result = extract_wikimedia_metadata(html)

        self.assertEqual(
            result["claims"]["file_information"]["creation_date"],
            "2008-09-16",
        )

    def test_implausible_creation_date_is_not_returned(self):
        html = """
        <html>
        <body>
            <div class="fileinfotpl_date">0528</div>
        </body>
        </html>
        """

        result = extract_wikimedia_metadata(html)

        self.assertNotIn(
            "creation_date",
            result["claims"]["file_information"],
        )

        self.assertIn(
            "creation_date",
            result["claims"]["missing_fields"],
        )

    def _build_sdc_html(self, statements):
        import json

        payload = {
            "entities": {
                "M123": {
                    "claims": {
                        "P2093": statements,
                    },
                },
            },
        }

        return f"""
        <html>
        <head>
            <script type="application/json" id="wikibase-data">
                {json.dumps(payload)}
            </script>
        </head>
        <body></body>
        </html>
        """

    def _creator_statement(self, name, profile_url=None):
        statement = {
            "mainsnak": {
                "snaktype": "value",
                "property": "P2093",
                "datavalue": {
                    "value": name,
                    "type": "string",
                },
            },
        }

        if profile_url:
            statement["qualifiers"] = {
                "P2699": [
                    {
                        "datavalue": {
                            "value": profile_url,
                            "type": "string",
                        },
                    },
                ],
            }

        return statement

    def test_extracts_creator_from_sdc_p2093(self):
        html = self._build_sdc_html([
            self._creator_statement("Vadim Zhivotovsky"),
        ])

        result = extract_wikimedia_metadata(html)

        self.assertEqual(
            result["claims"]["creators"],
            [{
                "name_or_credit": "Vadim Zhivotovsky",
                "links": [],
            }],
        )

    def test_sdc_creator_is_merged_with_html_creator(self):
        html = self._build_sdc_html([
            self._creator_statement("Example Photographer"),
        ]).replace(
            "<body>",
            """
            <body>
            <div class="fileinfotpl_artist">
                Example Photographer
            </div>
            """,
        )

        result = extract_wikimedia_metadata(html)

        creators = result["claims"]["creators"]

        matching = [
            creator
            for creator in creators
            if creator["name_or_credit"] == "Example Photographer"
        ]

        self.assertEqual(len(matching), 1)

    def test_untrusted_sdc_profile_url_is_not_returned(self):
        html = self._build_sdc_html([
            self._creator_statement(
                "Vadim Zhivotovsky",
                "https://evil.example/profile",
            ),
        ])

        result = extract_wikimedia_metadata(html)

        creator = result["claims"]["creators"][0]

        self.assertEqual(
            creator["name_or_credit"],
            "Vadim Zhivotovsky",
        )

        self.assertEqual(creator["links"], [])

    def test_trusted_sdc_profile_url_is_returned(self):
        html = self._build_sdc_html([
            self._creator_statement(
                "Example Photographer",
                "https://commons.wikimedia.org/wiki/User:Example",
            ),
        ])

        result = extract_wikimedia_metadata(html)

        creator = result["claims"]["creators"][0]

        self.assertEqual(
            creator["links"],
            [{
                "label": "Example Photographer",
                "url": "https://commons.wikimedia.org/wiki/User:Example",
            }],
        )

    def test_multiple_sdc_creators_are_extracted(self):
        html = self._build_sdc_html([
            self._creator_statement("Creator One"),
            self._creator_statement("Creator Two"),
        ])

        result = extract_wikimedia_metadata(html)

        names = [
            creator["name_or_credit"]
            for creator in result["claims"]["creators"]
        ]

        self.assertEqual(
            names,
            ["Creator One", "Creator Two"],
        )

    def test_sdc_does_not_claim_legal_ownership(self):
        html = self._build_sdc_html([
            self._creator_statement("Vadim Zhivotovsky"),
        ])

        result = extract_wikimedia_metadata(html)

        claims = result["claims"]

        self.assertFalse(claims["legal_ownership_verified"])
        self.assertFalse(claims["license_validity_verified"])
        self.assertFalse(claims["publication_approved"])

    def test_malformed_sdc_json_does_not_break_extraction(self):
        html = """
        <html>
        <body>
            <script type="application/json">
                {"entities": {"M123": {"claims":
            </script>
            <div class="fileinfotpl_artist">
                Existing HTML Creator
            </div>
        </body>
        </html>
        """

        result = extract_wikimedia_metadata(html)

        self.assertEqual(
            result["claims"]["creators"][0]["name_or_credit"],
            "Existing HTML Creator",
        )

    # Regression tests for current Wikimedia Commons RLCONF / wbEntity SDC.

    def _build_rlconf_sdc_html(self, creator_name, profile_url=None):
        import json

        qualifiers = {
            "P3831": [
                {
                    "datavalue": {
                        "value": {
                            "id": "Q33231",
                        },
                        "type": "wikibase-entityid",
                    },
                },
            ],
            "P2093": [
                {
                    "datavalue": {
                        "value": creator_name,
                        "type": "string",
                    },
                },
            ],
        }

        if profile_url:
            qualifiers["P2699"] = [
                {
                    "datavalue": {
                        "value": profile_url,
                        "type": "string",
                    },
                },
            ]

        payload = {
            "wbEntity": {
                "type": "mediainfo",
                "id": "M50994082",
                "statements": {
                    "P170": [
                        {
                            "mainsnak": {
                                "snaktype": "somevalue",
                                "property": "P170",
                            },
                            "qualifiers": qualifiers,
                            "qualifiers-order": [
                                "P3831",
                                "P2093",
                                "P2699",
                            ],
                        },
                    ],
                },
            },
        }

        return f"""
        <html>
        <head>
            <script>
                (function() {{ }})();
                RLCONF={json.dumps(payload)};
            </script>
        </head>
        <body></body>
        </html>
        """

    def test_extracts_creator_from_real_wikimedia_rlconf_structure(self):
        html = self._build_rlconf_sdc_html(
            "Vadim Zhivotovsky",
        )

        result = extract_wikimedia_metadata(html)

        self.assertEqual(
            result["claims"]["creators"],
            [{
                "name_or_credit": "Vadim Zhivotovsky",
                "links": [],
            }],
        )

    def test_rlconf_creator_profile_url_must_pass_allowlist(self):
        html = self._build_rlconf_sdc_html(
            "Vadim Zhivotovsky",
            "https://web.archive.org/web/20161012121010/"
            "http://www.panoramio.com/user/45852",
        )

        result = extract_wikimedia_metadata(html)

        self.assertEqual(
            result["claims"]["creators"],
            [{
                "name_or_credit": "Vadim Zhivotovsky",
                "links": [],
            }],
        )

    def test_rlconf_trusted_creator_profile_url_is_returned(self):
        html = self._build_rlconf_sdc_html(
            "Example Photographer",
            "https://commons.wikimedia.org/wiki/User:Example",
        )

        result = extract_wikimedia_metadata(html)

        self.assertEqual(
            result["claims"]["creators"],
            [{
                "name_or_credit": "Example Photographer",
                "links": [{
                    "label": "Example Photographer",
                    "url": (
                        "https://commons.wikimedia.org/wiki/User:Example"
                    ),
                }],
            }],
        )

    def test_rlconf_creator_is_merged_with_html_creator(self):
        html = self._build_rlconf_sdc_html(
            "Example Photographer",
        ).replace(
            "<body>",
            """
            <body>
            <div class="fileinfotpl_artist">
                Example Photographer
            </div>
            """,
        )

        result = extract_wikimedia_metadata(html)

        matching = [
            creator
            for creator in result["claims"]["creators"]
            if creator["name_or_credit"] == "Example Photographer"
        ]

        self.assertEqual(len(matching), 1)

    def test_malformed_rlconf_does_not_break_extraction(self):
        html = """
        <html>
        <body>
            <script>
                RLCONF={"wbEntity": {
            </script>
            <div class="fileinfotpl_artist">
                Existing HTML Creator
            </div>
        </body>
        </html>
        """

        result = extract_wikimedia_metadata(html)

        self.assertEqual(
            result["claims"]["creators"][0]["name_or_credit"],
            "Existing HTML Creator",
        )
