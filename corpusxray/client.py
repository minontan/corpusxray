"""Minimal SubQ Savant client (OpenAI-compatible chat completions).

The API key is read at call time from SUBQ_API_KEY, or from a .env file in the
working directory (or at the repository root, or the path in SUBQ_ENV_FILE).
It is never printed, logged, returned or stored anywhere.
"""
from __future__ import annotations

import http.client
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_BASE_URL = "https://api.subq.ai/v1"
DEFAULT_MODEL = "subq-savant-latest"
ENV_FILE_NAME = ".env"
MAX_RESPONSE_BYTES = 10 * 1024 * 1024
_ALLOWED_HOSTS = ("api.subq.ai",)

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _origin(parts):
    """(scheme, host, port) with the scheme's default port filled in."""
    port = parts.port
    if port is None:
        port = {"https": 443, "http": 80}.get(parts.scheme)
    return (parts.scheme, parts.hostname, port)


class _SameOriginRedirect(urllib.request.HTTPRedirectHandler):
    """Refuse a redirect that changes scheme, host or port."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old = urllib.parse.urlsplit(req.full_url)
        new = urllib.parse.urlsplit(newurl)
        try:
            same = _origin(old) == _origin(new)
        except ValueError:              # malformed port in the Location header
            same = False
        if not same:
            raise urllib.error.HTTPError(
                req.full_url, code,
                "refusing redirect to another origin: %s" % newurl, headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_OPENER = urllib.request.build_opener(_SameOriginRedirect())


def _choice_text(raw):
    """The assistant text of a chat-completions body, or a RuntimeError."""
    try:
        body = json.loads(raw.decode("utf-8"))
        content = body["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError):
        raise RuntimeError("unexpected response shape from SubQ") from None
    if not isinstance(content, str):
        raise RuntimeError("unexpected response shape from SubQ")
    return content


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
                mode = os.fstat(handle.fileno()).st_mode
                if mode & 0o077:
                    print("warning: %s is readable by group/other (mode %o); chmod 600 it"
                          % (path, mode & 0o777), file=sys.stderr)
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

    def __init__(self, model=DEFAULT_MODEL, base_url=None, timeout=900,
                 allow_insecure_base_url=False):
        url = (base_url or os.environ.get("SUBQ_BASE_URL") or DEFAULT_BASE_URL).strip().rstrip("/")
        parsed = urllib.parse.urlsplit(url)
        try:
            port = parsed.port
        except ValueError:
            port = -1
        allowed = (parsed.scheme == "https" and parsed.hostname in _ALLOWED_HOSTS
                   and port in (None, 443))
        local = (port != -1 and parsed.scheme == "http"
                 and parsed.hostname in ("127.0.0.1", "localhost"))
        if not allowed and not (allow_insecure_base_url and local):
            # only scheme and host are echoed: a URL can carry a credential
            raise RuntimeError(
                "refusing base URL %r: https://api.subq.ai is the only allowed host "
                "(allow_insecure_base_url=True permits a local test server)"
                % ("%s://%s" % (parsed.scheme, parsed.hostname or "<no host>")))
        self.base_url = url
        self.model = model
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
            headers={"Content-Type": "application/json"},
        )
        request.add_unredirected_header("Authorization", "Bearer " + self._key)
        try:
            with _OPENER.open(request, timeout=self.timeout) as response:
                raw = response.read(MAX_RESPONSE_BYTES)
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", "replace")[:400]
            raise RuntimeError("HTTP %s from SubQ: %s" % (error.code, detail)) from None
        except (urllib.error.URLError, TimeoutError, OSError,
                http.client.HTTPException) as error:
            raise RuntimeError("SubQ request failed: %s"
                               % (getattr(error, "reason", error),)) from None
        return _choice_text(raw)

    def models(self):
        """GET /models (no key printed)."""
        if not self._key:
            raise RuntimeError("SUBQ_API_KEY not found")
        request = urllib.request.Request(self.base_url + "/models")
        request.add_unredirected_header("Authorization", "Bearer " + self._key)
        try:
            with _OPENER.open(request, timeout=60) as response:
                raw = response.read(MAX_RESPONSE_BYTES)
        except urllib.error.HTTPError as error:
            raise RuntimeError("HTTP %s from SubQ" % error.code) from None
        except (urllib.error.URLError, TimeoutError, OSError,
                http.client.HTTPException) as error:
            raise RuntimeError("SubQ request failed: %s"
                               % (getattr(error, "reason", error),)) from None
        try:
            return json.loads(raw.decode("utf-8"))
        except ValueError:
            raise RuntimeError("unexpected response shape from SubQ") from None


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
