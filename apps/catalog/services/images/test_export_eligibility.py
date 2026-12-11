
from django.contrib.auth import get_user_model
from django.test import TestCase
from apps.catalog.services.images.license_policy import POLICY_VERSION
from apps.catalog.models import (
    DiscoveryRun,
    ImageCandidate,
    ImageSearchRun,
    ImageCopyrightReview,
    ImageLicensePolicyEvaluation,
    ImageRightsVerification,
)
from apps.catalog.services.images.copyright_review_service import (
    review_image_copyright,
)
from apps.catalog.services.images.license_policy_evaluation_service import (
    evaluate_and_record_license_policy,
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
            attribution_text="Example Photographer / Wikimedia",
            selected_for_use=True,
        )

        user_model = get_user_model()
        self.reviewer = user_model.objects.create_user(
            username="copyright-reviewer",
            password="test-password",
            is_staff=True,
            is_active=True,
        )

        self.create_real_review()

    def create_real_review(self, review_note=None):
        """
        Politika değerlendirmesi ve insan incelemesi oluşturur.

        İnsan onayı, otomatik hak doğrulamasının yerine geçmez.
        """
        evaluate_and_record_license_policy(self.candidate)

        review_image_copyright(
            image_candidate=self.candidate,
            reviewed_by=self.reviewer,
            decision=ImageCopyrightReview.Decision.APPROVED,
            review_note=(
                review_note
                or "Telif ve kullanım koşulları incelendi."
            ),
        )

        self.candidate.refresh_from_db()

    def create_policy_evaluation(self, decision):
        """
        Belirli bir politika kararını test etmek için
        değiştirilemeyen değerlendirme kaydı oluşturur.
        """
        return ImageLicensePolicyEvaluation.objects.create(
            image_candidate=self.candidate,
            policy_code="cc-by-sa-4.0",
            policy_version=POLICY_VERSION,
            decision=decision,
            commercial_use_allowed=True,
            modification_allowed=True,
            attribution_required=True,
            reasons=["Test değerlendirmesi."],
            metadata_snapshot=(
                self.candidate.get_rights_metadata_snapshot()
            ),
        )

    def create_accept_verification(self):
        return ImageRightsVerification.objects.create(
            image_candidate=self.candidate,
            decision=ImageRightsVerification.Decision.ACCEPT,
            verifier_name="test-verifier",
            verifier_version="1.0",
            policy_version="1.0",
            metadata_snapshot=self.candidate.get_rights_metadata_snapshot(),
            evidence_snapshot=[],
            checks={},
            reasons=[],
        )

    def test_explicit_approved_review_is_required_when_all_other_gates_pass(self):
        self.create_policy_evaluation(
            ImageLicensePolicyEvaluation.Decision.ACCEPT
        )
        self.create_accept_verification()
        self.candidate.copyright_reviews.all().delete()

        # Policy ACCEPT, technical ACCEPT, permissions, metadata and
        # candidate status are all valid; only the human review is absent.
        self.assertEqual(
            self.candidate.copyright_status,
            ImageCandidate.CopyrightStatus.APPROVED,
        )
        self.assertFalse(self.candidate.is_eligible_for_export)

    def test_latest_rejection_blocks_export_after_previous_approval(self):
        self.create_policy_evaluation(
            ImageLicensePolicyEvaluation.Decision.ACCEPT
        )
        self.create_accept_verification()
        review_image_copyright(
            image_candidate=self.candidate,
            reviewed_by=self.reviewer,
            decision=ImageCopyrightReview.Decision.REJECTED,
            review_note="Yeni incelemede kullanım riski tespit edildi.",
        )
        self.candidate.refresh_from_db()
        self.assertFalse(self.candidate.is_eligible_for_export)

    def test_review_decision_blocks_export_even_with_human_approval(self):
        """
        İnsan onayı, REVIEW kararını ACCEPT'e dönüştürmemelidir.
        """
        self.candidate.license_name = "CC BY-ND 4.0"
        self.candidate.license_code = "CC BY-ND 4.0"
        self.candidate.license_url = (
            "https://creativecommons.org/licenses/by-nd/4.0/"
        )

        self.candidate.save(
            update_fields=[
                "license_name",
                "license_code",
                "license_url",
            ]
        )

        self.create_real_review(
            review_note="ND lisansının kullanım koşulları incelendi.",
        )

        self.assertEqual(
            self.candidate.copyright_status,
            ImageCandidate.CopyrightStatus.APPROVED,
        )

        latest_policy = (
            self.candidate.license_policy_evaluations.first()
        )

        self.assertEqual(
            latest_policy.decision,
            ImageLicensePolicyEvaluation.Decision.REVIEW,
        )

        self.assertFalse(self.candidate.is_eligible_for_export)

    def test_accept_policy_without_rights_verification_blocks_export(self):
        """
        Politika ACCEPT ve insan onayı tek başına yeterli değildir.

        Güncel ImageRightsVerification ACCEPT kaydı ve kanıt
        eşleşmesi olmadan görsel dışa aktarılamaz.
        """
        self.create_policy_evaluation(
            ImageLicensePolicyEvaluation.Decision.ACCEPT
        )

        self.assertFalse(self.candidate.is_eligible_for_export)

    def test_reject_policy_decision_blocks_export(self):
        self.create_policy_evaluation(
            ImageLicensePolicyEvaluation.Decision.REJECT
        )

        self.assertFalse(self.candidate.is_eligible_for_export)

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

    def test_modification_permission_must_be_true(self):
        self.candidate.modification_allowed = None

        self.assertFalse(self.candidate.is_eligible_for_export)

        self.candidate.modification_allowed = False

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

        self.assertFalse(self.candidate.is_eligible_for_export)

        self.create_real_review(
            review_note=(
                "Atıf gerektirmeyen lisans koşulları incelendi."
            ),
        )

        self.assertFalse(self.candidate.is_eligible_for_export)

    def test_permission_evidence_does_not_bypass_review_decision(self):
        self.candidate.license_name = ""
        self.candidate.license_code = ""
        self.candidate.license_url = ""
        self.candidate.permission_evidence_url = (
            "https://example.com/permission-document"
        )

        self.assertFalse(self.candidate.is_eligible_for_export)

        self.create_real_review(
            review_note="İzin belgesi insan tarafından incelendi.",
        )

        self.assertFalse(self.candidate.is_eligible_for_export)

    def test_approved_review_record_is_required(self):
        self.candidate.copyright_reviews.all().delete()

        self.assertFalse(self.candidate.is_eligible_for_export)

    def test_metadata_change_invalidates_previous_approval(self):
        self.candidate.license_name = "Different license"

        self.assertFalse(self.candidate.is_eligible_for_export)

    def test_metadata_change_invalidates_policy_evaluation(self):
        self.create_policy_evaluation(
            ImageLicensePolicyEvaluation.Decision.ACCEPT
        )

        self.candidate.license_name = "Different license"

        self.assertFalse(self.candidate.is_eligible_for_export)

    def test_non_staff_user_cannot_review_image(self):
        normal_user = get_user_model().objects.create_user(
            username="normal-user",
            password="test-password",
            is_active=True,
            is_staff=False,
        )

        with self.assertRaises(Exception):
            review_image_copyright(
                image_candidate=self.candidate,
                reviewed_by=normal_user,
                decision=ImageCopyrightReview.Decision.APPROVED,
                review_note="Yetki kontrolü testi.",
            )

    def test_inactive_staff_user_cannot_review_image(self):
        inactive_staff = get_user_model().objects.create_user(
            username="inactive-staff",
            password="test-password",
            is_active=False,
            is_staff=True,
        )

        with self.assertRaises(Exception):
            review_image_copyright(
                image_candidate=self.candidate,
                reviewed_by=inactive_staff,
                decision=ImageCopyrightReview.Decision.APPROVED,
                review_note="Yetki kontrolü testi.",
            )
    def test_old_policy_version_blocks_export(self):
        ImageLicensePolicyEvaluation.objects.create(
            image_candidate=self.candidate,
            policy_code="cc-by-sa-4.0",
            policy_version="0.0.0",
            decision=ImageLicensePolicyEvaluation.Decision.ACCEPT,
            commercial_use_allowed=True,
            modification_allowed=True,
            attribution_required=True,
            reasons=["Eski politika sürümü testi."],
            metadata_snapshot=self.candidate.get_rights_metadata_snapshot(),
        )

        self.assertFalse(self.candidate.is_eligible_for_export)