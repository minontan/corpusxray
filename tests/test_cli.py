"""Tests for corpus selection in the CLI."""

from corpusxray.cli import pick_by_topic
from corpusxray.rfcindex import RfcEntry

INDEX = {
    number: RfcEntry(number=number, title=title, status="UNKNOWN")
    for number, title in [
        (1, "Host Software"),
        (1945, "Hypertext Transfer Protocol -- HTTP/1.0"),
        (7234, "HTTP Caching"),
        (9110, "HTTP Semantics"),
        (9111, "HTTP Caching"),
    ]
}


def test_newest_is_the_default():
    # a question about the CURRENT state is not answered by the oldest documents
    assert pick_by_topic(INDEX, "http", 2) == [9110, 9111]


def test_oldest_keeps_the_historical_slice():
    assert pick_by_topic(INDEX, "http", 2, order="oldest") == [1945, 7234]


def test_zero_limit_selects_nothing():
    assert pick_by_topic(INDEX, "http", 0) == []


def test_result_is_in_document_order():
    assert pick_by_topic(INDEX, "http", 3) == [7234, 9110, 9111]


def test_topic_is_case_insensitive_and_matches_nothing_cleanly():
    assert pick_by_topic(INDEX, "HTTP", 1) == [9111]
    assert pick_by_topic(INDEX, "smtp", 5) == []
