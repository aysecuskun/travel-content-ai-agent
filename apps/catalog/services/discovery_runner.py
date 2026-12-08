
from dataclasses import dataclass, field

from django.db import DatabaseError, transaction
from django.db.models import F
from django.utils import timezone

from apps.catalog.models import DiscoveryRun
from apps.catalog.services.candidate_validator import DiscoveryCandidate
from apps.catalog.services.candidate_persister import persist_candidate
from apps.catalog.services.scoring import score_catalog_item


class DiscoveryRunStateError(RuntimeError):
    """Keşif çalışmasının durumuyla ilgili sistemsel hata."""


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


def _increment_run_counters(
    discovery_run_id,
    *,
    candidates_found=0,
    candidates_created=0,
    duplicates_found=0,
    failed_candidates=0,
):
    """Run sayaçlarını atomik olarak artırır."""

    updates = {
        "updated_at": timezone.now(),
    }

    counter_values = {
        "candidates_found": candidates_found,
        "candidates_created": candidates_created,
        "duplicates_found": duplicates_found,
        "failed_candidates": failed_candidates,
    }

    for field_name, increment in counter_values.items():
        if increment:
            updates[field_name] = F(field_name) + increment

    updated_count = DiscoveryRun.objects.filter(
        pk=discovery_run_id,
        status=DiscoveryRun.Status.RUNNING,
    ).update(**updates)

    if updated_count != 1:
        raise DiscoveryRunStateError(
            "Keşif çalışmasının sayaçları güncellenemedi. "
            "Run artık RUNNING durumunda olmayabilir."
        )


def _build_run_summary(result):
    """Run sonuç özetini oluşturur."""

    return (
        f"Toplam {result.candidates_found} aday işlendi. "
        f"{result.candidates_created} yeni kayıt oluşturuldu. "
        f"{result.duplicates_found} eşleşme bulundu. "
        f"{result.failed_candidates} aday işlenemedi."
    )


def _mark_run_failed(discovery_run_id, error_message):
    """Beklenmeyen genel hata durumunda Run'ı FAILED yapar."""

    now = timezone.now()

    DiscoveryRun.objects.filter(
        pk=discovery_run_id,
        status=DiscoveryRun.Status.RUNNING,
    ).update(
        status=DiscoveryRun.Status.FAILED,
        completed_at=now,
        summary=(
            "Keşif çalışması beklenmeyen bir hatayla sonlandı: "
            f"{error_message}"
        ),
        updated_at=now,
    )


def start_discovery_run(discovery_run):
    """
    Run'ı PENDING durumundan RUNNING durumuna atomik olarak geçirir.

    Bu fonksiyon Search/Evaluate/Extract gibi pahalı dış işlemlerden önce
    çağrılabilir. Koşullu UPDATE, aynı Run'ı iki işlemin sahiplenmesini önler.
    """
    if not isinstance(discovery_run, DiscoveryRun):
        raise TypeError(
            "discovery_run, DiscoveryRun nesnesi olmalıdır."
        )

    if discovery_run.pk is None:
        raise ValueError(
            "Keşif çalışması önce veritabanına kaydedilmelidir."
        )

    started_at = timezone.now()

    with transaction.atomic():
        updated_count = DiscoveryRun.objects.filter(
            pk=discovery_run.pk,
            status=DiscoveryRun.Status.PENDING,
        ).update(
            status=DiscoveryRun.Status.RUNNING,
            started_at=started_at,
            completed_at=None,
            candidates_found=0,
            candidates_created=0,
            duplicates_found=0,
            failed_candidates=0,
            summary="",
            updated_at=started_at,
        )

    if updated_count != 1:
        raise ValueError(
            "Bu keşif çalışması başlatılamadı. "
            "Yalnızca PENDING durumundaki Run'lar başlatılabilir."
        )

    discovery_run.refresh_from_db()
    return discovery_run


def release_discovery_run(discovery_run_id):
    """
    Aday işleme başlamadan önceki bir hata durumunda Run sahipliğini bırakır.

    Yalnızca henüz sayaçları değişmemiş RUNNING kayıtları PENDING'e döner.
    Aday işleme başladıktan sonraki hatalar Discovery Runner tarafından FAILED
    olarak yönetilir ve bu fonksiyon onları geri almaz.
    """
    released_at = timezone.now()

    updated_count = DiscoveryRun.objects.filter(
        pk=discovery_run_id,
        status=DiscoveryRun.Status.RUNNING,
        candidates_found=0,
        candidates_created=0,
        duplicates_found=0,
        failed_candidates=0,
    ).update(
        status=DiscoveryRun.Status.PENDING,
        started_at=None,
        completed_at=None,
        summary="",
        updated_at=released_at,
    )

    return updated_count == 1


