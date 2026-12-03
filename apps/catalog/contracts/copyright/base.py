"""Shared base model for Copyright Agent contracts."""

from pydantic import BaseModel, ConfigDict


class ContractModel(BaseModel):
    """Base configuration shared by copyright contracts."""

    model_config = ConfigDict(
        extra="forbid",
        validate_assignment=True,
        str_strip_whitespace=True,
    )