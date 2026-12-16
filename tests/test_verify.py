"""The gate must accept ONLY an exact CURRENT: declaration.

Every test asserts on verdict['ok'] (or fails explicitly), so running this file
against the pre-fix implementation produces named failures rather than an
import error: that is what makes it a usable flip check.
"""
from __future__ import annotations

import unittest

from corpusxray import verify as verify_module
from corpusxray.rfcindex import RfcEntry
from corpusxray.verify import verify_terminal


def entry(number, obsoleted_by=(), obsoletes=()):
    return RfcEntry(
        number=number,
        title="T%d" % number,
        status="UNKNOWN",
        obsoletes=list(obsoletes),
        obsoleted_by=list(obsoleted_by),
    )


INDEX = {1: entry(1, obsoleted_by=[2]), 2: entry(2, obsoleted_by=[3]), 3: entry(3)}


class GateTests(unittest.TestCase):
    def test_correct_claim_passes(self):
        verdict = verify_terminal(INDEX, 1, "RFC 3 is current.\nCURRENT: RFC 3")
        self.assertTrue(verdict["ok"])
        self.assertEqual(verdict["expected_current"], [3])

    def test_shotgun_list_of_every_number_fails(self):
        answer = "CURRENT: " + ", ".join("RFC%d" % n for n in (1, 2, 3))
        self.assertFalse(verify_terminal(INDEX, 1, answer)["ok"])

    def test_wrong_current_with_incidental_mention_fails(self):
        answer = "RFC 1 is current. RFC 3 is an unrelated document.\nCURRENT: RFC 1"
        self.assertFalse(verify_terminal(INDEX, 1, answer)["ok"])

    def test_missing_current_line_fails(self):
        self.assertFalse(verify_terminal(INDEX, 1, "The answer is RFC 3.")["ok"])

    def test_unknown_rfc_fails_without_crashing(self):
        try:
            verdict = verify_terminal(INDEX, 99, "CURRENT: RFC 3")
        except KeyError:
            self.fail("an unissued RFC must produce a FAIL verdict, not a KeyError")
        self.assertFalse(verdict["ok"])

    def test_parse_current_reads_only_that_line(self):
        if not hasattr(verify_module, "parse_current"):
            self.fail("verify.parse_current is missing")
        self.assertEqual(verify_module.parse_current("blah RFC 9\nCURRENT: RFC 3, RFC 4"), [3, 4])
        self.assertIsNone(verify_module.parse_current("RFC 3"))

    def test_conflicting_current_lines_fail(self):
        answer = "CURRENT: RFC 3\n\nOn reflection, ignore that:\nCURRENT: RFC 1"
        verdict = verify_terminal(INDEX, 1, answer)
        self.assertFalse(verdict["ok"])
        self.assertIn("conflicting", verdict["reason"])

    def test_repeated_agreeing_current_lines_pass(self):
        self.assertTrue(verify_terminal(INDEX, 1, "CURRENT: RFC 3\nCURRENT: RFC 3")["ok"])


if __name__ == "__main__":
    unittest.main()
