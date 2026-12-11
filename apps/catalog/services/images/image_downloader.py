"""Safely download and store Wikimedia image candidates."""

import hashlib
import ipaddress
import logging
import socket
import warnings
from io import BytesIO
from urllib.parse import urljoin, urlparse

import requests
from django.core.files.base import ContentFile
from django.db import transaction
from PIL import Image, UnidentifiedImageError

from apps.catalog.models import ImageCandidate


logger = logging.getLogger(__name__)


ALLOWED_HOSTS = {"upload.wikimedia.org"}

ALLOWED_FORMATS = {
    "JPEG": "jpg",
    "PNG": "png",
    "WEBP": "webp",
}

USER_AGENT = (
    "TravelContentAIAgent/0.1 "
    "(https://github.com/aysecuskun/travel-content-ai-agent)"
)

MAX_DOWNLOAD_BYTES = 15 * 1024 * 1024
MAX_IMAGE_PIXELS = 40_000_000
MAX_REDIRECTS = 3

REQUEST_TIMEOUT = (5, 20)
CHUNK_SIZE = 64 * 1024


class ImageDownloadError(Exception):
    """Raised when an image cannot be safely downloaded or stored."""


def _validate_url(url):
    """Allow only HTTPS URLs on the Wikimedia upload host."""
    try:
        parsed = urlparse(url)
        port = parsed.port
    except (TypeError, ValueError) as exc:
        raise ImageDownloadError(
            "Görsel URL adresi geçersiz."
        ) from exc

    if (
        parsed.scheme != "https"
        or parsed.hostname not in ALLOWED_HOSTS
        or parsed.username is not None
        or parsed.password is not None
        or port not in (None, 443)
        or not parsed.path
    ):
        raise ImageDownloadError(
            "Görsel URL adresine izin verilmiyor."
        )

    return parsed


def _validate_public_dns(hostname):
    """
    Reject private, local and reserved IP addresses.

    This is a defense-in-depth DNS preflight check. It does not
    completely prevent DNS rebinding because the HTTP client performs
    its own DNS resolution when opening the connection.

    Production deployments must also restrict outbound network access.
    """
    try:
        addresses = socket.getaddrinfo(
            hostname,
            443,
            type=socket.SOCK_STREAM,
        )
    except socket.gaierror as exc:
        raise ImageDownloadError(
            "Görsel sunucusunun DNS kaydı çözülemedi."
        ) from exc

    if not addresses:
        raise ImageDownloadError(
            "Görsel sunucusunun IP adresi bulunamadı."
        )

    for address in addresses:
        try:
            ip = ipaddress.ip_address(address[4][0])
        except (ValueError, IndexError, TypeError) as exc:
            raise ImageDownloadError(
                "Görsel sunucusunun IP adresi geçersiz."
            ) from exc

        if not ip.is_global:
            raise ImageDownloadError(
                "Yerel veya özel IP adresine erişim engellendi."
            )


def _request_image(session, initial_url):
    """Fetch a response while validating every redirect."""
    current_url = initial_url

    for redirect_number in range(MAX_REDIRECTS + 1):
        parsed = _validate_url(current_url)
        _validate_public_dns(parsed.hostname)

        try:
            response = session.get(
                current_url,
                headers={"User-Agent": USER_AGENT},
                stream=True,
                timeout=REQUEST_TIMEOUT,
                allow_redirects=False,
            )
        except requests.RequestException as exc:
            raise ImageDownloadError(
                "Görsel sunucusuna erişilemedi."
            ) from exc

        if response.is_redirect:
            location = response.headers.get("Location")
            response.close()

            if not location or redirect_number >= MAX_REDIRECTS:
                raise ImageDownloadError(
                    "Görsel yönlendirme sınırı aşıldı."
                )

            current_url = urljoin(current_url, location)
            continue

        try:
            response.raise_for_status()
        except requests.RequestException as exc:
            status_code = getattr(response, "status_code", None)
            response.close()

            message = "Görsel sunucusu HTTP hatası döndürdü."

            if status_code is not None:
                message = (
                    f"Görsel sunucusu HTTP hatası döndürdü "
                    f"(HTTP {status_code})."
                )

            raise ImageDownloadError(message) from exc

        return response

    raise ImageDownloadError(
        "Görsel yönlendirmesi tamamlanamadı."
    )


def _read_limited_content(response):
    """Read the response without exceeding the configured byte limit."""
    content_length = response.headers.get("Content-Length")

    if content_length is not None:
        try:
            declared_size = int(content_length)
        except (TypeError, ValueError) as exc:
            raise ImageDownloadError(
                "Sunucunun bildirdiği dosya boyutu geçersiz."
            ) from exc

        if declared_size < 0 or declared_size > MAX_DOWNLOAD_BYTES:
            raise ImageDownloadError(
                "Görsel dosyası boyut sınırını aşıyor."
            )

    content = bytearray()
    digest = hashlib.sha256()

    try:
        for chunk in response.iter_content(
            chunk_size=CHUNK_SIZE
        ):
            if not chunk:
                continue

            if len(content) + len(chunk) > MAX_DOWNLOAD_BYTES:
                raise ImageDownloadError(
                    "İndirilen görsel dosyası boyut sınırını aşıyor."
                )

            content.extend(chunk)
            digest.update(chunk)

    except requests.RequestException as exc:
        raise ImageDownloadError(
            "Görsel indirilirken bağlantı hatası oluştu."
        ) from exc

    if not content:
        raise ImageDownloadError(
            "Sunucu boş bir görsel dosyası döndürdü."
        )

    return bytes(content), digest.hexdigest()


