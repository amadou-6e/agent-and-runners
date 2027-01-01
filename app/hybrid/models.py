"""Private configuration, public aliases and persisted hybrid login bindings."""

from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4

from pydantic import Field, field_validator

from .base import BaseHybridModel


class NativeProfile(BaseHybridModel):
    """An operator-approved profile; never serialized directly to the browser."""

    id: str = Field(
        pattern=r"^[a-z][a-z0-9-]{0,47}$",
        description="Stable public alias, not a credential or path.",
    )
    label: str = Field(
        min_length=1, max_length=80, description="Human-readable test account label."
    )
    provider: Literal["codex", "claude"] = Field(
        description="Native subscription client to invoke."
    )
    directory: Path = Field(
        description="Existing absolute native credential profile outside Git."
    )
    executable: Path = Field(
        description="Existing absolute native CLI executable, selected by the operator."
    )
    model: str = Field(
        min_length=1,
        max_length=100,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._:/-]*$",
        description="Exact model ID or native alias allowed for this fixture.",
    )
    effort: Literal["low", "medium", "high"] = Field(
        default="medium", description="Only reasoning effort offered for this fixture."
    )

    @field_validator("directory", "executable")
    @classmethod
    def absolute_existing(cls, value: Path) -> Path:
        """Resolve existing absolute locations, including symlinks, before admission."""
        if not value.is_absolute() or not value.exists():
            raise ValueError("An existing absolute location is required.")
        return value.resolve()


class ConnectRequest(BaseHybridModel):
    """A simulated consent decision naming only a configured public alias."""

    profile_id: str = Field(
        description="Alias returned by the hybrid profiles endpoint."
    )
    outcome: Literal["connect", "cancel", "fail"] = Field(
        default="connect",
        description="Simulated UI outcome; connect still checks the real native login.",
    )


class Binding(BaseHybridModel):
    """App-local consent and identity pin, containing no native credentials."""

    profile_id: str = Field(description="Approved fixture alias.")
    connection_id: UUID = Field(
        default_factory=uuid4, description="Opaque connection handle exposed to chat."
    )
    generation: int = Field(
        default=1,
        ge=1,
        description="Admission epoch invalidated by disconnect or rebind.",
    )
    identity_hash: str = Field(
        pattern=r"^[0-9a-f]{64}$",
        description="SHA256 of native account identity metadata; never an auth token.",
    )
    config_hash: str = Field(
        pattern=r"^[0-9a-f]{64}$",
        description="Fingerprint of the approved profile configuration.",
    )
    connected: bool = Field(
        default=True, description="Whether simulated consent currently permits use."
    )


class BindingStore(BaseHybridModel):
    """Persisted hybrid-only app bindings across host restarts."""

    bindings: list[Binding] = Field(
        default_factory=list,
        description="App-local binding records; no token material.",
    )


class PublicProfile(BaseHybridModel):
    """Browser-safe fixture selection; deliberately excludes native locations."""

    id: str = Field(description="Configured public profile alias.")
    label: str = Field(description="Operator-provided account label.")
    provider: Literal["codex", "claude"] = Field(
        description="Provider used for real chat."
    )


class PublicConnection(BaseHybridModel):
    """Existing assistant connection contract, projected from a hybrid binding."""

    connection_id: str = Field(description="Opaque app binding UUID.")
    generation: int = Field(description="Current binding admission epoch.")
    provider: str = Field(description="Bound native provider.")
    label: str = Field(description="Visible label clearly marking simulated login.")
    method: str = Field(
        description="Native credential mechanism, not a claim of OAuth test coverage."
    )
    lifecycle: str = Field(
        default="connected", description="App-local connection lifecycle."
    )
    auth_state: str = Field(
        description="Whether the configured credential file is still present."
    )
