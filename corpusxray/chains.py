"""Resolve obsoletes chains in a parsed RFC index.

``obsoleted_by`` points from an old RFC to its replacement, so following
those edges transitively from ``n`` ends at the RFC(s) that are current
today.  ``obsoletes``/``updates`` point the other way and do not affect
currentness.
"""

from typing import Dict, List, Set, Tuple

from .rfcindex import RfcEntry

__all__ = ["current_chain", "staleness"]


def current_chain(
    index: Dict[int, RfcEntry], n: int
) -> Tuple[List[int], List[int]]:
    """Follow ``obsoleted_by`` transitively from RFC ``n``.

    Returns ``(path, current)``:

    * ``path`` -- the first chain walked, from ``n`` to a terminal RFC.
    * ``current`` -- sorted list of every terminal RFC reachable from ``n``
      (an RFC can be replaced by more than one document).

    A cycle guard stops traversal when an RFC is reached twice, so a
    malformed index (``A`` obsoleted by ``B`` obsoleted by ``A``) terminates
    instead of looping forever.  The RFC where the walk stopped is reported
    as terminal.

    Raises ``KeyError`` if ``n`` is not in the index.
    """
    if n not in index:
        raise KeyError(n)

    first_path: List[int] = []
    terminals: Set[int] = set()

    def walk(number: int, trail: List[int], on_trail: Set[int]) -> None:
        nonlocal first_path
        entry = index.get(number)
        successors = sorted(set(entry.obsoleted_by)) if entry else []
        live = [succ for succ in successors if succ not in on_trail]
        if not live:
            terminals.add(number)
            if not first_path:
                first_path = list(trail)
            return
        for succ in live:
            on_trail.add(succ)
            trail.append(succ)
            walk(succ, trail, on_trail)
            trail.pop()
            on_trail.remove(succ)

    walk(n, [n], {n})
    return first_path, sorted(terminals)


def staleness(index: Dict[int, RfcEntry], n: int) -> bool:
    """True when RFC ``n`` is not current (it has been obsoleted).

    Unknown numbers count as stale.  A directly or transitively obsoleted
    RFC is stale; ``obsoleted_by`` is enough to decide because it is the
    edge that replaces the document.
    """
    entry = index.get(n)
    if entry is None:
        return True
    return bool(entry.obsoleted_by)
