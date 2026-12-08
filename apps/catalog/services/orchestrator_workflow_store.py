"""Persistence helpers for durable Orchestrator workflow state."""

from django.utils import timezone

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