def _validate_image(content):
    """Validate actual image format, dimensions and decoded content."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter(
                "error",
                Image.DecompressionBombWarning,
            )

            with Image.open(BytesIO(content)) as image:
                image_format = image.format

                if image_format not in ALLOWED_FORMATS:
                    raise ImageDownloadError(
                        "Desteklenmeyen görsel formatı. "
                        "JPEG, PNG veya WebP gerekli."
                    )

                width, height = image.size

                if width <= 0 or height <= 0:
                    raise ImageDownloadError(
                        "Görsel boyutları geçersiz."
                    )

                if width * height > MAX_IMAGE_PIXELS:
                    raise ImageDownloadError(
                        "Görsel izin verilen piksel sınırını aşıyor."
                    )

                if getattr(image, "is_animated", False):
                    raise ImageDownloadError(
                        "Animasyonlu görseller bu sürümde desteklenmiyor."
                    )

                image.verify()

            with Image.open(BytesIO(content)) as image:
                image.load()

                if (
                    image.format != image_format
                    or image.size != (width, height)
                ):
                    raise ImageDownloadError(
                        "Görsel doğrulaması tutarsız sonuç verdi."
                    )

    except ImageDownloadError:
        raise

    except (
        UnidentifiedImageError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        OSError,
        ValueError,
    ) as exc:
        raise ImageDownloadError(
            "İndirilen dosya geçerli veya güvenli bir görsel değil."
        ) from exc

    return (
        width,
        height,
        image_format,
        ALLOWED_FORMATS[image_format],
    )


def _cleanup_stored_file(storage, stored_name):
    """Try to remove a file if database persistence fails."""
    if not stored_name:
        return

    try:
        storage.delete(stored_name)
    except Exception:
        logger.exception(
            "İndirme sonrası dosya temizlenemedi: %s",
            stored_name,
        )


def download_wikimedia_image(candidate, session=None):
    """
    Download and store one Wikimedia candidate.

    Copyright status, rights decisions and selection fields are never
    modified by this function.
    """
    if not isinstance(candidate, ImageCandidate):
        raise TypeError(
            "candidate bir ImageCandidate nesnesi olmalıdır."
        )

    if not candidate.pk:
        raise ValueError(
            "ImageCandidate önce veritabanına kaydedilmelidir."
        )

    if candidate.search_run.provider != "wikimedia":
        raise ImageDownloadError(
            "Bu indirme servisi yalnızca Wikimedia adaylarını destekler."
        )

    if candidate.image_file:
        raise ImageDownloadError(
            "Bu adayın görsel dosyası zaten indirilmiş."
        )

    if not candidate.image_url:
        raise ImageDownloadError(
            "Görsel URL adresi boş olamaz."
        )

    # İndirme boyunca kullanılacak kaynak URL'sini sabitle.
    original_image_url = candidate.image_url

    owns_session = session is None

    if owns_session:
        session = requests.Session()
        session.trust_env = False

    response = None
    stored_name = None
    storage = None

    try:
        response = _request_image(
            session,
            original_image_url,
        )

        content, file_hash = _read_limited_content(response)

        width, height, image_format, extension = _validate_image(
            content
        )

        filename = f"{file_hash}.{extension}"
        content_file = ContentFile(
            content,
            name=filename,
        )

        with transaction.atomic():
            locked_candidate = (
                ImageCandidate.objects
                .select_for_update()
                .select_related("search_run")
                .get(pk=candidate.pk)
            )

            if locked_candidate.image_file:
                raise ImageDownloadError(
                    "Bu adayın görsel dosyası zaten indirilmiş."
                )

            if locked_candidate.search_run.provider != "wikimedia":
                raise ImageDownloadError(
                    "Bu indirme servisi yalnızca Wikimedia adaylarını destekler."
                )

            # İndirme sürerken kaynak URL değişmişse dosyayı kaydetme.
            if locked_candidate.image_url != original_image_url:
                raise ImageDownloadError(
                    "Görsel indirilirken kaynak URL değişti. "
                    "Dosya kaydedilmedi."
                )

            storage = locked_candidate.image_file.storage

            locked_candidate.image_file.save(
                filename,
                content_file,
                save=False,
            )

            stored_name = locked_candidate.image_file.name

            locked_candidate.width = width
            locked_candidate.height = height
            locked_candidate.file_format = image_format.lower()
            locked_candidate.file_hash_sha256 = file_hash

            locked_candidate.save(
                update_fields=[
                    "image_file",
                    "width",
                    "height",
                    "file_format",
                    "file_hash_sha256",
                    "updated_at",
                ]
            )

        candidate.image_file = locked_candidate.image_file
        candidate.width = width
        candidate.height = height
        candidate.file_format = image_format.lower()
        candidate.file_hash_sha256 = file_hash

        return {
            "candidate_id": candidate.pk,
            "file_name": candidate.image_file.name,
            "width": width,
            "height": height,
            "file_format": image_format.lower(),
            "sha256": file_hash,
        }

    except Exception:
        if storage is not None and stored_name:
            _cleanup_stored_file(
                storage,
                stored_name,
            )

        raise

    finally:
        if response is not None:
            response.close()

        if owns_session:
            session.close()