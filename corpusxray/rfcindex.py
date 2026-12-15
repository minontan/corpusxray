"""Parser for the RFC Editor's ``rfc-index.txt``.

The index is a human-readable listing, not a machine format, so parsing is
deliberately tolerant:

* An entry starts at column 0 with one or more digits followed by a space
  (the real file contains 1-, 4- and 5-digit RFC numbers).
* Continuation lines are indented; they are joined into a single string
  before the metadata is parsed, because metadata such as ``(Status:`` can
  wrap onto the next line.
* Metadata lives in parenthesised groups: ``(Format: ...)``,
  ``(Obsoletes RFC8415)``, ``(Obsoleted by RFC1234)``, ``(Updates ...)``,
  ``(Updated by ...)``, ``(Also STD102)``, ``(Status: ...)`` and
  ``(DOI: ...)``.  A group may contain several comma-separated RFC numbers
  and the same kind of group may appear more than once in one entry.
* ``#### Not Issued.`` entries are skipped.
* Everything before the first entry line is the file header and is ignored.

Only the standard library is used and the code is Python 3.9 compatible.
"""

import re
from dataclasses import dataclass, field
from typing import Dict, Iterator, List, Optional, Tuple

__all__ = ["RfcEntry", "load_index", "parse_entries"]


@dataclass
class RfcEntry:
    """One RFC as described by a single entry in ``rfc-index.txt``."""

    number: int
    title: str
    status: str
    obsoletes: List[int] = field(default_factory=list)
    obsoleted_by: List[int] = field(default_factory=list)
    updates: List[int] = field(default_factory=list)
    updated_by: List[int] = field(default_factory=list)
    doi: str = ""


# An entry starts at column 0 with digits followed by whitespace.  The real
# index has 1-digit (RFC 1), 4-digit and 5-digit (RFC 10000+) numbers.
_ENTRY_START = re.compile(r"^(\d+)\s")

# Known metadata groups.  "Obsoleted by" must be tried before "Obsoletes";
# the alternation order below guarantees that.  Groups never nest.
_METADATA = re.compile(
    r"\((Format|Obsoleted by|Obsoletes|Updated by|Updates"
    r"|Also (?:FYI|STD|BCP)|Status|DOI)[^()]*\)"
)

_RFC_REF = re.compile(r"RFC\s*(\d+)", re.IGNORECASE)

_DATE = re.compile(
    r"\b(?:January|February|March|April|May|June|July|August|September"
    r"|October|November|December)\s+\d{4}\.\s*$"
)

# Tokens that may appear in an author name: initials ("S.", "A.M."),
# surnames ("McKenzie"), particles ("van der Poel"), suffixes ("3rd"),
# organisation names with digits/slashes ("ESCC X.500/X.400 Task Force 88").
_NAME_TOKEN = r"(?:\d+[A-Za-z]*|[A-Z][A-Za-z0-9.'\-/&]*)"
_AUTHOR_ITEM = re.compile(r"^(?:" + _NAME_TOKEN + r")(?:\s+" + _NAME_TOKEN + r")*$")
_ROLE_ITEM = re.compile(r"^(?:Jr|Sr|II|III|IV|2nd|3rd|Ed|Editor)\.?$")


def _numbers(text: str) -> List[int]:
    """Extract RFC numbers from one metadata group, keeping order, no dupes."""
    seen = []
    for value in _RFC_REF.findall(text):
        number = int(value)
        if number not in seen:
            seen.append(number)
    return seen


def _looks_like_author_list(text: str) -> bool:
    """Heuristic: does ``text`` look like ``Author, Author, Ed.``?"""
    text = text.strip()
    if not text.endswith("."):
        return False
    text = text[:-1].strip()
    if not text:
        return False
    for item in text.split(", "):
        item = item.strip()
        if _ROLE_ITEM.match(item):
            continue
        if not _AUTHOR_ITEM.match(item):
            return False
    return True


def _split_title_and_authors(head: str) -> Tuple[str, str]:
    """Split ``Title. Author list.`` into title and author list.

    Titles can contain periods (``BBN Report No. 1822``, ``IEEE 802.11``) and
    author initials contain periods too, so the first ``". "`` is not always
    the title terminator.  The first boundary whose remainder looks like an
    author list wins; if none does, fall back to the first sentence.
    """
    position = 0
    while True:
        index = head.find(". ", position)
        if index == -1:
            break
        rest = head[index + 2:].strip()
        if _looks_like_author_list(rest):
            return head[:index].strip(), rest
        position = index + 1

    index = head.find(". ")
    if index == -1:
        return head.rstrip(".").strip(), ""
    return head[:index].strip(), head[index + 2:].strip()


def _parse_entry(number: int, text: str) -> Optional[RfcEntry]:
    """Parse one joined entry; return None for ``#### Not Issued.`` entries."""
    text = re.sub(r"\s+", " ", text).strip()

    obsoletes: List[int] = []
    obsoleted_by: List[int] = []
    updates: List[int] = []
    updated_by: List[int] = []
    status = ""
    doi = ""

    for match in _METADATA.finditer(text):
        kind = match.group(1)
        group = match.group(0)[1:-1]  # drop the surrounding parentheses
        if kind == "Obsoletes":
            obsoletes.extend(_numbers(group))
        elif kind == "Obsoleted by":
            obsoleted_by.extend(_numbers(group))
        elif kind == "Updates":
            updates.extend(_numbers(group))
        elif kind == "Updated by":
            updated_by.extend(_numbers(group))
        elif kind == "Status":
            status = group.split(":", 1)[1].strip() if ":" in group else group[6:].strip()
        elif kind == "DOI":
            doi = group.split(":", 1)[1].strip() if ":" in group else group[3:].strip()

    body = _METADATA.sub(" ", text)
    body = re.sub(r"^\d+\s+", "", body, count=1).strip()
    if body.startswith("Not Issued"):
        return None

    date = _DATE.search(body)
    head = body[:date.start()].strip() if date else body
    title, _authors = _split_title_and_authors(head)

    return RfcEntry(
        number=number,
        title=title,
        status=status,
        obsoletes=obsoletes,
        obsoleted_by=obsoleted_by,
        updates=updates,
        updated_by=updated_by,
        doi=doi,
    )


def parse_entries(path: str) -> Iterator[RfcEntry]:
    """Yield every issued RFC entry in ``path``, in file order."""
    number = None  # type: Optional[int]
    lines = []  # type: List[str]

    with open(path, encoding="utf-8", errors="replace") as handle:
        for raw in handle:
            line = raw.rstrip("\r\n")
            match = _ENTRY_START.match(line)
            if match:
                if number is not None:
                    entry = _parse_entry(number, " ".join(lines))
                    if entry is not None:
                        yield entry
                number = int(match.group(1))
                lines = [line]
            elif number is not None and line.strip():
                # Continuation line (indented).  Anything before the first
                # entry belongs to the header and is ignored.
                lines.append(line.strip())

    if number is not None:
        entry = _parse_entry(number, " ".join(lines))
        if entry is not None:
            yield entry


def load_index(path: str) -> Dict[int, RfcEntry]:
    """Load ``rfc-index.txt`` into a dict keyed by RFC number."""
    return {entry.number: entry for entry in parse_entries(path)}
