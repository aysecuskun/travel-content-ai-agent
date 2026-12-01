
"""Orchestrate Wikimedia image search, rights evidence collection and verification."""

from django.utils import timezone

from apps.catalog.models import (
    ImageCandidate,
    ImageRightsEvidence,
    ImageSearchRun,
)

from .candidate_persister import persist_wikimedia_candidates
from .rights_evidence_collector import collect_wikimedia_rights_evidence
from .rights_verification_service import verify_image_rights
from .wikimedia_client import (
    WikimediaClientError,
    WikimediaCommonsClient,
)


class ImageSearchServiceError(Exception):
    """Raised when a Wikimedia image search workflow fails."""


def _collect_candidate_rights_evidence(candidates):
    """Collect evidence and verify rights independently for each candidate."""

    results = {
        "candidates_checked": 0,
        "successful_collections": 0,
        "failed_collections": 0,
        "verification_attempted": 0,
        "successful_verifications": 0,
        "failed_verifications": 0,
        "decisions": {
            "accept": 0,
            "review": 0,
            "reject": 0,
            "other": 0,
        },
        "verifications": [],
        "errors": [],
    }

    for candidate in candidates:
        results["candidates_checked"] += 1

        # Step 1: Collect evidence.
        try:
            collection_result = collect_wikimedia_rights_evidence(
                candidate
            )

            evidence_ids = [
                collection_result.get("provider_evidence_id"),
                collection_result.get("source_page_evidence_id"),
            ]

            evidence_ids = [
                evidence_id
                for evidence_id in evidence_ids
                if evidence_id is not None
            ]

            collected_count = ImageRightsEvidence.objects.filter(
                pk__in=evidence_ids,
                collection_status=(
                    ImageRightsEvidence.CollectionStatus.COLLECTED
                ),
            ).count()

            if len(evidence_ids) == 2 and collected_count == 2:
                results["successful_collections"] += 1
            else:
                results["failed_collections"] += 1
                results["errors"].append({
                    "candidate_id": candidate.pk,
                    "stage": "evidence_collection",
                    "error": "Hak kanıtlarının tamamı toplanamadı.",
                })

        except Exception as exc:
            results["failed_collections"] += 1
            results["errors"].append({
                "candidate_id": candidate.pk,
                "stage": "evidence_collection",
                "error": str(exc)[:1000],
            })

        # Step 2: Verify rights even if evidence collection was incomplete.
        results["verification_attempted"] += 1

        try:
            verification = verify_image_rights(candidate)

            decision = str(verification.decision).casefold()

            if decision in results["decisions"]:
                results["decisions"][decision] += 1
            else:
                results["decisions"]["other"] += 1

            results["successful_verifications"] += 1

            results["verifications"].append({
                "candidate_id": candidate.pk,
                "verification_id": verification.pk,
                "decision": verification.decision,
            })

        except Exception as exc:
            results["failed_verifications"] += 1
            results["errors"].append({
                "candidate_id": candidate.pk,
                "stage": "rights_verification",
                "error": str(exc)[:1000],
            })

    return results


def run_wikimedia_image_search(search_run, client=None):
    """Search Wikimedia, persist candidates, collect evidence and verify rights."""

    if not isinstance(search_run, ImageSearchRun):
        raise TypeError(
            "search_run bir ImageSearchRun nesnesi olmalıdır."
        )

    if not search_run.pk:
        raise ValueError(
            "Kaydedilmemiş bir ImageSearchRun kullanılamaz."
        )

    search_run.refresh_from_db(fields=["status", "provider"])

    if search_run.status == ImageSearchRun.Status.RUNNING:
        raise ValueError(
            "Bu görsel araması zaten çalışıyor."
        )

    if search_run.provider != ImageSearchRun.Provider.WIKIMEDIA:
        raise ValueError(
            "Bu servis yalnızca Wikimedia aramaları için kullanılabilir."
        )

    query = (search_run.search_query or "").strip()

    if not query:
        raise ValueError("Görsel arama sorgusu boş olamaz.")

    requested_count = search_run.requested_count

    if (
        not isinstance(requested_count, int)
        or isinstance(requested_count, bool)
        or not 1 <= requested_count <= 50
    ):
        raise ValueError(
            "requested_count 1 ile 50 arasında olmalıdır."
        )

    search_run.status = ImageSearchRun.Status.RUNNING
    search_run.started_at = timezone.now()
    search_run.completed_at = None
    search_run.results_count = 0
    search_run.error_message = ""
    search_run.save(update_fields=[
        "status",
        "started_at",
        "completed_at",
        "results_count",
        "error_message",
    ])

    try:
        if client is None:
            client = WikimediaCommonsClient()

        provider_results = client.search_images(
            query,
            limit=requested_count,
        )

        persistence_result = persist_wikimedia_candidates(
            search_run,
            provider_results,
        )

        candidates = ImageCandidate.objects.filter(
            search_run=search_run,
        ).order_by("pk")

        total_persisted = candidates.count()

        evidence_result = _collect_candidate_rights_evidence(
            candidates
        )

        search_run.status = ImageSearchRun.Status.COMPLETED
        search_run.results_count = total_persisted
        search_run.completed_at = timezone.now()
        search_run.error_message = ""
        search_run.save(update_fields=[
            "status",
            "results_count",
            "completed_at",
            "error_message",
        ])

        return {
            "search_run_id": search_run.pk,
            "status": search_run.status,
            "results_count": total_persisted,
            "created": persistence_result["created"],
            "updated": persistence_result["updated"],
            "total_persisted": total_persisted,
            "rights_evidence": evidence_result,
        }

    except Exception as exc:
        search_run.status = ImageSearchRun.Status.FAILED
        search_run.completed_at = timezone.now()
        search_run.error_message = str(exc)[:2000]
        search_run.save(update_fields=[
            "status",
            "completed_at",
            "error_message",
        ])

        if isinstance(exc, WikimediaClientError):
            raise ImageSearchServiceError(
                "Wikimedia görsel araması başarısız oldu."
            ) from exc

        raise
