
"""Legacy Orchestrator Agent prototype.

DEPRECATED: New workflow code must import Orchestrator from
``apps.catalog.services.orchestrator``. This older prototype predates
persisted workflow checkpoints, Candidate Review continuation, and the
current bounded quality-routing behavior. It is retained temporarily only
for migration/reference purposes; do not use it for new executions.

Coordinates the travel content workflow across specialist agents.

The Orchestrator owns workflow sequencing and result aggregation.
It does not duplicate the specialized services of individual agents.

Publication is never authorized automatically. Every workflow ends
at a mandatory human-review gate.
"""

from uuid import uuid4

from apps.catalog.models import (
    CatalogItem,
    ContentDraft,
    DiscoveryRun,
    ImageSearchRun,
)
from apps.catalog.contracts.orchestrator import (
    AgentExecutionResult,
    HumanReviewRequest,
    WorkflowRequest,
    WorkflowResult,
    WorkflowState,
    WorkflowTransition,
)
from apps.catalog.services.research.research_agent import (
    ResearchAgentError,
    run_research_agent,
)
from apps.catalog.services.content_agent import (
    ContentAgent,
    ContentAgentError,
)
from apps.catalog.services.images.image_agent import (
    ImageAgent,
    ImageAgentError,
)
from apps.catalog.services.copyright_agent import (
    CopyrightAgent,
    CopyrightAgentError,
)
from apps.catalog.services.quality_agent import (
    QualityAgent,
    QualityAgentError,
)


ORCHESTRATOR_AGENT_NAME = "orchestrator_agent"
ORCHESTRATOR_AGENT_VERSION = "0.1.0"


class OrchestratorAgentError(Exception):
    """Raised when the Orchestrator cannot start or manage a workflow."""


