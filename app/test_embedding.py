"""Check explicit local embedding admission and unchanged HTTP authorization."""

from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from embedding import frame_ancestor_policy, local_frame_origin
from standalone import StandaloneServer


class EmbeddingTests(unittest.TestCase):
    """Exercise the actual local server policy with no provider operations."""

    def test_only_exact_loopback_origins_are_admitted(self):
        """Keep remote sites, wildcards, injected policy and URL extras out."""
        for value in ["http://127.0.0.1:64825", "http://localhost:64825/"]:
            self.assertEqual(local_frame_origin(value), value.rstrip("/"))
        for value in ["*", "https://example.com:443", "http://[::1]:64825", "http://127.0.0.1.evil:80", "http://user:pass@127.0.0.1:80", "http://127.0.0.1:80/path", "http://127.0.0.1:80?q=1", "http://127.0.0.1:80#x", "http://127.0.0.1", "http://127.0.0.1:80; *", "http://127.0.0.1:80\r\nX-Test: injected"]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                local_frame_origin(value)

    def test_vscode_webview_is_a_separate_explicit_opt_in(self):
        """Admit only the fixed VS Code CDN family in addition to the editor origin."""
        self.assertEqual(frame_ancestor_policy(None), "'none'")
        self.assertEqual(frame_ancestor_policy("http://127.0.0.1:64825"), "http://127.0.0.1:64825")
        self.assertEqual(frame_ancestor_policy("http://127.0.0.1:64825", True), "http://127.0.0.1:64825 https://*.vscode-cdn.net")
        with self.assertRaises(ValueError):
            frame_ancestor_policy(None, True)

    def test_default_refuses_framing_and_configured_origin_does_not_grant_api_access(self):
        """A configured parent affects CSP only; bearer and same-origin writes remain required."""
        for origin, webview in [(None, False), ("http://127.0.0.1:64825", False), ("http://127.0.0.1:64825", True)]:
            with self.subTest(origin=origin, webview=webview), TemporaryDirectory() as state:
                server = StandaloneServer(Path(state), True, 0, frame_ancestor=origin, allow_vscode_webview=webview)
                worker = Thread(target=server.serve_forever, daemon=True)
                worker.start()
                try:
                    with urlopen(server.origin + "/assistant", timeout=5) as response:
                        policy = response.headers["Content-Security-Policy"]
                        self.assertIn("frame-ancestors " + frame_ancestor_policy(origin, webview) + ";", policy)
                    with self.assertRaises(HTTPError) as missing:
                        urlopen(server.origin + "/api/session", timeout=5)
                    self.assertEqual(missing.exception.code, 403)
                    request = Request(server.origin + "/api/assistant/lock", data=b"{}", headers={"Authorization": "Bearer " + server.token, "Origin": origin or "http://other.invalid", "Content-Type": "application/json"})
                    with self.assertRaises(HTTPError) as foreign:
                        urlopen(request, timeout=5)
                    self.assertEqual(foreign.exception.code, 403)
                finally:
                    server.shutdown()
                    worker.join(timeout=5)
                    server.server_close()
