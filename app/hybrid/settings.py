"""Explicit settings for the test-only native-profile adapter."""

from pathlib import Path

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from .models import NativeProfile

VENDOR_SOURCE = Path(__file__).resolve().parents[1] / "_runner" / "src"
OUTPUT_LIMIT = 1024 * 1024
INHERITED_ENV = (
    "PATH",
    "PATHEXT",
    "SYSTEMROOT",
    "WINDIR",
    "COMSPEC",
    "TEMP",
    "TMP",
    "HOME",
    "USERPROFILE",
    "APPDATA",
    "LOCALAPPDATA",
    "LANG",
    "LC_ALL",
)


class HybridSettings(BaseSettings):
    """Load only an explicit operator JSON file; environment cannot enable this mode."""

    model_config = SettingsConfigDict(extra="forbid", env_prefix="UNUSED_HYBRID_")
    profiles: list[NativeProfile] = Field(
        min_length=1,
        max_length=16,
        description="Explicit allowlist of native test account profiles.",
    )
    lease_directory: Path = Field(
        description="Absolute private shared lock directory outside Git; use the same path for all hybrid instances."
    )
    timeout_seconds: int = Field(
        default=90,
        ge=10,
        le=180,
        description="Monotonic wall-clock limit for a native model turn.",
    )

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls,
        init_settings,
        env_settings,
        dotenv_settings,
        file_secret_settings,
    ):
        """Admit explicit constructor/file values only, ignoring ambient configuration."""
        return (init_settings,)

    @model_validator(mode="after")
    def unique_profiles(self):
        """Reject ambiguous aliases, nonfiles and nonabsolute lock roots."""
        if len({profile.id for profile in self.profiles}) != len(self.profiles):
            raise ValueError("Duplicate profile alias.")
        if not self.lease_directory.is_absolute():
            raise ValueError("The shared lease directory must be absolute.")
        for profile in self.profiles:
            if not profile.directory.is_dir() or not profile.executable.is_file():
                raise ValueError("Invalid native profile or executable.")
            if profile.executable.suffix.lower() in {".cmd", ".bat", ".ps1", ".sh"}:
                raise ValueError("Select a native executable, not a shell wrapper.")
        return self