class OrchestratorAgent:
    """Coordinates specialist agents for a destination workflow."""

    name = ORCHESTRATOR_AGENT_NAME
    version = ORCHESTRATOR_AGENT_VERSION

    def __init__(
        self,
        *,
        research_runner=None,
        content_agent=None,
        image_agent=None,
        copyright_agent=None,
        quality_agent=None,
    ):
        self.research_runner = (
            research_runner or run_research_agent
        )
        self.content_agent = content_agent or ContentAgent()
        self.image_agent = image_agent or ImageAgent()
        self.copyright_agent = (
            copyright_agent or CopyrightAgent()
        )
        self.quality_agent = quality_agent or QualityAgent()

    @staticmethod
    def _add_transition(
        transitions,
        workflow_id,
        from_stage,
        to_stage,
        reason="AGENT_COMPLETED",
        details=None,
        iteration=0,
    ):
        transitions.append(
            WorkflowTransition(
                workflow_id=workflow_id,
                from_stage=from_stage,
                to_stage=to_stage,
                reason=reason,
                iteration=iteration,
                details=details,
            )
        )

    @staticmethod
    def _add_execution(
        results,
        *,
        workflow_id,
        agent_name,
        status,
        subject_type,
        subject_id=None,
        output=None,
        error_code=None,
        error_message=None,
        quality_assessment=None,
        iteration=0,
    ):
        results.append(
            AgentExecutionResult(
                workflow_id=workflow_id,
                agent_name=agent_name,
                status=status,
                subject_type=subject_type,
                subject_id=(
                    str(subject_id)
                    if subject_id is not None
                    else None
                ),
                output=output or {},
                quality_assessment=quality_assessment,
                error_code=error_code,
                error_message=error_message,
                iteration=iteration,
            )
        )

    @staticmethod
    def _build_research_query(discovery_run):
        """Build a research query from the saved discovery request."""

        goal = (discovery_run.discovery_goal or "").strip()

        if goal:
            return goal

        parts = [
            discovery_run.name,
            discovery_run.city,
            discovery_run.country,
        ]

        return " ".join(
            part.strip()
            for part in parts
            if isinstance(part, str) and part.strip()
        )

    @staticmethod
    def _build_subject_name(discovery_run):
        """Determine the subject used by Research Agent."""

        return (
            discovery_run.city.strip()
            if discovery_run.city.strip()
            else discovery_run.name.strip()
        )

    @staticmethod
    def _get_unique_catalog_items(research_result):
        """Combine newly created and matched catalog items."""

        items = (
            list(research_result.created_items)
            + list(research_result.matched_items)
        )

        unique_items = []
        seen_ids = set()

        for item in items:
            if not isinstance(item, CatalogItem):
                continue

            if item.pk is None or item.pk in seen_ids:
                continue

            if item.item_type != CatalogItem.ItemType.DESTINATION:
                continue

            seen_ids.add(item.pk)
            unique_items.append(item)

        return unique_items

    def _run_research(
        self,
        discovery_run,
        workflow_id,
        results,
        transitions,
        errors,
    ):
        """Execute Research Agent and collect its output."""

        query = self._build_research_query(discovery_run)
        subject_name = self._build_subject_name(discovery_run)

        try:
            research_result = self.research_runner(
                discovery_run=discovery_run,
                query=query,
                subject_name=subject_name,
            )

        except Exception as exc:
            self._add_execution(
                results,
                workflow_id=workflow_id,
                agent_name="research_agent",
                status="FAILED",
                subject_type="DISCOVERY_RUN",
                subject_id=discovery_run.pk,
                error_code="RESEARCH_FAILED",
                error_message=str(exc),
            )
            errors.append(
                f"Research Agent başarısız: {exc}"
            )
            return None

        items = self._get_unique_catalog_items(
            research_result
        )

        self._add_execution(
            results,
            workflow_id=workflow_id,
            agent_name="research_agent",
            status="SUCCESS",
            subject_type="DISCOVERY_RUN",
            subject_id=discovery_run.pk,
            output={
                "status": research_result.status,
                "candidates_found": research_result.candidates_found,
                "candidates_created": research_result.candidates_created,
                "duplicates_found": research_result.duplicates_found,
                "failed_candidates": research_result.failed_candidates,
                "catalog_item_ids": [
                    item.pk for item in items
                ],
                "research_errors": research_result.errors,
            },
        )

        if research_result.errors:
            errors.append(
                "Research Agent bazı kaynak veya aday işlemlerinde "
                "uyarılar döndürdü."
            )

        self._add_transition(
            transitions,
            workflow_id,
            "RESEARCH",
            "CONTENT",
            details=(
                f"{len(items)} katalog kaydı içerik aşamasına aktarıldı."
            ),
        )

        return items

    def _run_content(
        self,
        discovery_run,
        items,
        workflow_id,
        results,
        errors,
    ):
        """Generate one content draft for each catalog item."""

        drafts = []

        for item in items:
            try:
                content_result = self.content_agent.generate_content(
                    discovery_run=discovery_run,
                    catalog_item=item,
                )

                draft = ContentDraft.objects.get(
                    pk=content_result.draft_id,
                    discovery_run=discovery_run,
                    catalog_item=item,
                )

                drafts.append(draft)

                self._add_execution(
                    results,
                    workflow_id=workflow_id,
                    agent_name="content_agent",
                    status="SUCCESS",
                    subject_type="CATALOG_ITEM",
                    subject_id=item.pk,
                    output={
                        "draft_id": draft.pk,
                        "used_source_ids": (
                            content_result.used_source_ids
                        ),
                        "skipped_source_count": (
                            content_result.skipped_source_count
                        ),
                        "draft_status": draft.status,
                    },
                )

            except Exception as exc:
                self._add_execution(
                    results,
                    workflow_id=workflow_id,
                    agent_name="content_agent",
                    status="FAILED",
                    subject_type="CATALOG_ITEM",
                    subject_id=item.pk,
                    error_code="CONTENT_GENERATION_FAILED",
                    error_message=str(exc),
                )
                errors.append(
                    f"CatalogItem {item.pk} için içerik üretilemedi."
                )

        return drafts

    def _run_images(
        self,
        discovery_run,
        items,
        workflow_id,
        results,
        errors,
    ):
        """Run image discovery and Copyright Agent for each catalog item."""

        for item in items:
            search_query = " ".join(
                part
                for part in (
                    item.name,
                    item.city,
                    item.country,
                )
                if part
            ).strip()

            try:
                search_run = ImageSearchRun.objects.create(
                    discovery_run=discovery_run,
                    catalog_item=item,
                    provider=ImageSearchRun.Provider.WIKIMEDIA,
                    search_query=search_query,
                    requested_count=5,
                )

                image_result = self.image_agent.process_search_run(
                    search_run,
                    download_images=False,
                )

                self._add_execution(
                    results,
                    workflow_id=workflow_id,
                    agent_name="image_agent",
                    status="SUCCESS",
                    subject_type="IMAGE_SEARCH_RUN",
                    subject_id=search_run.pk,
                    output={
                        "catalog_item_id": item.pk,
                        "status": image_result.status,
                        "results_count": image_result.results_count,
                        "successful_candidates": (
                            image_result.successful_candidates
                        ),
                        "failed_candidates": (
                            image_result.failed_candidates
                        ),
                    },
                )

            except Exception as exc:
                self._add_execution(
                    results,
                    workflow_id=workflow_id,
                    agent_name="image_agent",
                    status="FAILED",
                    subject_type="CATALOG_ITEM",
                    subject_id=item.pk,
                    error_code="IMAGE_PROCESSING_FAILED",
                    error_message=str(exc),
                )
                errors.append(
                    f"CatalogItem {item.pk} için görsel işlemi başarısız."
                )
                continue

            for candidate_result in image_result.candidate_results:
                if candidate_result.evidence_package is None:
                    errors.append(
                        "Image Agent kanıt paketi oluşturamadı: "
                        f"candidate_id={candidate_result.candidate_id}"
                    )
                    continue

                try:
                    copyright_result = (
                        self.copyright_agent.process_image_agent_result(
                            candidate_result
                        )
                    )

                    self._add_execution(
                        results,
                        workflow_id=workflow_id,
                        agent_name="copyright_agent",
                        status="SUCCESS",
                        subject_type="IMAGE_CANDIDATE",
                        subject_id=candidate_result.candidate_id,
                        output={
                            "verification_id": (
                                copyright_result.verification_id
                            ),
                            "assessment_id": (
                                copyright_result.assessment_id
                            ),
                            "recommendation": (
                                copyright_result.recommendation
                            ),
                            "risk_level": copyright_result.risk_level,
                            "publication_allowed": False,
                        },
                    )

                except Exception as exc:
                    self._add_execution(
                        results,
                        workflow_id=workflow_id,
                        agent_name="copyright_agent",
                        status="FAILED",
                        subject_type="IMAGE_CANDIDATE",
                        subject_id=candidate_result.candidate_id,
                        error_code="COPYRIGHT_ASSESSMENT_FAILED",
                        error_message=str(exc),
                    )
                    errors.append(
                        "Copyright değerlendirmesi başarısız: "
                        f"candidate_id={candidate_result.candidate_id}"
                    )

    def _run_quality(
        self,
        discovery_run,
        drafts,
        workflow_id,
        results,
        errors,
    ):
        """Assess every generated content draft."""

        for draft in drafts:
            try:
                quality_result = (
                    self.quality_agent.assess_destination_content(
                        discovery_run=discovery_run,
                        content_draft=draft,
                        workflow_id=workflow_id,
                        iteration=0,
                    )
                )

                assessment = quality_result.assessment

                self._add_execution(
                    results,
                    workflow_id=workflow_id,
                    agent_name="quality_agent",
                    status="SUCCESS",
                    subject_type=assessment.subject_type,
                    subject_id=assessment.subject_id,
                    quality_assessment=assessment,
                    output={
                        "decision": quality_result.decision,
                        "risk_level": quality_result.risk_level,
                        "finding_count": len(assessment.findings),
                        "feedback_count": len(assessment.feedback),
                        "review_required": assessment.review_required,
                        "publication_allowed": False,
                    },
                )

                if quality_result.decision in {"REWORK", "FAIL"}:
                    errors.append(
                        f"ContentDraft {draft.pk} kalite kararı: "
                        f"{quality_result.decision}. "
                        "Otomatik düzeltme yapılmadı."
                    )

                elif quality_result.decision == "REVIEW":
                    errors.append(
                        f"ContentDraft {draft.pk} insan incelemesi gerektiriyor."
                    )

            except Exception as exc:
                self._add_execution(
                    results,
                    workflow_id=workflow_id,
                    agent_name="quality_agent",
                    status="FAILED",
                    subject_type="DESTINATION_CONTENT",
                    subject_id=draft.pk,
                    error_code="QUALITY_ASSESSMENT_FAILED",
                    error_message=str(exc),
                )
                errors.append(
                    f"ContentDraft {draft.pk} kalite değerlendirmesi başarısız."
                )

    def run(self, request):
        """Execute a complete destination workflow."""

        try:
            workflow_request = (
                request
                if isinstance(request, WorkflowRequest)
                else WorkflowRequest.model_validate(request)
            )
        except Exception as exc:
            raise OrchestratorAgentError(
                f"WorkflowRequest geçersiz: {exc}"
            ) from exc

        try:
            discovery_run = DiscoveryRun.objects.get(
                pk=workflow_request.discovery_run_id
            )
        except DiscoveryRun.DoesNotExist as exc:
            raise OrchestratorAgentError(
                "İstenen DiscoveryRun bulunamadı."
            ) from exc

        if discovery_run.status != DiscoveryRun.Status.PENDING:
            raise OrchestratorAgentError(
                "Orchestrator yalnızca PENDING durumundaki "
                "DiscoveryRun kayıtlarını başlatabilir."
            )

        if discovery_run.item_type != DiscoveryRun.ItemType.DESTINATION:
            raise OrchestratorAgentError(
                "Orchestrator v0.1.0 yalnızca destinasyon "
                "keşif çalışmalarını destekler."
            )

        workflow_id = str(uuid4())

        state = WorkflowState(
            workflow_id=workflow_id,
            status="RUNNING",
            current_stage="RESEARCH",
            iteration=0,
            max_iterations=workflow_request.max_iterations,
        )

        results = []
        transitions = []
        errors = []

        # -----------------------------------------------------
        # 1. RESEARCH
        # -----------------------------------------------------

        items = self._run_research(
            discovery_run,
            workflow_id,
            results,
            transitions,
            errors,
        )

        if items is None:
            self._add_transition(
                transitions,
                workflow_id,
                "RESEARCH",
                "HUMAN_REVIEW",
                reason="ERROR",
                details="Araştırma aşaması tamamlanamadı.",
            )

        else:
            # -------------------------------------------------
            # 2. CONTENT
            # -------------------------------------------------

            drafts = self._run_content(
                discovery_run,
                items,
                workflow_id,
                results,
                errors,
            )

            self._add_transition(
                transitions,
                workflow_id,
                "CONTENT",
                "IMAGE",
                details=(
                    f"{len(drafts)} içerik taslağı oluşturuldu."
                ),
            )

            # -------------------------------------------------
            # 3. IMAGE + COPYRIGHT
            # -------------------------------------------------

            if workflow_request.include_images:
                self._run_images(
                    discovery_run,
                    items,
                    workflow_id,
                    results,
                    errors,
                )

            else:
                for item in items:
                    self._add_execution(
                        results,
                        workflow_id=workflow_id,
                        agent_name="image_agent",
                        status="SKIPPED",
                        subject_type="CATALOG_ITEM",
                        subject_id=item.pk,
                        output={
                            "reason": "include_images=False",
                        },
                    )

            self._add_transition(
                transitions,
                workflow_id,
                "IMAGE",
                "COPYRIGHT",
                details=(
                    "Görsel kanıtları Copyright Agent değerlendirmesine "
                    "aktarıldı."
                    if workflow_request.include_images
                    else "Görsel aşaması istek üzerine atlandı."
                ),
            )

            # -------------------------------------------------
            # 4. QUALITY
            # -------------------------------------------------

            self._run_quality(
                discovery_run,
                drafts,
                workflow_id,
                results,
                errors,
            )

            self._add_transition(
                transitions,
                workflow_id,
                "COPYRIGHT",
                "QUALITY",
                details="İçerik taslakları kalite değerlendirmesine aktarıldı.",
            )

            self._add_transition(
                transitions,
                workflow_id,
                "QUALITY",
                "HUMAN_REVIEW",
                reason="AGENT_COMPLETED",
                details=(
                    "Otomatik aşamalar tamamlandı. "
                    "Yayın öncesinde insan incelemesi zorunludur."
                ),
            )

        # -----------------------------------------------------
        # 5. HUMAN REVIEW GATE
        # -----------------------------------------------------

        state.status = "WAITING_FOR_REVIEW"
        state.current_stage = "HUMAN_REVIEW"
        state.last_error = "; ".join(errors) if errors else None

        review_reason = (
            "İş akışı tamamlandı. "
            "Araştırma, içerik, görsel/telif ve kalite sonuçları "
            "yayın öncesinde yetkili bir kişi tarafından incelenmelidir."
        )

        if errors:
            review_reason += (
                " İş akışı sırasında uyarılar veya başarısız işlemler "
                "oluştu; incelemede ayrıca ele alınmalıdır."
            )

        human_review = HumanReviewRequest(
            workflow_id=workflow_id,
            subject_type="DISCOVERY_RUN",
            subject_id=str(discovery_run.pk),
            reason=review_reason,
        )

        return WorkflowResult(
            state=state,
            agent_results=results,
            transitions=transitions,
            human_review=human_review,
            publication_allowed=False,
        )


def run_orchestrator_workflow(request):
    """Convenience function for starting an Orchestrator workflow."""

    return OrchestratorAgent().run(request)
