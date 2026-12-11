"""Persistence helpers for durable Orchestrator workflow state."""

from django.utils import timezone
from django.db import transaction

from apps.catalog.contracts.orchestrator import WorkflowTransition
from apps.catalog.models import OrchestratorWorkflow


def persist_workflow_result(
    workflow_record,
    result,
    *,
    catalog_item_ids=None,
):
    """Persist a validated workflow snapshot without granting publication."""

    if not isinstance(workflow_record, OrchestratorWorkflow):
        raise TypeError("workflow_record must be an OrchestratorWorkflow.")

    workflow_record.status = result.state.status
    workflow_record.current_stage = result.state.current_stage
    workflow_record.iteration = result.state.iteration
    workflow_record.agent_results = [
        item.model_dump(mode="json")
        for item in result.agent_results
    ]
    workflow_record.transitions = [
        item.model_dump(mode="json")
        for item in result.transitions
    ]
    workflow_record.human_review = (
        result.human_review.model_dump(mode="json")
        if result.human_review is not None
        else None
    )
    workflow_record.last_error = result.state.last_error or ""

    if catalog_item_ids is not None:
        workflow_record.catalog_item_ids = sorted(
            {int(item_id) for item_id in catalog_item_ids}
        )

    if result.state.status in {"FAILED", "COMPLETED", "CANCELLED"}:
        workflow_record.finished_at = timezone.now()
    else:
        workflow_record.finished_at = None

    workflow_record.save(
        update_fields=[
            "status",
            "current_stage",
            "iteration",
            "agent_results",
            "transitions",
            "human_review",
            "last_error",
            "catalog_item_ids",
            "finished_at",
            "updated_at",
        ]
    )

    return workflow_record



def recover_stale_workflows(*, stale_before, batch_size=100):
    """Move stale RUNNING workflows to human review without replaying agents.

    Call this only after independently confirming that the worker process
    is no longer active; a healthy long-running call can also look stale.
    A worker may have stopped after an external side effect but before its
    result was checkpointed. Replaying such a stage automatically could
    duplicate discovery, image searches, or generated drafts. Recovery
    therefore quarantines stale executions for explicit human inspection.
    This does not provide a generic workflow resume or global idempotency.
    """

    if stale_before is None:
        raise ValueError("stale_before is required.")

    if batch_size < 1:
        raise ValueError("batch_size must be at least 1.")

    recovered_ids = []

    with transaction.atomic():
        records = list(
            OrchestratorWorkflow.objects.select_for_update()
            .filter(
                status=OrchestratorWorkflow.Status.RUNNING,
                updated_at__lt=stale_before,
            )
            .order_by("updated_at")[:batch_size]
        )

        for record in records:
            previous_stage = record.current_stage
            reason = (
                "Workflow beklenenden uzun süredir RUNNING durumunda. "
                f"Son kayıtlı aşama: {record.current_stage}. "
                "Harici işlemlerin tamamlanıp tamamlanmadığı kesin "
                "olarak belirlenemediğinden ajanlar otomatik yeniden "
                "çalıştırılmadı. İnsan incelemesi gerekiyor."
            )
            record.status = OrchestratorWorkflow.Status.WAITING_FOR_REVIEW
            record.current_stage = "HUMAN_REVIEW"
            record.human_review = {
                "workflow_id": str(record.workflow_id),
                "subject_type": "DISCOVERY_RUN",
                "subject_id": str(record.discovery_run_id),
                "reason": reason,
            }
            transitions = list(record.transitions or [])
            transitions.append(
                WorkflowTransition(
                    workflow_id=str(record.workflow_id),
                    from_stage=previous_stage,
                    to_stage="HUMAN_REVIEW",
                    reason="ERROR",
                    iteration=record.iteration,
                    details=reason,
                ).model_dump(mode="json")
            )
            record.transitions = transitions
            record.last_error = reason
            record.finished_at = None
            record.save(
                update_fields=[
                    "status",
                    "current_stage",
                    "human_review",
                    "transitions",
                    "last_error",
                    "finished_at",
                    "updated_at",
                ]
            )
            recovered_ids.append(str(record.workflow_id))

    return recovered_ids
