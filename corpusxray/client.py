"""Minimal SubQ Savant client (OpenAI-compatible chat completions).

The API key is read at call time from SUBQ_API_KEY, or from a .env file in the
working directory (or at the repository root, or the path in SUBQ_ENV_FILE).
It is never printed, logged, returned or stored anywhere.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

DEFAULT_BASE_URL = "https://api.subq.ai/v1"
DEFAULT_MODEL = "subq-savant-latest"
ENV_FILE_NAME = ".env"

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def env_candidates(env_file=None):
    """Paths searched for the key when it is not in the environment."""
    if env_file:
        return [env_file]
    if os.environ.get("SUBQ_ENV_FILE"):
        return [os.environ["SUBQ_ENV_FILE"]]
    return [os.path.join(os.getcwd(), ENV_FILE_NAME), os.path.join(_REPO_ROOT, ENV_FILE_NAME)]


def load_key(name="SUBQ_API_KEY", env_file=None):
    """Return the key, or None. Never logs the value."""
    value = os.environ.get(name)
    if value:
        return value.strip()
    for path in env_candidates(env_file):
        try:
            with open(path, "r") as handle:
                for line in handle:
                    line = line.strip()
                    if line.startswith("#") or "=" not in line:
                        continue
                    key, _, val = line.partition("=")
                    if key.strip() == name:
                        return val.strip().strip('"').strip("'")
        except OSError:
            continue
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
                "SUBQ_API_KEY not found in the environment or in .env; "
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
