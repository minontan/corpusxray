"""Base-URL and redirect tests for the SubQ client (no network, no real key)."""
from __future__ import annotations

import json
import os
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest import mock

from corpusxray import client as client_module
from corpusxray.client import SubqClient


class _Handler(BaseHTTPRequestHandler):
    """Records (path, Authorization) per request; /chat/completions redirects."""

    seen = []

    def _record(self):
        type(self).seen.append((self.path, self.headers.get("Authorization")))

    def do_POST(self):
        self._record()
        if self.path == "/chat/completions":
            self.send_response(302)
            self.send_header("Location", "/final")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self._json()

    def do_GET(self):
        self._record()
        self._json()

    def _json(self):
        payload = json.dumps({"choices": [{"message": {"content": "ok"}}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format, *args):
        pass


class _Server:
    def __init__(self, handler):
        self.httpd = HTTPServer(("127.0.0.1", 0), handler)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.url = "http://127.0.0.1:%d" % self.httpd.server_address[1]

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


class RedirectTests(unittest.TestCase):
    def setUp(self):
        _Handler.seen = []
        self.env = mock.patch.dict(os.environ, {"SUBQ_API_KEY": "test-key"})
        self.env.start()

    def tearDown(self):
        self.env.stop()

    def test_same_origin_redirect_keeps_the_bearer_off_the_second_hop(self):
        server = _Server(_Handler)
        try:
            client = SubqClient(base_url=server.url, allow_insecure_base_url=True)
            self.assertEqual(client.chat([{"role": "user", "content": "hi"}]), "ok")
        finally:
            server.close()
        self.assertEqual([path for path, _ in _Handler.seen], ["/chat/completions", "/final"])
        self.assertEqual(_Handler.seen[0][1], "Bearer test-key")
        self.assertIsNone(_Handler.seen[1][1])   # urllib copies headers, not unredirected ones

    def test_cross_origin_redirect_is_refused_before_the_second_hop(self):
        target_hits = []

        class Target(_Handler):
            def do_GET(self):
                target_hits.append(self.path)
                self._json()

        class Redirector(_Handler):
            def do_POST(self):
                self.send_response(302)
                self.send_header("Location", target.url + "/final")
                self.send_header("Content-Length", "0")
                self.end_headers()

        target = _Server(Target)
        redirector = _Server(Redirector)
        try:
            client = SubqClient(base_url=redirector.url, allow_insecure_base_url=True)
            with self.assertRaises(RuntimeError) as caught:
                client.chat([{"role": "user", "content": "hi"}])
            self.assertIn("302", str(caught.exception))
        finally:
            redirector.close()
            target.close()
        self.assertEqual(target_hits, [])

    def test_a_foreign_base_url_is_refused(self):
        with self.assertRaises(RuntimeError):
            SubqClient(base_url="https://evil.example/v1")

    def test_a_local_base_url_needs_the_explicit_opt_in(self):
        with self.assertRaises(RuntimeError):
            SubqClient(base_url="http://127.0.0.1:1/v1")

    def test_unexpected_response_shape_is_a_runtime_error(self):
        for raw in (b"not json", b'{"choices": []}', b'{"choices": [{"message": {"content": 3}}]}'):
            with self.assertRaises(RuntimeError):
                client_module._choice_text(raw)


class ErrorPathTests(unittest.TestCase):
    def setUp(self):
        self.env = mock.patch.dict(os.environ, {"SUBQ_API_KEY": "test-key"})
        self.env.start()

    def tearDown(self):
        self.env.stop()

    def test_http_error_becomes_a_runtime_error(self):
        class Failing(BaseHTTPRequestHandler):
            def do_POST(self):
                self.send_response(500)
                self.send_header("Content-Length", "4")
                self.end_headers()
                self.wfile.write(b"boom")

            def log_message(self, format, *args):
                pass

        server = _Server(Failing)
        try:
            client = SubqClient(base_url=server.url, allow_insecure_base_url=True)
            with self.assertRaises(RuntimeError) as caught:
                client.chat([{"role": "user", "content": "hi"}])
            self.assertIn("500", str(caught.exception))
        finally:
            server.close()

    def test_a_malformed_port_is_refused(self):
        with self.assertRaises(RuntimeError):
            SubqClient(base_url="https://api.subq.ai:abc/v1")

    def test_refusal_does_not_echo_a_credential(self):
        with self.assertRaises(RuntimeError) as caught:
            SubqClient(base_url="https://SECRETVALUE@evil.example/v1")
        self.assertNotIn("SECRETVALUE", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
