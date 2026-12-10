
"""Research Agent.

Coordinates source research, candidate generation and persistence.

The agent does not duplicate the responsibilities of the research
pipeline, candidate generator, candidate persister or discovery runner.
Source-to-CatalogItem relationships are created by the existing
candidate persistence workflow through DiscoveryEvidence.
"""

from dataclasses import dataclass, field

from apps.catalog.models import (
    CatalogItem,
    DiscoveryRun,
    DiscoverySourceResult,
)
from apps.catalog.services.discovery_runner import (
    process_discovery_candidates,
    release_discovery_run,
    start_discovery_run,
)
from apps.catalog.services.research.candidate_generator import (
    generate_candidates,
)
from apps.catalog.services.research.openai_client import (
    OpenAIJSONClient,
)
from apps.catalog.services.research.research_pipeline import (
    run_research_pipeline,
)
from apps.catalog.services.research.source_evaluator import (
    is_candidate_source_eligible,
)


RESEARCH_AGENT_NAME = "research_agent"
RESEARCH_AGENT_VERSION = "0.4.0"


class ResearchAgentError(Exception):
    """Raised when Research Agent cannot complete its workflow."""


@dataclass
class ResearchAgentResult:
    """Result returned by Research Agent."""

    agent_name: str = RESEARCH_AGENT_NAME
    agent_version: str = RESEARCH_AGENT_VERSION

    discovery_run_id: int | None = None

    research_result: object | None = None
    candidate_generation_result: object | None = None
    discovery_result: object | None = None

    created_items: list = field(default_factory=list)
    matched_items: list = field(default_factory=list)
    reviews: list = field(default_factory=list)
    errors: list = field(default_factory=list)

    status: str = "completed"

    @property
    def candidates_found(self):
        if self.discovery_result is None:
            return 0

        return self.discovery_result.candidates_found

    @property
    def candidates_created(self):
        if self.discovery_result is None:
            return 0

        return self.discovery_result.candidates_created

    @property
    def duplicates_found(self):
        if self.discovery_result is None:
            return 0

        return self.discovery_result.duplicates_found

    @property
    def failed_candidates(self):
        if self.discovery_result is None:
            return 0

        return self.discovery_result.failed_candidates


def _validate_discovery_run(discovery_run):
    """Validate the run before any external API call."""

    if not isinstance(discovery_run, DiscoveryRun):
        raise TypeError(
            "discovery_run bir DiscoveryRun nesnesi olmalıdır."
        )

    if discovery_run.pk is None:
        raise ValueError(
            "DiscoveryRun önce veritabanına kaydedilmelidir."
        )

    if discovery_run.status != DiscoveryRun.Status.PENDING:
        raise ValueError(
            "Research Agent yalnızca PENDING durumundaki "
            "DiscoveryRun kayıtlarını başlatabilir."
        )

    if discovery_run.item_type != DiscoveryRun.ItemType.DESTINATION:
        raise ValueError(
            "Research Agent v0.4.0 yalnızca destinasyon "
            "keşif çalışmalarını destekler."
        )


def _validate_research_inputs(query, subject_name, alternative_names):
    """Validate research parameters."""

    if not isinstance(query, str) or not query.strip():
        raise ValueError("Araştırma sorgusu boş olamaz.")

    if not isinstance(subject_name, str) or not subject_name.strip():
        raise ValueError("Araştırma konusu boş olamaz.")

    if alternative_names is not None:
        if not isinstance(alternative_names, (list, tuple)):
            raise TypeError(
                "alternative_names bir liste veya tuple olmalıdır."
            )

        if any(
            not isinstance(name, str) or not name.strip()
            for name in alternative_names
        ):
            raise ValueError(
                "Alternatif isimler boş olmayan metinlerden oluşmalıdır."
            )


def _validate_research_sources(discovery_run, sources):
    """Ensure every returned source belongs to the requested run."""

    for source in sources:
        if not isinstance(source, DiscoverySourceResult):
            raise ResearchAgentError(
                "Research Pipeline beklenmeyen bir kaynak nesnesi döndürdü."
            )

        if source.pk is None:
            raise ResearchAgentError(
                "Kaydedilmemiş bir araştırma kaynağı döndürüldü."
            )

        if source.discovery_run_id != discovery_run.pk:
            raise ResearchAgentError(
                "Araştırma sonucu başka bir DiscoveryRun kaynağı içeriyor."
            )


