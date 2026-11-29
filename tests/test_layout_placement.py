"""
P1237 L2 (design row 8): the one place check, `why_not_here`, and `legal_places`, which yields the places it passes
(`spark.layout.placement`), on a small hand-made surface with no breadboard: five columns of three holes, each column a
group, and a rail under them whose holes take no pin.

    python3 -m unittest tests.test_layout_placement
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.core.codes import Code  # noqa: E402
from spark.layout.layout_codes import CODES, PLACE_CODES  # noqa: E402
from spark.layout.footprint import Footprint  # noqa: E402
from spark.layout.placement import (NotHereResult, Place, PlaceCheck, PlaceHoles, legal_places,  # noqa: E402
                                    why_not_here)
from spark.layout.surface import Hole, HoleLedger, Surface  # noqa: E402

#: Two pins two columns apart with the hole between them under the body; turned 90 the pins share a column; turned 270
#: the pins are one column apart and the body covers the hole under the first.
FOOTPRINT = Footprint({
    0: {"1": ({"1": (0, 0), "2": (2, 0)}, {(1, 0)}), "2": ({"1": (-2, 0), "2": (0, 0)}, {(-1, 0)})},
    90: {"1": ({"1": (0, 0), "2": (0, 2)}, {(0, 1)})},
    270: {"1": ({"1": (0, 0), "2": (1, 0)}, {(0, 1)})},
})


def hand_surface():
    """Columns 1 to 5 of holes a to c, each column a group, and the rail's holes under them, which take no pin."""
    holes = [Hole("%d.%s" % (column, letter), column * 9.6, row * 9.6, str(column), column, (column - 1, row))
             for column in range(1, 6) for row, letter in enumerate("abc")]
    rail = [Hole("rail.%d" % column, column * 9.6, 3 * 9.6, "rail", 0, (column - 1, 3)) for column in range(1, 6)]
    return Surface(holes + rail, pin_holes=holes)


class Refuses:
    """A rule of a kind that refuses every place with its code."""

    def __init__(self, code):
        self.code = code

    def why_not(self, footprint, holes, ledger):
        return NotHereResult(self.code, {})


class Passes:
    def why_not(self, footprint, holes, ledger):
        return None


class WhyNotHereTest(unittest.TestCase):
    def setUp(self):
        self.surface = hand_surface()
        self.ledger = HoleLedger(self.surface)
        self.holes = {hole.name: hole for hole in self.surface.holes}

    def why(self, pin, hole, turn=0, check=PlaceCheck((), None)):
        return why_not_here(FOOTPRINT, Place(pin, self.holes[hole], turn), self.ledger, check)

    def test_a_place_where_every_rule_holds_has_no_reason(self):
        self.assertIsNone(self.why("1", "1.a", check=PlaceCheck((Passes(),), None)))

    def test_a_pin_past_the_board_lies_on_no_hole(self):
        self.assertEqual(self.why("1", "4.a"), NotHereResult("pin_off_hole", {"pin": "2"}))

    def test_a_hole_that_takes_no_pin_is_no_hole_for_a_pin(self):
        self.assertEqual(self.why("1", "rail.1"), NotHereResult("pin_off_hole", {"pin": "1"}))

    def test_the_pin_that_joins_a_group_lies_in_it(self):
        self.assertEqual(self.why("1", "2.a", check=PlaceCheck((), "1")),
                         NotHereResult("pin_off_group", {"pin": "1", "group": "1"}))

    def test_a_pin_s_hole_that_is_taken_is_named_with_what_holds_it(self):
        self.ledger.claim(self.holes["3.a"], "LED A")
        self.assertEqual(self.why("1", "1.a"), NotHereResult("hole_taken", {"hole": "3.a", "by": "LED A"}))

    def test_a_body_over_a_taken_hole_is_refused(self):
        self.ledger.claim(self.holes["2.a"], "a jumper")
        self.assertEqual(self.why("1", "1.a"), NotHereResult("hole_taken", {"hole": "2.a", "by": "a jumper"}))

    def test_a_covered_hole_may_be_one_that_takes_no_pin(self):
        self.ledger.claim(self.holes["rail.1"], "a jumper")
        self.assertEqual(self.why("1", "1.c", 270),
                         NotHereResult("hole_taken", {"hole": "rail.1", "by": "a jumper"}))

    def test_two_pins_in_one_group_share_it(self):
        self.assertEqual(self.why("1", "1.a", 90), NotHereResult("group_shared", {"pin": "2", "group": "1"}))

    def test_a_pin_s_group_that_holds_another_part_is_shared(self):
        self.ledger.claim(self.holes["3.c"], "LED A")
        self.assertEqual(self.why("1", "1.a"), NotHereResult("group_shared", {"pin": "2", "group": "3"}))

    def test_the_pin_that_joins_a_group_shares_it_and_no_other_pin_does(self):
        self.ledger.claim(self.holes["1.c"], "LED A")
        self.assertIsNone(self.why("1", "1.a", check=PlaceCheck((), "1")))
        self.ledger.claim(self.holes["3.c"], "LED B")
        self.assertEqual(self.why("1", "1.a", check=PlaceCheck((), "1")),
                         NotHereResult("group_shared", {"pin": "2", "group": "3"}))

    def test_the_place_s_own_pin_joins_the_group_and_not_the_first_pin(self):
        self.ledger.claim(self.holes["3.c"], "LED A")
        self.assertIsNone(self.why("2", "3.a", check=PlaceCheck((), "3")))

    def test_of_two_reasons_the_first_in_the_codes_order_is_given(self):
        self.ledger.claim(self.holes["3.a"], "LED A")  # the hole is taken, and so its group holds another part
        self.assertEqual(self.why("1", "1.a").code, "hole_taken")
        check = PlaceCheck((Passes(), Refuses("first"), Refuses("second")), None)
        self.assertEqual(self.why("1", "2.b", check=check), NotHereResult("first", {}))

    def test_the_kind_s_rules_come_after_the_library_s(self):
        self.assertEqual(self.why("1", "4.a", check=PlaceCheck((Refuses("first"),), None)).code,
                         "pin_off_hole")


