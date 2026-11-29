"""
P1355: the joins and the same-pins check of the layout area: the one union-find, the groups a surface's joins connect
and the three codes of the check.

    python3 -m unittest tests.test_layout_connected
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.layout.connected import DisjointSets  # noqa: E402


class TheDisjointSetsTest(unittest.TestCase):
    def test_a_key_joined_through_another_has_the_first_key_s_root(self):
        sets = DisjointSets([("a", "b"), ("c", "a")])
        self.assertEqual((sets.find("b"), sets.find("a"), sets.find("c")), ("c", "c", "c"))

    def test_a_key_no_pair_named_is_its_own_root_and_not_in_the_sets(self):
        sets = DisjointSets([("a", "b")])
        self.assertEqual((sets.find("z"), "z" in sets, "a" in sets), ("z", False, True))

    def test_two_keys_no_pair_joins_stay_apart(self):
        sets = DisjointSets([("a", "b"), ("c", "d")])
        self.assertNotEqual(sets.find("a"), sets.find("c"))
        self.assertEqual(DisjointSets([("a", "a")]).find("a"), "a")

    def test_a_key_is_any_hashable_value_and_never_parsed(self):
        sets = DisjointSets([(("perfboard-2", "12t"), ("perfboard-2", "13t"))])
        self.assertEqual(sets.find(("perfboard-2", "13t")), ("perfboard-2", "12t"))
        self.assertNotIn("('perfboard-2', '12t')", sets)
        self.assertNotIn(("breadboard", "12t"), sets)


if __name__ == "__main__":
    unittest.main()
