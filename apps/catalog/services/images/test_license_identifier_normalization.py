from django.test import SimpleTestCase

from apps.catalog.services.images.rights_verification_service import (
    _normalize_license_identifier,
)


class LicenseIdentifierNormalizationTests(SimpleTestCase):

    def test_cc_by_sa_name_variants_normalize_identically(self):
        values = [
            "CC BY-SA 4.0",
            "CC BY-SA 4.0 International",
            "Creative Commons Attribution-ShareAlike 4.0 International",
            "Attribution-ShareAlike 4.0",
        ]

        normalized = {
            _normalize_license_identifier(value)
            for value in values
        }

        self.assertEqual(normalized, {"cc-by-sa-4.0"})

    def test_cc_by_sa_url_matches_name(self):
        values = [
            "CC BY-SA 4.0",
            "https://creativecommons.org/licenses/by-sa/4.0/",
            "https://creativecommons.org/licenses/by-sa/4.0/legalcode",
        ]

        normalized = {
            _normalize_license_identifier(value)
            for value in values
        }

        self.assertEqual(normalized, {"cc-by-sa-4.0"})

    def test_cc_by_name_and_url_match(self):
        self.assertEqual(
            _normalize_license_identifier("CC BY 4.0"),
            _normalize_license_identifier(
                "https://creativecommons.org/licenses/by/4.0/"
            ),
        )

    def test_cc_by_nc_sa_name_and_url_match(self):
        self.assertEqual(
            _normalize_license_identifier(
                "Creative Commons Attribution-NonCommercial-ShareAlike "
                "4.0 International"
            ),
            _normalize_license_identifier(
                "https://creativecommons.org/licenses/by-nc-sa/4.0/"
            ),
        )

    def test_cc_by_nc_nd_name_and_url_match(self):
        self.assertEqual(
            _normalize_license_identifier(
                "Creative Commons Attribution-NonCommercial-NoDerivatives "
                "4.0 International"
            ),
            _normalize_license_identifier(
                "https://creativecommons.org/licenses/by-nc-nd/4.0/"
            ),
        )

    def test_different_license_variants_remain_distinct(self):
        values = {
            _normalize_license_identifier("CC BY-SA 4.0"),
            _normalize_license_identifier("CC BY-NC-SA 4.0"),
            _normalize_license_identifier("CC BY-ND 4.0"),
            _normalize_license_identifier("CC BY-NC 4.0"),
        }

        self.assertEqual(
            len(values),
            4,
        )

    def test_different_versions_remain_distinct(self):
        self.assertNotEqual(
            _normalize_license_identifier("CC BY-SA 3.0"),
            _normalize_license_identifier("CC BY-SA 4.0"),
        )

    def test_cc0_name_and_url_match(self):
        self.assertEqual(
            _normalize_license_identifier("CC0 1.0"),
            _normalize_license_identifier(
                "https://creativecommons.org/publicdomain/zero/1.0/"
            ),
        )

    def test_unknown_url_does_not_become_known_license(self):
        result = _normalize_license_identifier(
            "https://example.com/licenses/by-sa/4.0/"
        )

        self.assertTrue(result.startswith("url:"))
        self.assertNotEqual(result, "cc-by-sa-4.0")

    def test_empty_or_invalid_values_return_none(self):
        self.assertIsNone(_normalize_license_identifier(""))
        self.assertIsNone(_normalize_license_identifier("   "))
        self.assertIsNone(_normalize_license_identifier(None))
        self.assertIsNone(_normalize_license_identifier(123))