
import hashlib
import socket
from io import BytesIO
from unittest.mock import Mock, patch

import requests
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from PIL import Image

from apps.catalog.models import (
    DiscoveryRun,
    ImageCandidate,
    ImageSearchRun,
)
from apps.catalog.services.images.image_downloader import (
    ImageDownloadError,
    download_wikimedia_image,
)


class WikimediaImageDownloaderTests(TestCase):

    def setUp(self):
        self.discovery_run = DiscoveryRun.objects.create(
            name="Galata Kulesi görsel indirme testi",
        )

        self.search_run = ImageSearchRun.objects.create(
            discovery_run=self.discovery_run,
            provider=ImageSearchRun.Provider.WIKIMEDIA,
            search_query="Galata Tower",
            requested_count=10,
        )

        self.candidate = ImageCandidate.objects.create(
            search_run=self.search_run,
            provider_image_id="galata-123",
            image_url="https://upload.wikimedia.org/example.jpg",
            thumbnail_url="https://upload.wikimedia.org/thumb/example.jpg",
            source_page_url="https://commons.wikimedia.org/wiki/File:Example.jpg",
            title="File:Galata Tower.jpg",
            photographer_name="Example Photographer",
            license_code="CC BY-SA 4.0",
            license_name="Creative Commons Attribution-Share Alike 4.0",
            license_url="https://creativecommons.org/licenses/by-sa/4.0/",
        )

    def make_image(self, image_format="JPEG", size=(100, 80)):
        buffer = BytesIO()

        image = Image.new(
            "RGB",
            size,
            color=(120, 150, 180),
        )
        image.save(buffer, format=image_format)

        return buffer.getvalue()

    def make_response(self, content, headers=None, status_code=200):
        response = Mock()
        response.status_code = status_code
        response.headers = headers or {
            "Content-Length": str(len(content)),
            "Content-Type": "image/jpeg",
        }
        response.is_redirect = False
        response.iter_content.return_value = [
            content[index:index + 1024]
            for index in range(0, len(content), 1024)
        ]
        response.raise_for_status.return_value = None
        return response

    def make_session(self, response):
        session = Mock()
        session.get.return_value = response
        return session

    @patch(
        "apps.catalog.services.images.image_downloader._validate_public_dns"
    )
    def test_image_url_change_during_download_prevents_file_storage(
        self,
        mock_dns,
    ):
        content = self.make_image()
        response = self.make_response(content)

        changed_url = (
            "https://upload.wikimedia.org/changed-example.jpg"
        )

        session = Mock()

        def update_url_and_return_response(*args, **kwargs):
            # Ağ isteği devam ederken başka bir işlem URL'yi değiştiriyor.
            ImageCandidate.objects.filter(
                pk=self.candidate.pk
            ).update(image_url=changed_url)

            return response

        session.get.side_effect = update_url_and_return_response

        with self.assertRaisesMessage(
            ImageDownloadError,
            "Görsel indirilirken kaynak URL değişti.",
        ):
            download_wikimedia_image(
                self.candidate,
                session=session,
            )

        self.candidate.refresh_from_db()

        self.assertEqual(
            self.candidate.image_url,
            changed_url,
        )

        self.assertFalse(self.candidate.image_file)
        self.assertIsNone(self.candidate.width)
        self.assertIsNone(self.candidate.height)
        self.assertEqual(self.candidate.file_format, "")
        self.assertEqual(self.candidate.file_hash_sha256, "")

        response.close.assert_called_once()

    @patch(
        "apps.catalog.services.images.image_downloader._validate_public_dns"
    )
    def test_successful_jpeg_download(self, mock_dns):
        content = self.make_image("JPEG")
        response = self.make_response(content)
        session = self.make_session(response)

        result = download_wikimedia_image(
            self.candidate,
            session=session,
        )

        self.candidate.refresh_from_db()

        self.assertTrue(self.candidate.image_file)
        self.assertEqual(self.candidate.width, 100)
        self.assertEqual(self.candidate.height, 80)
        self.assertEqual(self.candidate.file_format, "jpeg")
        self.assertEqual(
            self.candidate.file_hash_sha256,
            hashlib.sha256(content).hexdigest(),
        )
        self.assertEqual(result["candidate_id"], self.candidate.pk)
        self.assertEqual(
            result["sha256"],
            hashlib.sha256(content).hexdigest(),
        )
        self.assertTrue(
            self.candidate.image_file.storage.exists(
                self.candidate.image_file.name
            )
        )

        response.close.assert_called_once()
        mock_dns.assert_called_once_with("upload.wikimedia.org")

    @patch(
        "apps.catalog.services.images.image_downloader._validate_public_dns"
    )
    def test_successful_png_download(self, mock_dns):
        content = self.make_image("PNG")
        response = self.make_response(content)
        session = self.make_session(response)

        result = download_wikimedia_image(
            self.candidate,
            session=session,
        )

        self.candidate.refresh_from_db()

        self.assertEqual(self.candidate.file_format, "png")
        self.assertEqual(result["file_format"], "png")
        self.assertEqual(self.candidate.width, 100)
        self.assertEqual(self.candidate.height, 80)

    @patch(
        "apps.catalog.services.images.image_downloader._validate_public_dns"
    )
    def test_successful_webp_download(self, mock_dns):
        content = self.make_image("WEBP")
        response = self.make_response(content)
        session = self.make_session(response)

        result = download_wikimedia_image(
            self.candidate,
            session=session,
        )

        self.candidate.refresh_from_db()

        self.assertEqual(self.candidate.file_format, "webp")
        self.assertEqual(result["file_format"], "webp")

    @patch(
        "apps.catalog.services.images.image_downloader._validate_public_dns"
    )
    def test_copyright_and_selection_fields_are_not_changed(self, mock_dns):
        self.candidate.copyright_status = (
            ImageCandidate.CopyrightStatus.PENDING
        )
        self.candidate.commercial_use_allowed = None
        self.candidate.modification_allowed = None
        self.candidate.selected_for_use = False
        self.candidate.copyright_review_note = "İnceleme bekliyor"
        self.candidate.save()

        content = self.make_image()
        response = self.make_response(content)
        session = self.make_session(response)

        download_wikimedia_image(
            self.candidate,
            session=session,
        )

        self.candidate.refresh_from_db()

        self.assertEqual(
            self.candidate.copyright_status,
            ImageCandidate.CopyrightStatus.PENDING,
        )
        self.assertIsNone(self.candidate.commercial_use_allowed)
        self.assertIsNone(self.candidate.modification_allowed)
        self.assertFalse(self.candidate.selected_for_use)
        self.assertEqual(
            self.candidate.copyright_review_note,
            "İnceleme bekliyor",
        )

    def test_invalid_candidate_type_is_rejected(self):
        with self.assertRaises(TypeError):
            download_wikimedia_image(object())

    def test_unsaved_candidate_is_rejected(self):
        candidate = ImageCandidate(
            search_run=self.search_run,
            image_url="https://upload.wikimedia.org/example.jpg",
        )

        with self.assertRaises(ValueError):
            download_wikimedia_image(candidate)

    def test_non_wikimedia_provider_is_rejected(self):
        self.search_run.provider = ImageSearchRun.Provider.PIXABAY
        self.search_run.save()

        with self.assertRaises(ImageDownloadError):
            download_wikimedia_image(self.candidate)

    def test_already_downloaded_candidate_is_rejected(self):
        self.candidate.image_file = SimpleUploadedFile(
            "existing.jpg",
            self.make_image(),
            content_type="image/jpeg",
        )
        self.candidate.save()

        session = Mock()

        with self.assertRaises(ImageDownloadError):
            download_wikimedia_image(
                self.candidate,
                session=session,
            )

        session.get.assert_not_called()

    def test_http_url_is_rejected(self):
        self.candidate.image_url = (
            "http://upload.wikimedia.org/example.jpg"
        )
        self.candidate.save()

        session = Mock()

        with self.assertRaises(ImageDownloadError):
            download_wikimedia_image(
                self.candidate,
                session=session,
            )

        session.get.assert_not_called()

    def test_untrusted_host_is_rejected(self):
        self.candidate.image_url = "https://example.com/image.jpg"
        self.candidate.save()

        session = Mock()

        with self.assertRaises(ImageDownloadError):
            download_wikimedia_image(
                self.candidate,
                session=session,
            )

        session.get.assert_not_called()

    def test_url_with_credentials_is_rejected(self):
        self.candidate.image_url = (
            "https://user:password@upload.wikimedia.org/example.jpg"
        )
        self.candidate.save()

        session = Mock()

        with self.assertRaises(ImageDownloadError):
            download_wikimedia_image(
                self.candidate,
                session=session,
            )

        session.get.assert_not_called()

    def test_private_ip_is_rejected(self):
        from apps.catalog.services.images.image_downloader import (
            _validate_public_dns,
        )

        with patch(
            "apps.catalog.services.images.image_downloader.socket.getaddrinfo",
            return_value=[
                (
                    socket.AF_INET,
                    socket.SOCK_STREAM,
                    6,
                    "",
                    ("127.0.0.1", 443),
                )
            ],
        ):
            with self.assertRaises(ImageDownloadError):
                _validate_public_dns("upload.wikimedia.org")

    @patch(
        "apps.catalog.services.images.image_downloader._validate_public_dns"
    )
    def test_empty_response_is_rejected(self, mock_dns):
        response = self.make_response(b"")
        response.headers = {"Content-Length": "0"}
        session = self.make_session(response)

        with self.assertRaises(ImageDownloadError):
            download_wikimedia_image(
                self.candidate,
                session=session,
            )

        self.candidate.refresh_from_db()
        self.assertFalse(self.candidate.image_file)

    @patch(
        "apps.catalog.services.images.image_downloader._validate_public_dns"
    )
    def test_corrupt_image_is_rejected(self, mock_dns):
        content = b"this is not an image"
        response = self.make_response(content)
        session = self.make_session(response)

        with self.assertRaises(ImageDownloadError):
            download_wikimedia_image(
                self.candidate,
                session=session,
            )

        self.candidate.refresh_from_db()
        self.assertFalse(self.candidate.image_file)
        self.assertEqual(self.candidate.file_hash_sha256, "")

    @patch(
        "apps.catalog.services.images.image_downloader._validate_public_dns"
    )
    def test_unsupported_svg_content_is_rejected(self, mock_dns):
        content = (
            b'<svg xmlns="http://www.w3.org/2000/svg">'
            b'<rect width="10" height="10"/></svg>'
        )
        response = self.make_response(content)
        session = self.make_session(response)

        with self.assertRaises(ImageDownloadError):
            download_wikimedia_image(
                self.candidate,
                session=session,
            )

        self.candidate.refresh_from_db()
        self.assertFalse(self.candidate.image_file)

    @patch(
        "apps.catalog.services.images.image_downloader._validate_public_dns"
    )
    def test_declared_file_size_limit_is_enforced(self, mock_dns):
        response = self.make_response(b"small")
        response.headers = {
            "Content-Length": str(16 * 1024 * 1024),
        }
        session = self.make_session(response)

        with self.assertRaises(ImageDownloadError):
            download_wikimedia_image(
                self.candidate,
                session=session,
            )

        self.candidate.refresh_from_db()
        self.assertFalse(self.candidate.image_file)

    @patch(
        "apps.catalog.services.images.image_downloader._validate_public_dns"
    )
    def test_streamed_file_size_limit_is_enforced(self, mock_dns):
        from apps.catalog.services.images.image_downloader import (
            MAX_DOWNLOAD_BYTES,
        )

        response = self.make_response(b"x")
        response.headers = {}

        response.iter_content.return_value = [
            b"x" * (MAX_DOWNLOAD_BYTES // 2),
            b"x" * (MAX_DOWNLOAD_BYTES // 2),
            b"x",
        ]

        session = self.make_session(response)

        with self.assertRaises(ImageDownloadError):
            download_wikimedia_image(
                self.candidate,
                session=session,
            )

        self.candidate.refresh_from_db()
        self.assertFalse(self.candidate.image_file)

    @patch(
        "apps.catalog.services.images.image_downloader._validate_public_dns"
    )
    def test_oversized_image_dimensions_are_rejected(self, mock_dns):
        content = self.make_image(
            "JPEG",
            size=(10, 10),
        )

        response = self.make_response(content)
        session = self.make_session(response)

        with patch(
            "apps.catalog.services.images.image_downloader.MAX_IMAGE_PIXELS",
            50,
        ):
            with self.assertRaises(ImageDownloadError):
                download_wikimedia_image(
                    self.candidate,
                    session=session,
                )

        self.candidate.refresh_from_db()
        self.assertFalse(self.candidate.image_file)

    @patch(
        "apps.catalog.services.images.image_downloader._validate_public_dns"
    )
    def test_redirect_to_untrusted_host_is_rejected(self, mock_dns):
        response = self.make_response(b"")
        response.is_redirect = True
        response.headers = {
            "Location": "https://example.com/image.jpg",
        }

        session = self.make_session(response)

        with self.assertRaises(ImageDownloadError):
            download_wikimedia_image(
                self.candidate,
                session=session,
            )

        self.assertEqual(session.get.call_count, 1)

    @patch(
        "apps.catalog.services.images.image_downloader._validate_public_dns"
    )
    def test_redirect_to_http_is_rejected(self, mock_dns):
        response = self.make_response(b"")
        response.is_redirect = True
        response.headers = {
            "Location": "http://upload.wikimedia.org/image.jpg",
        }

        session = self.make_session(response)

        with self.assertRaises(ImageDownloadError):
            download_wikimedia_image(
                self.candidate,
                session=session,
            )

        self.assertEqual(session.get.call_count, 1)

    @patch(
        "apps.catalog.services.images.image_downloader._validate_public_dns"
    )
    def test_redirect_to_allowed_host_is_followed(self, mock_dns):
        content = self.make_image()

        redirect_response = self.make_response(b"")
        redirect_response.is_redirect = True
        redirect_response.headers = {
            "Location": "/commons/example.jpg",
        }

        final_response = self.make_response(content)

        session = Mock()
        session.get.side_effect = [
            redirect_response,
            final_response,
        ]

        result = download_wikimedia_image(
            self.candidate,
            session=session,
        )

        self.assertEqual(session.get.call_count, 2)
        self.assertEqual(result["file_format"], "jpeg")

    @patch(
        "apps.catalog.services.images.image_downloader._validate_public_dns"
    )
    def test_http_error_includes_status_code_and_does_not_store_file(
        self,
        mock_dns,
    ):
        response = self.make_response(
            b"",
            status_code=403,
        )
        response.raise_for_status.side_effect = requests.HTTPError(
            "HTTP error"
        )
        session = self.make_session(response)

        with self.assertRaisesMessage(
            ImageDownloadError,
            "HTTP 403",
        ):
            download_wikimedia_image(
                self.candidate,
                session=session,
            )

        self.candidate.refresh_from_db()
        self.assertFalse(self.candidate.image_file)
        response.close.assert_called_once()

    @patch(
        "apps.catalog.services.images.image_downloader._validate_public_dns"
    )
    def test_file_hash_is_deterministic(self, mock_dns):
        content = self.make_image()
        expected_hash = hashlib.sha256(content).hexdigest()

        response = self.make_response(content)
        session = self.make_session(response)

        result = download_wikimedia_image(
            self.candidate,
            session=session,
        )

        self.assertEqual(result["sha256"], expected_hash)

    @patch(
        "apps.catalog.services.images.image_downloader._validate_public_dns"
    )
    def test_candidate_metadata_is_saved_only_after_validation(self, mock_dns):
        content = b"invalid image data"
        response = self.make_response(content)
        session = self.make_session(response)

        with self.assertRaises(ImageDownloadError):
            download_wikimedia_image(
                self.candidate,
                session=session,
            )

        self.candidate.refresh_from_db()

        self.assertFalse(self.candidate.image_file)
        self.assertIsNone(self.candidate.width)
        self.assertIsNone(self.candidate.height)
        self.assertEqual(self.candidate.file_format, "")
        self.assertEqual(self.candidate.file_hash_sha256, "")
