
from dataclasses import dataclass, field

from django.utils import timezone

from apps.catalog.models import DiscoveryRun
from apps.catalog.services.candidate_validator import DiscoveryCandidate
from apps.catalog.services.candidate_persister import persist_candidate


@dataclass
class DiscoveryRunResult:
    """Toplu keşif çalışmasının sonuçlarını temsil eder."""

    candidates_found: int = 0
    candidates_created: int = 0
    duplicates_found: int = 0
    failed_candidates: int = 0

    created_items: list = field(default_factory=list)
    matched_items: list = field(default_factory=list)
    reviews: list = field(default_factory=list)
    errors: list = field(default_factory=list)


def process_discovery_candidates(discovery_run, candidates):
    """
    Keşif adaylarını sırayla işler.

    Her aday bağımsız olarak doğrulanır ve kaydedilir.
    Bir aday başarısız olsa bile diğer adaylar işlenmeye devam eder.

    Her aday şu yapıda gönderilmelidir:

    {
        "candidate": {
            "name": "...",
            "item_type": "destination",
            ...
        },
        "evidences": [
            {
                "source_type": "...",
                "source_name": "...",
                ...
            }
        ]
    }
    """

    if not isinstance(discovery_run, DiscoveryRun):
        raise TypeError(
            "discovery_run, DiscoveryRun nesnesi olmalıdır."
        )

    if discovery_run.pk is None:
        raise ValueError(
            "Keşif çalışması önce veritabanına kaydedilmelidir."
        )

    if discovery_run.status not in (
        DiscoveryRun.Status.PENDING,
        DiscoveryRun.Status.RUNNING,
    ):
        raise ValueError(
            "Yalnızca bekleyen veya çalışan keşif işlemleri yürütülebilir."
        )

    result = DiscoveryRunResult()

    discovery_run.status = DiscoveryRun.Status.RUNNING
    discovery_run.started_at = timezone.now()
    discovery_run.completed_at = None

    discovery_run.save(
        update_fields=[
            "status",
            "started_at",
            "completed_at",
            "updated_at",
        ]
    )

    for candidate_data in candidates:
        result.candidates_found += 1

        try:
            if not isinstance(candidate_data, dict):
                raise TypeError(
                    "Her aday verisi bir sözlük olmalıdır."
                )

            if "candidate" not in candidate_data:
                raise ValueError(
                    "Aday verisinde 'candidate' alanı bulunmalıdır."
                )

            candidate_payload = candidate_data["candidate"]
            evidence_data = candidate_data.get("evidences", [])

            if isinstance(candidate_payload, DiscoveryCandidate):
                candidate = candidate_payload
            else:
                candidate = DiscoveryCandidate.model_validate(
                    candidate_payload
                )

            if not isinstance(evidence_data, list):
                raise TypeError(
                    "evidences alanı bir liste olmalıdır."
                )

            persistence_result = persist_candidate(
                discovery_run=discovery_run,
                candidate=candidate,
                evidences=evidence_data,
            )

            if persistence_result.status == "created":
                result.candidates_created += 1
                result.created_items.append(
                    persistence_result.catalog_item
                )

            elif persistence_result.status == "matched":
                result.duplicates_found += 1
                result.matched_items.append(
                    persistence_result.catalog_item
                )

            elif persistence_result.status == "review_required":
                result.duplicates_found += 1
                result.reviews.append(
                    persistence_result.review
                )

        except Exception as exc:
            result.failed_candidates += 1

            result.errors.append({
                "candidate": str(candidate_data),
                "error": str(exc),
            })

    discovery_run.candidates_found = result.candidates_found
    discovery_run.candidates_created = result.candidates_created
    discovery_run.duplicates_found = result.duplicates_found
    discovery_run.failed_candidates = result.failed_candidates

    discovery_run.status = DiscoveryRun.Status.COMPLETED
    discovery_run.completed_at = timezone.now()

    discovery_run.summary = (
        f"Toplam {result.candidates_found} aday işlendi. "
        f"{result.candidates_created} yeni kayıt oluşturuldu. "
        f"{result.duplicates_found} eşleşme bulundu. "
        f"{result.failed_candidates} aday işlenemedi."
    )

    discovery_run.save(
        update_fields=[
            "candidates_found",
            "candidates_created",
            "duplicates_found",
            "failed_candidates",
            "status",
            "completed_at",
            "summary",
            "updated_at",
        ]
    )

    return result
