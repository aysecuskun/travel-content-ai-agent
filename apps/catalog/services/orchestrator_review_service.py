"""Record human decisions on Orchestrator review requests without resuming workflows."""

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.catalog.models import OrchestratorWorkflow, OrchestratorWorkflowReview


class OrchestratorWorkflowReviewError(ValidationError):
    """Raised when a workflow review decision cannot be recorded."""


def _validate_reviewer(reviewer):
    if (
        reviewer is None
        or not getattr(reviewer, "is_authenticated", False)
        or not getattr(reviewer, "is_active", False)
        or not getattr(reviewer, "is_staff", False)
    ):
        raise OrchestratorWorkflowReviewError(
            "Workflow incelemesi için aktif ve yönetici yetkisine sahip bir kullanıcı gereklidir."
        )


@transaction.atomic
def review_orchestrator_workflow(
    *, workflow, reviewed_by, decision, review_note=""
):
    """Persist a human decision; this function never resumes or publishes."""
    _validate_reviewer(reviewed_by)
    allowed = {
        OrchestratorWorkflowReview.Decision.APPROVED,
        OrchestratorWorkflowReview.Decision.REJECTED,
        OrchestratorWorkflowReview.Decision.CHANGES_REQUESTED,
    }
    if decision not in allowed:
        raise OrchestratorWorkflowReviewError("Geçersiz workflow inceleme kararı.")

    note = (review_note or "").strip()
    if decision in {
        OrchestratorWorkflowReview.Decision.REJECTED,
        OrchestratorWorkflowReview.Decision.CHANGES_REQUESTED,
    } and not note:
        raise OrchestratorWorkflowReviewError("Ret ve revizyon kararları için gerekçe zorunludur.")

    workflow_pk = getattr(workflow, "pk", None)
    if not workflow_pk:
        raise OrchestratorWorkflowReviewError("Kaydedilmiş bir workflow gereklidir.")

    try:
        record = OrchestratorWorkflow.objects.select_for_update().get(pk=workflow_pk)
    except OrchestratorWorkflow.DoesNotExist:
        raise OrchestratorWorkflowReviewError("Workflow kaydı bulunamadı.")

    if record.status != OrchestratorWorkflow.Status.WAITING_FOR_REVIEW:
        raise OrchestratorWorkflowReviewError("Yalnızca insan incelemesi bekleyen workflow karara bağlanabilir.")

    request_snapshot = record.human_review
    if not isinstance(request_snapshot, dict):
        raise OrchestratorWorkflowReviewError("Workflow için insan inceleme isteği bulunamadı.")

    if request_snapshot.get("status", "PENDING") != "PENDING":
        raise OrchestratorWorkflowReviewError("Bu workflow için insan kararı zaten kaydedilmiş.")

    review = OrchestratorWorkflowReview.objects.create(
        workflow=record,
        reviewed_by=reviewed_by,
        decision=decision,
        review_note=note,
        request_snapshot=request_snapshot,
    )

    status_by_decision = {
        OrchestratorWorkflowReview.Decision.APPROVED: "APPROVED",
        OrchestratorWorkflowReview.Decision.REJECTED: "REJECTED",
        OrchestratorWorkflowReview.Decision.CHANGES_REQUESTED: "CHANGES_REQUESTED",
    }
    record.human_review = {
        **request_snapshot,
        "status": status_by_decision[decision],
        "reviewer": getattr(reviewed_by, "get_username", lambda: str(reviewed_by))(),
        "review_notes": note,
    }
    # Deliberately keep WAITING_FOR_REVIEW: a decision is not a resume or publish command.
    record.save(update_fields=["human_review", "updated_at"])
    return review
