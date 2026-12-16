"""Fetch and slice the RFC corpus.

Documents are cached under data/rfcs/ so a demo is reproducible offline after
the first fetch. Nothing here needs credentials: rfc-editor.org is public.

The cache is written atomically and carries a sha256 sidecar (``<file>.sha256``),
so a truncated or corrupt cache file is re-downloaded instead of being silently
trusted. The sidecar is a self-recorded digest: it detects corruption and naive
tampering, not an attacker who can write the cache directory itself. A legacy
cache file without a sidecar is still accepted.
"""
from __future__ import annotations

import hashlib
import os
import tempfile
import urllib.request

INDEX_URL = "https://www.rfc-editor.org/rfc-index.txt"
RFC_URL = "https://www.rfc-editor.org/rfc/rfc%d.txt"
DEFAULT_CACHE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "rfcs")


def _download(url, path, timeout=120):
    """Fetch ``url`` to ``path`` atomically and record its sha256 beside it."""
    with urllib.request.urlopen(url, timeout=timeout) as response:
        data = response.read()
    digest = hashlib.sha256(data).hexdigest()
    directory = os.path.dirname(path)
    os.makedirs(directory, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=directory, suffix=".part")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise
    fd, tmp = tempfile.mkstemp(dir=directory, suffix=".sha256.part")
    try:
        with os.fdopen(fd, "w", encoding="ascii") as handle:
            handle.write("%s  %s\n" % (digest, os.path.basename(path)))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path + ".sha256")
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise
    return data


def _read_cached(path):
    """Cached text, or None when the cache is missing, unreadable, truncated or tampered."""
    sidecar = path + ".sha256"
    try:
        with open(path, "rb") as handle:
            data = handle.read()
        expected = None
        if os.path.exists(sidecar):
            with open(sidecar, encoding="ascii") as handle:
                expected = handle.read().split()
    except (OSError, UnicodeDecodeError):
        return None
    if expected is not None:
        if not expected or hashlib.sha256(data).hexdigest() != expected[0]:
            return None                      # corrupt or tampered: re-download
    return data.decode("utf-8", "replace")


def fetch_index(cache_dir=None, refresh=False):
    """Return the rfc-index.txt text, downloading it once (or again with refresh)."""
    cache_dir = cache_dir or DEFAULT_CACHE
    os.makedirs(cache_dir, exist_ok=True)
    path = os.path.join(cache_dir, "rfc-index.txt")
    text = None if refresh else _read_cached(path)
    if text is None:
        _download(INDEX_URL, path)
        text = _read_cached(path)
    return text


def fetch_rfc(number, cache_dir=None, refresh=False):
    """Return one RFC's text, downloading it once (or again with refresh)."""
    cache_dir = cache_dir or DEFAULT_CACHE
    os.makedirs(cache_dir, exist_ok=True)
    path = os.path.join(cache_dir, "rfc%d.txt" % number)
    text = None if refresh else _read_cached(path)
    if text is None:
        _download(RFC_URL % number, path)
        text = _read_cached(path)
    return text


def build_corpus(numbers, cache_dir=None, refresh=False):
    """Return ((doc_id, text), ...) for the given RFC numbers."""
    docs = []
    for number in numbers:
        docs.append(("RFC%d" % number, fetch_rfc(number, cache_dir, refresh=refresh)))
    return tuple(docs)


def estimate_tokens(text):
    """Rough 4-chars-per-token estimate; used only for sizing, never for a verdict."""
    return max(1, len(text) // 4)


def slice_by_budget(numbers, budget_tokens, cache_dir=None, refresh=False):
    """Greedily take documents until the estimated token budget is reached."""
    chosen, used = [], 0
    for number in numbers:
        text = fetch_rfc(number, cache_dir, refresh=refresh)
        cost = estimate_tokens(text)
        if chosen and used + cost > budget_tokens:
            break
        chosen.append(number)
        used += cost
    return chosen, used
