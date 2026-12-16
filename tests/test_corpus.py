"""Cache-integrity tests for corpus.py: a corrupt cache is re-downloaded."""
from __future__ import annotations

import os
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest import mock

from corpusxray import corpus

PAYLOAD = b"rfc-index content\n"


class _Handler(BaseHTTPRequestHandler):
    hits = 0

    def do_GET(self):
        type(self).hits += 1
        self.send_response(200)
        self.send_header("Content-Length", str(len(PAYLOAD)))
        self.end_headers()
        self.wfile.write(PAYLOAD)

    def log_message(self, format, *args):
        pass


class CacheIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.cache = tempfile.mkdtemp()
        _Handler.hits = 0
        self.server = HTTPServer(("127.0.0.1", 0), _Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        base = "http://127.0.0.1:%d" % self.server.server_address[1]
        self.patches = [
            mock.patch.object(corpus, "INDEX_URL", base + "/rfc-index.txt"),
            mock.patch.object(corpus, "RFC_URL", base + "/rfc%d.txt"),
        ]
        for patcher in self.patches:
            patcher.start()
        self.index_path = os.path.join(self.cache, "rfc-index.txt")

    def tearDown(self):
        for patcher in self.patches:
            patcher.stop()
        self.server.shutdown()
        self.server.server_close()

    def read(self, path):
        with open(path, "rb") as handle:
            return handle.read()

    def test_first_fetch_downloads_and_writes_the_sidecar(self):
        self.assertEqual(corpus.fetch_index(cache_dir=self.cache), PAYLOAD.decode())
        self.assertEqual(_Handler.hits, 1)
        self.assertTrue(os.path.exists(self.index_path + ".sha256"))

    def test_second_fetch_uses_the_cache(self):
        corpus.fetch_index(cache_dir=self.cache)
        corpus.fetch_index(cache_dir=self.cache)
        self.assertEqual(_Handler.hits, 1)

    def test_corrupt_cache_is_redownloaded(self):
        corpus.fetch_index(cache_dir=self.cache)
        with open(self.index_path, "wb") as handle:
            handle.write(b"tampered")
        self.assertEqual(corpus.fetch_index(cache_dir=self.cache), PAYLOAD.decode())
        self.assertEqual(_Handler.hits, 2)
        self.assertEqual(self.read(self.index_path), PAYLOAD)

    def test_truncated_cache_is_redownloaded(self):
        corpus.fetch_index(cache_dir=self.cache)
        with open(self.index_path, "wb") as handle:
            handle.write(PAYLOAD[:-5])
        corpus.fetch_index(cache_dir=self.cache)
        self.assertEqual(_Handler.hits, 2)

    def test_refresh_forces_a_download(self):
        corpus.fetch_index(cache_dir=self.cache)
        corpus.fetch_index(cache_dir=self.cache, refresh=True)
        self.assertEqual(_Handler.hits, 2)

    def test_a_legacy_cache_without_a_sidecar_is_accepted(self):
        with open(self.index_path, "wb") as handle:
            handle.write(PAYLOAD)
        self.assertEqual(corpus.fetch_index(cache_dir=self.cache), PAYLOAD.decode())
        self.assertEqual(_Handler.hits, 0)

    def test_rfc_cache_is_verified_too(self):
        corpus.fetch_rfc(1, cache_dir=self.cache)
        path = os.path.join(self.cache, "rfc1.txt")
        with open(path, "wb") as handle:
            handle.write(b"tampered")
        self.assertEqual(corpus.fetch_rfc(1, cache_dir=self.cache), PAYLOAD.decode())
        self.assertEqual(_Handler.hits, 2)


if __name__ == "__main__":
    unittest.main()
