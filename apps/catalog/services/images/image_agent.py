
"""Image Agent orchestration service.

Coordinates Wikimedia image discovery, candidate persistence,
rights evidence collection, rights verification and evidence packaging.

The existing services remain responsible for their specialized tasks.
The agent coordinates them without repeating rights verification.
"""

from dataclasses import dataclass
from typing import Optional

from apps.catalog.models import (
    ImageCandidate,
    ImageRightsVerification,
    ImageSearchRun,
)

from apps.catalog.services.images.search_service import (
    ImageSearchServiceError,
    run_wikimedia_image_search,
)

from apps.catalog.services.images.rights_verification_service import (
    verify_image_rights,
)

from apps.catalog.services.images.evidence_package_builder import (
    ImageEvidencePackageBuilderError,
    build_image_evidence_package,
)

from apps.catalog.services.images.image_downloader import (
    ImageDownloadError,
    download_wikimedia_image,
)


IMAGE_AGENT_NAME = "image_agent"
IMAGE_AGENT_VERSION = "0.2.1"


class ImageAgentError(Exception):
    """Raised when the Image Agent workflow cannot be completed."""


@dataclass(frozen=True)
class ImageAgentResult:
    """Result of processing one image candidate."""

    candidate_id: int
    verification_id: int
    decision: str
    evidence_package: object
    agent_name: str = IMAGE_AGENT_NAME
    agent_version: str = IMAGE_AGENT_VERSION


@dataclass(frozen=True)
class ImageAgentCandidateResult:
    """Result of processing one candidate during a search run."""

    candidate_id: int
    verification_id: Optional[int]
    decision: Optional[str]
    evidence_package: Optional[object]
    download_result: Optional[dict] = None
    error: str = ""
    download_error: str = ""


@dataclass(frozen=True)
class ImageAgentRunResult:
    """Result of a complete Image Agent search workflow."""

    search_run_id: int
    status: str
    results_count: int
    created: int
    updated: int
    candidate_results: tuple
    agent_name: str = IMAGE_AGENT_NAME
    agent_version: str = IMAGE_AGENT_VERSION

    @property
    def successful_candidates(self):
        return sum(
            1
            for result in self.candidate_results
            if result.evidence_package is not None
        )

    @property
    def failed_candidates(self):
        return sum(
            1
            for result in self.candidate_results
            if result.evidence_package is None
        )