def _has_candidate_eligible_sources(sources):
    """Check whether candidate generation has usable source material."""

    return any(
        is_candidate_source_eligible(source)
        for source in sources
    )


def run_research_agent(
    discovery_run,
    query,
    subject_name,
    alternative_names=None,
    *,
    llm_client=None,
    max_results=5,
    search_depth="basic",
    max_content_length=5000,
    extract_depth="basic",
    extract_timeout=30,
):
    """Run the destination research workflow.

    Workflow:
        1. Validate the DiscoveryRun and input.
        2. Atomically claim the Run before any external API call.
        3. Collect, evaluate and extract research sources.
        4. Generate candidates from eligible sources.
        5. Persist candidates and their source evidence.
        6. Return a structured result for Orchestrator.

    DiscoveryRunner owns the Run lifecycle. A pre-persistence research error
    releases the claim back to PENDING so the workflow can be retried.
    Candidate persistence errors are handled by DiscoveryRunner as FAILED.

    ResearchAgent does not approve candidates or authorize publication.
    """

    _validate_discovery_run(discovery_run)

    _validate_research_inputs(
        query=query,
        subject_name=subject_name,
        alternative_names=alternative_names,
    )

    # Claim the run before Search/Evaluate/Extract. The conditional database
    # update inside this helper ensures that only one caller can proceed.
    start_discovery_run(discovery_run)

    result = ResearchAgentResult(
        discovery_run_id=discovery_run.pk,
    )

    try:
        research_result = run_research_pipeline(
            discovery_run=discovery_run,
            query=query.strip(),
            subject_name=subject_name.strip(),
            alternative_names=alternative_names,
            max_results=max_results,
            search_depth=search_depth,
            max_content_length=max_content_length,
            extract_depth=extract_depth,
            extract_timeout=extract_timeout,
        )

        result.research_result = research_result

        _validate_research_sources(
            discovery_run,
            research_result.sources,
        )

        if llm_client is None and _has_candidate_eligible_sources(
            research_result.sources
        ):
            llm_client = OpenAIJSONClient()

        candidate_result = generate_candidates(
            llm_client=llm_client,
            subject=subject_name.strip(),
            country=discovery_run.country,
            city=discovery_run.city,
            item_type=discovery_run.item_type,
            sources=research_result.sources,
        )

        result.candidate_generation_result = candidate_result
        candidate_payloads = candidate_result.candidates

    except Exception as exc:
        # No candidate persistence has started yet. Release the atomic claim
        # and preserve the established retry behavior for upstream failures.
        release_discovery_run(discovery_run.pk)
        discovery_run.refresh_from_db()

        if isinstance(exc, ResearchAgentError):
            raise

        raise ResearchAgentError(
            "Research Agent iş akışı tamamlanamadı. "
            f"Neden: {type(exc).__name__}: {exc}"
        ) from exc

    try:
        # The Run was already claimed before external work. DiscoveryRunner
        # now processes candidates without attempting a second PENDING claim.
        discovery_result = process_discovery_candidates(
            discovery_run=discovery_run,
            candidates=candidate_payloads,
            run_already_started=True,
        )

    except Exception as exc:
        if isinstance(exc, ResearchAgentError):
            raise

        raise ResearchAgentError(
            "Research Agent iş akışı tamamlanamadı. "
            f"Neden: {type(exc).__name__}: {exc}"
        ) from exc

    result.discovery_result = discovery_result
    result.created_items = discovery_result.created_items
    result.matched_items = discovery_result.matched_items
    result.reviews = discovery_result.reviews

    result.errors.extend(
        research_result.evaluation_errors
    )

    if research_result.extract_error:
        result.errors.append({
            "stage": "extract",
            "error": research_result.extract_error,
        })

    result.errors.extend(candidate_result.errors)
    result.errors.extend(discovery_result.errors)

    if (
        discovery_result.failed_candidates
        or result.errors
    ):
        result.status = "completed_with_warnings"

    return result
