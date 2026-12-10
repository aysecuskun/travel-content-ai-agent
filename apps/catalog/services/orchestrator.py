
"""Orchestrator Agent.

Coordinates the existing Research, Content, Image, Copyright and
Quality Agents into one destination content workflow.

The Orchestrator coordinates specialist agents without duplicating their
business logic or granting publication permission. It executes bounded
Content Agent revisions when Quality feedback targets that agent.
"""

import logging
from types import SimpleNamespace
from uuid import uuid4

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction

from apps.catalog.contracts.orchestrator import (
    AgentExecutionResult,
    HumanReviewRequest,
    WorkflowRequest,
    WorkflowResult,
    WorkflowState,
    WorkflowTransition,
)
from apps.catalog.models import (
    CatalogItem,
    ContentDraft,
    DiscoveryCandidateReview,
    DiscoveryEvidence,
    DiscoveryRun,
    ImageCandidate,
    ImageSearchRun,
    OrchestratorWorkflow,
)
from apps.catalog.services.copyright_agent import (
    CopyrightAgent,
)
from apps.catalog.services.content_agent import (
    ContentAgent,
)
from apps.catalog.services.images.image_agent import (
    ImageAgent,
)
from apps.catalog.services.quality_agent import (
    QualityAgent,
    QualityAgentResult,
)
from apps.catalog.services.research.research_agent import (
    run_research_agent,
)
from apps.catalog.services.orchestrator_workflow_store import (
    persist_workflow_result,
)
from apps.catalog.services.orchestrator_quality_decision import (
    decide_quality_outcome,
)


logger = logging.getLogger(__name__)

ORCHESTRATOR_NAME = "orchestrator_agent"
ORCHESTRATOR_VERSION = "0.9.0"


class OrchestratorError(Exception):
    """Raised when the Orchestrator cannot start a workflow."""


