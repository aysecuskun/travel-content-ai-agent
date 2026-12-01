
from django.test import TestCase

from apps.catalog.models import (
    DiscoveryRun,
    ImageCandidate,
    ImageSearchRun,
    ImageRightsEvidence,
    ImageRightsVerification,
)

from apps.catalog.services.images.rights_evidence_service import (
    record_image_rights_evidence,
)

from apps.catalog.services.images.rights_verification_service import (
    verify_image_rights,
    ImageRightsVerificationError,
)


class ImageRightsVerificationServiceTests(TestCase):

    def setUp(self):
        discovery_run = DiscoveryRun.objects.create(
            name="Galata Kulesi hak doğrulama testi",
        )

        search_run = ImageSearchRun.objects.create(
            discovery_run=discovery_run,
            provider=ImageSearchRun.Provider.WIKIMEDIA,
            search_query="Galata Tower",
        )

        self.candidate = ImageCandidate.objects.create(
            search_run=search_run,
            provider_image_id="galata-verification-001",
            image_url="https://upload.wikimedia.org/example.jpg",
            source_page_url=(
                "https://commons.wikimedia.org/wiki/File:Example.jpg"
            ),
            title="Galata Tower",
            license_name="CC BY-SA 4.0",
            license_code="CC BY-SA 4.0",
            license_url="https://creativecommons.org/licenses/by-sa/4.0/",
            commercial_use_allowed=True,
            modification_allowed=True,
            attribution_required=True,
        )

    def add_evidence(
        self,
        evidence_type,
        claims=None,
        source_url="https://example.com/evidence",
        content_snapshot=None,
        collection_status="collected",
        http_status=None,
    ):
        return record_image_rights_evidence(
            image_candidate=self.candidate,
            evidence_type=evidence_type,
            source_url=source_url,
            source_name="Test evidence source",
            content_snapshot=(
                content_snapshot
                if content_snapshot is not None
                else {"verified_test_content": True}
            ),
            claims=claims or {},
            collection_status=collection_status,
            http_status=http_status,
        )

    def add_provider_metadata(
        self,
        license_code="CC BY-SA 4.0",
        license_name="CC BY-SA 4.0",
        license_url=(
            "https://creativecommons.org/licenses/by-sa/4.0/"
        ),
        photographer_name="Jane Doe",
    ):
        return self.add_evidence(
            ImageRightsEvidence.EvidenceType.PROVIDER_METADATA,
            claims={
                "evidence_origin": "provider_metadata",
                "license_is_provider_reported": True,
                "ownership_verified": False,
                "legal_permission_verified": False,
            },
            source_url=(
                "https://commons.wikimedia.org/wiki/File:Example.jpg"
            ),
            content_snapshot={
                "provider": "wikimedia",
                "license_code": license_code,
                "license_name": license_name,
                "license_url": license_url,
                "photographer_name": photographer_name,
            },
        )

    def add_source_page_observations(
        self,
        licenses=None,
        creators=None,
        extraction_status="complete",
    ):
        return self.add_evidence(
            ImageRightsEvidence.EvidenceType.SOURCE_PAGE,
            claims={
                "evidence_origin": "source_page_http_response",
                "collection_succeeded": True,
                "metadata_extraction_status": extraction_status,
                "metadata_extractor": "wikimedia_metadata_extractor",
                "metadata_extractor_version": "1.0.1",
                "source_observations": {
                    "licenses": licenses or [],
                    "creators": creators or [],
                    "claims_are_source_observations": True,
                    "legal_ownership_verified": False,
                    "license_validity_verified": False,
                    "publication_approved": False,
                },
            },
            source_url=(
                "https://commons.wikimedia.org/wiki/File:Example.jpg"
            ),
            content_snapshot={
                "requested_url": (
                    "https://commons.wikimedia.org/wiki/File:Example.jpg"
                ),
                "final_url": (
                    "https://commons.wikimedia.org/wiki/File:Example.jpg"
                ),
                "http_status": 200,
                "body": "<html>Test Commons page</html>",
            },
        )

    # ---------------------------------------------------------
    # Basic decision tests
    # ---------------------------------------------------------

    def test_no_evidence_returns_review(self):
        verification = verify_image_rights(self.candidate)

        self.assertEqual(
            verification.decision,
            ImageRightsVerification.Decision.REVIEW,
        )

    def test_provider_metadata_alone_never_returns_accept(self):
        self.add_evidence(
            ImageRightsEvidence.EvidenceType.PROVIDER_METADATA,
            claims={
                "license": "CC BY-SA 4.0",
                "author": "Example Photographer",
                "own_work": True,
            },
        )

        verification = verify_image_rights(self.candidate)

        self.assertEqual(
            verification.decision,
            ImageRightsVerification.Decision.REVIEW,
        )

    def test_own_work_claim_alone_is_not_authority_proof(self):
        self.add_evidence(
            ImageRightsEvidence.EvidenceType.PROVIDER_METADATA,
            claims={"own_work": True},
        )

        verification = verify_image_rights(self.candidate)

        self.assertFalse(
            verification.checks[
                "author_authority_evidence_available"
            ]
        )

    # ---------------------------------------------------------
    # License absence tests
    # ---------------------------------------------------------

    def test_confirmed_license_absence_returns_reject(self):
        self.add_evidence(
            ImageRightsEvidence.EvidenceType.SOURCE_PAGE,
            claims={
                "license_absent": True,
                "absence_confirmed": True,
                "collection_succeeded": True,
                "metadata_extraction_status": "complete",
                "metadata_extractor": "wikimedia_metadata_extractor",
                "metadata_extractor_version": "1.0.1",
                "source_observations": {
                    "licenses": [],
                    "creators": [],
                    "claims_are_source_observations": True,
                    "legal_ownership_verified": False,
                    "license_validity_verified": False,
                    "publication_approved": False,
                },
            },
            source_url=(
                "https://commons.wikimedia.org/wiki/File:Example.jpg"
            ),
            content_snapshot={
                "requested_url": (
                    "https://commons.wikimedia.org/wiki/File:Example.jpg"
                ),
                "final_url": (
                    "https://commons.wikimedia.org/wiki/File:Example.jpg"
                ),
                "http_status": 200,
                "body": (
                    "<html>Complete test page without license data</html>"
                ),
            },
        )

        verification = verify_image_rights(self.candidate)

        self.assertEqual(
            verification.decision,
            ImageRightsVerification.Decision.REJECT,
        )
        self.assertTrue(
            verification.checks["confirmed_license_absence"]
        )

    def test_unconfirmed_license_absence_returns_review(self):
        self.add_evidence(
            ImageRightsEvidence.EvidenceType.SOURCE_PAGE,
            claims={
                "license_absent": True,
                "absence_confirmed": False,
            },
        )

        verification = verify_image_rights(self.candidate)

        self.assertEqual(
            verification.decision,
            ImageRightsVerification.Decision.REVIEW,
        )

    def test_incomplete_extraction_cannot_confirm_license_absence(self):
        self.add_evidence(
            ImageRightsEvidence.EvidenceType.SOURCE_PAGE,
            claims={
                "license_absent": True,
                "absence_confirmed": True,
                "collection_succeeded": True,
                "metadata_extraction_status": "incomplete",
                "metadata_extractor": "wikimedia_metadata_extractor",
                "metadata_extractor_version": "1.0.1",
                "source_observations": {
                    "licenses": [],
                    "creators": [],
                    "claims_are_source_observations": True,
                },
            },
            source_url=(
                "https://commons.wikimedia.org/wiki/File:Example.jpg"
            ),
            content_snapshot={
                "requested_url": (
                    "https://commons.wikimedia.org/wiki/File:Example.jpg"
                ),
                "final_url": (
                    "https://commons.wikimedia.org/wiki/File:Example.jpg"
                ),
                "http_status": 200,
                "body": "<html>Partially extracted page</html>",
            },
        )

        verification = verify_image_rights(self.candidate)

        self.assertEqual(
            verification.decision,
            ImageRightsVerification.Decision.REVIEW,
        )
        self.assertFalse(
            verification.checks["confirmed_license_absence"]
        )

    def test_failed_collection_cannot_confirm_license_absence(self):
        self.add_evidence(
            ImageRightsEvidence.EvidenceType.SOURCE_PAGE,
            claims={
                "license_absent": True,
                "absence_confirmed": True,
                "collection_succeeded": True,
                "metadata_extraction_status": "complete",
                "metadata_extractor": "wikimedia_metadata_extractor",
                "metadata_extractor_version": "1.0.1",
                "source_observations": {
                    "licenses": [],
                    "creators": [],
                    "claims_are_source_observations": True,
                },
            },
            source_url=(
                "https://commons.wikimedia.org/wiki/File:Example.jpg"
            ),
            content_snapshot={
                "requested_url": (
                    "https://commons.wikimedia.org/wiki/File:Example.jpg"
                ),
                "final_url": (
                    "https://commons.wikimedia.org/wiki/File:Example.jpg"
                ),
                "http_status": 503,
                "body": "",
            },
            collection_status="failed",
            http_status=503,
        )

        verification = verify_image_rights(self.candidate)

        self.assertEqual(
            verification.decision,
            ImageRightsVerification.Decision.REVIEW,
        )
        self.assertFalse(
            verification.checks["confirmed_license_absence"]
        )

    def test_license_absence_without_source_observations_returns_review(self):
        self.add_evidence(
            ImageRightsEvidence.EvidenceType.SOURCE_PAGE,
            claims={
                "license_absent": True,
                "absence_confirmed": True,
                "collection_succeeded": True,
                "metadata_extraction_status": "complete",
                "metadata_extractor": "wikimedia_metadata_extractor",
                "metadata_extractor_version": "1.0.1",
            },
            source_url=(
                "https://commons.wikimedia.org/wiki/File:Example.jpg"
            ),
            content_snapshot={
                "requested_url": (
                    "https://commons.wikimedia.org/wiki/File:Example.jpg"
                ),
                "final_url": (
                    "https://commons.wikimedia.org/wiki/File:Example.jpg"
                ),
                "http_status": 200,
                "body": "<html>Page without extracted observations</html>",
            },
        )

        verification = verify_image_rights(self.candidate)

        self.assertEqual(
            verification.decision,
            ImageRightsVerification.Decision.REVIEW,
        )
        self.assertFalse(
            verification.checks["confirmed_license_absence"]
        )

    # ---------------------------------------------------------
    # Prohibited usage tests
    # ---------------------------------------------------------

    def test_unverified_commercial_prohibition_returns_review(self):
        self.candidate.commercial_use_allowed = False
        self.candidate.save(
            update_fields=["commercial_use_allowed"]
        )

        verification = verify_image_rights(self.candidate)

        self.assertEqual(
            verification.decision,
            ImageRightsVerification.Decision.REVIEW,
        )
        self.assertTrue(
            verification.checks["unverified_prohibition_metadata"]
        )
        self.assertFalse(
            verification.checks["evidence_backed_prohibited_usage"]
        )

    def test_unverified_modification_prohibition_returns_review(self):
        self.candidate.modification_allowed = False
        self.candidate.save(
            update_fields=["modification_allowed"]
        )

        verification = verify_image_rights(self.candidate)

        self.assertEqual(
            verification.decision,
            ImageRightsVerification.Decision.REVIEW,
        )
        self.assertTrue(
            verification.checks["unverified_prohibition_metadata"]
        )
        self.assertFalse(
            verification.checks["evidence_backed_prohibited_usage"]
        )

    def test_evidence_backed_commercial_prohibition_returns_reject(self):
        self.add_evidence(
            ImageRightsEvidence.EvidenceType.LICENSE_TERMS,
            claims={"commercial_use_allowed": False},
        )

        verification = verify_image_rights(self.candidate)

        self.assertEqual(
            verification.decision,
            ImageRightsVerification.Decision.REJECT,
        )
        self.assertTrue(
            verification.checks["evidence_backed_prohibited_usage"]
        )

    def test_evidence_backed_modification_prohibition_returns_reject(self):
        self.add_evidence(
            ImageRightsEvidence.EvidenceType.LICENSE_TERMS,
            claims={"modification_allowed": False},
        )

        verification = verify_image_rights(self.candidate)

        self.assertEqual(
            verification.decision,
            ImageRightsVerification.Decision.REJECT,
        )
        self.assertTrue(
            verification.checks["evidence_backed_prohibited_usage"]
        )

    def test_missing_commercial_permission_returns_review(self):
        self.candidate.commercial_use_allowed = None
        self.candidate.save(
            update_fields=["commercial_use_allowed"]
        )

        verification = verify_image_rights(self.candidate)

        self.assertEqual(
            verification.decision,
            ImageRightsVerification.Decision.REVIEW,
        )

    def test_missing_modification_permission_returns_review(self):
        self.candidate.modification_allowed = None
        self.candidate.save(
            update_fields=["modification_allowed"]
        )

        verification = verify_image_rights(self.candidate)

        self.assertEqual(
            verification.decision,
            ImageRightsVerification.Decision.REVIEW,
        )

    # ---------------------------------------------------------
    # Evidence completeness tests
    # ---------------------------------------------------------

    def test_incomplete_evidence_returns_review(self):
        self.add_evidence(
            ImageRightsEvidence.EvidenceType.EXPLICIT_PERMISSION,
        )

        verification = verify_image_rights(self.candidate)

        self.assertEqual(
            verification.decision,
            ImageRightsVerification.Decision.REVIEW,
        )

    def test_complete_evidence_categories_still_require_review(self):
        self.add_evidence(
            ImageRightsEvidence.EvidenceType.EXPLICIT_PERMISSION,
        )
        self.add_evidence(
            ImageRightsEvidence.EvidenceType.AUTHOR_PROFILE,
        )
        self.add_evidence(
            ImageRightsEvidence.EvidenceType.LICENSE_TERMS,
        )

        verification = verify_image_rights(self.candidate)

        self.assertTrue(
            verification.checks[
                "independent_rights_evidence_complete"
            ]
        )

        self.assertEqual(
            verification.decision,
            ImageRightsVerification.Decision.REVIEW,
        )

    # ---------------------------------------------------------
    # Conflicting evidence tests
    # ---------------------------------------------------------

    def test_conflicting_commercial_permissions_return_review(self):
        self.add_evidence(
            ImageRightsEvidence.EvidenceType.LICENSE_TERMS,
            claims={"commercial_use_allowed": True},
            source_url="https://example.com/license-a",
        )
        self.add_evidence(
            ImageRightsEvidence.EvidenceType.EXPLICIT_PERMISSION,
            claims={"commercial_use_allowed": False},
            source_url="https://example.com/permission-b",
        )

        verification = verify_image_rights(self.candidate)

        self.assertEqual(
            verification.decision,
            ImageRightsVerification.Decision.REVIEW,
        )
        self.assertTrue(
            verification.checks["evidence_conflicts_detected"]
        )
        self.assertTrue(
            any(
                conflict["claim"] == "commercial_use_allowed"
                for conflict in verification.checks["evidence_conflicts"]
            )
        )

    def test_conflicting_modification_permissions_return_review(self):
        self.add_evidence(
            ImageRightsEvidence.EvidenceType.LICENSE_TERMS,
            claims={"modification_allowed": True},
            source_url="https://example.com/license-a",
        )
        self.add_evidence(
            ImageRightsEvidence.EvidenceType.EXPLICIT_PERMISSION,
            claims={"modification_allowed": False},
            source_url="https://example.com/permission-b",
        )

        verification = verify_image_rights(self.candidate)

        self.assertEqual(
            verification.decision,
            ImageRightsVerification.Decision.REVIEW,
        )
        self.assertTrue(
            verification.checks["evidence_conflicts_detected"]
        )

    def test_conflicting_license_identifiers_return_review(self):
        self.add_evidence(
            ImageRightsEvidence.EvidenceType.LICENSE_TERMS,
            claims={"license_code": "CC BY-SA 4.0"},
            source_url="https://example.com/license-a",
        )
        self.add_evidence(
            ImageRightsEvidence.EvidenceType.LICENSE_TERMS,
            claims={"license_code": "CC BY-NC 4.0"},
            source_url="https://example.com/license-b",
        )

        verification = verify_image_rights(self.candidate)

        self.assertEqual(
            verification.decision,
            ImageRightsVerification.Decision.REVIEW,
        )
        self.assertTrue(
            verification.checks["evidence_conflicts_detected"]
        )
        self.assertTrue(
            any(
                conflict["claim"] == "license"
                for conflict in verification.checks["evidence_conflicts"]
            )
        )

    def test_license_absence_conflicting_with_license_evidence_returns_review(self):
        self.add_evidence(
            ImageRightsEvidence.EvidenceType.SOURCE_PAGE,
            claims={
                "license_absent": True,
                "absence_confirmed": True,
            },
            source_url="https://example.com/source-page",
        )
        self.add_evidence(
            ImageRightsEvidence.EvidenceType.LICENSE_TERMS,
            claims={"license_code": "CC BY-SA 4.0"},
            source_url="https://example.com/license-terms",
        )

        verification = verify_image_rights(self.candidate)

        self.assertEqual(
            verification.decision,
            ImageRightsVerification.Decision.REVIEW,
        )
        self.assertTrue(
            verification.checks["evidence_conflicts_detected"]
        )
        self.assertFalse(
            verification.checks["confirmed_license_absence"]
        )

    # ---------------------------------------------------------
    # Provider metadata and Commons observation comparison
    # ---------------------------------------------------------

    def test_matching_provider_and_source_license_returns_no_conflict(self):
        self.add_provider_metadata()

        self.add_source_page_observations(
            licenses=[
                {
                    "name": "CC BY-SA 4.0",
                    "url": (
                        "https://creativecommons.org/licenses/by-sa/4.0/"
                    ),
                },
            ],
            creators=[
                {
                    "name_or_credit": "Jane Doe",
                    "links": [],
                },
            ],
        )

        verification = verify_image_rights(self.candidate)

        self.assertFalse(
            verification.checks["evidence_conflicts_detected"]
        )
        self.assertEqual(
            verification.decision,
            ImageRightsVerification.Decision.REVIEW,
        )

    def test_matching_one_of_multiple_source_licenses_is_not_a_conflict(self):
        self.add_provider_metadata(
            license_code="CC BY-SA 4.0",
            license_name="CC BY-SA 4.0",
            license_url=(
                "https://creativecommons.org/licenses/by-sa/4.0/"
            ),
        )

        self.add_source_page_observations(
            licenses=[
                {
                    "name": "CC BY 4.0",
                    "url": "https://creativecommons.org/licenses/by/4.0/",
                },
                {
                    "name": "CC BY-SA 4.0",
                    "url": (
                        "https://creativecommons.org/licenses/by-sa/4.0/"
                    ),
                },
            ],
        )

        verification = verify_image_rights(self.candidate)

        self.assertFalse(
            verification.checks["evidence_conflicts_detected"]
        )

    def test_provider_and_source_license_mismatch_returns_review(self):
        self.add_provider_metadata(
            license_code="CC BY-SA 4.0",
            license_name="CC BY-SA 4.0",
            license_url=(
                "https://creativecommons.org/licenses/by-sa/4.0/"
            ),
        )

        self.add_source_page_observations(
            licenses=[
                {
                    "name": "CC BY-NC 4.0",
                    "url": (
                        "https://creativecommons.org/licenses/by-nc/4.0/"
                    ),
                },
            ],
        )

        verification = verify_image_rights(self.candidate)

        self.assertEqual(
            verification.decision,
            ImageRightsVerification.Decision.REVIEW,
        )
        self.assertTrue(
            verification.checks["evidence_conflicts_detected"]
        )
        self.assertTrue(
            any(
                conflict["type"] == "provider_source_license_mismatch"
                for conflict in verification.checks["evidence_conflicts"]
            )
        )

    def test_provider_and_source_creator_mismatch_returns_review(self):
        self.add_provider_metadata(
            photographer_name="Jane Doe",
        )

        self.add_source_page_observations(
            creators=[
                {
                    "name_or_credit": "John Smith",
                    "links": [],
                },
            ],
        )

        verification = verify_image_rights(self.candidate)

        self.assertEqual(
            verification.decision,
            ImageRightsVerification.Decision.REVIEW,
        )
        self.assertTrue(
            verification.checks["evidence_conflicts_detected"]
        )
        self.assertTrue(
            any(
                conflict["type"] == "provider_source_creator_mismatch"
                for conflict in verification.checks["evidence_conflicts"]
            )
        )

    def test_matching_provider_and_source_creator_is_not_a_conflict(self):
        self.add_provider_metadata(
            photographer_name="Jane Doe",
        )

        self.add_source_page_observations(
            creators=[
                {
                    "name_or_credit": "Jane Doe",
                    "links": [],
                },
            ],
        )

        verification = verify_image_rights(self.candidate)

        self.assertFalse(
            verification.checks["evidence_conflicts_detected"]
        )

    def test_incomplete_source_metadata_does_not_create_false_conflict(self):
        self.add_provider_metadata(
            license_code="CC BY-SA 4.0",
            photographer_name="Jane Doe",
        )

        self.add_source_page_observations(
            licenses=[],
            creators=[],
            extraction_status="incomplete",
        )

        verification = verify_image_rights(self.candidate)

        self.assertFalse(
            verification.checks["evidence_conflicts_detected"]
        )
        self.assertEqual(
            verification.checks[
                "source_page_metadata_extraction_status"
            ],
            "incomplete",
        )
        self.assertEqual(
            verification.decision,
            ImageRightsVerification.Decision.REVIEW,
        )

    def test_extracted_metadata_never_grants_automatic_accept(self):
        self.add_provider_metadata()

        self.add_source_page_observations(
            licenses=[
                {
                    "name": "CC BY-SA 4.0",
                    "url": (
                        "https://creativecommons.org/licenses/by-sa/4.0/"
                    ),
                },
            ],
            creators=[
                {
                    "name_or_credit": "Jane Doe",
                    "links": [],
                },
            ],
        )

        verification = verify_image_rights(self.candidate)

        self.assertEqual(
            verification.decision,
            ImageRightsVerification.Decision.REVIEW,
        )

    # ---------------------------------------------------------
    # Evidence integrity tests
    # ---------------------------------------------------------

    def test_modified_evidence_hash_returns_review(self):
        evidence = self.add_evidence(
            ImageRightsEvidence.EvidenceType.SOURCE_PAGE,
        )

        ImageRightsEvidence.objects.filter(
            pk=evidence.pk,
        ).update(
            evidence_sha256="0" * 64,
        )

        verification = verify_image_rights(self.candidate)

        self.assertEqual(
            verification.decision,
            ImageRightsVerification.Decision.REVIEW,
        )
        self.assertFalse(
            verification.checks["evidence_integrity_valid"]
        )
        self.assertEqual(
            verification.checks["evidence_integrity_failures"][0][
                "evidence_id"
            ],
            evidence.pk,
        )

    def test_modified_evidence_content_returns_review(self):
        evidence = self.add_evidence(
            ImageRightsEvidence.EvidenceType.SOURCE_PAGE,
            content_snapshot={"original": "content"},
        )

        ImageRightsEvidence.objects.filter(
            pk=evidence.pk,
        ).update(
            content_snapshot={"modified": "content"},
        )

        verification = verify_image_rights(self.candidate)

        self.assertEqual(
            verification.decision,
            ImageRightsVerification.Decision.REVIEW,
        )
        self.assertFalse(
            verification.checks["evidence_integrity_valid"]
        )
        self.assertIn(
            "İçerik hash değeri uyuşmuyor.",
            [
                failure["reason"]
                for failure in verification.checks[
                    "evidence_integrity_failures"
                ]
            ],
        )

    def test_missing_evidence_hash_returns_review(self):
        evidence = self.add_evidence(
            ImageRightsEvidence.EvidenceType.SOURCE_PAGE,
        )

        ImageRightsEvidence.objects.filter(
            pk=evidence.pk,
        ).update(
            evidence_sha256="",
        )

        verification = verify_image_rights(self.candidate)

        self.assertEqual(
            verification.decision,
            ImageRightsVerification.Decision.REVIEW,
        )
        self.assertFalse(
            verification.checks["evidence_integrity_valid"]
        )
        self.assertIn(
            "Kanıt bütünlük hash değeri bulunamadı.",
            [
                failure["reason"]
                for failure in verification.checks[
                    "evidence_integrity_failures"
                ]
            ],
        )

    def test_invalid_source_url_in_evidence_returns_review(self):
        evidence = self.add_evidence(
            ImageRightsEvidence.EvidenceType.SOURCE_PAGE,
        )

        ImageRightsEvidence.objects.filter(
            pk=evidence.pk,
        ).update(
            source_url="javascript:alert(1)",
        )

        verification = verify_image_rights(self.candidate)

        self.assertEqual(
            verification.decision,
            ImageRightsVerification.Decision.REVIEW,
        )
        self.assertFalse(
            verification.checks["evidence_integrity_valid"]
        )

    # ---------------------------------------------------------
    # Snapshot and immutable record tests
    # ---------------------------------------------------------

    def test_verification_record_contains_metadata_snapshot(self):
        verification = verify_image_rights(self.candidate)

        self.assertEqual(
            verification.metadata_snapshot,
            self.candidate.get_rights_metadata_snapshot(),
        )

    def test_verification_record_contains_evidence_snapshot(self):
        evidence = self.add_evidence(
            ImageRightsEvidence.EvidenceType.SOURCE_PAGE,
        )

        verification = verify_image_rights(self.candidate)

        self.assertEqual(len(verification.evidence_snapshot), 1)
        self.assertEqual(
            verification.evidence_snapshot[0]["evidence_type"],
            ImageRightsEvidence.EvidenceType.SOURCE_PAGE,
        )
        self.assertEqual(
            verification.evidence_snapshot[0]["evidence_sha256"],
            evidence.evidence_sha256,
        )
        self.assertTrue(
            verification.evidence_snapshot[0]["integrity_valid"]
        )

    def test_each_verification_creates_a_new_record(self):
        first = verify_image_rights(self.candidate)
        second = verify_image_rights(self.candidate)

        self.assertNotEqual(first.pk, second.pk)

        self.assertEqual(
            ImageRightsVerification.objects.filter(
                image_candidate=self.candidate,
            ).count(),
            2,
        )

    def test_verification_record_cannot_be_updated(self):
        verification = verify_image_rights(self.candidate)
        verification.reasons = ["Changed result"]

        with self.assertRaises(Exception):
            verification.save()

    def test_verification_record_cannot_be_deleted(self):
        verification = verify_image_rights(self.candidate)

        with self.assertRaises(Exception):
            verification.delete()

    def test_unsaved_candidate_is_rejected(self):
        unsaved_candidate = ImageCandidate(
            provider_image_id="unsaved-image",
        )

        with self.assertRaises(ImageRightsVerificationError):
            verify_image_rights(unsaved_candidate)

    def test_invalid_candidate_type_is_rejected(self):
        with self.assertRaises(ImageRightsVerificationError):
            verify_image_rights("invalid candidate")