def process_discovery_candidates(
    discovery_run,
    candidates,
    *,
    run_already_started=False,
):
    """
    Keşif adaylarını sırayla işler.

    Varsayılan olarak Run atomik biçimde başlatılır. Research Agent,
    dış araştırma çağrılarından önce Run'ı başlattıysa run_already_started=True
    ile mevcut RUNNING sahipliği kullanılır.

    Her adayın kayıt, puanlama ve sayaç güncellemesi
    aynı transaction içerisinde yürütülür.

    Normal aday hataları diğer adayların işlenmesini durdurmaz.
    Veritabanı ve Run durum hataları ise genel sistem hatasıdır.

    Genel sistem hatalarında Run FAILED olarak işaretlenir.
    Daha önce başarıyla tamamlanan adayların kayıtları korunur.
    """

    if not isinstance(discovery_run, DiscoveryRun):
        raise TypeError(
            "discovery_run, DiscoveryRun nesnesi olmalıdır."
        )

    if discovery_run.pk is None:
        raise ValueError(
            "Keşif çalışması önce veritabanına kaydedilmelidir."
        )

    discovery_run_id = discovery_run.pk

    result = DiscoveryRunResult()

    # --------------------------------------------------------
    # 1. RUN SAHİPLİĞİNİ DOĞRULA / BAŞLAT
    # --------------------------------------------------------

    if run_already_started:
        discovery_run.refresh_from_db()

        if discovery_run.status != DiscoveryRun.Status.RUNNING:
            raise ValueError(
                "Önceden başlatılmış keşif çalışması RUNNING "
                "durumunda olmalıdır."
            )
    else:
        start_discovery_run(discovery_run)

    # --------------------------------------------------------
    # 2. ADAYLARI İŞLE
    # --------------------------------------------------------

    try:
        for candidate_data in candidates:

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

                # ------------------------------------------------
                # KAYIT + PUANLAMA + SAYAÇLAR
                # TEK TRANSACTION İÇERİSİNDE
                # ------------------------------------------------

                with transaction.atomic():

                    persistence_result = persist_candidate(
                        discovery_run=discovery_run,
                        candidate=candidate,
                        evidences=evidence_data,
                    )

                    if persistence_result.status in ("created", "matched"):

                        if persistence_result.catalog_item is None:
                            raise RuntimeError(
                                "Kayıt işlemi başarılı ancak "
                                "katalog kaydı bulunamadı."
                            )

                        score_catalog_item(
                            persistence_result.catalog_item
                        )

                    if persistence_result.status == "created":

                        _increment_run_counters(
                            discovery_run_id,
                            candidates_found=1,
                            candidates_created=1,
                        )

                    elif persistence_result.status == "matched":

                        _increment_run_counters(
                            discovery_run_id,
                            candidates_found=1,
                            duplicates_found=1,
                        )

                    elif persistence_result.status == "review_required":

                        _increment_run_counters(
                            discovery_run_id,
                            candidates_found=1,
                            duplicates_found=1,
                        )

                    else:
                        raise RuntimeError(
                            "Bilinmeyen aday kayıt sonucu: "
                            f"{persistence_result.status}"
                        )

                # Transaction başarıyla tamamlandıktan sonra
                # Python sonuç nesnesini güncelle.

                result.candidates_found += 1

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

            except (DatabaseError, DiscoveryRunStateError):
                # Veritabanı ve Run durum hataları aday hatası değildir.
                # Genel hata yönetimine aktarılmalıdır.
                raise

            except Exception as exc:

                # Normal aday hatası:
                # Yalnızca ilgili aday başarısız sayılır.
                # Diğer adaylar işlenmeye devam eder.

                _increment_run_counters(
                    discovery_run_id,
                    candidates_found=1,
                    failed_candidates=1,
                )

                result.candidates_found += 1
                result.failed_candidates += 1

                result.errors.append({
                    "candidate": str(candidate_data),
                    "error": str(exc),
                })

        # ----------------------------------------------------
        # 3. RUN'I TAMAMLA
        # ----------------------------------------------------

        completed_at = timezone.now()

        with transaction.atomic():

            updated_count = DiscoveryRun.objects.filter(
                pk=discovery_run_id,
                status=DiscoveryRun.Status.RUNNING,
            ).update(
                status=DiscoveryRun.Status.COMPLETED,
                completed_at=completed_at,
                summary=_build_run_summary(result),
                updated_at=completed_at,
            )

            if updated_count != 1:
                raise DiscoveryRunStateError(
                    "Keşif çalışması tamamlanamadı. "
                    "Run durumu beklenmedik şekilde değişmiş olabilir."
                )

    except Exception as exc:

        # Genel hata:
        # Run başarısız olarak işaretlenir.
        # Daha önce başarıyla tamamlanan adayların kayıtları korunur.

        _mark_run_failed(
            discovery_run_id,
            str(exc),
        )

        raise

    discovery_run.refresh_from_db()

    return result
