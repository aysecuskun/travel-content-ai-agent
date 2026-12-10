
"""Workflow initiation contract for Orchestrator."""

from pydantic import Field

from apps.catalog.contracts.orchestrator.base import (
    OrchestratorContractModel,
)


class WorkflowRequest(OrchestratorContractModel):
    """Input contract for starting a travel content workflow."""

    discovery_run_id: int = Field(gt=0)

    # The DiscoveryRun name identifies the batch, not necessarily the destination.
    subject_name: str | None = Field(default=None, min_length=1)

    requested_by: str = Field(min_length=1)

    max_iterations: int = Field(default=3, ge=1, le=10)

    include_images: bool = True
