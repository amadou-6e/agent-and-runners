"""Shared validation policy for hybrid-mode data contracts."""

from pydantic import BaseModel, ConfigDict


class BaseHybridModel(BaseModel):
    """Reject unknown configuration and request fields at the test boundary."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
