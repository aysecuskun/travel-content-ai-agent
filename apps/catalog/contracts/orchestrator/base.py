
"""Shared base model for Orchestrator contracts.

Provides strict validation for workflow coordination contracts.
"""

from pydantic import BaseModel, ConfigDict


class OrchestratorContractModel(BaseModel):
    """Base configuration shared by Orchestrator contracts."""

    model_config = ConfigDict(
        extra="forbid",
        validate_assignment=True,
        str_strip_whitespace=True,
    )
