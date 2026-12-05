
import unittest

from apps.catalog.contracts.images.image_evidence_package import (
    AttributionData,
    CreatorData,
    EvidenceData,
    EvidenceRecordReference,
    ImageData,
    ImageEvidencePackage,
    IntegrityData,
    LicenseData,
    PermissionClaims,
    PreliminaryAssessment,
    SourceData,
)

from apps.catalog.contracts.copyright.copyright_assessment import (
    CopyrightAssessment,
)

from apps.catalog.services.copyright_assessment_engine import (
    COPYRIGHT_AGENT_NAME,
    COPYRIGHT_AGENT_VERSION,
    COPYRIGHT_POLICY_VERSION,
    REQUIRED_EVIDENCE_TYPES,
    CopyrightAssessmentEngineError,
    assess_image_evidence_package,
)


class CopyrightAssessmentEngineTests(unittest.TestCase):

    def make_evidence(
        self,
        evidence_id,
        evidence_type,
        collection_status="collected",
        integrity_valid=True,
        usable_for_verification=True,
    ):
        return EvidenceRecordReference(
            evidence_id=evidence_id,
            evidence_type=evidence_type,
            source_url=f"https://example.com/evidence/{evidence_id}",
            source_name="Test evidence source",
            collection_status=collection_status,
            content_sha256="a" * 64,
            evidence_sha256="b" * 64,
            integrity_valid=integrity_valid,
            usable_for_verification=usable_for_verification,
            claims={},
        )

    def make_package(
        self,
        records=None,
        preliminary_decision="accept",
        collection_status="complete",
        all_collected_records_valid=True,
        failed_record_ids=None,
        license_code="CC BY 4.0",
        photographer_name="Jane Doe",
        rights_holder="Jane Doe",
        attribution_required=True,
        attribution_text="Jane Doe / CC BY 4.0",
        commercial_use_allowed=True,
        modification_allowed=True,
    ):
        if records is None:
            records = [
                self.make_evidence(11, "explicit_permission"),
                self.make_evidence(12, "author_profile"),
                self.make_evidence(13, "license_terms"),
            ]

        return ImageEvidencePackage(
            candidate_id=101,
            image=ImageData(
                image_url="https://upload.wikimedia.org/example.jpg",
            ),
            source=SourceData(
                provider="wikimedia",
                provider_image_id="test-image-001",
                source_page_url=(
                    "https://commons.wikimedia.org/wiki/File:Example.jpg"
                ),
                title="Test image",
            ),
            creator=CreatorData(
                photographer_name=photographer_name,
                rights_holder=rights_holder,
            ),
            license=LicenseData(
                code=license_code,
                name=license_code,
                url="https://creativecommons.org/licenses/by/4.0/",
            ),
            attribution=AttributionData(
                required=attribution_required,
                text=attribution_text,
            ),
            reported_permissions=PermissionClaims(
                commercial_use_allowed=commercial_use_allowed,
                modification_allowed=modification_allowed,
                permission_evidence_url=(
                    "https://example.com/permission"
                ),
            ),
            evidence=EvidenceData(
                records=records,
                total_count=len(records),
                collection_status=collection_status,
            ),
            integrity=IntegrityData(
                all_collected_records_valid=(
                    all_collected_records_valid
                ),
                failed_record_ids=failed_record_ids or [],
            ),
            preliminary_assessment=PreliminaryAssessment(
                decision=preliminary_decision,
                verifier_version="1.5.2",
                policy_version="1.2.0",
                reasons=["Test verification"],
            ),
        )

    # ---------------------------------------------------------
    # Basic assessment tests
    # ---------------------------------------------------------

    def test_returns_copyright_assessment(self):
        result = assess_image_evidence_package(self.make_package())
        self.assertIsInstance(result, CopyrightAssessment)

    def test_assessment_contains_candidate_id(self):
        result = assess_image_evidence_package(self.make_package())
        self.assertEqual(result.candidate_id, 101)

    def test_assessment_contains_agent_identity(self):
        result = assess_image_evidence_package(self.make_package())

        self.assertEqual(result.agent_name, COPYRIGHT_AGENT_NAME)
        self.assertEqual(result.agent_version, COPYRIGHT_AGENT_VERSION)
        self.assertEqual(result.policy_version, COPYRIGHT_POLICY_VERSION)

    def test_assessment_always_requires_human_review(self):
        result = assess_image_evidence_package(self.make_package())
        self.assertTrue(result.review_required)

    def test_assessment_never_allows_publication(self):
        result = assess_image_evidence_package(self.make_package())
        self.assertFalse(result.publication_allowed)

    def test_assessment_contains_checks(self):
        result = assess_image_evidence_package(self.make_package())
        self.assertTrue(result.checks)

    def test_assessment_contains_hash(self):
        result = assess_image_evidence_package(self.make_package())

        self.assertIsNotNone(result.assessment_hash)
        self.assertEqual(len(result.assessment_hash), 64)

    def test_same_package_produces_same_assessment_hash(self):
        package = self.make_package()

        first = assess_image_evidence_package(package)
        second = assess_image_evidence_package(package)

        self.assertEqual(
            first.assessment_hash,
            second.assessment_hash,
        )

    def test_changed_assessment_result_changes_hash(self):
        accepted = assess_image_evidence_package(
            self.make_package(preliminary_decision="accept")
        )
        review = assess_image_evidence_package(
            self.make_package(preliminary_decision="review")
        )

        self.assertNotEqual(
            accepted.assessment_hash,
            review.assessment_hash,
        )

    # ---------------------------------------------------------
    # Positive recommendation tests
    # ---------------------------------------------------------

    def test_complete_valid_package_can_receive_accept_recommendation(self):
        result = assess_image_evidence_package(self.make_package())

        self.assertEqual(result.recommendation, "ACCEPT")
        self.assertTrue(result.review_required)
        self.assertFalse(result.publication_allowed)

    def test_accept_recommendation_is_not_publication_approval(self):
        result = assess_image_evidence_package(self.make_package())

        if result.recommendation == "ACCEPT":
            self.assertTrue(result.review_required)
            self.assertFalse(result.publication_allowed)

    # ---------------------------------------------------------
    # Evidence tests
    # ---------------------------------------------------------

    def test_required_evidence_types_are_defined(self):
        self.assertEqual(
            set(REQUIRED_EVIDENCE_TYPES),
            {
                "explicit_permission",
                "author_profile",
                "license_terms",
            },
        )

    def test_missing_required_evidence_requires_review(self):
        records = [
            self.make_evidence(12, "author_profile"),
            self.make_evidence(13, "license_terms"),
        ]

        package = self.make_package(
            records=records,
            collection_status="partial",
        )

        result = assess_image_evidence_package(package)

        self.assertEqual(result.recommendation, "REVIEW")
        self.assertTrue(result.review_required)
        self.assertFalse(result.publication_allowed)

    def test_failed_collection_does_not_become_usable_evidence(self):
        records = [
            self.make_evidence(11, "explicit_permission"),
            self.make_evidence(12, "author_profile"),
            self.make_evidence(
                13,
                "license_terms",
                collection_status="failed",
                integrity_valid=False,
                usable_for_verification=False,
            ),
        ]

        package = self.make_package(
            records=records,
            collection_status="partial",
            all_collected_records_valid=True,
        )

        result = assess_image_evidence_package(package)

        self.assertNotIn(13, result.evidence_ids)
        self.assertEqual(result.recommendation, "REVIEW")

    def test_unusable_evidence_is_excluded_from_evidence_ids(self):
        records = [
            self.make_evidence(11, "explicit_permission"),
            self.make_evidence(12, "author_profile"),
            self.make_evidence(13, "license_terms"),
            self.make_evidence(
                14,
                "other",
                integrity_valid=False,
                usable_for_verification=False,
            ),
        ]

        package = self.make_package(
            records=records,
            all_collected_records_valid=False,
            failed_record_ids=[14],
        )

        result = assess_image_evidence_package(package)

        self.assertNotIn(14, result.evidence_ids)

    # ---------------------------------------------------------
    # Integrity tests
    # ---------------------------------------------------------

    def test_invalid_collected_evidence_causes_rejection(self):
        records = [
            self.make_evidence(11, "explicit_permission"),
            self.make_evidence(
                12,
                "author_profile",
                integrity_valid=False,
                usable_for_verification=False,
            ),
            self.make_evidence(13, "license_terms"),
        ]

        package = self.make_package(
            records=records,
            all_collected_records_valid=False,
            failed_record_ids=[12],
        )

        result = assess_image_evidence_package(package)

        self.assertEqual(result.recommendation, "REJECT")
        self.assertTrue(result.findings)

    def test_failed_record_ids_cause_integrity_rejection(self):
        records = [
            self.make_evidence(11, "explicit_permission"),
            self.make_evidence(
                12,
                "author_profile",
                integrity_valid=False,
                usable_for_verification=False,
            ),
            self.make_evidence(13, "license_terms"),
        ]

        package = self.make_package(
            records=records,
            all_collected_records_valid=False,
            failed_record_ids=[12],
        )

        result = assess_image_evidence_package(package)

        self.assertEqual(result.recommendation, "REJECT")
        self.assertTrue(result.findings)

    def test_no_successful_collection_requires_review_not_rejection(self):
        records = [
            self.make_evidence(
                11,
                "explicit_permission",
                collection_status="failed",
                integrity_valid=False,
                usable_for_verification=False,
            ),
            self.make_evidence(
                12,
                "author_profile",
                collection_status="failed",
                integrity_valid=False,
                usable_for_verification=False,
            ),
            self.make_evidence(
                13,
                "license_terms",
                collection_status="failed",
                integrity_valid=False,
                usable_for_verification=False,
            ),
        ]

        package = self.make_package(
            records=records,
            collection_status="failed",
            all_collected_records_valid=False,
        )

        result = assess_image_evidence_package(package)

        self.assertEqual(result.recommendation, "REVIEW")

    # ---------------------------------------------------------
    # License tests
    # ---------------------------------------------------------

    def test_non_commercial_license_is_rejected(self):
        package = self.make_package(
            license_code="CC BY-NC 4.0",
            commercial_use_allowed=False,
        )

        result = assess_image_evidence_package(package)

        self.assertEqual(result.recommendation, "REJECT")
        self.assertTrue(result.findings)

    def test_no_derivatives_license_requires_review(self):
        package = self.make_package(
            license_code="CC BY-ND 4.0",
            modification_allowed=False,
        )

        result = assess_image_evidence_package(package)

        self.assertEqual(result.recommendation, "REVIEW")

    def test_unknown_license_requires_review(self):
        package = self.make_package(
            license_code="UNKNOWN LICENSE",
        )

        result = assess_image_evidence_package(package)

        self.assertEqual(result.recommendation, "REVIEW")

    def test_commercial_permission_conflict_causes_rejection(self):
        package = self.make_package(
            license_code="CC BY 4.0",
            commercial_use_allowed=False,
        )

        result = assess_image_evidence_package(package)

        self.assertEqual(result.recommendation, "REJECT")
        self.assertTrue(
            any(
                finding.finding_code == "PERMISSION_CLAIM_CONFLICT"
                for finding in result.findings
            )
        )

    def test_modification_permission_conflict_causes_rejection(self):
        package = self.make_package(
            license_code="CC BY 4.0",
            modification_allowed=False,
        )

        result = assess_image_evidence_package(package)

        self.assertEqual(result.recommendation, "REJECT")
        self.assertTrue(
            any(
                finding.finding_code == "PERMISSION_CLAIM_CONFLICT"
                for finding in result.findings
            )
        )

    # ---------------------------------------------------------
    # Preliminary verification tests
    # ---------------------------------------------------------

    def test_preliminary_rejection_is_preserved(self):
        package = self.make_package(
            preliminary_decision="reject",
        )

        result = assess_image_evidence_package(package)

        self.assertEqual(result.recommendation, "REJECT")
        self.assertTrue(result.findings)

    def test_preliminary_review_does_not_become_automatic_approval(self):
        package = self.make_package(
            preliminary_decision="review",
        )

        result = assess_image_evidence_package(package)

        self.assertNotEqual(result.recommendation, "ACCEPT")
        self.assertTrue(result.review_required)
        self.assertFalse(result.publication_allowed)

    # ---------------------------------------------------------
    # Creator and attribution tests
    # ---------------------------------------------------------

    def test_missing_creator_information_requires_review(self):
        package = self.make_package(
            photographer_name=None,
            rights_holder=None,
        )

        result = assess_image_evidence_package(package)

        self.assertEqual(result.recommendation, "REVIEW")

    def test_missing_required_attribution_requires_review(self):
        package = self.make_package(
            attribution_required=True,
            attribution_text="",
        )

        result = assess_image_evidence_package(package)

        self.assertEqual(result.recommendation, "REVIEW")

    # ---------------------------------------------------------
    # Input validation tests
    # ---------------------------------------------------------

    def test_rejects_invalid_package_type(self):
        with self.assertRaises(CopyrightAssessmentEngineError):
            assess_image_evidence_package("invalid package")

    def test_rejects_none_package(self):
        with self.assertRaises(CopyrightAssessmentEngineError):
            assess_image_evidence_package(None)


if __name__ == "__main__":
    unittest.main()
