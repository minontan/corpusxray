"""Minimal SubQ Savant client (OpenAI-compatible chat completions).

The API key is read at call time from the environment or from ~/.hermes/.env.
It is never printed, logged, returned or stored anywhere.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

DEFAULT_BASE_URL = "https://api.subq.ai/v1"
DEFAULT_MODEL = "subq-savant-latest"
DEFAULT_ENV_FILE = os.path.expanduser("~/.hermes/.env")


def load_key(name="SUBQ_API_KEY", env_file=DEFAULT_ENV_FILE):
    """Return the key, or None. Never logs the value."""
    value = os.environ.get(name)
    if value:
        return value.strip()
    try:
        with open(env_file, "r") as handle:
            for line in handle:
                line = line.strip()
                if line.startswith("#") or "=" not in line:
                    continue
                key, _, val = line.partition("=")
                if key.strip() == name:
                    return val.strip().strip('"').strip("'")
    except OSError:
        pass
    return None


class SubqClient:
    """Thin wrapper over POST /chat/completions."""

    def __init__(self, model=DEFAULT_MODEL, base_url=None, timeout=900):
        self.model = model
        self.base_url = (base_url or os.environ.get("SUBQ_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
        self.timeout = timeout
        self._key = load_key()

    @property
    def available(self):
        return bool(self._key)

    def chat(self, messages, max_tokens=None, temperature=None):
        """Send one request. Returns the assistant text."""
        if not self._key:
            raise RuntimeError(
                "SUBQ_API_KEY not found in the environment or ~/.hermes/.env; "
                "set it or run with --mock"
            )
        payload = {"model": self.model, "messages": messages}
        if max_tokens:
            payload["max_tokens"] = max_tokens
        if temperature is not None:
            payload["temperature"] = temperature
        request = urllib.request.Request(
            self.base_url + "/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + self._key,
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                body = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", "replace")[:400]
            raise RuntimeError("HTTP %s from SubQ: %s" % (error.code, detail)) from None
        return body["choices"][0]["message"]["content"]

    def models(self):
        """GET /models (no key printed)."""
        if not self._key:
            raise RuntimeError("SUBQ_API_KEY not found")
        request = urllib.request.Request(
            self.base_url + "/models",
            headers={"Authorization": "Bearer " + self._key},
        )
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.loads(response.read().decode("utf-8"))


class MockClient:
    """Deterministic offline client: answers by scanning the last user message.

    Used by the test suite and by `--mock` so the harness runs with no key.
    """

    model = "mock"

    def __init__(self, rules=None):
        self.rules = rules or []
        self.calls = []

    @property
    def available(self):
        return True

    def chat(self, messages, max_tokens=None, temperature=None):
        text = messages[-1]["content"]
        self.calls.append(len(text))
        for needle, answer in self.rules:
            if needle in text:
                return answer
        return "UNKNOWN"
