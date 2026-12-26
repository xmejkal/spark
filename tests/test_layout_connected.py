"""
P1355: the joins and the same-pins check of the layout area: the one union-find, the groups a surface's joins connect
and the three codes of the check.

    python3 -m unittest tests.test_layout_connected
"""

import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from platform_base.core.codes import Code  # noqa: E402
from platform_base.core.disjoint_sets import DisjointSets  # noqa: E402
from spark.layout.connected import ConnectedGroups, DifferenceResult  # noqa: E402
from spark.layout.joins import KINDS, Join  # noqa: E402
from spark.layout.layout_codes import (ADD_CODES, CHANGED_CODES, CODES, EDIT_CODES, HISTORY_CODES, JOIN_EDIT_CODES, JOINED_TO_OTHER, JOINED_TO_UNUSED, NOT_JOINED,  # noqa: E402
                                        PLACE_CODES, SAME_PINS_CODES, SURFACE_RECORD_CODES, UNKNOWN_SURFACE, join_subject, turn_words)
from spark.breadboard.breadboard_codes import RESISTOR_NOT_EDITABLE  # noqa: E402
from spark.layout.surface import Hole  # noqa: E402


def hole(group):
    return Hole(group + ".a", 0, 0, group, 0)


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

    def test_the_one_union_find_in_scripts_is_here(self):
        found = sorted(path.relative_to(ROOT).as_posix() for path in (ROOT / "scripts").rglob("*.py")
                       if re.search(r"parent\[", path.read_text()))
        self.assertEqual(found, ["scripts/platform_base/core/disjoint_sets.py"])


class TheConnectedGroupsTest(unittest.TestCase):
    def test_a_jumper_joins_its_two_groups(self):
        groups = ConnectedGroups([Join("jumper", (hole("1t"), hole("5t")))])
        self.assertEqual(groups.differences([[("A", "1t"), ("B", "5t")]], []), [])

    def test_an_end_no_join_reaches_is_not_joined(self):
        self.assertEqual(ConnectedGroups([]).differences([[("A", "1t"), ("B", "5t")]], []),
                         [DifferenceResult("not_joined", "B", "A")])

    def test_a_part_s_contact_joins_its_groups(self):
        groups = ConnectedGroups([], [[hole("14t"), hole("14b")]])
        self.assertEqual(groups.differences([[("button A", "14t"), ("LED A", "14b")]], []), [])

    def test_a_short_between_two_points_is_named_once(self):
        groups = ConnectedGroups([Join("jumper", (hole("1t"), hole("2t")))])
        self.assertEqual(groups.differences([[("A", "1t")], [("B", "2t"), ("C", "2t")]], []),
                         [DifferenceResult("joined_to_other", "B", "A")])

    def test_a_bare_wire_over_another_point_s_pad_is_a_short(self):
        # read by its two ends only, the wire joins A to B and misses C's pad under it
        wire = Join("bare-wire", (hole("p1"), hole("p2"), hole("p3")))
        self.assertEqual(ConnectedGroups([wire]).differences([[("A", "p1"), ("B", "p3")], [("C", "p2")]], []),
                         [DifferenceResult("joined_to_other", "C", "A")])

    def test_a_point_joined_to_a_pin_no_point_names_is_a_short(self):
        groups = ConnectedGroups([Join("jumper", (hole("17b"), hole("3t")))])
        self.assertEqual(groups.differences([[("board GND", "17b")]], [("board 5V", "3t")]),
                         [DifferenceResult("joined_to_unused", "board GND", "board 5V")])

    def test_a_point_with_no_ends_says_nothing(self):
        self.assertEqual(ConnectedGroups([]).differences([[]], [("board 5V", "3t")]), [])


class TheJoinTest(unittest.TestCase):
    def test_a_join_names_no_ends_unless_it_is_given_them(self):
        self.assertEqual(Join("jumper", (hole("1t"), hole("5t"))).ends, ())
        self.assertEqual(KINDS, ("jumper", "bare-wire", "bridge"))


class TheThreeCodesTest(unittest.TestCase):
    def test_the_check_s_codes_are_codes_in_snake_case(self):
        self.assertEqual(sorted(SAME_PINS_CODES), ["joined_to_other", "joined_to_unused", "not_joined"])
        # P1237 L2: the table grows by the place check's four codes; L3 (a contract change: the layout record and
        # edit-layout) by the seven codes of an edit and of the record; L4 by the three codes of a join edit; P1485 by the two of the history; P1892 by the one of a surface record
        self.assertEqual(sorted(CODES), sorted(SAME_PINS_CODES + (UNKNOWN_SURFACE,) + PLACE_CODES + EDIT_CODES + JOIN_EDIT_CODES + ADD_CODES + HISTORY_CODES + CHANGED_CODES + SURFACE_RECORD_CODES))
        self.assertEqual([type(code) for code in (NOT_JOINED, JOINED_TO_OTHER, JOINED_TO_UNUSED)], [Code, Code, Code])
        self.assertEqual(NOT_JOINED.fix, "wire from the sheet's steps, not from the drawing")


class TheEditWordsTest(unittest.TestCase):
    """P1237 L3: the words of an edit: the turn as the text view and the tell say it, and the seven new codes."""

    def test_a_turn_is_said_in_words(self):
        self.assertEqual(turn_words(0), "not turned")
        self.assertEqual(turn_words(90), "turned 90")
        self.assertEqual(turn_words(270), "turned 270")

    def test_the_seven_codes_are_codes_with_a_fix(self):
        self.assertEqual(sorted(EDIT_CODES), ["hole_unknown", "layout_record_key_unknown", "layout_record_newer",
                                              "layout_record_unreadable", "no_kept_edit", "part_not_in_plan",
                                              "pin_unknown"])
        for code in EDIT_CODES + (RESISTOR_NOT_EDITABLE,):
            with self.subTest(code=code):
                self.assertIsInstance(code, Code)
                self.assertTrue(code.meaning and code.fix)
        self.assertNotIn("delete", " ".join(code.fix for code in EDIT_CODES))
        self.assertIn("move .spark/layout-edits.json aside", EDIT_CODES[4].fix)

    def test_the_join_edit_codes_are_codes_with_a_fix_and_no_command(self):
        """P1237 L4: a join edit's refusals, each a named template that names no command."""
        self.assertEqual(sorted(JOIN_EDIT_CODES), ["join_holes_not_through", "join_not_in_plan", "join_off_group", "no_trail_through", "through_one_pad"])
        for code in JOIN_EDIT_CODES:
            with self.subTest(code=code):
                self.assertIsInstance(code, Code)
                self.assertTrue(code.meaning and code.fix)
                self.assertNotIn("edit-layout", code.fix)
        self.assertEqual(JOIN_EDIT_CODES[0].fix % {"joins": "a, b"}, "pick the ends of one of the plan's joins: a, b")

    def test_a_join_is_named_by_its_ends(self):
        self.assertEqual(join_subject(["board D3", "TactileButton A"]), "board D3 to TactileButton A")
        self.assertEqual(join_subject(["board GND"]), "board GND")


if __name__ == "__main__":
    unittest.main()