class Orchestrator:
    """Coordinates the specialist agents for a destination workflow."""

    name = ORCHESTRATOR_NAME
    version = ORCHESTRATOR_VERSION

    def __init__(
        self,
        *,
        research_llm_client=None,
        content_llm_client=None,
        image_client=None,
        max_results=5,
        search_depth="basic",
    ):
        self.research_llm_client = research_llm_client
        self.content_llm_client = content_llm_client
        self.image_client = image_client
        self.max_results = max_results
        self.search_depth = search_depth

        self.content_agent = ContentAgent()
        self.image_agent = ImageAgent()
        self.copyright_agent = CopyrightAgent()
        self.quality_agent = QualityAgent()

    def run(
        self,
        request,
        *,
        resume_workflow_id=None,
        resume_mode="candidate_review",
    ):
        """Execute a workflow and quarantine unexpected runtime failures."""

        request = self._validate_request(request)
        discovery_run = self._get_discovery_run(request.discovery_run_id)
        workflow_id = str(resume_workflow_id or uuid4())

        try:
            return self._run_workflow(
                request,
                discovery_run,
                workflow_id,
                resume_workflow_id=resume_workflow_id,
                resume_mode=resume_mode,
            )
        except Exception as exc:
            logger.exception(
                "Unexpected Orchestrator failure; quarantining workflow %s.",
                workflow_id,
            )
            workflow_record = OrchestratorWorkflow.objects.filter(
                workflow_id=workflow_id
            ).first()
            if (
                workflow_record is None
                or workflow_record.status != OrchestratorWorkflow.Status.RUNNING
            ):
                raise

            result = self._quarantine_unexpected_failure(
                workflow_record=workflow_record,
                error=exc,
            )
            if result is None:
                raise
            return result

    def _run_workflow(
        self,
        request,
        discovery_run,
        workflow_id,
        *,
        resume_workflow_id=None,
        resume_mode="candidate_review",
    ):
        """Execute a validated workflow continuation without rerunning Research."""

        if resume_workflow_id is not None:
            workflow_record = self._claim_workflow_for_resume(
                resume_workflow_id=resume_workflow_id,
                request=request,
                discovery_run=discovery_run,
                resume_mode=resume_mode,
            )
            workflow_id = str(workflow_record.workflow_id)
            state = WorkflowState(
                workflow_id=workflow_id,
                status="RUNNING",
                current_stage="CONTENT",
                iteration=workflow_record.iteration,
                max_iterations=workflow_record.max_iterations,
            )
            agent_results = [
                AgentExecutionResult.model_validate(item)
                for item in workflow_record.agent_results
            ]
            transitions = [
                WorkflowTransition.model_validate(item)
                for item in workflow_record.transitions
            ]

            approved_item_ids = list(
                DiscoveryCandidateReview.objects.filter(
                    discovery_run=discovery_run,
                    status=DiscoveryCandidateReview.Status.APPROVED,
                ).values_list("matched_catalog_item_id", flat=True)
            )
            catalog_item_ids = sorted(
                set(workflow_record.catalog_item_ids)
                | set(approved_item_ids)
            )
            resume_items = list(
                CatalogItem.objects.filter(
                    pk__in=catalog_item_ids,
                    item_type=CatalogItem.ItemType.DESTINATION,
                )
            )
            research_result = SimpleNamespace(
                created_items=resume_items,
                matched_items=[],
                reviews=[],
            )
            transitions.append(
                self._transition(
                    workflow_id,
                    "HUMAN_REVIEW",
                    "CONTENT",
                    (
                        "HUMAN_APPROVED"
                        if resume_mode == "candidate_review"
                        else "CONTENT_RETRY"
                    ),
                    state.iteration,
                    (
                        "Bekleyen aday incelemeleri sonuçlandı; iş akışı devam ediyor."
                        if resume_mode == "candidate_review"
                        else "Başarısız Content Agent aşaması güvenli biçimde yeniden başlatılıyor."
                    ),
                )
            )
            workflow_record.current_stage = "CONTENT"
            workflow_record.status = OrchestratorWorkflow.Status.RUNNING
            workflow_record.save(
                update_fields=["current_stage", "status", "updated_at"]
            )
        else:
            state = WorkflowState(
                workflow_id=workflow_id,
                status="RUNNING",
                current_stage="RESEARCH",
                iteration=0,
                max_iterations=request.max_iterations,
            )
            workflow_record = OrchestratorWorkflow.objects.create(
                workflow_id=workflow_id,
                discovery_run=discovery_run,
                requested_by=request.requested_by,
                status=OrchestratorWorkflow.Status.RUNNING,
                current_stage="RESEARCH",
                iteration=0,
                max_iterations=request.max_iterations,
                include_images=request.include_images,
            )
            agent_results = []
            transitions = []
            research_result = self._run_research(
                discovery_run=discovery_run,
                subject_name=request.subject_name,
                workflow_id=workflow_id,
                iteration=state.iteration,
                agent_results=agent_results,
            )
            self._checkpoint(
                workflow_record=workflow_record,
                state=state,
                agent_results=agent_results,
                transitions=transitions,
            )

        if research_result is None:
            state.status = "FAILED"
            state.last_error = (
                "Research Agent iş akışını tamamlayamadı."
            )

            transitions.append(
                self._transition(
                    workflow_id,
                    "RESEARCH",
                    "COMPLETED",
                    "ERROR",
                    state.iteration,
                    state.last_error,
                )
            )

            result = WorkflowResult(
                state=state,
                agent_results=agent_results,
                transitions=transitions,
            )
            persist_workflow_result(workflow_record, result)
            return result

        # A pending duplicate review is a hard gate for every downstream
        # specialist, even when other candidates were created successfully.
        if resume_workflow_id is None:
            pending_reviews = DiscoveryCandidateReview.objects.filter(
                discovery_run=discovery_run,
                status=DiscoveryCandidateReview.Status.PENDING,
            ).exists()
            if pending_reviews:
                state.status = "WAITING_FOR_REVIEW"
                state.current_stage = "HUMAN_REVIEW"
                reason = (
                    "Research Agent olası eşleşmeler buldu. "
                    "Bekleyen Candidate Review kayıtları sonuçlanmadan "
                    "Content, Image ve Quality aşamaları başlatılmadı."
                )
                human_review = HumanReviewRequest(
                    workflow_id=workflow_id,
                    subject_type="DISCOVERY_RUN",
                    subject_id=str(discovery_run.pk),
                    reason=reason,
                )
                transitions.append(
                    self._transition(
                        workflow_id,
                        "RESEARCH",
                        "HUMAN_REVIEW",
                        "AGENT_COMPLETED",
                        state.iteration,
                        reason,
                    )
                )
                result = WorkflowResult(
                    state=state,
                    agent_results=agent_results,
                    transitions=transitions,
                    human_review=human_review,
                    publication_allowed=False,
                )
                safe_item_ids = [
                    item.pk
                    for item in (
                        list(getattr(research_result, "created_items", []) or [])
                        + list(getattr(research_result, "matched_items", []) or [])
                    )
                    if isinstance(item, CatalogItem) and item.pk is not None
                ]
                persist_workflow_result(
                    workflow_record,
                    result,
                    catalog_item_ids=safe_item_ids,
                )
                return result

        # Check persisted CatalogItems before entering CONTENT.
        catalog_items = self._collect_catalog_items(research_result)

        if not catalog_items:
            result = self._finish_without_items(
                discovery_run=discovery_run,
                research_result=research_result,
                state=state,
                agent_results=agent_results,
                transitions=transitions,
            )
            persist_workflow_result(workflow_record, result)
            return result

        transitions.append(
            self._transition(
                workflow_id,
                "RESEARCH",
                "CONTENT",
                "AGENT_COMPLETED",
                state.iteration,
                "Research Agent tamamlandı.",
            )
        )

        state.current_stage = "CONTENT"
        self._checkpoint(
            workflow_record=workflow_record,
            state=state,
            agent_results=agent_results,
            transitions=transitions,
            catalog_item_ids=[item.pk for item in catalog_items],
        )

        content_drafts = []

        for catalog_item in catalog_items:
            content_result = self._run_content(
                discovery_run=discovery_run,
                catalog_item=catalog_item,
                workflow_id=workflow_id,
                iteration=state.iteration,
                agent_results=agent_results,
            )
            self._checkpoint(
                workflow_record=workflow_record,
                state=state,
                agent_results=agent_results,
                transitions=transitions,
                catalog_item_ids=[item.pk for item in catalog_items],
            )

            if content_result is None:
                continue

            try:
                draft = ContentDraft.objects.get(
                    pk=content_result.draft_id,
                    discovery_run=discovery_run,
                    catalog_item=catalog_item,
                )

            except ContentDraft.DoesNotExist:
                self._record_failure(
                    agent_results=agent_results,
                    workflow_id=workflow_id,
                    agent_name="content_agent",
                    subject_type="CATALOG_ITEM",
                    subject_id=catalog_item.pk,
                    iteration=state.iteration,
                    error_code="CONTENT_DRAFT_NOT_FOUND",
                    error_message=(
                        "Content Agent tarafından döndürülen "
                        "taslak veritabanında bulunamadı."
                    ),
                )
                continue

            content_drafts.append(draft)
            self._checkpoint(
                workflow_record=workflow_record,
                state=state,
                agent_results=agent_results,
                transitions=transitions,
                catalog_item_ids=[item.pk for item in catalog_items],
            )

        if not content_drafts:
            result = self._finish_without_drafts(
                state=state,
                agent_results=agent_results,
                transitions=transitions,
            )
            persist_workflow_result(
                workflow_record,
                result,
                catalog_item_ids=[item.pk for item in catalog_items],
            )
            return result

        if request.include_images:
            transitions.append(
                self._transition(
                    workflow_id,
                    "CONTENT",
                    "IMAGE",
                    "AGENT_COMPLETED",
                    state.iteration,
                    "İçerik taslakları oluşturuldu.",
                )
            )

            state.current_stage = "IMAGE"
            self._checkpoint(
                workflow_record=workflow_record,
                state=state,
                agent_results=agent_results,
                transitions=transitions,
                catalog_item_ids=[item.pk for item in catalog_items],
            )

            # Image processing is only necessary for items
            # that have a successfully persisted content draft.
            for draft in content_drafts:
                self._run_images_and_copyright(
                    discovery_run=discovery_run,
                    catalog_item=draft.catalog_item,
                    workflow_id=workflow_id,
                    iteration=state.iteration,
                    agent_results=agent_results,
                )
                self._checkpoint(
                    workflow_record=workflow_record,
                    state=state,
                    agent_results=agent_results,
                    transitions=transitions,
                    catalog_item_ids=[item.pk for item in catalog_items],
                )

            transitions.append(
                self._transition(
                    workflow_id,
                    "IMAGE",
                    "COPYRIGHT",
                    "AGENT_COMPLETED",
                    state.iteration,
                    (
                        "Image Agent işlemleri tamamlandı. "
                        "Aday sonuçları ayrıca kaydedildi."
                    ),
                )
            )

            state.current_stage = "COPYRIGHT"

            transitions.append(
                self._transition(
                    workflow_id,
                    "COPYRIGHT",
                    "QUALITY",
                    "AGENT_COMPLETED",
                    state.iteration,
                    (
                        "Copyright Agent işlemleri tamamlandı. "
                        "Yayın izni verilmedi."
                    ),
                )
            )

        else:
            transitions.append(
                self._transition(
                    workflow_id,
                    "CONTENT",
                    "QUALITY",
                    "AGENT_COMPLETED",
                    state.iteration,
                    "Görsel aşaması istek kapsamında atlandı.",
                )
            )

        state.current_stage = "QUALITY"
        self._checkpoint(
            workflow_record=workflow_record,
            state=state,
            agent_results=agent_results,
            transitions=transitions,
            catalog_item_ids=[item.pk for item in catalog_items],
        )

        quality_requires_review = False

        for original_draft in content_drafts:
            active_draft = original_draft

            while True:
                quality_result = self._run_quality(
                    discovery_run=discovery_run,
                    draft=active_draft,
                    workflow_id=workflow_id,
                    iteration=state.iteration,
                    agent_results=agent_results,
                    workflow_state=state,
                )
                self._checkpoint(
                    workflow_record=workflow_record,
                    state=state,
                    agent_results=agent_results,
                    transitions=transitions,
                    catalog_item_ids=[item.pk for item in catalog_items],
                )

                if quality_result is None:
                    quality_requires_review = True
                    break

                quality_execution = next(
                    (
                        item for item in reversed(agent_results)
                        if (
                            item.agent_name == "quality_agent"
                            and item.subject_id == str(active_draft.pk)
                            and item.iteration == state.iteration
                        )
                    ),
                    None,
                )
                decision = str(quality_result.decision).upper()
                action = (
                    quality_execution.output.get("orchestrator_action")
                    if quality_execution is not None
                    else None
                )

                if action == "STOP_WORKFLOW":
                    reason = (
                        "Quality Agent kritik bir FAIL kararı verdi. "
                        "Otomatik işlem durduruldu; insan incelemesi gerekiyor."
                    )
                    state.status = "FAILED"
                    state.current_stage = "COMPLETED"
                    state.last_error = reason
                    human_review = HumanReviewRequest(
                        workflow_id=workflow_id,
                        subject_type="DISCOVERY_RUN",
                        subject_id=str(discovery_run.pk),
                        reason=reason,
                    )
                    transitions.append(
                        self._transition(
                            workflow_id,
                            "QUALITY",
                            "COMPLETED",
                            "ERROR",
                            state.iteration,
                            reason,
                        )
                    )
                    result = WorkflowResult(
                        state=state,
                        agent_results=agent_results,
                        transitions=transitions,
                        human_review=human_review,
                        publication_allowed=False,
                    )
                    persist_workflow_result(
                        workflow_record,
                        result,
                        catalog_item_ids=[item.pk for item in catalog_items],
                    )
                    return result

                if decision != "REWORK" or action != "ROUTE_FEEDBACK":
                    if decision != "PASS":
                        quality_requires_review = True
                    break

                routes = (
                    quality_execution.output.get("routes", [])
                    if quality_execution is not None
                    else []
                )

                # The current Research Agent contract is a one-shot discovery
                # operation. Do not rerun it blindly; unsupported targets are
                # escalated for human review instead of replaying discovery.
                if (
                    not routes
                    or any(
                        route.get("target_agent") != "content_agent"
                        for route in routes
                    )
                ):
                    quality_requires_review = True
                    break

                if state.iteration_limit_reached:
                    quality_requires_review = True
                    break

                feedback = [
                    {
                        "instruction": route["instruction"],
                        "reason": route["reason"],
                        "related_finding_codes": route.get(
                            "related_finding_codes", []
                        ),
                        "priority": route.get("priority", "MEDIUM"),
                    }
                    for route in routes
                ]
                next_iteration = state.iteration + 1

                transitions.append(
                    self._transition(
                        workflow_id,
                        "QUALITY",
                        "CONTENT",
                        "QUALITY_REWORK",
                        state.iteration,
                        "Quality geri bildirimi Content Agent'a yönlendirildi.",
                    )
                )
                state.iteration = next_iteration
                state.current_stage = "CONTENT"
                self._checkpoint(
                    workflow_record=workflow_record,
                    state=state,
                    agent_results=agent_results,
                    transitions=transitions,
                    catalog_item_ids=[item.pk for item in catalog_items],
                )

                content_result = self._run_content(
                    discovery_run=discovery_run,
                    catalog_item=active_draft.catalog_item,
                    workflow_id=workflow_id,
                    iteration=next_iteration,
                    agent_results=agent_results,
                    feedback=feedback,
                )

                self._checkpoint(
                    workflow_record=workflow_record,
                    state=state,
                    agent_results=agent_results,
                    transitions=transitions,
                    catalog_item_ids=[item.pk for item in catalog_items],
                )
                if content_result is None:
                    quality_requires_review = True
                    break

                try:
                    revised_draft = ContentDraft.objects.get(
                        pk=content_result.draft_id,
                        discovery_run=discovery_run,
                        catalog_item=active_draft.catalog_item,
                    )
                except ContentDraft.DoesNotExist:
                    quality_requires_review = True
                    self._record_failure(
                        agent_results=agent_results,
                        workflow_id=workflow_id,
                        agent_name="content_agent",
                        subject_type="CATALOG_ITEM",
                        subject_id=active_draft.catalog_item_id,
                        iteration=next_iteration,
                        error_code="REWORK_DRAFT_NOT_FOUND",
                        error_message=(
                            "Content Agent yeni taslak döndürdü ancak "
                            "taslak veritabanında bulunamadı."
                        ),
                    )
                    break

                state.current_stage = "QUALITY"
                transitions.append(
                    self._transition(
                        workflow_id,
                        "CONTENT",
                        "QUALITY",
                        "AGENT_COMPLETED",
                        state.iteration,
                        "Düzeltilmiş taslak yeniden kalite değerlendirmesine gönderildi.",
                    )
                )
                active_draft = revised_draft
                self._checkpoint(
                    workflow_record=workflow_record,
                    state=state,
                    agent_results=agent_results,
                    transitions=transitions,
                    catalog_item_ids=[item.pk for item in catalog_items],
                )

        # Any failed specialist execution must also be visible
        # in the final human review decision.
        latest_execution_by_subject = {}
        for execution in agent_results:
            latest_execution_by_subject[
                (
                    execution.agent_name,
                    execution.subject_type,
                    execution.subject_id,
                )
            ] = execution
        agent_failures = any(
            execution.status == "FAILED"
            for execution in latest_execution_by_subject.values()
        )

        if quality_requires_review:
            review_reason = (
                "Kalite değerlendirmesinde insan incelemesi "
                "veya ek işlem gerektiren sonuçlar bulundu. "
                "Otomatik içerik düzeltmesi yapılmadı."
            )

        elif agent_failures:
            review_reason = (
                "Uzman ajan aşamalarında başarısız işlemler "
                "bulundu. Sonuçların insan tarafından "
                "incelenmesi gerekiyor."
            )

        else:
            review_reason = (
                "İçerik taslakları insan incelemesi bekliyor."
            )

        # ContentDraft records remain pending human review.
        # A successful quality assessment does not approve publication.
        human_review = HumanReviewRequest(
            workflow_id=workflow_id,
            subject_type="DISCOVERY_RUN",
            subject_id=str(discovery_run.pk),
            reason=review_reason,
        )

        state.status = "WAITING_FOR_REVIEW"
        state.current_stage = "HUMAN_REVIEW"

        transitions.append(
            self._transition(
                workflow_id,
                "QUALITY",
                "HUMAN_REVIEW",
                "AGENT_COMPLETED",
                state.iteration,
                review_reason,
            )
        )

        result = WorkflowResult(
            state=state,
            agent_results=agent_results,
            transitions=transitions,
            human_review=human_review,
            publication_allowed=False,
        )
        persist_workflow_result(
            workflow_record,
            result,
            catalog_item_ids=[item.pk for item in catalog_items],
        )
        return result

    @staticmethod
    def _quarantine_unexpected_failure(*, workflow_record, error):
        """Persist unexpected runtime failures for human inspection.

        This is not a retry or resume operation. The latest persisted
        checkpoint is retained because the failed stage may already have
        produced external side effects.
        """

        with transaction.atomic():
            record = (
                OrchestratorWorkflow.objects.select_for_update()
                .get(pk=workflow_record.pk)
            )
            if record.status != OrchestratorWorkflow.Status.RUNNING:
                return None

            workflow_id = str(record.workflow_id)
            previous_stage = record.current_stage
            error_code = type(error).__name__
            last_error = (
                "Orchestrator beklenmeyen bir çalışma zamanı hatasıyla "
                f"karşılaştı ({error_code}). Workflow otomatik "
                "tekrar çalıştırılmadı; son checkpoint insan "
                "incelemesi için korundu."
            )
            agent_results = [
                AgentExecutionResult.model_validate(item)
                for item in (record.agent_results or [])
            ]
            transitions = [
                WorkflowTransition.model_validate(item)
                for item in (record.transitions or [])
            ]
            transitions.append(
                WorkflowTransition(
                    workflow_id=workflow_id,
                    from_stage=previous_stage,
                    to_stage="HUMAN_REVIEW",
                    reason="ERROR",
                    iteration=record.iteration,
                    details=last_error,
                )
            )

            state = WorkflowState(
                workflow_id=workflow_id,
                status="WAITING_FOR_REVIEW",
                current_stage="HUMAN_REVIEW",
                iteration=record.iteration,
                max_iterations=record.max_iterations,
                last_error=last_error,
            )
            human_review = HumanReviewRequest(
                workflow_id=workflow_id,
                subject_type="DISCOVERY_RUN",
                subject_id=str(record.discovery_run_id),
                reason=last_error,
            )
            result = WorkflowResult(
                state=state,
                agent_results=agent_results,
                transitions=transitions,
                human_review=human_review,
                publication_allowed=False,
            )
            persist_workflow_result(
                record,
                result,
                catalog_item_ids=record.catalog_item_ids,
            )
            return result

    def resume_after_candidate_reviews(self, workflow_id, request):
        """Resume a paused workflow after every candidate review is resolved."""

        return self.run(
            request,
            resume_workflow_id=workflow_id,
            resume_mode="candidate_review",
        )

    def resume_after_content_failure(self, workflow_id, request):
        """Retry a failed Content stage without rerunning Research.

        This is a single, guarded retry for workflows where every Content
        execution failed before producing a draft. A second retry is rejected.
        """

        return self.run(
            request,
            resume_workflow_id=workflow_id,
            resume_mode="content_failure",
        )

    @staticmethod
    def _claim_workflow_for_resume(
        *,
        resume_workflow_id,
        request,
        discovery_run,
        resume_mode="candidate_review",
    ):
        """Atomically claim a paused workflow after all candidate reviews resolve."""

        with transaction.atomic():
            try:
                record = (
                    OrchestratorWorkflow.objects
                    .select_for_update()
                    .get(workflow_id=resume_workflow_id)
                )
            except (OrchestratorWorkflow.DoesNotExist, ValueError, TypeError, DjangoValidationError) as exc:
                raise OrchestratorError(
                    "Devam ettirilecek Orchestrator workflow bulunamadı."
                ) from exc

            if record.discovery_run_id != discovery_run.pk:
                raise OrchestratorError(
                    "Workflow farklı bir DiscoveryRun kaydına ait."
                )

            if record.status != OrchestratorWorkflow.Status.WAITING_FOR_REVIEW:
                raise OrchestratorError(
                    "Yalnızca insan incelemesi bekleyen workflow devam ettirilebilir."
                )

            review_reason = (
                (record.human_review or {}).get("reason", "")
                if isinstance(record.human_review, dict)
                else ""
            )

            if resume_mode == "candidate_review":
                if "Candidate Review" not in review_reason:
                    raise OrchestratorError(
                        "Bu workflow Candidate Review onayı sonrası devam ettirilemez."
                    )
            elif resume_mode == "content_failure":
                executions = record.agent_results or []
                content_executions = [
                    item for item in executions
                    if isinstance(item, dict)
                    and item.get("agent_name") == "content_agent"
                ]
                has_successful_content = any(
                    item.get("status") == "SUCCESS"
                    for item in content_executions
                )
                has_failed_content = any(
                    item.get("status") == "FAILED"
                    for item in content_executions
                )
                already_retried = any(
                    isinstance(item, dict)
                    and item.get("reason") == "CONTENT_RETRY"
                    for item in (record.transitions or [])
                )
                existing_drafts = ContentDraft.objects.filter(
                    discovery_run=discovery_run,
                    catalog_item_id__in=record.catalog_item_ids,
                ).exists()
                if (
                    "Hiçbir katalog kaydı için içerik taslağı" not in review_reason
                    or not record.catalog_item_ids
                    or not has_failed_content
                    or has_successful_content
                    or already_retried
                    or existing_drafts
                ):
                    raise OrchestratorError(
                        "Workflow yalnızca ilk Content Agent başarısızlığından sonra devam ettirilebilir."
                    )
            else:
                raise OrchestratorError("Geçersiz workflow devam ettirme türü.")

            if (
                record.max_iterations != request.max_iterations
                or record.include_images != request.include_images
            ):
                raise OrchestratorError(
                    "Devam isteği, kayıtlı workflow ayarlarıyla uyuşmuyor."
                )

            pending_exists = DiscoveryCandidateReview.objects.filter(
                discovery_run=discovery_run,
                status=DiscoveryCandidateReview.Status.PENDING,
            ).exists()
            if pending_exists:
                raise OrchestratorError(
                    "Workflow devam ettirilemez: bekleyen Candidate Review kayıtları var."
                )

            updated_count = OrchestratorWorkflow.objects.filter(
                pk=record.pk,
                status=OrchestratorWorkflow.Status.WAITING_FOR_REVIEW,
            ).update(
                status=OrchestratorWorkflow.Status.RUNNING,
                current_stage="CONTENT",
            )
            if updated_count != 1:
                raise OrchestratorError(
                    "Workflow başka bir işlem tarafından devam ettirildi."
                )
            record.refresh_from_db()
            return record

    @staticmethod
    def _checkpoint(
        *,
        workflow_record,
        state,
        agent_results,
        transitions,
        catalog_item_ids=None,
    ):
        """Persist the latest safe workflow snapshot while execution is active."""

        snapshot = WorkflowResult(
            state=state,
            agent_results=agent_results,
            transitions=transitions,
            publication_allowed=False,
        )
        persist_workflow_result(
            workflow_record,
            snapshot,
            catalog_item_ids=catalog_item_ids,
        )

    @staticmethod
    def _validate_request(request):
        """Validate the incoming workflow request."""

        try:
            if isinstance(request, WorkflowRequest):
                return request

            return WorkflowRequest.model_validate(request)

        except Exception as exc:
            raise OrchestratorError(
                "Geçersiz Orchestrator WorkflowRequest."
            ) from exc

    @staticmethod
    def _get_discovery_run(discovery_run_id):
        """Retrieve the persisted DiscoveryRun."""

        try:
            return DiscoveryRun.objects.get(
                pk=discovery_run_id
            )

        except DiscoveryRun.DoesNotExist as exc:
            raise OrchestratorError(
                "Belirtilen DiscoveryRun bulunamadı."
            ) from exc

    def _run_research(
        self,
        *,
        discovery_run,
        subject_name=None,
        workflow_id,
        iteration,
        agent_results,
    ):
        """Execute Research Agent and record its result."""

        # DiscoveryRun.name is a batch label, not necessarily the destination.
        # Keep the fallback for older clients; new workflows should pass the
        # actual destination through WorkflowRequest.subject_name.
        subject_name = (
            subject_name
            or discovery_run.name
            or ""
        ).strip()

        # discovery_goal describes the workflow objective; it is not a
        # search phrase. Keep provider queries focused on the destination
        # and its geographic context. The research pipeline adds dedicated
        # official and academic discovery queries independently.
        query_parts = [
            subject_name,
            (discovery_run.city or "").strip(),
            (discovery_run.country or "").strip(),
        ]

        query = " ".join(
            part for part in query_parts if part
        ).strip()

        try:
            result = run_research_agent(
                discovery_run=discovery_run,
                query=query,
                subject_name=subject_name,
                llm_client=self.research_llm_client,
                max_results=self.max_results,
                search_depth=self.search_depth,
            )

            self._validate_research_result(
                result,
                discovery_run=discovery_run,
            )

            agent_results.append(
                AgentExecutionResult(
                    workflow_id=workflow_id,
                    agent_name="research_agent",
                    status="SUCCESS",
                    subject_type="DISCOVERY_RUN",
                    subject_id=str(discovery_run.pk),
                    iteration=iteration,
                    output={
                        "discovery_run_id": result.discovery_run_id,
                        "status": result.status,
                        "outcome": (
                            "CANDIDATES_FOUND"
                            if result.created_items or result.matched_items
                            else "REVIEW_REQUIRED"
                            if result.reviews
                            else "NO_CANDIDATES"
                        ),
                        "research_metrics": {
                            "collected_sources": getattr(
                                getattr(result, "research_result", None),
                                "collected_count",
                                0,
                            ),
                            "reused_sources": getattr(
                                getattr(result, "research_result", None),
                                "reused_source_count",
                                0,
                            ),
                            "evaluated_sources": getattr(
                                getattr(result, "research_result", None),
                                "evaluated_count",
                                0,
                            ),
                            "processed_sources": getattr(
                                getattr(result, "research_result", None),
                                "processed_count",
                                0,
                            ),
                            "pending_sources": getattr(
                                getattr(result, "research_result", None),
                                "pending_count",
                                0,
                            ),
                            "rejected_sources": getattr(
                                getattr(result, "research_result", None),
                                "rejected_count",
                                0,
                            ),
                            "candidate_eligible_sources": getattr(
                                getattr(result, "research_result", None),
                                "extract_eligible_count",
                                0,
                            ),
                        },
                        "created_item_ids": [
                            item.pk
                            for item in result.created_items
                        ],
                        "matched_item_ids": [
                            item.pk
                            for item in result.matched_items
                        ],
                        "candidates_found": result.candidates_found,
                        "candidates_created": result.candidates_created,
                        "duplicates_found": result.duplicates_found,
                        "failed_candidates": result.failed_candidates,
                        "errors": result.errors,
                    },
                )
            )

            return result

        except Exception as exc:
            self._record_failure(
                agent_results=agent_results,
                workflow_id=workflow_id,
                agent_name="research_agent",
                subject_type="DISCOVERY_RUN",
                subject_id=discovery_run.pk,
                iteration=iteration,
                error_code="RESEARCH_AGENT_FAILED",
                error_message=str(exc),
            )
            return None

    @staticmethod
    def _validate_research_result(result, *, discovery_run):
        """Validate Research Agent output and item provenance."""

        if result is None:
            raise ValueError("Research Agent boş sonuç döndürdü.")

        required_fields = (
            "discovery_run_id",
            "status",
            "created_items",
            "matched_items",
            "reviews",
            "errors",
            "candidates_found",
            "candidates_created",
            "duplicates_found",
            "failed_candidates",
        )
        missing_fields = [
            field for field in required_fields
            if not hasattr(result, field)
        ]
        if missing_fields:
            raise ValueError(
                "Research Agent sonucu eksik alanlar içeriyor: "
                + ", ".join(missing_fields)
            )

        if result.discovery_run_id != discovery_run.pk:
            raise ValueError(
                "Research Agent sonucu farklı bir DiscoveryRun için "
                "oluşturulmuş."
            )

        if result.status not in {"completed", "completed_with_warnings"}:
            raise ValueError(
                "Research Agent geçersiz tamamlanma durumu döndürdü."
            )

        for field in ("created_items", "matched_items", "reviews", "errors"):
            if not isinstance(getattr(result, field), list):
                raise ValueError(
                    f"Research Agent {field} alanı liste olmalıdır."
                )

        for field in (
            "candidates_found",
            "candidates_created",
            "duplicates_found",
            "failed_candidates",
        ):
            value = getattr(result, field)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError(
                    f"Research Agent {field} alanı negatif olmayan "
                    "bir tam sayı olmalıdır."
                )

        for field in ("created_items", "matched_items"):
            for item in getattr(result, field):
                if not isinstance(item, CatalogItem) or item.pk is None:
                    raise ValueError(
                        f"Research Agent {field} içinde geçersiz "
                        "CatalogItem bulundu."
                    )

                if item.item_type != CatalogItem.ItemType.DESTINATION:
                    raise ValueError(
                        "Research Agent destinasyon dışı CatalogItem döndürdü."
                    )

                persisted = CatalogItem.objects.filter(
                    pk=item.pk,
                    item_type=CatalogItem.ItemType.DESTINATION,
                ).exists()
                if not persisted:
                    raise ValueError(
                        "Research Agent kaydedilmemiş veya bulunamayan "
                        "CatalogItem döndürdü."
                    )

                has_run_evidence = DiscoveryEvidence.objects.filter(
                    discovery_run=discovery_run,
                    catalog_item_id=item.pk,
                ).exists()
                if not has_run_evidence:
                    raise ValueError(
                        "Research Agent CatalogItem kaydı için bu "
                        "DiscoveryRun'a ait kanıt bulunamadı."
                    )

        for review in result.reviews:
            if (
                not isinstance(review, DiscoveryCandidateReview)
                or review.pk is None
                or review.discovery_run_id != discovery_run.pk
            ):
                raise ValueError(
                    "Research Agent başka bir DiscoveryRun'a ait veya "
                    "geçersiz Candidate Review döndürdü."
                )

            if not DiscoveryCandidateReview.objects.filter(
                pk=review.pk,
                discovery_run=discovery_run,
            ).exists():
                raise ValueError(
                    "Research Agent Candidate Review kaydı veritabanında "
                    "bulunamadı."
                )

    @staticmethod
    def _collect_catalog_items(research_result):
        """Return unique persisted destination items."""

        items = []
        seen_ids = set()

        for item in (
            list(research_result.created_items)
            + list(research_result.matched_items)
        ):
            if not isinstance(item, CatalogItem):
                continue

            if item.pk is None or item.pk in seen_ids:
                continue

            if item.item_type != CatalogItem.ItemType.DESTINATION:
                continue

            seen_ids.add(item.pk)
            items.append(item)

        return items

    def _run_content(
        self,
        *,
        discovery_run,
        catalog_item,
        workflow_id,
        iteration,
        agent_results,
        feedback=None,
    ):
        """Generate content for one CatalogItem, optionally applying Quality feedback."""

        try:
            content_kwargs = {
                "discovery_run": discovery_run,
                "catalog_item": catalog_item,
                "llm_client": self.content_llm_client,
            }
            if feedback:
                content_kwargs["feedback"] = feedback

            result = self.content_agent.generate_content(**content_kwargs)

            if result is None:
                raise ValueError("Content Agent boş sonuç döndürdü.")

            required_result_fields = (
                "catalog_item_id",
                "draft_id",
                "used_source_ids",
                "skipped_source_count",
                "message",
            )
            missing_result_fields = [
                field for field in required_result_fields
                if not hasattr(result, field)
            ]
            if missing_result_fields:
                raise ValueError(
                    "Content Agent sonucu eksik alanlar içeriyor: "
                    + ", ".join(missing_result_fields)
                )

            if (
                isinstance(result.catalog_item_id, bool)
                or not isinstance(result.catalog_item_id, int)
                or result.catalog_item_id != catalog_item.pk
            ):
                raise ValueError(
                    "Content Agent sonucu farklı veya geçersiz bir "
                    "CatalogItem kimliği içeriyor."
                )

            if (
                isinstance(result.draft_id, bool)
                or not isinstance(result.draft_id, int)
                or result.draft_id < 1
            ):
                raise ValueError(
                    "Content Agent geçerli bir draft_id döndürmedi."
                )

            if (
                isinstance(result.skipped_source_count, bool)
                or not isinstance(result.skipped_source_count, int)
                or result.skipped_source_count < 0
            ):
                raise ValueError(
                    "Content Agent geçersiz skipped_source_count döndürdü."
                )

            if not isinstance(result.used_source_ids, (list, tuple)):
                raise ValueError(
                    "Content Agent used_source_ids alanı liste olmalıdır."
                )

            if any(
                isinstance(source_id, bool)
                or not isinstance(source_id, int)
                or source_id < 1
                for source_id in result.used_source_ids
            ):
                raise ValueError(
                    "Content Agent used_source_ids pozitif tam sayılardan oluşmalıdır."
                )

            if len(result.used_source_ids) != len(set(result.used_source_ids)):
                raise ValueError(
                    "Content Agent used_source_ids tekrarlanan kimlik içeremez."
                )

            if not isinstance(result.message, str):
                raise ValueError(
                    "Content Agent message alanı metin olmalıdır."
                )

            agent_results.append(
                AgentExecutionResult(
                    workflow_id=workflow_id,
                    agent_name="content_agent",
                    status="SUCCESS",
                    subject_type="CATALOG_ITEM",
                    subject_id=str(catalog_item.pk),
                    iteration=iteration,
                    output={
                        "catalog_item_id": result.catalog_item_id,
                        "draft_id": result.draft_id,
                        "used_source_ids": result.used_source_ids,
                        "skipped_source_count": (
                            result.skipped_source_count
                        ),
                        "message": result.message,
                        "quality_feedback_applied": bool(feedback),
                        "quality_feedback_finding_codes": sorted({
                            code
                            for item in (feedback or [])
                            for code in item.get("related_finding_codes", [])
                        }),
                    },
                )
            )

            return result

        except Exception as exc:
            self._record_failure(
                agent_results=agent_results,
                workflow_id=workflow_id,
                agent_name="content_agent",
                subject_type="CATALOG_ITEM",
                subject_id=catalog_item.pk,
                iteration=iteration,
                error_code="CONTENT_AGENT_FAILED",
                error_message=str(exc),
            )
            return None

    def _run_images_and_copyright(
        self,
        *,
        discovery_run,
        catalog_item,
        workflow_id,
        iteration,
        agent_results,
    ):
        """Run image discovery and copyright assessment."""

        try:
            search_run = ImageSearchRun.objects.create(
                discovery_run=discovery_run,
                catalog_item=catalog_item,
                provider=ImageSearchRun.Provider.WIKIMEDIA,
                search_query=self._build_image_query(catalog_item),
            )

            image_result = self.image_agent.process_search_run(
                search_run,
                client=self.image_client,
                download_images=True,
            )

            if image_result is None:
                raise ValueError("Image Agent boş sonuç döndürdü.")

            required_result_fields = (
                "search_run_id", "status", "results_count",
                "created", "updated", "candidate_results",
            )
            missing_result_fields = [
                field for field in required_result_fields
                if not hasattr(image_result, field)
            ]
            if missing_result_fields:
                raise ValueError(
                    "Image Agent sonucu eksik alanlar içeriyor: "
                    + ", ".join(missing_result_fields)
                )

            if (
                isinstance(image_result.search_run_id, bool)
                or not isinstance(image_result.search_run_id, int)
                or image_result.search_run_id != search_run.pk
            ):
                raise ValueError(
                    "Image Agent sonucu farklı veya geçersiz bir ImageSearchRun kimliği içeriyor."
                )

            if image_result.status not in ImageSearchRun.Status.values:
                raise ValueError(
                    "Image Agent geçersiz bir arama durumu döndürdü."
                )

            for field in ("results_count", "created", "updated"):
                value = getattr(image_result, field)
                if (
                    isinstance(value, bool)
                    or not isinstance(value, int)
                    or value < 0
                ):
                    raise ValueError(
                        f"Image Agent {field} alanı negatif olmayan bir tam sayı olmalıdır."
                    )

            if not isinstance(image_result.candidate_results, (list, tuple)):
                raise ValueError(
                    "Image Agent candidate_results alanı liste veya tuple olmalıdır."
                )

            candidate_results = tuple(image_result.candidate_results)
            seen_candidate_ids = set()
            for candidate_result in candidate_results:
                required_candidate_fields = (
                    "candidate_id",
                    "evidence_package",
                    "error",
                    "download_result",
                    "download_error",
                )
                missing_candidate_fields = [
                    field for field in required_candidate_fields
                    if not hasattr(candidate_result, field)
                ]
                if missing_candidate_fields:
                    raise ValueError(
                        "Image Agent aday sonucu eksik alanlar içeriyor: "
                        + ", ".join(missing_candidate_fields)
                    )

                candidate_id = candidate_result.candidate_id
                if (
                    isinstance(candidate_id, bool)
                    or not isinstance(candidate_id, int)
                    or candidate_id < 1
                ):
                    raise ValueError(
                        "Image Agent geçersiz candidate_id döndürdü."
                    )
                if candidate_id in seen_candidate_ids:
                    raise ValueError(
                        "Image Agent tekrarlanan candidate_id döndürdü."
                    )
                seen_candidate_ids.add(candidate_id)

                verification_id = candidate_result.verification_id
                if verification_id is not None and (
                    isinstance(verification_id, bool)
                    or not isinstance(verification_id, int)
                    or verification_id < 1
                ):
                    raise ValueError(
                        "Image Agent geçersiz verification_id döndürdü."
                    )

                if not isinstance(candidate_result.error, str):
                    raise ValueError(
                        "Image Agent aday hata açıklaması metin olmalıdır."
                    )

                if not isinstance(candidate_result.download_error, str):
                    raise ValueError(
                        "Image Agent indirme hata açıklaması metin olmalıdır."
                    )

                download_result = candidate_result.download_result
                if download_result is not None:
                    if not isinstance(download_result, dict):
                        raise ValueError(
                            "Image Agent download_result alanı sözlük veya None olmalıdır."
                        )

                    expected_download_fields = {
                        "candidate_id",
                        "file_name",
                        "width",
                        "height",
                        "file_format",
                        "sha256",
                    }
                    if not expected_download_fields.issubset(download_result):
                        raise ValueError(
                            "Image Agent indirme sonucu gerekli dosya bilgilerini içermiyor."
                        )

                    if (
                        isinstance(download_result["candidate_id"], bool)
                        or not isinstance(download_result["candidate_id"], int)
                        or download_result["candidate_id"] != candidate_id
                    ):
                        raise ValueError(
                            "Image Agent indirme sonucu farklı veya geçersiz bir candidate_id içeriyor."
                        )

                    if (
                        not isinstance(download_result["file_name"], str)
                        or not download_result["file_name"].strip()
                        or isinstance(download_result["width"], bool)
                        or not isinstance(download_result["width"], int)
                        or download_result["width"] < 1
                        or isinstance(download_result["height"], bool)
                        or not isinstance(download_result["height"], int)
                        or download_result["height"] < 1
                        or download_result["file_format"] not in {"jpeg", "png", "webp"}
                        or not isinstance(download_result["sha256"], str)
                        or len(download_result["sha256"]) != 64
                        or any(
                            character not in "0123456789abcdef"
                            for character in download_result["sha256"].lower()
                        )
                    ):
                        raise ValueError(
                            "Image Agent indirme sonucu geçersiz dosya metadata'sı içeriyor."
                        )

                    try:
                        persisted_candidate = ImageCandidate.objects.get(
                            pk=candidate_id,
                            search_run=search_run,
                        )
                    except ImageCandidate.DoesNotExist as exc:
                        raise ValueError(
                            "İndirilen görsel adayı ilgili ImageSearchRun kaydında bulunamadı."
                        ) from exc

                    if (
                        not persisted_candidate.image_file
                        or persisted_candidate.image_file.name
                        != download_result["file_name"]
                        or persisted_candidate.width != download_result["width"]
                        or persisted_candidate.height != download_result["height"]
                        or persisted_candidate.file_format
                        != download_result["file_format"]
                        or persisted_candidate.file_hash_sha256
                        != download_result["sha256"]
                        or not persisted_candidate.image_file.storage.exists(
                            persisted_candidate.image_file.name
                        )
                    ):
                        raise ValueError(
                            "Image Agent indirme sonucu kalıcı dosya kaydıyla eşleşmiyor."
                        )

                    if candidate_result.download_error:
                        raise ValueError(
                            "Image Agent aynı aday için hem indirme sonucu hem hata döndürdü."
                        )

        except Exception as exc:
            self._record_failure(
                agent_results=agent_results,
                workflow_id=workflow_id,
                agent_name="image_agent",
                subject_type="CATALOG_ITEM",
                subject_id=catalog_item.pk,
                iteration=iteration,
                error_code="IMAGE_AGENT_FAILED",
                error_message=str(exc),
            )
            return

        candidate_results = tuple(
            getattr(image_result, "candidate_results", ()) or ()
        )

        successful_candidates = sum(
            1
            for candidate in candidate_results
            if candidate.evidence_package is not None
        )

        failed_candidates = (
            len(candidate_results) - successful_candidates
        )
        downloaded_candidates = sum(
            1 for candidate in candidate_results
            if candidate.download_result is not None
        )
        download_failed_candidates = sum(
            1 for candidate in candidate_results
            if bool(candidate.download_error)
        )

        image_status = str(
            image_result.status or ""
        ).strip().upper()

        explicitly_failed_statuses = {
            "FAILED",
            "FAILURE",
            "ERROR",
            "CANCELLED",
            "PARTIAL",
        }

        image_execution_failed = (
            image_status in explicitly_failed_statuses
            or failed_candidates > 0
        )

        if image_execution_failed:
            image_execution_status = "FAILED"

            if image_status in explicitly_failed_statuses:
                error_code = "IMAGE_SEARCH_FAILED"
                error_message = (
                    "Image Agent arama durumu: "
                    f"{image_result.status}"
                )
            else:
                error_code = "IMAGE_CANDIDATE_PROCESSING_FAILED"
                error_message = (
                    f"{failed_candidates} görsel adayının "
                    "kanıt paketi oluşturulamadı."
                )

        else:
            image_execution_status = "SUCCESS"
            error_code = None
            error_message = None

        image_output = {
            "search_run_id": image_result.search_run_id,
            "status": image_result.status,
            "results_count": image_result.results_count,
            "created": image_result.created,
            "updated": image_result.updated,
            "successful_candidates": successful_candidates,
            "failed_candidates": failed_candidates,
            "downloaded_candidates": downloaded_candidates,
            "download_failed_candidates": download_failed_candidates,
            "candidate_ids": [
                candidate.candidate_id
                for candidate in candidate_results
            ],
        }

        image_execution = AgentExecutionResult(
            workflow_id=workflow_id,
            agent_name="image_agent",
            status=image_execution_status,
            subject_type="CATALOG_ITEM",
            subject_id=str(catalog_item.pk),
            iteration=iteration,
            output=image_output,
            error_code=error_code,
            error_message=error_message,
        )

        agent_results.append(image_execution)

        # Record download failures independently from rights evidence.
        # A failed download must not prevent Copyright Agent from assessing
        # an otherwise valid evidence package.
        for candidate_result in candidate_results:
            if candidate_result.download_error:
                self._record_failure(
                    agent_results=agent_results,
                    workflow_id=workflow_id,
                    agent_name="image_agent",
                    subject_type="IMAGE_CANDIDATE",
                    subject_id=candidate_result.candidate_id,
                    iteration=iteration,
                    error_code="IMAGE_DOWNLOAD_FAILED",
                    error_message=candidate_result.download_error,
                )

            if candidate_result.evidence_package is None:
                candidate_error = (
                    candidate_result.error
                    or "Aday için kanıt paketi oluşturulamadı."
                )

                self._record_failure(
                    agent_results=agent_results,
                    workflow_id=workflow_id,
                    agent_name="image_agent",
                    subject_type="IMAGE_CANDIDATE",
                    subject_id=candidate_result.candidate_id,
                    iteration=iteration,
                    error_code="IMAGE_EVIDENCE_PACKAGE_MISSING",
                    error_message=candidate_error,
                )
                continue

            try:
                copyright_result = (
                    self.copyright_agent.process_image_agent_result(
                        candidate_result
                    )
                )

                agent_results.append(
                    AgentExecutionResult(
                        workflow_id=workflow_id,
                        agent_name="copyright_agent",
                        status="SUCCESS",
                        subject_type="IMAGE_CANDIDATE",
                        subject_id=str(
                            copyright_result.candidate_id
                        ),
                        iteration=iteration,
                        output={
                            "candidate_id": (
                                copyright_result.candidate_id
                            ),
                            "verification_id": (
                                copyright_result.verification_id
                            ),
                            "assessment_id": (
                                copyright_result.assessment_id
                            ),
                            "recommendation": str(
                                copyright_result.recommendation
                            ),
                            "risk_level": str(
                                copyright_result.risk_level
                            ),
                            "publication_allowed": False,
                        },
                    )
                )

            except Exception as exc:
                self._record_failure(
                    agent_results=agent_results,
                    workflow_id=workflow_id,
                    agent_name="copyright_agent",
                    subject_type="IMAGE_CANDIDATE",
                    subject_id=candidate_result.candidate_id,
                    iteration=iteration,
                    error_code="COPYRIGHT_AGENT_FAILED",
                    error_message=str(exc),
                )

    def _run_quality(
        self,
        *,
        discovery_run,
        draft,
        workflow_id,
        iteration,
        agent_results,
        workflow_state,
    ):
        """Assess one ContentDraft and translate its outcome into a directive."""

        try:
            result = self.quality_agent.assess_destination_content(
                discovery_run,
                draft,
                workflow_id=workflow_id,
                iteration=iteration,
            )

            if not isinstance(result, QualityAgentResult):
                raise ValueError(
                    "Quality Agent geçerli bir QualityAgentResult döndürmedi."
                )

            assessment = result.assessment

            if result.workflow_id != workflow_id:
                raise ValueError(
                    "Quality Agent sonucu farklı bir workflow_id içeriyor."
                )

            if result.subject_type != "DESTINATION_CONTENT":
                raise ValueError(
                    "Quality Agent sonucu beklenmeyen subject_type içeriyor."
                )

            if result.subject_id != str(draft.pk):
                raise ValueError(
                    "Quality Agent sonucu farklı bir ContentDraft içeriyor."
                )

            if result.iteration != iteration:
                raise ValueError(
                    "Quality Agent sonucu farklı bir iteration içeriyor."
                )

            if result.decision != assessment.decision:
                raise ValueError(
                    "Quality Agent karar alanı ile assessment kararı uyuşmuyor."
                )

            if result.risk_level != assessment.risk_level:
                raise ValueError(
                    "Quality Agent risk seviyesi ile assessment uyuşmuyor."
                )

            decision_result = decide_quality_outcome(
                assessment,
                workflow_state,
            )

            agent_results.append(
                AgentExecutionResult(
                    workflow_id=workflow_id,
                    agent_name="quality_agent",
                    status="SUCCESS",
                    subject_type=result.subject_type,
                    subject_id=str(result.subject_id),
                    iteration=iteration,
                    quality_assessment=assessment,
                    output={
                        "workflow_id": result.workflow_id,
                        "subject_type": result.subject_type,
                        "subject_id": result.subject_id,
                        "decision": str(result.decision),
                        "risk_level": str(result.risk_level),
                        "agent_name": result.agent_name,
                        "agent_version": result.agent_version,
                        "publication_allowed": False,
                        "orchestrator_action": decision_result.action,
                        "human_review_required": (
                            decision_result.human_review_required
                        ),
                        "routes": [
                            route.model_dump(mode="json")
                            for route in decision_result.routes
                        ],
                        "directives": [
                            directive.model_dump(mode="json")
                            for directive in decision_result.directives
                        ],
                    },
                )
            )

            return result

        except Exception as exc:
            self._record_failure(
                agent_results=agent_results,
                workflow_id=workflow_id,
                agent_name="quality_agent",
                subject_type="CONTENT_DRAFT",
                subject_id=draft.pk,
                iteration=iteration,
                error_code="QUALITY_AGENT_FAILED",
                error_message=str(exc),
            )
            return None

    @staticmethod
    def _build_image_query(catalog_item):
        """Build a conservative image search query."""

        parts = [
            catalog_item.name,
            catalog_item.city,
            catalog_item.country,
        ]

        return " ".join(
            part.strip()
            for part in parts
            if isinstance(part, str) and part.strip()
        )[:500]

    @staticmethod
    def _record_failure(
        *,
        agent_results,
        workflow_id,
        agent_name,
        subject_type,
        subject_id,
        iteration,
        error_code,
        error_message,
    ):
        """Append a standardized failed execution result."""

        agent_results.append(
            AgentExecutionResult(
                workflow_id=workflow_id,
                agent_name=agent_name,
                status="FAILED",
                subject_type=subject_type,
                subject_id=str(subject_id),
                iteration=iteration,
                error_code=error_code,
                error_message=(
                    error_message or "Bilinmeyen hata."
                ),
            )
        )

    @staticmethod
    def _transition(
        workflow_id,
        from_stage,
        to_stage,
        reason,
        iteration,
        details=None,
    ):
        """Create a validated workflow transition."""

        return WorkflowTransition(
            workflow_id=workflow_id,
            from_stage=from_stage,
            to_stage=to_stage,
            reason=reason,
            iteration=iteration,
            details=details,
        )

    def _finish_without_items(
        self,
        *,
        discovery_run,
        research_result,
        state,
        agent_results,
        transitions,
    ):
        """Finish safely when Research returns no CatalogItems."""

        pending_reviews = list(
            getattr(research_result, "reviews", []) or []
        )

        # Pending duplicate reviews are handled by the dedicated gate before
        # this method is reached. With no CatalogItem and no pending review,
        # there is nothing for a human to approve: finish with an explicit
        # no-output outcome instead of creating a misleading review request.
        if pending_reviews:
            reason = (
                "Research Agent tamamlandı ancak "
                f"{len(pending_reviews)} aday insan incelemesi "
                "beklediği için içerik işleme aşamasına geçilmedi."
            )
            state.status = "WAITING_FOR_REVIEW"
            state.current_stage = "HUMAN_REVIEW"
            review = HumanReviewRequest(
                workflow_id=state.workflow_id,
                subject_type="DISCOVERY_RUN",
                subject_id=str(discovery_run.pk),
                reason=reason,
            )
            target_stage = "HUMAN_REVIEW"
            transition_reason = "REVIEW_REQUIRED"
        else:
            reason = (
                "Araştırma tamamlandı ancak kullanılabilir kaynaklardan "
                "destinasyon adayı üretilemedi. Yeni kaynak veya daha "
                "uygun araştırma girdisi gerekiyor."
            )
            state.status = "COMPLETED"
            state.current_stage = "COMPLETED"
            review = None
            target_stage = "COMPLETED"
            transition_reason = "NO_CANDIDATES"

        transitions.append(
            self._transition(
                state.workflow_id,
                "RESEARCH",
                target_stage,
                transition_reason,
                state.iteration,
                reason,
            )
        )

        return WorkflowResult(
            state=state,
            agent_results=agent_results,
            transitions=transitions,
            human_review=review,
            publication_allowed=False,
        )

    def _finish_without_drafts(
        self,
        *,
        state,
        agent_results,
        transitions,
    ):
        """Finish safely when no content draft was generated."""

        reason = (
            "Hiçbir katalog kaydı için içerik taslağı "
            "oluşturulamadı. İnsan incelemesi gerekiyor."
        )

        state.status = "WAITING_FOR_REVIEW"
        state.current_stage = "HUMAN_REVIEW"

        discovery_result = next(
            (
                result
                for result in agent_results
                if result.agent_name == "research_agent"
            ),
            None,
        )

        subject_id = (
            discovery_result.subject_id
            if discovery_result is not None
            else "unknown"
        )

        review = HumanReviewRequest(
            workflow_id=state.workflow_id,
            subject_type="DISCOVERY_RUN",
            subject_id=str(subject_id),
            reason=reason,
        )

        transitions.append(
            self._transition(
                state.workflow_id,
                "CONTENT",
                "HUMAN_REVIEW",
                "AGENT_COMPLETED",
                state.iteration,
                reason,
            )
        )

        return WorkflowResult(
            state=state,
            agent_results=agent_results,
            transitions=transitions,
            human_review=review,
            publication_allowed=False,
        )


def run_orchestrator_workflow(
    request,
    *,
    research_llm_client=None,
    content_llm_client=None,
    image_client=None,
    max_results=5,
    search_depth="basic",
):
    """Convenience entry point for running the Orchestrator."""

    orchestrator = Orchestrator(
        research_llm_client=research_llm_client,
        content_llm_client=content_llm_client,
        image_client=image_client,
        max_results=max_results,
        search_depth=search_depth,
    )

    return orchestrator.run(request)