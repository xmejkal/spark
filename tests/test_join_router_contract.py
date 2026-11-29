"""
P1379: a breadboard Jumper has a Join's three names, and every join router keeps the contract of `JoinRouter`.

    python3 -m unittest tests.test_join_router_contract
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from spark.breadboard import drawing  # noqa: E402
from spark.layout.connected import ConnectedGroups  # noqa: E402

HOLES = {hole.name: hole for hole in drawing.BreadboardSurface.load_full().holes}


class TheJumperTest(unittest.TestCase):
    def test_a_jumper_has_a_join_s_kind_holes_and_ends(self):
        one, other = HOLES["10t.a"], HOLES["20t.a"]
        jumper = drawing.Jumper(one, other, 3)
        self.assertEqual((jumper.kind, jumper.holes, jumper.ends), ("jumper", (one, other), ()))

    def test_the_check_reads_a_jumper_through_a_join_s_names(self):
        one, other = HOLES["10t.a"], HOLES["20t.a"]
        groups = ConnectedGroups([drawing.Jumper(one, other, 3)])
        self.assertEqual(groups.differences([[("one", one.group), ("other", other.group)]], []), [])
        self.assertEqual([found.code for found in groups.differences([[("one", one.group)], [("other", other.group)]], [])],
                         ["joined_to_other"])
