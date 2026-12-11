
from unittest.mock import Mock, patch

from django.test import TestCase

from apps.catalog.models import (
    DiscoveryRun,
    ImageCandidate,
    ImageLicensePolicyEvaluation,
    ImageRightsEvidence,
    ImageRightsVerification,
    ImageSearchRun,
)

from apps.catalog.services.images.search_service import (
    run_wikimedia_image_search,
)

from apps.catalog.services.images.wikimedia_client import (
    WikimediaImageCandidate,
)


class ImagePipelineIntegrationTests(TestCase):
    """Integration test for the Wikimedia image-rights pipeline."""

    def setUp(self):
        self.discovery_run = DiscoveryRun.objects.create(
            name="Galata Kulesi uçtan uca görsel testi",
        )

        self.search_run = ImageSearchRun.objects.create(
            discovery_run=self.discovery_run,
            provider=ImageSearchRun.Provider.WIKIMEDIA,
            search_query="Galata Tower",
            requested_count=10,
        )

    def make_candidate(self):
        return WikimediaImageCandidate(
            provider_image_id="galata-integration-001",
            image_url=(
                "https://upload.wikimedia.org/"
                "wikipedia/commons/example.jpg"
            ),
            thumbnail_url=(
                "https://upload.wikimedia.org/"
                "wikipedia/commons/thumb/example.jpg"
            ),
            source_page_url=(
                "https://commons.wikimedia.org/wiki/"
                "File:Galata_Tower.jpg"
            ),
            title="File:Galata Tower.jpg",
            photographer_name="Test Photographer",
            rights_holder="",
            license_code="CC BY-SA 4.0",
            license_name=(
                "Creative Commons Attribution-ShareAlike 4.0"
            ),
            license_url=(
                "https://creativecommons.org/licenses/by-sa/4.0/"
            ),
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

    def make_http_response(self):
        # Bilerek basit bir Commons HTML sayfası kullanıyoruz.
        # Metadata çıkarımı eksik kalabilir; bu testin amacı
        # kanıt toplama ve doğrulama zincirinin çalışmasıdır.
        html = (
            b"<!DOCTYPE html>"
            b"<html>"
            b"<head><title>File:Galata Tower.jpg</title></head>"
            b"<body>"
            b"<h1>File:Galata Tower.jpg</h1>"
            b"<p>Galata Tower photograph.</p>"
            b"<p>Creative Commons Attribution-ShareAlike 4.0</p>"
            b"</body>"
            b"</html>"
        )

        response = Mock()
        response.status_code = 200
        response.url = (
            "https://commons.wikimedia.org/wiki/"
            "File:Galata_Tower.jpg"
        )
        response.encoding = "utf-8"
        response.headers = {
            "Content-Type": "text/html; charset=utf-8",
        }
        response.iter_content.return_value = [html]
        response.close = Mock()

        return response

    @patch(
        "apps.catalog.services.images.rights_evidence_collector."
        "requests.Session"
    )
    def test_complete_wikimedia_to_rights_verification_flow(
        self,
        mock_session_class,
    ):
        # Arrange: yalnızca dış Wikimedia API sınırı mock ediliyor.
        client = Mock()
        client.search_images.return_value = [
            self.make_candidate(),
        ]

        # Arrange: HTTP yanıtı kontrollü olarak sağlanıyor.
        response = self.make_http_response()

        session = Mock()
        session.get.return_value = response

        mock_session_class.return_value = session

        # Act: gerçek arama servisi ve iç servis zinciri çalışıyor.
        result = run_wikimedia_image_search(
            self.search_run,
            client=client,
        )

        # 1. Arama tamamlanmış olmalı.
        self.search_run.refresh_from_db()

        self.assertEqual(
            self.search_run.status,
            ImageSearchRun.Status.COMPLETED,
        )

        # 2. Aday veritabanına kaydedilmiş olmalı.
        candidate = ImageCandidate.objects.get(
            search_run=self.search_run,
            provider_image_id="galata-integration-001",
        )

        self.assertFalse(candidate.selected_for_use)

        # 3. Beş kanıt kategorisinin ayrı kayıtları bulunmalı.
        evidence_records = ImageRightsEvidence.objects.filter(
            image_candidate=candidate,
        )

        self.assertEqual(evidence_records.count(), 5)

        provider_evidence = evidence_records.get(
            evidence_type=(
                ImageRightsEvidence.EvidenceType.PROVIDER_METADATA
            ),
        )

        source_evidence = evidence_records.get(
            evidence_type=(
                ImageRightsEvidence.EvidenceType.SOURCE_PAGE
            ),
        )

        license_evidence = evidence_records.get(
            evidence_type=(
                ImageRightsEvidence.EvidenceType.LICENSE_TERMS
            ),
        )

        author_evidence = evidence_records.get(
            evidence_type=(
                ImageRightsEvidence.EvidenceType.AUTHOR_PROFILE
            ),
        )

        permission_evidence = evidence_records.get(
            evidence_type=(
                ImageRightsEvidence.EvidenceType.EXPLICIT_PERMISSION
            ),
        )

        self.assertEqual(
            provider_evidence.collection_status,
            ImageRightsEvidence.CollectionStatus.COLLECTED,
        )

        self.assertEqual(
            source_evidence.collection_status,
            ImageRightsEvidence.CollectionStatus.COLLECTED,
        )

        self.assertEqual(
            license_evidence.collection_status,
            ImageRightsEvidence.CollectionStatus.UNAVAILABLE,
        )

        self.assertEqual(
            author_evidence.collection_status,
            ImageRightsEvidence.CollectionStatus.UNAVAILABLE,
        )

        self.assertEqual(
            permission_evidence.collection_status,
            ImageRightsEvidence.CollectionStatus.UNAVAILABLE,
        )

        # 4. Toplanan kanıtların hash değerleri bulunmalı.
        self.assertTrue(provider_evidence.content_sha256)
        self.assertTrue(provider_evidence.evidence_sha256)

        self.assertTrue(source_evidence.content_sha256)
        self.assertTrue(source_evidence.evidence_sha256)

        # 5. Kaynak sayfası HTTP üzerinden alınmış olmalı.
        session.get.assert_called_once()

        self.assertFalse(
            session.get.call_args.kwargs["allow_redirects"]
        )

        # 6. Lisans politikası değerlendirmesi kaydedilmiş olmalı.
        self.assertTrue(
            ImageLicensePolicyEvaluation.objects.filter(
                image_candidate=candidate,
            ).exists()
        )

        # 7. Hak doğrulama servisi çalışmış ve denetim kaydı
        # oluşturmuş olmalı.
        verification = ImageRightsVerification.objects.get(
            image_candidate=candidate,
        )

        self.assertEqual(
            verification.decision,
            ImageRightsVerification.Decision.REVIEW,
        )

        # 8. Otomatik ACCEPT kapalı olduğu için aday
        # yayınlanabilir duruma gelmemeli.
        candidate.refresh_from_db()

        self.assertFalse(candidate.is_eligible_for_export)
        self.assertFalse(candidate.selected_for_use)

        # 9. Arama servisi sağlayıcı sınırını gerçekten çağırmış olmalı.
        client.search_images.assert_called_once()

        # Sonuç nesnesi de servis tarafından döndürülmeli.
        self.assertIsNotNone(result)