class ImageAgent:
    """Coordinates the complete image discovery and rights workflow."""

    name = IMAGE_AGENT_NAME
    version = IMAGE_AGENT_VERSION

    @staticmethod
    def _get_latest_verification(candidate):
        """Return the latest rights verification for a candidate."""

        return (
            ImageRightsVerification.objects
            .filter(image_candidate=candidate)
            .order_by("-verified_at", "-pk")
            .first()
        )

    def process_candidate(
        self,
        candidate: ImageCandidate,
    ) -> ImageAgentResult:
        """Verify one candidate and build its evidence package."""

        if not isinstance(candidate, ImageCandidate):
            raise ImageAgentError(
                "Image Agent yalnızca ImageCandidate kabul eder."
            )

        if candidate.pk is None:
            raise ImageAgentError(
                "Kaydedilmemiş ImageCandidate işlenemez."
            )

        try:
            verification = verify_image_rights(candidate)

            evidence_package = build_image_evidence_package(candidate)

            return ImageAgentResult(
                candidate_id=candidate.pk,
                verification_id=verification.pk,
                decision=verification.decision,
                evidence_package=evidence_package,
            )

        except ImageEvidencePackageBuilderError as exc:
            raise ImageAgentError(
                f"Evidence Package oluşturulamadı: {exc}"
            ) from exc

        except Exception as exc:
            raise ImageAgentError(
                f"Image Agent işlemi başarısız: {exc}"
            ) from exc

    def _process_already_verified_candidate(
        self,
        candidate: ImageCandidate,
        *,
        download_image: bool = False,
    ) -> ImageAgentCandidateResult:
        """Build a current package, refreshing verification after download.

        A successful download changes the candidate's content hash, which is
        part of its rights metadata snapshot. Reverify that updated state
        before creating the Copyright Agent handoff package.
        """

        verification = self._get_latest_verification(candidate)

        if verification is None:
            return ImageAgentCandidateResult(
                candidate_id=candidate.pk,
                verification_id=None,
                decision=None,
                evidence_package=None,
                error="Aday için hak doğrulama kaydı bulunamadı.",
            )

        download_result = None
        download_error = ""

        if download_image:
            try:
                download_result = download_wikimedia_image(candidate)

            except ImageDownloadError as exc:
                download_error = str(exc)

            except Exception as exc:
                download_error = (
                    f"Görsel indirme işlemi başarısız: {exc}"
                )

            if download_result is not None:
                # The downloaded file hash becomes part of the candidate's
                # rights metadata. Refresh and verify that new state before
                # building the package consumed by Copyright Agent.
                candidate.refresh_from_db()

                try:
                    verification = verify_image_rights(candidate)
                except Exception as exc:
                    return ImageAgentCandidateResult(
                        candidate_id=candidate.pk,
                        verification_id=None,
                        decision=None,
                        evidence_package=None,
                        download_result=download_result,
                        error=(
                            "İndirilen görselin güncel metadata bilgileri "
                            "için hak doğrulaması yenilenemedi: "
                            f"{exc}"
                        ),
                        download_error=download_error,
                    )

        try:
            evidence_package = build_image_evidence_package(candidate)

        except ImageEvidencePackageBuilderError as exc:
            return ImageAgentCandidateResult(
                candidate_id=candidate.pk,
                verification_id=verification.pk,
                decision=verification.decision,
                evidence_package=None,
                download_result=download_result,
                error=f"Evidence Package oluşturulamadı: {exc}",
                download_error=download_error,
            )

        return ImageAgentCandidateResult(
            candidate_id=candidate.pk,
            verification_id=verification.pk,
            decision=verification.decision,
            evidence_package=evidence_package,
            download_result=download_result,
            download_error=download_error,
        )

    def process_search_run(
        self,
        search_run: ImageSearchRun,
        *,
        client=None,
        download_images: bool = False,
    ) -> ImageAgentRunResult:
        """Run the complete Wikimedia image discovery workflow.

        Search service responsibilities:
        - Provider search
        - Candidate persistence
        - License policy evaluation
        - Rights evidence collection
        - Rights verification

        Image Agent responsibilities after search:
        - Retrieve the existing verification
        - Build the evidence package
        - Optionally download the image for internal review

        Downloading never grants publication eligibility.
        """

        if not isinstance(search_run, ImageSearchRun):
            raise ImageAgentError(
                "Image Agent yalnızca ImageSearchRun kabul eder."
            )

        if search_run.pk is None:
            raise ImageAgentError(
                "Kaydedilmemiş ImageSearchRun işlenemez."
            )

        if not isinstance(download_images, bool):
            raise ImageAgentError(
                "download_images boolean olmalıdır."
            )

        try:
            search_result = run_wikimedia_image_search(
                search_run,
                client=client,
            )

        except ImageSearchServiceError as exc:
            raise ImageAgentError(
                f"Görsel arama işlemi başarısız: {exc}"
            ) from exc

        except Exception as exc:
            raise ImageAgentError(
                f"Image Agent arama akışı başarısız: {exc}"
            ) from exc

        candidates = (
            ImageCandidate.objects
            .filter(search_run=search_run)
            .select_related("search_run")
            .order_by("pk")
        )

        candidate_results = []

        for candidate in candidates:
            result = self._process_already_verified_candidate(
                candidate,
                download_image=download_images,
            )
            candidate_results.append(result)

        search_run.refresh_from_db()

        return ImageAgentRunResult(
            search_run_id=search_run.pk,
            status=search_run.status,
            results_count=search_result["results_count"],
            created=search_result["created"],
            updated=search_result["updated"],
            candidate_results=tuple(candidate_results),
        )


def process_image_candidate(
    candidate: ImageCandidate,
) -> ImageAgentResult:
    """Convenience function for processing a single candidate."""

    return ImageAgent().process_candidate(candidate)


def process_image_search_run(
    search_run: ImageSearchRun,
    *,
    client=None,
    download_images: bool = False,
) -> ImageAgentRunResult:
    """Convenience function for running the complete Image Agent workflow."""

    return ImageAgent().process_search_run(
        search_run,
        client=client,
        download_images=download_images,
    )
