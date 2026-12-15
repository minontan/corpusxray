"""Machine-checkable verification of a long-context answer against the RFC index.

The point of the demo is not that a model sounds convincing: it is that the
claim "RFC X is the current specification" can be checked against the index's
own obsoletes/updates metadata.
"""
from __future__ import annotations

import re

from .chains import current_chain, staleness

RFC_RE = re.compile(r"\bRFC\s*0*(\d{1,5})\b", re.IGNORECASE)


def extract_rfc_numbers(text):
    """Every RFC number mentioned in a free-text answer, sorted."""
    return sorted({int(m.group(1)) for m in RFC_RE.finditer(text or "")})


def verify_terminal(index, start, answer):
    """Check an answer about `start` against the index-derived chain.

    ok is True when the answer names at least one of the terminal (current)
    RFCs. `stale_cited` lists numbers the answer cites that are themselves
    obsoleted -- informational, since citing history is legitimate.
    """
    path, current = current_chain(index, start)
    claimed = extract_rfc_numbers(answer)
    terminal = set(current)
    stale_cited = [n for n in claimed if n not in terminal and staleness(index, n)]
    return {
        "start": start,
        "path": path,
        "expected_current": current,
        "claimed": claimed,
        "ok": bool(terminal & set(claimed)),
        "stale_cited": stale_cited,
    }
