"""Hybrid boundary checks; real subscription calls require an explicit live config."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from uuid import uuid4

from filelock import Timeout
from pydantic import ValidationError

from hybrid.settings import HybridSettings
from standalone import StandaloneServer


class HybridTests(unittest.TestCase):
    """Test local consent/binding contracts without invoking a provider."""

    def setUp(self):
        """Create private synthetic profiles and a real loopback hybrid app."""
        self.temporary = TemporaryDirectory(prefix="hybrid-contract-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.profile = self.root / "external-profile"
        self.profile.mkdir()
        self.credential = self.profile / "auth.json"
        self.credential.write_text(
            '{"tokens":{"account_id":"synthetic-account"}}', encoding="utf-8"
        )
        self.settings = HybridSettings(
            profiles=[
                {
                    "id": "codex-test",
                    "label": "Synthetic test profile",
                    "provider": "codex",
                    "directory": self.profile,
                    "executable": Path(sys.executable),
                    "model": "test-model",
                }
            ],
            lease_directory=self.root / "leases",
        )
        self.app = StandaloneServer(
            self.root / "state", False, 0, hybrid_settings=self.settings
        )
        self.addCleanup(self.app.server_close)
        self.identity = patch.object(
            self.app.hybrid.runner, "identity", return_value="a" * 64
        )
        self.probe = self.identity.start()
        self.addCleanup(self.identity.stop)
        self.receiver = Thread(target=self.app.serve_forever, daemon=True)
        self.receiver.start()
        self.addCleanup(self.app.shutdown)

    def request(self, path, body=None, *, capability=True, origin=True):
        """Exercise the existing HTTP capability and mutation-origin boundary."""
        headers = {}
        if capability:
            headers["Authorization"] = "Bearer " + self.app.token
        if origin:
            headers["Origin"] = self.app.origin
        payload = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            payload = json.dumps(body).encode()
        with urlopen(
            Request(self.app.origin + path, data=payload, headers=headers), timeout=20
        ) as response:
            return json.load(response)

    def connect(self):
        """Accept simulated consent and return its public connection binding."""
        result = self.request("/api/hybrid/connect", {"profile_id": "codex-test"})
        self.assertTrue(result["simulated"])
        return self.app.hybrid.connections()[0]

    def test_explicit_mode_aliases_and_request_guards(self):
        """Public routes omit paths and reject unauthenticated or path-bearing requests."""
        session = self.request("/api/session")
        self.assertTrue(session["hybrid"])
        self.assertFalse(session["fixture"])
        public = json.dumps(self.request("/api/hybrid/profiles"))
        self.assertNotIn(str(self.profile), public)
        self.assertNotIn(str(sys.executable), public)
        for options in ({"capability": False}, {"origin": False}):
            with self.assertRaises(HTTPError) as failure:
                self.request(
                    "/api/hybrid/connect", {"profile_id": "codex-test"}, **options
                )
            self.assertEqual(failure.exception.code, 403)
        for payload in (
            {"profile_id": "../../other"},
            {"profile_id": "codex-test", "directory": "/other"},
        ):
            with self.assertRaises(HTTPError):
                self.request("/api/hybrid/connect", payload)
        self.probe.assert_not_called()

    def test_cancel_failure_and_disconnect_preserve_native_credentials(self):
        """Simulated failures and app disconnect never delete or rewrite the real profile."""
        original = self.credential.read_bytes()
        for outcome in ("cancel", "fail"):
            self.request(
                "/api/hybrid/connect", {"profile_id": "codex-test", "outcome": outcome}
            )
        self.probe.assert_not_called()
        self.assertEqual(self.app.hybrid.connections(), [])
        binding = self.connect()
        self.request(
            "/api/hybrid/disconnect", {"connection_id": binding["connection_id"]}
        )
        self.assertEqual(self.app.hybrid.connections(), [])
        self.assertEqual(self.credential.read_bytes(), original)

    def test_stale_identity_config_and_profile_lease_are_refused(self):
        """A different native identity, stale generation or concurrent hybrid writer cannot run."""
        binding = self.connect()
        connection = {
            "provider": "codex",
            "connection_id": binding["connection_id"],
            "connection_generation": binding["generation"],
        }
        message = {"text": "hello", "model": "test-model", "effort": "medium"}
        with patch.object(self.app.hybrid.runner, "execute") as execute:
            self.probe.return_value = "b" * 64
            with self.assertRaisesRegex(ValueError, "identity_changed"):
                self.app.hybrid.run(connection, message, [], lambda child: None)
            execute.assert_not_called()
        self.probe.return_value = "a" * 64
        with self.app.hybrid.runner.lease(self.settings.profiles[0]):
            with self.assertRaisesRegex(ValueError, "hybrid_profile_busy"):
                self.app.hybrid.connect({"profile_id": "codex-test"})
        self.app.hybrid.connect({"profile_id": "codex-test"})
        with self.assertRaisesRegex(ValueError, "connection_changed"):
            self.app.hybrid.admitted(connection)
        self.settings.profiles[0].model = "other-model"
        self.assertEqual(self.app.hybrid.connections()[0]["auth_state"], "unavailable")

    def test_normal_mode_does_not_expose_hybrid_routes(self):
        """An ordinary fixture instance has no hidden test-account bypass endpoint."""
        normal = StandaloneServer(self.root / "normal", True, 0)
        try:
            with self.assertRaisesRegex(ValueError, "hybrid_mode_disabled"):
                normal.hybrid_routes("POST", ["connect"], {"profile_id": "codex-test"})
            self.assertIsNone(normal.hybrid)
        finally:
            normal.server_close()

    def test_simultaneous_state_owner_and_restart(self):
        """One app owns a state root; a clean restart retains its consent binding."""
        binding = self.connect()
        with self.assertRaises(Timeout):
            StandaloneServer(
                self.root / "state", False, 0, hybrid_settings=self.settings
            )
        self.app.shutdown()
        self.app.server_close()
        restored = StandaloneServer(
            self.root / "state", False, 0, hybrid_settings=self.settings
        )
        try:
            self.assertEqual(
                restored.hybrid.connections()[0]["connection_id"],
                binding["connection_id"],
            )
        finally:
            restored.server_close()

    def test_native_signed_out_refuses_binding_and_ambient_api_credentials(self):
        """Real status parsing rejects absent login and never inherits key overrides."""
        self.identity.stop()
        with patch.dict(
            os.environ,
            {"OPENAI_API_KEY": "synthetic", "CLAUDE_CODE_OAUTH_TOKEN": "synthetic"},
        ):
            env = self.app.hybrid.runner.environment(self.settings.profiles[0])
        self.assertNotIn("OPENAI_API_KEY", env)
        self.assertNotIn("CLAUDE_CODE_OAUTH_TOKEN", env)
        with patch(
            "hybrid.native.subprocess.run",
            return_value=subprocess.CompletedProcess([], 1, "", ""),
        ):
            with self.assertRaisesRegex(ValueError, "signed_out"):
                self.app.hybrid.connect({"profile_id": "codex-test"})
        self.assertEqual(self.app.hybrid.connections(), [])

    def test_nonreading_native_child_is_bounded_and_reaped(self):
        """A real subprocess that never reads a large prompt cannot defeat the deadline."""
        runner = self.app.hybrid.runner
        runner.settings = self.settings.model_copy(update={"timeout_seconds": 1})
        popen = subprocess.Popen
        children = []

        def nonreading_child(arguments, **options):
            """Replace only the executable command with a controlled sleeping process."""
            child = popen(
                [sys.executable, "-c", "import time; time.sleep(30)"], **options
            )
            children.append(child)
            return child

        started = time.monotonic()
        with patch("hybrid.native.subprocess.Popen", side_effect=nonreading_child):
            with self.assertRaisesRegex(ValueError, "hybrid_turn_limit"):
                runner.execute(
                    self.settings.profiles[0], "x" * 200000, [], lambda child: None
                )
        self.assertLess(time.monotonic() - started, 10)
        self.assertIsNotNone(children[0].poll())
        self.assertFalse(runner.children)


@unittest.skipUnless(
    os.environ.get("HYBRID_LIVE_CONFIG"), "Requires explicit real-account opt-in"
)
class HybridLiveTests(unittest.TestCase):
    """Use real configured subscriptions through the actual app HTTP/chat boundary."""

    def test_real_chat_and_restart(self):
        """Connect both providers without OAuth, send real turns, restart and disconnect."""
        settings = HybridSettings.model_validate_json(
            Path(os.environ["HYBRID_LIVE_CONFIG"]).read_bytes()
        )
        with TemporaryDirectory(prefix="hybrid-live-app-") as temporary:
            state = Path(temporary)
            credentials = [
                profile.directory
                / ("auth.json" if profile.provider == "codex" else ".credentials.json")
                for profile in settings.profiles
            ]
            before = [
                hashlib.sha256(path.read_bytes()).hexdigest() for path in credentials
            ]
            app = StandaloneServer(state, False, 0, hybrid_settings=settings)
            Thread(target=app.serve_forever, daemon=True).start()

            def request(server, prefix, method, parts, body=None, query=None):
                """Use authenticated HTTP rather than calling service methods directly."""
                path = prefix + "/" + "/".join(parts)
                if query:
                    path += "?" + urlencode(query)
                headers = {
                    "Authorization": "Bearer " + server.token,
                    "Origin": server.origin,
                    "Content-Type": "application/json",
                }
                payload = json.dumps(body or {}).encode() if method != "GET" else None
                with urlopen(
                    Request(
                        server.origin + path,
                        data=payload,
                        headers=headers,
                        method=method,
                    ),
                    timeout=25,
                ) as response:
                    return json.load(response)

            def chat(method, parts, body=None, query=None):
                """Address the running chat server through its HTTP transport."""
                return request(app, "/api/assistant", method, parts, body, query)

            saved_conversations = []
            try:
                for profile in settings.profiles:
                    before_bindings = request(app, "/api/hybrid", "GET", ["profiles"])[
                        "connections"
                    ]
                    for outcome, expected in (
                        ("cancel", "cancelled"),
                        ("fail", "failed"),
                    ):
                        decision = request(
                            app,
                            "/api/hybrid",
                            "POST",
                            ["connect"],
                            {
                                "profile_id": profile.id,
                                "outcome": outcome,
                            },
                        )
                        self.assertEqual(decision["status"], expected)
                        self.assertEqual(
                            request(app, "/api/hybrid", "GET", ["profiles"])[
                                "connections"
                            ],
                            before_bindings,
                        )
                    result = request(
                        app,
                        "/api/hybrid",
                        "POST",
                        ["connect"],
                        {"profile_id": profile.id},
                    )
                    connection = next(
                        row
                        for row in app.hybrid.connections()
                        if row["connection_id"] == result["connection_id"]
                    )
                    binding = {
                        "provider": profile.provider,
                        "connection_id": connection["connection_id"],
                        "connection_generation": connection["generation"],
                    }
                    model = chat(
                        "GET",
                        ["models"],
                        {},
                        {key: str(value) for key, value in binding.items()},
                    )["models"][0]
                    key = chat(
                        "POST",
                        ["conversations"],
                        {
                            **binding,
                            "model": model["id"],
                            "effort": model["efforts"][0],
                        },
                    )["id"]
                    marker = "hybrid-" + uuid4().hex[:10]
                    for question in (
                        "Remember this marker and reply with it only: " + marker,
                        "What was the marker? Reply with it only.",
                    ):
                        receipt = chat(
                            "POST",
                            ["conversations", key, "messages"],
                            {
                                "client_message_id": str(uuid4()),
                                "text": question,
                                "model": model["id"],
                                "effort": model["efforts"][0],
                            },
                        )
                        deadline = time.monotonic() + settings.timeout_seconds + 10
                        while time.monotonic() < deadline:
                            detail = chat("GET", ["conversations", key], {})
                            latest = next(
                                item
                                for item in detail["messages"]
                                if item["id"] == receipt["id"]
                            )
                            if latest["state"] != "running":
                                break
                            time.sleep(0.1)
                        self.assertEqual(
                            latest["state"], "completed", latest.get("error_code")
                        )
                        self.assertIn(marker, latest["response"])
                    saved_conversations.append((key, marker, model))
                ids = {item["connection_id"] for item in app.hybrid.connections()}
            finally:
                app.shutdown()
                app.server_close()
            restored = StandaloneServer(state, False, 0, hybrid_settings=settings)
            Thread(target=restored.serve_forever, daemon=True).start()
            try:
                self.assertEqual(
                    {
                        item["connection_id"]
                        for item in request(
                            restored, "/api/hybrid", "GET", ["profiles"]
                        )["connections"]
                    },
                    ids,
                )
                for key, marker, model in saved_conversations:
                    receipt = request(
                        restored,
                        "/api/assistant",
                        "POST",
                        ["conversations", key, "messages"],
                        {
                            "client_message_id": str(uuid4()),
                            "text": "After restarting the app, what was the marker? Reply with it only.",
                            "model": model["id"],
                            "effort": model["efforts"][0],
                        },
                    )
                    deadline = time.monotonic() + settings.timeout_seconds + 10
                    while time.monotonic() < deadline:
                        detail = request(
                            restored, "/api/assistant", "GET", ["conversations", key]
                        )
                        latest = next(
                            item
                            for item in detail["messages"]
                            if item["id"] == receipt["id"]
                        )
                        if latest["state"] != "running":
                            break
                        time.sleep(0.1)
                    self.assertEqual(
                        latest["state"], "completed", latest.get("error_code")
                    )
                    self.assertIn(marker, latest["response"])
                for connection in ids:
                    request(
                        restored,
                        "/api/hybrid",
                        "POST",
                        ["disconnect"],
                        {"connection_id": connection},
                    )
                self.assertEqual(restored.hybrid.connections(), [])
            finally:
                restored.shutdown()
                restored.server_close()
            # Valid current tokens need no rewrite for this short test. Refresh remains native-owned.
            after = [
                hashlib.sha256(path.read_bytes()).hexdigest() for path in credentials
            ]
            print(
                json.dumps(
                    {
                        "live_providers": [
                            profile.provider for profile in settings.profiles
                        ],
                        "credential_files_unchanged": before == after,
                    }
                )
            )
