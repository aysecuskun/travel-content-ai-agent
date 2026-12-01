
from unittest import TestCase

from apps.catalog.services.images.license_policy import (
    LICENSE_RULES,
    POLICY_VERSION,
    LicenseDecision,
    evaluate_license,
    normalize_license_code,
)


class LicensePolicyTests(TestCase):

    def test_policy_version_is_defined(self):
        self.assertEqual(POLICY_VERSION, "1.1.0")

    def test_known_license_rules_are_defined(self):
        self.assertIn("CC0", LICENSE_RULES)
        self.assertIn("CC BY 4.0", LICENSE_RULES)
        self.assertIn("CC BY-SA 4.0", LICENSE_RULES)

    def test_cc0_is_accepted_by_license_policy(self):
        result = evaluate_license(
            license_code="CC0",
        )

        self.assertEqual(result.decision, LicenseDecision.ACCEPT)
        self.assertTrue(result.commercial_use_allowed)
        self.assertTrue(result.modification_allowed)
        self.assertFalse(result.attribution_required)
        self.assertTrue(result.is_eligible_for_approval)

    def test_cc_by_4_is_accepted_by_license_policy(self):
        result = evaluate_license(
            license_code="CC BY 4.0",
        )

        self.assertEqual(result.decision, LicenseDecision.ACCEPT)
        self.assertTrue(result.commercial_use_allowed)
        self.assertTrue(result.modification_allowed)
        self.assertTrue(result.attribution_required)
        self.assertTrue(result.is_eligible_for_approval)

    def test_cc_by_sa_4_is_accepted_by_license_policy(self):
        result = evaluate_license(
            license_code="CC BY-SA 4.0",
        )

        self.assertEqual(result.decision, LicenseDecision.ACCEPT)
        self.assertTrue(result.commercial_use_allowed)
        self.assertTrue(result.modification_allowed)
        self.assertTrue(result.attribution_required)
        self.assertTrue(result.is_eligible_for_approval)

    def test_cc_by_sa_requires_share_alike_compliance(self):
        result = evaluate_license(
            license_code="CC BY-SA 4.0",
        )

        self.assertIn(
            "ShareAlike",
            " ".join(result.reasons),
        )

    def test_cc_by_requires_attribution(self):
        result = evaluate_license(
            license_code="CC BY 4.0",
        )

        self.assertIn(
            "atıf",
            " ".join(result.reasons).lower(),
        )

    def test_accept_only_confirms_license_policy_compatibility(self):
        result = evaluate_license(
            license_code="CC BY 4.0",
        )

        self.assertEqual(result.decision, LicenseDecision.ACCEPT)
        self.assertIn(
            "Copyright Agent",
            " ".join(result.reasons),
        )

    def test_all_supported_cc_by_versions_are_accepted(self):
        for license_code in (
            "CC BY 2.0",
            "CC BY 2.5",
            "CC BY 3.0",
            "CC BY 4.0",
        ):
            with self.subTest(license_code=license_code):
                result = evaluate_license(license_code=license_code)

                self.assertEqual(
                    result.decision,
                    LicenseDecision.ACCEPT,
                )

    def test_all_supported_cc_by_sa_versions_are_accepted(self):
        for license_code in (
            "CC BY-SA 2.0",
            "CC BY-SA 2.5",
            "CC BY-SA 3.0",
            "CC BY-SA 4.0",
        ):
            with self.subTest(license_code=license_code):
                result = evaluate_license(license_code=license_code)

                self.assertEqual(
                    result.decision,
                    LicenseDecision.ACCEPT,
                )

    def test_non_commercial_license_is_rejected(self):
        result = evaluate_license(
            license_code="CC BY-NC 4.0",
        )

        self.assertEqual(result.decision, LicenseDecision.REJECT)
        self.assertFalse(result.commercial_use_allowed)
        self.assertTrue(result.modification_allowed)

    def test_non_commercial_share_alike_license_is_rejected(self):
        result = evaluate_license(
            license_code="CC BY-NC-SA 4.0",
        )

        self.assertEqual(result.decision, LicenseDecision.REJECT)
        self.assertFalse(result.commercial_use_allowed)

    def test_no_derivatives_license_requires_review(self):
        result = evaluate_license(
            license_code="CC BY-ND 4.0",
        )

        self.assertEqual(result.decision, LicenseDecision.REVIEW)
        self.assertTrue(result.commercial_use_allowed)
        self.assertFalse(result.modification_allowed)
        self.assertFalse(result.is_eligible_for_approval)

    def test_non_commercial_no_derivatives_license_is_rejected(self):
        result = evaluate_license(
            license_code="CC BY-NC-ND 4.0",
        )

        self.assertEqual(result.decision, LicenseDecision.REJECT)
        self.assertFalse(result.commercial_use_allowed)
        self.assertFalse(result.modification_allowed)

    def test_unknown_license_requires_review(self):
        result = evaluate_license(
            license_code="UNKNOWN LICENSE",
        )

        self.assertEqual(result.decision, LicenseDecision.REVIEW)
        self.assertIn(
            "Lisans türü tanınmıyor",
            " ".join(result.reasons),
        )

    def test_missing_license_requires_review(self):
        result = evaluate_license()

        self.assertEqual(result.decision, LicenseDecision.REVIEW)
        self.assertIsNone(result.commercial_use_allowed)
        self.assertIsNone(result.modification_allowed)

    def test_explicit_commercial_prohibition_is_rejected(self):
        result = evaluate_license(
            license_code="UNKNOWN LICENSE",
            commercial_use_allowed=False,
            modification_allowed=True,
        )

        self.assertEqual(result.decision, LicenseDecision.REJECT)

    def test_explicit_modification_prohibition_is_rejected(self):
        result = evaluate_license(
            license_code="UNKNOWN LICENSE",
            commercial_use_allowed=True,
            modification_allowed=False,
        )

        self.assertEqual(result.decision, LicenseDecision.REJECT)

    def test_permission_url_does_not_create_automatic_approval(self):
        result = evaluate_license(
            license_code="UNKNOWN LICENSE",
            permission_evidence_url="https://example.com/permission",
        )

        self.assertEqual(result.decision, LicenseDecision.REVIEW)
        self.assertFalse(result.is_eligible_for_approval)

    def test_permission_url_does_not_override_restrictions(self):
        result = evaluate_license(
            license_code="CC BY-NC 4.0",
            permission_evidence_url="https://example.com/permission",
        )

        self.assertEqual(result.decision, LicenseDecision.REJECT)

    def test_policy_version_is_included_in_result(self):
        result = evaluate_license(
            license_code="CC BY 4.0",
        )

        self.assertEqual(result.policy_version, POLICY_VERSION)

    def test_result_is_immutable(self):
        result = evaluate_license(
            license_code="CC BY 4.0",
        )

        with self.assertRaises(AttributeError):
            result.decision = LicenseDecision.REVIEW

    def test_license_code_normalization(self):
        self.assertEqual(
            normalize_license_code(" cc by 4.0 "),
            "CC BY 4.0",
        )

    def test_creative_commons_name_normalization(self):
        self.assertEqual(
            normalize_license_code(
                "Creative Commons Attribution-Share Alike 4.0"
            ),
            "CC BY-SA 4.0",
        )

    def test_empty_license_code_normalization(self):
        self.assertEqual(normalize_license_code(""), "")

    def test_none_license_code_normalization(self):
        self.assertEqual(normalize_license_code(None), "")
