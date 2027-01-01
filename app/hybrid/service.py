"""Explicit simulated-consent bindings, isolated from production provider accounts."""

import hashlib
import json
from pathlib import Path
import sys
import threading

from filelock import FileLock, Timeout

from .models import (
    Binding,
    BindingStore,
    ConnectRequest,
    PublicConnection,
    PublicProfile,
)
from .native import NativeRunner
from .settings import VENDOR_SOURCE


class HybridLogin:
    """Select approved external profiles without copying, exposing or deleting tokens."""

    def __init__(self, state, settings):
        """Require private state outside Git, load bindings, and acquire one state owner."""
        self.state = Path(state).resolve()
        self.settings = settings
        self.lock = threading.RLock()
        self.closed = False
        for path in [
            self.state,
            settings.lease_directory.resolve(),
            *[profile.directory for profile in settings.profiles],
        ]:
            if any((parent / ".git").exists() for parent in [path, *path.parents]):
                raise ValueError("hybrid_paths_must_be_outside_git")
        if any(
            self.state == profile.directory
            or self.state.is_relative_to(profile.directory)
            or profile.directory.is_relative_to(self.state)
            for profile in settings.profiles
        ):
            raise ValueError("hybrid_state_must_not_contain_profiles")
        sys.path.insert(0, str(VENDOR_SOURCE))
        from laomedo.host.private_state.utils import restrict_directory

        for path in (self.state, settings.lease_directory):
            path.mkdir(mode=0o700, parents=True, exist_ok=True)
            restrict_directory(path)
        self.owner = FileLock(self.state / "hybrid-owner.lock", timeout=0)
        self.owner.acquire()
        try:
            self.path = self.state / "hybrid-bindings.json"
            self.store = (
                BindingStore.model_validate_json(self.path.read_bytes())
                if self.path.exists()
                else BindingStore()
            )
            self.runner = NativeRunner(settings)
        except Exception:
            self.owner.release()
            raise

    def profile(self, alias):
        """Resolve only an operator-configured alias, never a request-supplied path."""
        if self.closed:
            raise ValueError("hybrid_closed")
        for profile in self.settings.profiles:
            if profile.id == alias:
                return profile
        raise ValueError("hybrid_profile_not_allowed")

    def fingerprint(self, profile):
        """Bind persisted consent to the complete current operator configuration."""
        return hashlib.sha256(profile.model_dump_json().encode()).hexdigest()

    def save(self):
        """Atomically persist metadata in private state, never in the native profile."""
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(self.store.model_dump_json(), encoding="utf-8")
        temporary.replace(self.path)

    def profiles(self):
        """Return browser-safe fixture aliases only."""
        return [
            PublicProfile(
                id=item.id, label=item.label, provider=item.provider
            ).model_dump()
            for item in self.settings.profiles
        ]

    def connect(self, payload):
        """Simulate a decision; connect validates a real native subscription profile."""
        request = ConnectRequest.model_validate(payload)
        profile = self.profile(request.profile_id)
        if request.outcome != "connect":
            return {
                "status": "cancelled" if request.outcome == "cancel" else "failed",
                "simulated": True,
            }
        try:
            with self.runner.lease(profile):
                identity = self.runner.identity(profile)
                with self.lock:
                    previous = next(
                        (
                            item
                            for item in self.store.bindings
                            if item.profile_id == profile.id
                        ),
                        None,
                    )
                    if previous:
                        previous.generation += 1
                        previous.identity_hash = identity
                        previous.config_hash = self.fingerprint(profile)
                        previous.connected = True
                        binding = previous
                    else:
                        binding = Binding(
                            profile_id=profile.id,
                            identity_hash=identity,
                            config_hash=self.fingerprint(profile),
                        )
                        self.store.bindings.append(binding)
                    self.save()
                    return {
                        "status": "connected",
                        "simulated": True,
                        "connection_id": str(binding.connection_id),
                    }
        except Timeout:
            raise ValueError("hybrid_profile_busy") from None

    def connections(self):
        """Project connected aliases; persisted presence is not fresh provider acceptance."""
        result = []
        with self.lock:
            for binding in self.store.bindings:
                if not binding.connected:
                    continue
                try:
                    profile = self.profile(binding.profile_id)
                except ValueError:
                    continue
                ready = (
                    binding.config_hash == self.fingerprint(profile)
                    and self.runner.credential_file(profile).is_file()
                )
                result.append(
                    PublicConnection(
                        connection_id=str(binding.connection_id),
                        generation=binding.generation,
                        provider=profile.provider,
                        label=profile.label + " (hybrid test)",
                        method=(
                            "chatgpt_plan_oauth"
                            if profile.provider == "codex"
                            else "claude_code_oauth"
                        ),
                        auth_state="ready" if ready else "unavailable",
                    ).model_dump()
                )
        return result

    def admitted(self, connection):
        """Reject disconnected, stale-generation or changed-configuration bindings."""
        with self.lock:
            for binding in self.store.bindings:
                if str(binding.connection_id) == connection.get("connection_id"):
                    profile = self.profile(binding.profile_id)
                    if (
                        not binding.connected
                        or binding.generation != connection.get("connection_generation")
                        or profile.provider != connection.get("provider")
                        or binding.config_hash != self.fingerprint(profile)
                    ):
                        break
                    return profile, binding.model_copy()
        raise ValueError("provider_connection_changed")

    def catalog(self, connection):
        """Offer only the model and effort explicitly approved for this profile."""
        profile, _ = self.admitted(connection)
        return [{"id": profile.model, "efforts": [profile.effort]}]

    def run(self, connection, message, history, on_start):
        """Validate the pinned identity and execute a real turn under one hybrid lease."""
        profile, binding = self.admitted(connection)
        if (message["model"], message["effort"]) != (profile.model, profile.effort):
            raise ValueError("provider_connection_changed")
        try:
            with self.runner.lease(profile):
                self.admitted(connection)
                if self.runner.identity(profile) != binding.identity_hash:
                    raise ValueError("hybrid_profile_identity_changed")
                return self.runner.execute(profile, message["text"], history, on_start)
        except Timeout:
            raise ValueError("hybrid_profile_busy") from None

    def disconnect(self, connection_id):
        """Forget simulated consent only; external credentials and sessions are untouched."""
        with self.lock:
            for binding in self.store.bindings:
                if str(binding.connection_id) == connection_id:
                    binding.connected = False
                    binding.generation += 1
                    self.save()
                    return {"status": "removed"}
        raise ValueError("provider_connection_unavailable")

    def close(self):
        """Stop owned work and release this app's state lease, without native logout."""
        if not self.closed:
            self.closed = True
            self.runner.close()
            self.owner.release()
