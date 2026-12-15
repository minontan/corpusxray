"""Fetch and slice the RFC corpus.

Documents are cached under data/rfcs/ so a demo is reproducible offline after
the first fetch. Nothing here needs credentials: rfc-editor.org is public.
"""
from __future__ import annotations

import os
import urllib.request

INDEX_URL = "https://www.rfc-editor.org/rfc-index.txt"
RFC_URL = "https://www.rfc-editor.org/rfc/rfc%d.txt"
DEFAULT_CACHE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "rfcs")


def fetch_index(cache_dir=None):
    """Return the rfc-index.txt text, downloading it once."""
    cache_dir = cache_dir or DEFAULT_CACHE
    os.makedirs(cache_dir, exist_ok=True)
    path = os.path.join(cache_dir, "rfc-index.txt")
    if not os.path.exists(path):
        with urllib.request.urlopen(INDEX_URL, timeout=120) as response:
            data = response.read()
        with open(path, "wb") as handle:
            handle.write(data)
    with open(path, "r", encoding="utf-8", errors="replace") as handle:
        return handle.read()


def fetch_rfc(number, cache_dir=None):
    """Return one RFC's text, downloading it once."""
    cache_dir = cache_dir or DEFAULT_CACHE
    os.makedirs(cache_dir, exist_ok=True)
    path = os.path.join(cache_dir, "rfc%d.txt" % number)
    if not os.path.exists(path):
        with urllib.request.urlopen(RFC_URL % number, timeout=120) as response:
            data = response.read()
        with open(path, "wb") as handle:
            handle.write(data)
    with open(path, "r", encoding="utf-8", errors="replace") as handle:
        return handle.read()


def build_corpus(numbers, cache_dir=None):
    """Return ((doc_id, text), ...) for the given RFC numbers."""
    docs = []
    for number in numbers:
        docs.append(("RFC%d" % number, fetch_rfc(number, cache_dir)))
    return tuple(docs)


def estimate_tokens(text):
    """Rough 4-chars-per-token estimate; used only for sizing, never for a verdict."""
    return max(1, len(text) // 4)


def slice_by_budget(numbers, budget_tokens, cache_dir=None):
    """Greedily take documents until the estimated token budget is reached."""
    chosen, used = [], 0
    for number in numbers:
        text = fetch_rfc(number, cache_dir)
        cost = estimate_tokens(text)
        if chosen and used + cost > budget_tokens:
            break
        chosen.append(number)
        used += cost
    return chosen, used
