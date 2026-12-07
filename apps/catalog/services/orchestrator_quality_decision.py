
"""Translate Quality Agent assessments into Orchestrator decisions.

This service is responsible for interpreting quality outcomes and preparing
routing instructions or workflow directives.

It does not execute agents, mutate workflow state, or authorize publication.
"""

from apps.catalog.contracts.orchestrator.orchestrator_directive import (
    OrchestratorDirective,
)
from apps.catalog.contracts.orchestrator.quality_decision import (
    QualityDecisionResult,
)
from apps.catalog.contracts.orchestrator.routing import AgentRoute
from apps.catalog.contracts.orchestrator.workflow import WorkflowState
from apps.catalog.contracts.quality.quality_assessment import (
    QualityAssessment,
)


def decide_quality_outcome(
    assessment: QualityAssessment,
    workflow: WorkflowState,
) -> QualityDecisionResult:
    """Convert a quality assessment into an Orchestrator decision."""

    if not isinstance(assessment, QualityAssessment):
        raise TypeError(
            "assessment must be a QualityAssessment instance."
        )

    if not isinstance(workflow, WorkflowState):
        raise TypeError(
            "workflow must be a WorkflowState instance."
        )

    if assessment.workflow_id is None:
        raise ValueError(
            "Quality assessment must contain a workflow_id."
        )

    if assessment.workflow_id != workflow.workflow_id:
        raise ValueError(
            "Quality assessment and workflow IDs do not match."
        )

    if assessment.iteration != workflow.iteration:
        raise ValueError(
            "Quality assessment iteration does not match workflow iteration."
        )

    common_data = {
        "workflow_id": workflow.workflow_id,
        "assessment_id": assessment.assessment_id,
        "decision": assessment.decision,
        "iteration": workflow.iteration,
        "max_iterations": workflow.max_iterations,
        "human_review_required": True,
        "publication_allowed": False,
    }

    if assessment.decision == "PASS":
        return QualityDecisionResult(
            **common_data,
            action="REQUEST_HUMAN_REVIEW",
        )

    if assessment.decision == "REVIEW":
        return QualityDecisionResult(
            **common_data,
            action="REQUEST_HUMAN_REVIEW",
        )

    if assessment.decision == "FAIL":
        directive = OrchestratorDirective(
            workflow_id=workflow.workflow_id,
            directive_type="STOP_WORKFLOW",
            instruction="Stop workflow execution and escalate the failure.",
            reason="Quality assessment returned FAIL.",
            iteration=workflow.iteration,
            priority="CRITICAL",
            related_finding_codes=[
                finding.finding_code
                for finding in assessment.findings
            ],
        )

        return QualityDecisionResult(
            **common_data,
            action="STOP_WORKFLOW",
            directives=[directive],
        )

    if assessment.decision == "REWORK":
        if workflow.iteration_limit_reached:
            directive = OrchestratorDirective(
                workflow_id=workflow.workflow_id,
                directive_type="REQUEST_HUMAN_REVIEW",
                instruction=(
                    "Review the workflow because the maximum number "
                    "of quality correction iterations has been reached."
                ),
                reason="The workflow iteration limit has been reached.",
                iteration=workflow.iteration,
                priority="HIGH",
                related_finding_codes=[
                    finding.finding_code
                    for finding in assessment.findings
                ],
            )

            return QualityDecisionResult(
                **common_data,
                action="REQUEST_HUMAN_REVIEW",
                directives=[directive],
            )

        routes = []
        directives = []

        for feedback in assessment.feedback:
            if feedback.target_agent == "orchestrator":
                directives.append(
                    OrchestratorDirective(
                        workflow_id=workflow.workflow_id,
                        directive_type="PAUSE_WORKFLOW",
                        instruction=feedback.instruction,
                        reason=feedback.reason,
                        iteration=workflow.iteration,
                        priority=feedback.priority,
                        related_finding_codes=(
                            feedback.related_finding_codes
                        ),
                    )
                )
            else:
                routes.append(
                    AgentRoute(
                        workflow_id=workflow.workflow_id,
                        target_agent=feedback.target_agent,
                        instruction=feedback.instruction,
                        reason=feedback.reason,
                        iteration=workflow.iteration,
                        priority=feedback.priority,
                        related_finding_codes=(
                            feedback.related_finding_codes
                        ),
                    )
                )

        if routes:
            action = "ROUTE_FEEDBACK"
        else:
            action = "PAUSE_WORKFLOW"

        return QualityDecisionResult(
            **common_data,
            action=action,
            routes=routes,
            directives=directives,
        )

    raise ValueError(
        f"Unsupported quality decision: {assessment.decision}"
    )
