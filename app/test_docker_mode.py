"""Exercise the shared chat against the runner contract without a provider account."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import time
import unittest
from unittest.mock import patch
from urllib.request import build_opener
from uuid import uuid4
import sys

from docker_runner import DockerRunner, NoRedirect, PROVIDERS
from standalone import Chat, StandaloneServer

sys.path.insert(0, str(Path(__file__).parent / "_runner" / "src"))
from laomedo.agents.agents.base.models import ResumeDispatchRequest


class ContractFailure(Exception):
    pass


class RunnerFixture(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def reply(self, body, status=200):
        self.send_response(status)
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())

    def do_GET(self):
        if self.headers.get("Authorization") != "Bearer fixture-runner":
            self.reply({}, 401)
            return
        if self.path.startswith("/v1/requests/"):
            request_id = self.path.rsplit("/", 1)[-1]
            if request_id != self.server.record.get("client_request_id"):
                self.reply({"error_category": "request_not_found"}, 404)
                return
        if "/resume/" in self.path:
            attempt = self.path.rsplit("/", 1)[-1]
            if attempt in self.server.refused_resumes:
                self.reply(self.server.refused_resumes[attempt])
                return
        if self.server.deny_status and self.path.startswith("/v1/runs/"):
            self.reply({"error_category": "provider_connection_unavailable"}, 409)
            return
        self.reply(self.server.record)

    def do_POST(self):
        if self.headers.get("Authorization") != "Bearer fixture-runner":
            self.reply({}, 401)
            return
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.calls.append((self.path, data))
        current = self.server.record
        if self.path == "/v1/runs/async":
            current = {
                "run_id": str(uuid4()),
                "thread_id": str(uuid4()),
                "client_request_id": data["request_id"],
            }
            attempt = str(uuid4())
        elif self.path == f"/v1/runs/{current['run_id']}/resume/async":
            ResumeDispatchRequest.model_validate(data)
            if (data["expected_thread_id"], data["expected_post_run_hash"]) != (
                current["thread_id"],
                current["post_run_hash"],
            ):
                self.reply({"error_category": "resume_context_changed"}, 409)
                return
            attempt = data["activity_attempt_id"]
            if data["task"] in {
                "Refuse after reservation",
                "Unknown after reservation",
                "Refuse after restart",
            }:
                errors = {
                    "Refuse after reservation": "resume_context_changed",
                    "Refuse after restart": "resume_after_runner_restart_forbidden",
                }
                error = errors.get(data["task"])
                self.server.refused_resumes[attempt] = {
                    "run_id": current["run_id"],
                    "activity_attempt_id": attempt,
                    "status": "failed" if error else "unknown",
                    "error_category": error,
                }
                self.reply(
                    {"run_id": current["run_id"], "activity_attempt_id": attempt}, 202
                )
                return
        elif self.path == f"/v1/runs/{current['run_id']}/cancel":
            current.update(
                status="cancelled", cancel_confirmed=True, attempt_finished=True
            )
            self.reply(current)
            return
        else:
            self.reply({}, 404)
            return
        hold = data["task"] == "Wait for stop"
        self.server.deny_status = data["task"] == "Lose status access"
        current.update(
            activity_attempt_id=attempt,
            post_run_hash="sha256:" + sha256(attempt.encode()).hexdigest(),
            activity_initial_attempt_id=attempt,
            status="running" if hold else "completed",
            attempt_finished=not hold,
            answer="Reply to " + data["task"],
        )
        self.server.record = current
        if data["task"] == "Lose acknowledgement":
            self.close_connection = True
            return
        if data["task"] == "Journal read failed after reservation":
            self.reply({"error_category": "resume_journal_unavailable"}, 400)
            return
        self.reply(current)


class DockerContractTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.state = Path(directory.name)
        self.app = StandaloneServer(self.state, True, 0)
        self.addCleanup(self.app.server_close)
        self.endpoint = ThreadingHTTPServer(("127.0.0.1", 0), RunnerFixture)
        self.endpoint.record = {}
        self.endpoint.calls = []
        self.endpoint.refused_resumes = {}
        self.endpoint.deny_status = False
        self.addCleanup(self.endpoint.server_close)
        receiver = Thread(target=self.endpoint.serve_forever, daemon=True)
        receiver.start()
        self.addCleanup(receiver.join, 5)
        self.addCleanup(self.endpoint.shutdown)
        token = self.state / "fixture-capability"
        token.write_text("fixture-runner", encoding="utf-8")
        self.bindings = []

        class Controllers:
            def assistant_endpoint(_, owner, connection, generation, *, run_id=None):
                self.bindings.append((connection, generation))
                return f"http://127.0.0.1:{self.endpoint.server_port}", token

            def assistant_settled(_, owner, connection, generation, run):
                return True

        runner = DockerRunner.__new__(DockerRunner)
        runner.opener = build_opener(NoRedirect())
        runner.controllers = Controllers()
        runner.failure = ContractFailure
        self.accounts = [
            {
                "provider": name,
                "connection_id": str(uuid4()),
                "generation": 1,
                "lifecycle": "connected",
                "auth_state": "ready",
            }
            for name in PROVIDERS
        ]
        opencode = next(row for row in self.accounts if row["provider"] == "opencode")
        opencode.update(method="opencode_go_key", auth_state="unavailable")
        runner.connections = lambda: self.accounts
        runner.catalog = lambda binding: [
            {"id": binding["provider"] + "-model", "efforts": ["default"]}
        ]
        self.app.chat.docker = runner

    def choose(self, account, **conversation):
        chat = self.app.chat
        binding = dict(
            provider=account["provider"],
            connection_id=account["connection_id"],
            connection_generation=1,
        )
        result = chat.routes(
            "GET", ["models"], {}, {**binding, "connection_generation": "1"}
        )
        return chat.create(
            {**binding, "model": result["models"][0]["id"], "effort": "default", **conversation}
        )["id"]

    def send(self, key, text):
        chat = self.app.chat
        return chat.routes(
            "POST",
            ["conversations", key, "messages"],
            {
                "client_message_id": str(uuid4()),
                "model": chat.rows[key]["conversation"]["model"],
                "effort": "default",
                "text": text,
            },
        )

    def until_finished(self, key):
        deadline = time.monotonic() + 4
        while time.monotonic() < deadline:
            row = self.app.chat.routes("GET", ["conversations", key], {})
            if row["conversation"]["active_message_id"] is None:
                return row
            time.sleep(0.02)
        self.fail("Runner attempt did not settle")

    def test_selects_each_provider_and_resumes_the_exact_native_thread(self):
        for account in self.accounts:
            with self.subTest(provider=account["provider"]):
                key = self.choose(account)
                self.send(key, "First message")
                first = self.until_finished(key)
                self.assertEqual(
                    first["messages"][-1]["response"], "Reply to First message"
                )
                self.send(key, "Follow up")
                next_row = self.until_finished(key)
                self.assertEqual(
                    next_row["messages"][-1]["response"], "Reply to Follow up"
                )
                self.assertEqual(
                    next_row["conversation"]["thread_id"],
                    first["conversation"]["thread_id"],
                )
                self.assertEqual(str(self.bindings[-1][0]), account["connection_id"])
        stored = json.loads((self.state / "conversations.json").read_bytes())
        self.assertEqual(
            {row["conversation"]["provider"] for row in stored.values()}, set(PROVIDERS)
        )

    def test_ineligible_connections_cannot_load_the_catalog(self):
        accounts = {row["provider"]: row for row in self.accounts}
        unavailable = "provider_connection_unavailable"
        cases = (
            ({**accounts["codex"], "auth_state": "unavailable"}, 1, unavailable),
            ({**accounts["claude"], "auth_state": "unavailable"}, 1, unavailable),
            ({**accounts["opencode"], "auth_state": "revoked"}, 1, unavailable),
            ({**accounts["opencode"], "method": "other"}, 1, unavailable),
            ({**accounts["opencode"], "lifecycle": "disconnecting"}, 1, unavailable),
            (accounts["opencode"], 2, "provider_connection_changed"),
        )
        for account, generation, error in cases:
            with self.subTest(account=account, generation=generation):
                self.accounts[:] = [account]
                query = {
                    "provider": account["provider"],
                    "connection_id": account["connection_id"],
                    "connection_generation": str(generation),
                }
                with self.assertRaisesRegex(ValueError, f"^{error}$"):
                    self.app.chat.routes("GET", ["models"], {}, query)

    def test_stop_targets_exact_active_attempt_and_waits_for_confirmation(self):
        key = self.choose(self.accounts[0])
        message = self.send(key, "Wait for stop")
        deadline = time.monotonic() + 4
        while not self.endpoint.calls and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertTrue(self.endpoint.calls)
        self.app.chat.routes(
            "POST",
            ["conversations", key, "stop"],
            {"attempt_id": message["attempt_id"]},
        )
        row = self.until_finished(key)
        self.assertEqual(row["messages"][-1]["state"], "cancelled")
        self.assertEqual(row["conversation"]["state"], "idle")
        self.assertEqual(
            self.endpoint.calls[-1][0],
            f"/v1/runs/{self.endpoint.record['run_id']}/cancel",
        )

    def test_reads_durable_receipt_when_first_send_acknowledgement_is_lost(self):
        key = self.choose(self.accounts[0])
        self.send(key, "Lose acknowledgement")
        row = self.until_finished(key)
        self.assertEqual(
            row["messages"][-1]["response"], "Reply to Lose acknowledgement"
        )
        self.assertEqual(len(self.endpoint.calls), 1)

    def test_refused_resume_does_not_wait_on_previous_terminal_record(self):
        key = self.choose(self.accounts[0])
        self.send(key, "First message")
        prior = self.until_finished(key)
        self.send(key, "Refuse after reservation")
        refused = self.until_finished(key)
        self.assertEqual(refused["messages"][-1]["state"], "failed")
        self.assertEqual(
            refused["messages"][-1]["error_code"], "resume_context_changed"
        )
        self.assertEqual(refused["conversation"]["state"], "idle")
        self.assertEqual(
            refused["conversation"]["workspace_hash"],
            prior["conversation"]["workspace_hash"],
        )

    def test_restart_refusal_requires_an_explicit_linked_conversation(self):
        account = self.accounts[0]
        key = self.choose(account)
        self.send(key, "First message")
        prior = self.until_finished(key)
        self.send(key, "Refuse after restart")
        retained = self.until_finished(key)
        self.assertEqual(retained["messages"][0], prior["messages"][0])
        self.assertEqual(retained["messages"][-1]["state"], "failed")
        self.assertEqual(retained["conversation"]["state"], "attention")
        self.assertEqual(
            retained["conversation"]["error_code"], "resume_after_runner_restart_forbidden"
        )
        self.assertEqual(retained["conversation"]["thread_id"], prior["conversation"]["thread_id"])
        with self.assertRaisesRegex(ValueError, "^resume_after_runner_restart_forbidden$"):
            self.send(key, "Do not send to the old thread")
        self.assertEqual(len(self.endpoint.calls), 2)

        linked = self.choose(account, linked_conversation_id=key)
        self.assertEqual(len(self.endpoint.calls), 2)
        self.send(linked, "Explicit linked message")
        result = self.until_finished(linked)
        self.assertEqual(result["conversation"]["linked_conversation_id"], key)
        self.assertNotEqual(result["conversation"]["thread_id"], prior["conversation"]["thread_id"])
        self.assertEqual(result["messages"][-1]["response"], "Reply to Explicit linked message")
        self.assertEqual(len(self.endpoint.calls), 3)
        self.assertEqual(self.endpoint.calls[-1][0], "/v1/runs/async")

    def test_reopening_a_saved_restart_refusal_restores_its_attention_state(self):
        key = self.choose(self.accounts[0])
        self.send(key, "First message")
        prior = self.until_finished(key)
        self.send(key, "Refuse after restart")
        legacy = self.until_finished(key)
        saved = self.app.chat.rows[key]["conversation"]
        saved.update(state="idle", error_code=None)
        self.app.chat.save()
        reopened = Chat(self.state, self.app.account, self.state, docker=self.app.chat.docker)
        result = reopened.routes("GET", ["conversations", key], {})
        self.assertEqual(result["conversation"]["state"], "attention")
        self.assertEqual(
            result["conversation"]["error_code"], "resume_after_runner_restart_forbidden"
        )
        self.assertEqual(result["conversation"]["thread_id"], prior["conversation"]["thread_id"])
        self.assertEqual(result["messages"], legacy["messages"])
        self.assertEqual(len(self.endpoint.calls), 2)

    def test_unknown_resume_receipt_does_not_redispatch_or_unlock(self):
        key = self.choose(self.accounts[0])
        self.send(key, "First message")
        self.until_finished(key)
        self.send(key, "Unknown after reservation")
        row = self.until_finished(key)
        self.assertEqual(row["messages"][-1]["state"], "unknown")
        self.assertEqual(row["conversation"]["state"], "attention")
        self.assertEqual(len(self.endpoint.calls), 2)

    def test_refused_status_read_does_not_turn_accepted_work_into_a_known_failure(self):
        key = self.choose(self.accounts[0])
        with patch("standalone.STATUS_ERROR_SECONDS", 0):
            self.send(key, "Lose status access")
            row = self.until_finished(key)
        self.assertEqual(row["messages"][-1]["state"], "unknown")
        self.assertEqual(row["conversation"]["state"], "attention")
        with self.assertRaisesRegex(ValueError, "assistant_dispatch_unknown"):
            self.send(key, "Retry would create a second run")
        self.assertEqual(len(self.endpoint.calls), 1)

    def test_journal_error_after_reservation_is_reconciled_without_redispatch(self):
        key = self.choose(self.accounts[0])
        self.send(key, "First message")
        self.until_finished(key)
        self.send(key, "Journal read failed after reservation")
        row = self.until_finished(key)
        self.assertEqual(row["messages"][-1]["state"], "completed")
        self.assertEqual(len(self.endpoint.calls), 2)

    def test_explicit_slash_command_binds_catalog_and_resume_once(self):
        key = self.choose(self.accounts[0])
        self.send(key, "First message")
        self.until_finished(key)
        revision = "a" * 64
        self.app.chat.docker.commands = lambda conversation: {
            "state": "available",
            "revision": revision,
            "commands": [
                {"name": "status", "executable": True, "accepts_arguments": False}
            ],
        }
        command = {
            "name": "status",
            "arguments": "",
            "catalog_revision": revision,
            "operation_key": str(uuid4()),
        }
        route = ["conversations", key, "native-commands"]
        self.app.chat.routes("POST", route, command)
        row = self.until_finished(key)
        self.app.chat.routes("POST", route, command)
        self.assertEqual(len(self.endpoint.calls), 2)
        self.assertEqual(
            self.endpoint.calls[-1][1]["native_command"]["catalog_revision"], revision
        )
        self.assertEqual(row["messages"][-1]["text"], "/status")


if __name__ == "__main__":
    unittest.main()
