# No private name, path or address in a tracked file: crewkit's list from outside the repository.
import unittest
from pathlib import Path

from crewkit.machine import denylist

ROOT = Path(__file__).resolve().parents[1]


class PrivateTerms(unittest.TestCase):
    def test_clean(self):
        denylist.assert_clean(self, ROOT)
