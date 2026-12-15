"""Standalone host adapter for the existing saved-account Docker runners."""

from hashlib import sha256
import json
from pathlib import Path
import sys
from http.client import RemoteDisconnected
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from uuid import UUID

PROVIDERS = ("codex", "claude", "opencode")
OWNER = UUID("bc64abca-d0d3-4ee9-b682-774dbafed5cd")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class RunnerRefused(ValueError):
    """The runner returned a definite request rejection."""


class ResumeRejected(RunnerRefused):
    """The exact resume journal confirms the follow-up did not dispatch."""


def projection(value):
    return value.model_dump(mode="json")


class DockerRunner:
    """Use a private account store and the original Docker controller manager."""

    def __init__(self, state: Path, token: str):
        vendor = Path(__file__).parent / "_runner" / "src"
        if not (vendor / "laomedo" / "agents" / "connections").is_dir():
            raise RuntimeError(
                "Stage the Laomedo runner source before using Docker mode."
            )
        sys.path.insert(0, str(vendor.resolve()))
        from laomedo.agents.connections import models
        from laomedo.agents.connections.controllers import ProviderControllers
        from laomedo.agents.connections.errors import ProviderConnectionError
        from laomedo.agents.connections.service import ProviderConnections

        self.models = models
        self.failure = ProviderConnectionError
        self.lease = sha256(token.encode()).hexdigest()
        self.opener = build_opener(ProxyHandler({}), NoRedirect())
        self.service = ProviderConnections(state / "provider-connections")
        try:
            self.controllers = ProviderControllers(
                self.service,
                state / "controllers",
                state / "skills",
                None,
            )
            self.controllers.recover()
            self.controllers.install()
        except Exception:
            self.service.close()
            raise

    def close(self):
        try:
            self.controllers.close()
        finally:
            self.service.close()

    def connections(self):
        return [projection(row) for row in self.service.list(OWNER)]

    def providers(self, method, parts, data, query):
        try:
            return self._providers(method, parts, data, query)
        except self.failure as error:
            raise RunnerRefused(error.code) from None

    def _providers(self, method, parts, data, query):
        service, lease, models = self.service, self.lease, self.models
        service.check_lease(lease)
        match method, parts:
            case "GET", []:
                return {"connections": self.connections()}
            case "POST", ["attempts"]:
                payload = models.StartProviderLogin.model_validate(data)
                return service.adapter(payload.provider).begin(
                    OWNER,
                    connection_id=payload.connection_id,
                    lease_hash=lease,
                )
            case "GET", ["attempts", attempt]:
                return projection(
                    service.progress(OWNER, UUID(attempt), lease_hash=lease)
                )
            case "POST", ["attempts", attempt, "cancel"]:
                return projection(
                    service.cancel(OWNER, UUID(attempt), lease_hash=lease)
                )
            case "GET", [("codex" | "claude") as provider, "attempts", attempt]:
                return service.adapter(provider).details(
                    OWNER, UUID(attempt), lease_hash=lease
                )
            case "POST", ["claude", "attempts", attempt, "code"]:
                payload = models.SubmitClaudeCode.model_validate(data)
                return projection(
                    service.claude.submit(
                        OWNER, UUID(attempt), payload.code, lease_hash=lease
                    )
                )
            case "POST", ["codex", "attempts", attempt, "confirm"]:
                return projection(
                    service.codex.confirm(OWNER, UUID(attempt), lease_hash=lease)
                )
            case "POST", ["opencode-go"]:
                payload = models.SaveGoConnection.model_validate(data)
                row, duplicate = service.go.save(
                    OWNER, payload.key, payload.label, lease_hash=lease
                )
                return {"connection": projection(row), "duplicate": duplicate}
            case "GET", ["limits", connection]:
                return projection(
                    service.subscriptions.read(
                        OWNER, UUID(connection), int(query["generation"]), lease
                    )
                )
            case "POST", ["limits", connection]:
                payload = models.SubscriptionRequest.model_validate(data)
                return projection(
                    service.subscriptions.refresh(
                        OWNER, UUID(connection), payload.generation, lease
                    )
                )
            case "GET", [connection, "disconnect"]:
                return projection(service.disconnect_info(OWNER, UUID(connection)))
            case "POST", [connection, "disconnect"]:
                payload = models.DisconnectRequest.model_validate(data)
                return projection(
                    service.disconnect(
                        OWNER, UUID(connection), payload.generation, payload.revision
                    )
                )
            case "POST", [connection, "cleanup"]:
                return projection(service.retry_cleanup(OWNER, UUID(connection)))
        raise ValueError("provider_request_refused")

    def request(self, binding, method, path, body=None, *, run_id=None):
        """Use the controller URL and capability obtained through the account binding."""
        connection = UUID(binding["connection_id"])
        generation = binding["connection_generation"]
        try:
            address, token_file = self.controllers.assistant_endpoint(
                OWNER,
                connection,
                generation,
                run_id=run_id,
            )
            request = Request(
                address + path,
                method=method,
                data=json.dumps(body).encode() if body is not None else None,
                headers={
                    "Authorization": "Bearer " + token_file.read_text().strip(),
                    "Content-Type": "application/json",
                },
            )
            with self.opener.open(request, timeout=30) as response:
                data = response.read(4_194_305)
            if len(data) > 4_194_304:
                raise ValueError("assistant_runner_response_too_large")
            return json.loads(data)
        except self.failure as error:
            raise RunnerRefused(error.code) from None
        except HTTPError as error:
            refusal = RunnerRefused if 400 <= error.code < 500 else ValueError
            with error:
                try:
                    payload = json.loads(error.read(65536))
                    code = payload.get("error_category") or payload.get("code")
                    if (
                        isinstance(code, str)
                        and code.isidentifier()
                        and len(code) < 100
                    ):
                        if code in {
                            "request_identity_conflict",
                            "resume_attempt_not_found",
                            "resume_journal_unavailable",
                            "runner_runtime_unknown",
                        }:
                            raise ValueError(code) from None
                        raise refusal(code) from None
                except (json.JSONDecodeError, AttributeError):
                    pass
            raise ValueError("assistant_runner_unavailable") from None
        except (URLError, OSError, RemoteDisconnected):
            raise ValueError("assistant_dispatch_unknown") from None

    def catalog(self, binding):
        from laomedo.agents.agents.base.models import ModelCatalog

        result = self.request(binding, "GET", "/v1/models")
        return [
            model.to_payload()
            for model in ModelCatalog.from_payload(result).models[:100]
        ]

    def start(self, conversation, message):
        payload = {
            "task": message["text"],
            "model": message["model"],
            "effort": message["effort"],
        }
        run = conversation.get("run_id")
        if conversation.get("thread_id"):
            payload.update(
                activity_attempt_id=message["attempt_id"],
                expected_thread_id=conversation["thread_id"],
                expected_post_run_hash=conversation["workspace_hash"],
            )
            if message.get("native_command"):
                payload["native_command"] = message["native_command"]
            path = f"/v1/runs/{run}/resume/async"
        else:
            payload["request_id"] = message["id"]
            if message.get("initial_native_command"):
                payload["initial_native_command"] = message["initial_native_command"]
            path = "/v1/runs/async"
        record = self.request(conversation, "POST", path, payload, run_id=run)
        run = str(UUID(record["run_id"]))
        attempt = (
            message["attempt_id"]
            if conversation.get("thread_id")
            else record.get("activity_initial_attempt_id")
            or record.get("activity_attempt_id")
        )
        return run, str(UUID(attempt))

    def lookup(self, conversation, message):
        """Reconcile a lost acknowledgement using only the accepted request identity."""
        if conversation.get("thread_id"):
            run = conversation["run_id"]
            attempt = message["attempt_id"]
            self.resume_receipt(conversation, run, attempt)
            return run, attempt
        receipt = self.request(conversation, "GET", f"/v1/requests/{message['id']}")
        if receipt.get("client_request_id") != message["id"]:
            raise ValueError("assistant_native_identity_mismatch")
        run = str(UUID(receipt["run_id"]))
        record = self.status(conversation, run)
        attempt = record.get("activity_initial_attempt_id") or record.get(
            "activity_attempt_id"
        )
        return run, str(UUID(attempt))

    def resume_receipt(self, conversation, run, attempt):
        receipt = self.request(
            conversation, "GET", f"/v1/runs/{run}/resume/{attempt}", run_id=run
        )
        if (
            receipt.get("run_id") != run
            or receipt.get("activity_attempt_id") != attempt
        ):
            raise ValueError("assistant_native_identity_mismatch")
        if receipt.get("status") == "failed":
            raise ResumeRejected(
                receipt.get("error_category") or "assistant_turn_failed"
            )
        return receipt

    def status(self, binding, run):
        return self.request(binding, "GET", f"/v1/runs/{run}", run_id=run)

    def commands(self, conversation):
        from laomedo.agents.agents.base.models import NativeCommandDiscovery

        if not conversation.get("run_id"):
            return {
                "state": "unavailable",
                "reason": "native_session_not_created",
                "commands": [],
            }
        record = self.status(conversation, conversation["run_id"])
        observed = record.get("native_commands") or {}
        if (
            observed.get("projection")
            and observed.get("thread_id")
            == record.get("thread_id")
            == conversation["thread_id"]
        ):
            return projection(
                NativeCommandDiscovery.model_validate(observed["projection"])
            )
        return {
            "state": "unavailable",
            "reason": "native_catalog_not_observed",
            "commands": [],
        }

    def cancel(self, binding, run):
        self.request(binding, "POST", f"/v1/runs/{run}/cancel", {}, run_id=run)

    def settled(self, binding, run):
        return self.controllers.assistant_settled(
            OWNER,
            UUID(binding["connection_id"]),
            binding["connection_generation"],
            run,
        )

    def activity(self, binding, run, attempt, after):
        query = urlencode({"attempt": attempt, "after": after})
        return self.request(
            binding, "GET", f"/v1/runs/{run}/activity?{query}", run_id=run
        )
