"""Tests for the rfc-index.txt parser."""

import re
from pathlib import Path

import pytest

from corpusxray.rfcindex import RfcEntry, load_index

INDEX = Path(__file__).resolve().parents[1] / "data" / "rfcs" / "rfc-index.txt"

# Mirrors the real file's shape: a header, multi-line entries, wrapped
# metadata, several RFC numbers in one group, a Not Issued entry, a title
# that itself contains parentheses, and 1-digit / 5-digit numbers.
FIXTURE = """\
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
                             RFC INDEX
(Obsoletes xxx) (Obsoleted by xxx) (Updates xxx) (Updated by xxx)
(Status: ssssss) (DOI: ddd)

9915 Dynamic Host Configuration Protocol for IPv6 (DHCPv6). T. Mrugalski,
       B. Volz. January 2026. (Format: HTML, TXT) (Obsoletes RFC8415)
       (Also STD102) (Status: INTERNET STANDARD) (DOI: 10.17487/RFC9915)

1 Host Software. S. Crocker. April 1969. (Format: TXT, HTML) (Status:
  UNKNOWN) (DOI: 10.17487/RFC1)

2 Second RFC with a wrapped
  title. B. Author. February 1969. (Obsoletes RFC1) (Updates RFC1,
  RFC3) (Status: PROPOSED STANDARD) (DOI: 10.17487/RFC2)

3 Third RFC. C. Author. March 1969. (Obsoleted by RFC4,
  RFC5) (Status: INTERNET STANDARD) (DOI: 10.17487/RFC3)

9999 Not Issued.

10000 Big number RFC. D. Author. April 2026. (Status: INFORMATIONAL) \
(DOI: 10.17487/RFC10000)
"""


@pytest.fixture()
def fixture_index(tmp_path):
    path = tmp_path / "rfc-index.txt"
    path.write_text(FIXTURE, encoding="utf-8")
    return load_index(str(path))


def test_counts_and_skips_not_issued(fixture_index):
    # 1, 2, 3, 9915, 10000 -- 9999 is skipped, header is not parsed.
    assert sorted(fixture_index) == [1, 2, 3, 9915, 10000]


def test_entry_fields(fixture_index):
    entry = fixture_index[2]
    assert isinstance(entry, RfcEntry)
    assert entry.number == 2
    assert entry.title == "Second RFC with a wrapped title"
    assert entry.obsoletes == [1]
    assert entry.updates == [1, 3]
    assert entry.obsoleted_by == []
    assert entry.status == "PROPOSED STANDARD"
    assert entry.doi == "10.17487/RFC2"


def test_wrapped_metadata_and_multiple_numbers(fixture_index):
    entry = fixture_index[3]
    assert entry.obsoleted_by == [4, 5]
    assert entry.status == "INTERNET STANDARD"


def test_parentheses_inside_title_are_kept(fixture_index):
    entry = fixture_index[9915]
    assert entry.title == (
        "Dynamic Host Configuration Protocol for IPv6 (DHCPv6)"
    )
    assert entry.obsoletes == [8415]
    assert entry.status == "INTERNET STANDARD"
    assert entry.doi == "10.17487/RFC9915"


def test_single_and_five_digit_numbers(fixture_index):
    assert fixture_index[1].title == "Host Software"
    assert fixture_index[1].status == "UNKNOWN"
    assert fixture_index[10000].title == "Big number RFC"
    assert fixture_index[10000].status == "INFORMATIONAL"


@pytest.mark.skipif(not INDEX.exists(), reason="rfc-index.txt is not available")
def test_smoke_real_index():
    index = load_index(str(INDEX))

    # Independent count straight from the raw text: entry-start lines that
    # are not "Not Issued." entries.
    start = re.compile(r"^\d+ ")
    real = 0
    for line in INDEX.read_text(encoding="utf-8", errors="replace").splitlines():
        if start.match(line) and not line.split(" ", 1)[1].startswith("Not Issued"):
            real += 1

    print("parsed {} RFC entries from {}".format(len(index), INDEX.name))
    assert len(index) == real
    assert len(index) > 9000

    entry = index[9915]
    assert entry.obsoletes == [8415]
    assert entry.status == "INTERNET STANDARD"
    assert entry.doi == "10.17487/RFC9915"
