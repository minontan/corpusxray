"""Machine-checkable verification of a long-context answer against the RFC index.

The model must declare its answer on a single ``CURRENT:`` line, and the gate
compares that set EXACTLY with the index-derived terminal set. A number that
merely appears in the prose is not a claim, and only a claim is checked: an
answer that lists every RFC number, or asserts the wrong RFC is current while
mentioning the right one, fails.
"""
from __future__ import annotations

import re

from .chains import current_chain, staleness

RFC_RE = re.compile(r"\bRFC\s*0*(\d{1,5})\b", re.IGNORECASE)
CURRENT_RE = re.compile(r"^\s*CURRENT\s*:\s*(.+)$", re.IGNORECASE | re.MULTILINE)


def extract_rfc_numbers(text):
    """Every RFC number mentioned in a free-text answer, sorted."""
    return sorted({int(m.group(1)) for m in RFC_RE.finditer(text or "")})


def parse_current(answer):
    """The RFC numbers declared on the CURRENT: line(s), or None if absent.

    Every CURRENT: line is read, not just the first one: an answer that declares
    one set and then contradicts itself on a later line must not pass.
    """
    lines = current_lines(answer)
    if not lines:
        return None
    return sorted({number for line in lines for number in line})


def current_lines(answer):
    """The number set of every CURRENT: line, in the order they appear."""
    return [
        sorted(set(extract_rfc_numbers(match.group(1))))
        for match in CURRENT_RE.finditer(answer or "")
    ]


def verify_terminal(index, start, answer):
    """Check an answer about `start` against the index-derived chain.

    ok is True only when the CURRENT: line exists, every CURRENT: line agrees,
    and its number set equals the terminal (current) set exactly.
    """
    try:
        path, current = current_chain(index, start)
    except KeyError:
        return {
            "start": start,
            "path": [],
            "expected_current": [],
            "declared": parse_current(answer),
            "mentioned": extract_rfc_numbers(answer),
            "ok": False,
            "reason": "RFC%d is not in the index" % start,
            "stale_mentioned": [],
        }
    expected = sorted(set(current))
    lines = current_lines(answer)
    declared = parse_current(answer)
    mentioned = extract_rfc_numbers(answer)
    if declared is None:
        reason = "no CURRENT: line"
        ok = False
    elif len({tuple(line) for line in lines}) > 1:
        reason = "conflicting CURRENT: lines (%s)" % " / ".join(
            ", ".join("RFC%d" % n for n in line) or "none" for line in lines
        )
        ok = False
    elif declared == expected:
        reason = "CURRENT: line matches the index"
        ok = True
    else:
        reason = "CURRENT: line %s != index %s" % (declared, expected)
        ok = False
    return {
        "start": start,
        "path": path,
        "expected_current": expected,
        "declared": declared,
        "mentioned": mentioned,
        "ok": ok,
        "reason": reason,
        "stale_mentioned": [n for n in mentioned if n not in expected and staleness(index, n)],
    }
