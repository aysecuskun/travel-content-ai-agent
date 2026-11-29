
"""Orchestrate Wikimedia image search and candidate persistence."""

from django.utils import timezone

from apps.catalog.models import ImageSearchRun

from .candidate_persister import persist_wikimedia_candidates
from .wikimedia_client import (
    WikimediaClientError,
    WikimediaCommonsClient,
)


class ImageSearchServiceError(Exception):
    """Raised when an image search workflow fails."""


def run_wikimedia_image_search(search_run, client=None):
    """
    Execute a Wikimedia search for an existing ImageSearchRun.

    The function:
    - validates the search run,
    - marks it as running,
    - queries Wikimedia Commons,
    - persists returned candidates,
    - records the final status and result count.

    It never approves copyright or usage rights.
    """
    if not isinstance(search_run, ImageSearchRun):
        raise TypeError("search_run bir ImageSearchRun nesnesi olmalıdır.")

    if not search_run.pk:
        raise ValueError("ImageSearchRun önce veritabanına kaydedilmelidir.")

    if search_run.provider != ImageSearchRun.Provider.WIKIMEDIA:
        raise ValueError(
            "Bu servis yalnızca Wikimedia arama çalışmaları içindir."
        )

    query = (search_run.search_query or "").strip()

    if not query:
        raise ValueError("Arama sorgusu boş olamaz.")

    if not 1 <= search_run.requested_count <= 50:
        raise ValueError(
            "Wikimedia arama sonuç sayısı 1 ile 50 arasında olmalıdır."
        )

    if search_run.status == ImageSearchRun.Status.RUNNING:
        raise ValueError("Bu arama çalışması zaten devam ediyor.")

    search_run.status = ImageSearchRun.Status.RUNNING
    search_run.started_at = timezone.now()
    search_run.completed_at = None
    search_run.error_message = ""
    search_run.results_count = 0
    search_run.save(
        update_fields=[
            "status",
            "started_at",
            "completed_at",
            "error_message",
            "results_count",
            "updated_at",
        ]
    )

    try:
        # İstemci oluşturma da try bloğunda olmalı.
        # Böylece oluşturma hatasında kayıt RUNNING kalmaz.
        if client is None:
            client = WikimediaCommonsClient()

        candidates = client.search_images(
            query,
            limit=search_run.requested_count,
        )

        persistence_result = persist_wikimedia_candidates(
            search_run,
            candidates,
        )

        search_run.results_count = len(candidates)
        search_run.status = ImageSearchRun.Status.COMPLETED
        search_run.completed_at = timezone.now()
        search_run.error_message = ""
        search_run.save(
            update_fields=[
                "results_count",
                "status",
                "completed_at",
                "error_message",
                "updated_at",
            ]
        )

        return {
            "search_run_id": search_run.pk,
            "status": search_run.status,
            "results_count": search_run.results_count,
            "created": persistence_result["created"],
            "updated": persistence_result["updated"],
            "total_persisted": persistence_result["total"],
        }

    except Exception as exc:
        search_run.status = ImageSearchRun.Status.FAILED
        search_run.completed_at = timezone.now()
        search_run.error_message = str(exc)[:5000]
        search_run.save(
            update_fields=[
                "status",
                "completed_at",
                "error_message",
                "updated_at",
            ]
        )

        if isinstance(exc, WikimediaClientError):
            raise ImageSearchServiceError(
                f"Wikimedia araması başarısız oldu: {exc}"
            ) from exc

        raise
