"""Tests for the obsoletes chain resolver."""

import pytest

from corpusxray.chains import current_chain, staleness
from corpusxray.rfcindex import RfcEntry


def entry(number, obsoleted_by=(), obsoletes=(), updates=(), updated_by=()):
    return RfcEntry(
        number=number,
        title="RFC {}".format(number),
        status="UNKNOWN",
        obsoletes=list(obsoletes),
        obsoleted_by=list(obsoleted_by),
        updates=list(updates),
        updated_by=list(updated_by),
    )


@pytest.fixture()
def index():
    entries = [
        # 10 -> 20 -> 30, a chain of length >= 2.
        entry(10, obsoleted_by=[20]),
        entry(20, obsoleted_by=[30]),
        entry(30),
        # 40 is replaced by both 50 and 60, which are both replaced by 70.
        entry(40, obsoleted_by=[50, 60]),
        entry(50, obsoleted_by=[70]),
        entry(60, obsoleted_by=[70]),
        entry(70),
        # A two-node cycle.
        entry(80, obsoleted_by=[90]),
        entry(90, obsoleted_by=[80]),
        # A self-cycle.
        entry(95, obsoleted_by=[95]),
        # Updates must not affect currentness.
        entry(100, updated_by=[110]),
        entry(110, updates=[100]),
    ]
    return {item.number: item for item in entries}


def test_linear_chain(index):
    path, current = current_chain(index, 10)
    assert path == [10, 20, 30]
    assert current == [30]


def test_current_rfc_has_trivial_chain(index):
    assert current_chain(index, 30) == ([30], [30])


def test_branching_chain_reports_all_terminals(index):
    path, current = current_chain(index, 40)
    assert current == [70]
    assert path == [40, 50, 70]  # successors are followed in sorted order


def test_cycle_is_guarded(index):
    path, current = current_chain(index, 80)
    assert path == [80, 90]
    assert current == [90]


def test_self_cycle_is_guarded(index):
    assert current_chain(index, 95) == ([95], [95])


def test_updates_do_not_make_an_rfc_stale(index):
    path, current = current_chain(index, 100)
    assert path == [100]
    assert current == [100]
    assert staleness(index, 100) is False
    assert staleness(index, 110) is False


def test_staleness(index):
    assert staleness(index, 10) is True
    assert staleness(index, 20) is True
    assert staleness(index, 30) is False
    assert staleness(index, 999) is True  # unknown numbers count as stale


def test_unknown_number_raises_in_chain(index):
    with pytest.raises(KeyError):
        current_chain(index, 999)
