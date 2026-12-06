"""Shared base model for Quality Agent contracts."""

from pydantic import BaseModel, ConfigDict


class ContractModel(BaseModel):
    """Base configuration shared by quality contracts."""

    model_config = ConfigDict(
        extra="forbid",
        validate_assignment=True,
        str_strip_whitespace=True,
    )