class ThePlaceCodesTest(unittest.TestCase):
    def test_the_four_codes_are_codes_with_a_meaning_and_a_fix_in_the_layout_s_table(self):
        self.assertEqual(list(PLACE_CODES), ["pin_off_hole", "pin_off_group", "hole_taken", "group_shared"])
        for code in PLACE_CODES:
            with self.subTest(code=code):
                self.assertIsInstance(code, Code)
                self.assertTrue(code.meaning and code.fix)
                self.assertEqual(CODES[code], code.meaning)


class EveryFixIsFilledFromItsFactsTest(unittest.TestCase):
    """The review of #2027: each refusal's fix is a named template, so `code.fix % result.facts` fills it whole."""

    setUp, why = WhyNotHereTest.setUp, WhyNotHereTest.why

    def test_the_fix_of_each_library_refusal_is_filled_from_its_facts(self):
        refusals = [self.why("1", "4.a"), self.why("1", "2.a", check=PlaceCheck((), "1")),
                    self.why("1", "1.a", 90)]
        self.ledger.claim(self.holes["3.a"], "LED A")
        refusals.append(self.why("1", "1.a"))
        self.assertEqual([found.code for found in refusals], ["pin_off_hole", "pin_off_group", "group_shared", "hole_taken"])
        for found in refusals:
            with self.subTest(code=found.code):
                self.assertEqual([mark for mark in "%{" if mark in found.code.fix % found.facts], [])


class LegalPlacesTest(unittest.TestCase):
    def test_it_yields_each_place_that_passes_with_its_holes_in_the_order_given(self):
        surface = hand_surface()
        holes = {hole.name: hole for hole in surface.holes}
        places = [Place("1", holes[name], turn) for name, turn in (("4.a", 0), ("1.c", 270), ("2.b", 0))]
        found = list(legal_places(FOOTPRINT, places, HoleLedger(surface), PlaceCheck((), None)))
        self.assertEqual(found, [PlaceHoles(places[1], {"1": holes["1.c"], "2": holes["2.c"]}, (holes["rail.1"],)),
                                 PlaceHoles(places[2], {"1": holes["2.b"], "2": holes["4.b"]}, (holes["3.b"],))])

    def test_it_is_lazy_so_first_fit_stops_at_the_first(self):
        surface = hand_surface()
        places = iter([Place("1", surface.holes[0], 0), "never read"])
        found = legal_places(FOOTPRINT, places, HoleLedger(surface), PlaceCheck((), None))
        self.assertEqual(next(found).place, Place("1", surface.holes[0], 0))


if __name__ == "__main__":
    unittest.main()
