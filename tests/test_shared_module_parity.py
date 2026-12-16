"""client.py and corpus.py are shared verbatim with the twin repository.

Both repositories carry byte-identical copies of these two modules, so a fix
applied to one side only must fail here until the twin is updated as well. The
recorded digests are the agreed pair: changing them is a deliberate two-repo
change, never a one-sided edit.
"""
import hashlib
import os
import unittest

PACKAGE = "corpusxray"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SHARED_DIGESTS = {
    "client.py": "20030e28e2cb2c5a930c182c88faba7fbb84b47fcf2f6630d4a308551f56bea1",
    "corpus.py": "e29d6ec3236612729b1d88e84900704ec11e22722f8c25d14b150ae132df358b",
}


def digest(path):
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


class SharedModuleParityTests(unittest.TestCase):
    def test_shared_modules_match_the_recorded_digests(self):
        for name, expected in SHARED_DIGESTS.items():
            path = os.path.join(ROOT, PACKAGE, name)
            self.assertEqual(
                digest(path), expected,
                "%s changed: update the copy in BOTH repos and this pin together" % name)


if __name__ == "__main__":
    unittest.main()
