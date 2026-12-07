"""
P1237 L3 (D6): the breadboard's Decorator of a part placement that keeps the layout record's part edits,
`layout_edits.EditKeepingPartPlacement` with `kept_edits.BreadboardPartEditRules`: it claims each edit first through the one place check, with spark's bound at
column 0, and hands every other part on. On button-light's geometry (the FireBeetle 2 ESP32-S3 fixture).

    python3 -m unittest tests.test_breadboard_kept_edits
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_temp  # noqa: E402,F401

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.breadboard import drawing  # noqa: E402
from spark.breadboard import planned_layout  # noqa: E402
from spark.breadboard import kept_moves  # noqa: E402
from spark.breadboard.breadboard_json_scene import BreadboardJsonScene  # noqa: E402
from spark.breadboard.kept_edits import BreadboardJoinEditRules, BreadboardPartEditRules, edit_findings, name_edits_not_kept  # noqa: E402
from spark.layout.layout_edits import EditKeepingJoinRouter, EditKeepingPartPlacement, JoinEdit, PartEdit  # noqa: E402

BUTTON_LIGHT = ROOT / "tests" / "data" / "breadboard" / "button-light"


def holes_of(layout, part):
    found = next(one for one in layout.parts if one.id == part)
    return {pin: hole.name for pin, hole in found.holes.items()}


class TheDecoratorTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.read = planned_layout.read_build(BUTTON_LIGHT / "requirements.json")
        cls.geometry, cls.catalog = planned_layout.load_drawing_inputs(cls.read)

    def plan(self, *edits):
        placement = EditKeepingPartPlacement(drawing.FirstFitPartPlacement(self.geometry), edits,
                                             BreadboardPartEditRules(self.geometry, self.catalog))
        layout = drawing.BreadboardPlanner(self.geometry, self.catalog, placement).plan(self.read.steps)
        return layout, placement

    def test_an_edit_holds_its_part_s_pins_in_the_record_s_holes(self):
        layout, placement = self.plan(PartEdit("TactileButton", "1.l", "50t.e", 90))
        self.assertEqual(holes_of(layout, "TactileButton"), {"1.l": "50t.e", "2.l": "48t.e", "1.r": "50b.f", "2.r": "48b.f"})
        self.assertEqual(placement.refused, {})

    def test_an_edit_names_a_pin_as_the_record_does_and_the_old_wokwi_name_still_reads(self):
        """P1482: the LED's cathode is K, Wokwi's pin C; an older layout record that says C is still kept."""
        by_record = self.plan(PartEdit("LedRed5mm", "K", "50t.e", 0))
        by_wokwi = self.plan(PartEdit("LedRed5mm", "C", "50t.e", 0))
        self.assertEqual(holes_of(by_record[0], "LedRed5mm")["C"], "50t.e")
        self.assertEqual((by_record[1].refused, by_wokwi[1].refused), ({}, {}))
        self.assertEqual(holes_of(by_wokwi[0], "LedRed5mm"), holes_of(by_record[0], "LedRed5mm"))

    def test_a_pin_the_part_lacks_lists_the_record_s_names(self):
        _, placement = self.plan(PartEdit("LedRed5mm", "Q", "50t.e", 0))
        self.assertEqual((placement.refused["LedRed5mm"].code, placement.refused["LedRed5mm"].facts["pins"]), ("pin_unknown", "A, K"))

    def test_with_no_edit_the_plan_is_first_fit_s(self):
        layout, _ = self.plan()
        fresh = planned_layout.plan_layout(self.read)
        self.assertEqual(layout.parts, fresh.parts)
        self.assertEqual(layout.jumpers, fresh.jumpers)

    def test_a_resistor_edit_is_refused_and_first_fit_places_it(self):
        layout, placement = self.plan(PartEdit("R1", "1", "50t.e", 0))
        self.assertEqual(placement.refused["R1"].code, "resistor_not_editable")
        self.assertEqual(placement.refused["R1"].facts, {"part": "R1"})
        self.assertEqual(holes_of(layout, "R1"), holes_of(planned_layout.plan_layout(self.read), "R1"))

    def test_an_edit_left_of_spark_s_own_bound_is_kept(self):
        fresh = holes_of(planned_layout.plan_layout(self.read), "TactileButton")
        self.assertEqual(fresh["2.l"], "30t.e")
        layout, placement = self.plan(PartEdit("TactileButton", "1.l", "27t.e", 90))
        self.assertEqual((holes_of(layout, "TactileButton")["2.l"], placement.refused), ("25t.e", {}))

    def test_an_edit_the_check_refuses_is_named_and_first_fit_places_the_part(self):
        # the edits are claimed first, before the board, so an edit loses a hole only to an earlier edit
        layout, placement = self.plan(PartEdit("TactileButton", "1.l", "50t.e", 90), PartEdit("LedRed5mm", "A", "50t.e", 0))
        self.assertEqual(placement.refused["LedRed5mm"].code, "hole_taken")
        self.assertEqual(placement.refused["LedRed5mm"].facts, {"hole": "50t.e", "by": "TactileButton A"})
        self.assertNotIn("50t.e", holes_of(layout, "LedRed5mm").values())


class TheEditsNotKeptTest(unittest.TestCase):
    """Each edit a plan did not keep is named in the layout record: a refused one by its reason's Code and filled fix,
    and with a plan that had no room, each other one no-room (kept moves' code)."""

    def test_a_refused_edit_and_a_plan_with_no_room_name_each_edit_in_the_record(self):
        read = planned_layout.read_build(BUTTON_LIGHT / "requirements.json")
        geometry, catalog = planned_layout.load_drawing_inputs(read)
        edits = (PartEdit("TactileButton", "1.l", "50t.e", 90), PartEdit("R1", "1", "50t.e", 0))
        placement = EditKeepingPartPlacement(drawing.FirstFitPartPlacement(geometry), edits, BreadboardPartEditRules(geometry, catalog))
        drawing.BreadboardPlanner(geometry, catalog, placement).plan(read.steps)
        self.assertEqual(name_edits_not_kept(edit_findings(edits, placement.refused)), [kept_moves.NotKeptResult(
            "R1", "resistor_not_editable", "your layout edit is not kept, so spark placed it: move the part R1 joins: "
            "spark puts the resistor's leg in that row", ".spark/layout-edits.json")])
        self.assertEqual([(one.subject, one.code, one.file) for one in
                          name_edits_not_kept(edit_findings(edits, placement.refused, "no-room"))],
                         [("TactileButton", "no-room", ".spark/layout-edits.json"),
                          ("R1", "resistor_not_editable", ".spark/layout-edits.json")])


STEP_6, STEP_9 = ("board D3", "TactileButton A"), ("TactileButton B", "GND rail")
STEP_6_SUBJECT = " to ".join(STEP_6)


def jumper_holes(layout, ends):
    found = next(one for one in layout.jumpers if set(one.ends) == set(ends))
    return [found.one.name, found.other.name]


class TheJoinRulesTest(unittest.TestCase):
    """P1237 L4: the breadboard's `JoinEditRules` on button-light: step 6 runs 20b.j to 32t.a, the body covers 20b.f to 20b.h and the
    board's pin takes 20b.i; step 9 runs 30t.a to bn.25."""

    @classmethod
    def setUpClass(cls):
        cls.read = planned_layout.read_build(BUTTON_LIGHT / "requirements.json")
        cls.geometry, cls.catalog = planned_layout.load_drawing_inputs(cls.read)
        cls.fresh = planned_layout.plan_layout(cls.read)

    def plan(self, *edits):
        router = EditKeepingJoinRouter(drawing.StepJumperJoinRouter(), edits, BreadboardJoinEditRules())
        layout = drawing.BreadboardPlanner(self.geometry, self.catalog, None, router).plan(self.read.steps)
        return layout, router

    def test_the_fresh_plan_is_what_the_fixture_holds(self):
        self.assertEqual((jumper_holes(self.fresh, STEP_6), jumper_holes(self.fresh, STEP_9)), (["20b.j", "32t.a"], ["30t.a", "bn.25"]))

    def test_an_edit_holds_a_jumper_in_the_two_holes_with_the_same_ends_step_and_no_route(self):
        layout, router = self.plan(JoinEdit(STEP_6, ("20b.j", "32t.c")))
        self.assertEqual((jumper_holes(layout, STEP_6), router.refused), (["20b.j", "32t.c"], {}))
        kept = next(one for one in layout.jumpers if one.ends == STEP_6)
        planned = next(one for one in self.fresh.jumpers if one.ends == STEP_6)
        self.assertEqual((kept.step, kept.role, kept.pill_words, kept.route), (planned.step, planned.role, planned.pill_words, ()))
        self.assertEqual([one.step for one in layout.jumpers], [one.step for one in self.fresh.jumpers])

    def test_the_holes_in_either_order_go_to_the_end_of_their_group(self):
        layout, _ = self.plan(JoinEdit(STEP_6, ("32t.c", "20b.j")))
        self.assertEqual(jumper_holes(layout, STEP_6), ["20b.j", "32t.c"])

    def test_one_hole_or_three_or_the_same_hole_twice_is_jumper_holes(self):
        for holes in (("20b.j",), ("20b.j", "32t.c", "32t.b"), ("20b.j", "20b.j")):
            with self.subTest(holes=holes):
                _, router = self.plan(JoinEdit(STEP_6, holes))
                refused = router.refused[STEP_6_SUBJECT]
                self.assertEqual((refused.code, refused.facts), ("jumper_holes", {"groups": "20b and 32t"}))

    def test_a_hole_named_twice_among_three_is_jumper_holes(self):
        _, router = self.plan(JoinEdit(STEP_6, ("20b.j", "32t.c", "20b.j")))
        self.assertEqual(router.refused[STEP_6_SUBJECT].code, "jumper_holes")

    def test_a_hole_in_a_group_the_join_does_not_join_is_join_off_group_and_its_fix_names_free_holes_that_stand(self):
        layout, router = self.plan(JoinEdit(STEP_6, ("20b.j", "31t.c")))
        refused = router.refused[STEP_6_SUBJECT]
        self.assertEqual((refused.code, refused.facts["groups"]), ("join_off_group", "20b and 32t"))
        self.assertIn("20b and 32t", refused.code.fix % refused.facts)
        free = refused.facts["free"].split(" and ")
        self.assertEqual([name[:3] for name in free], ["20b", "32t"])
        self.assertEqual(jumper_holes(layout, STEP_6), ["20b.j", "32t.a"])  # not held: the plan's own
        after, again = self.plan(JoinEdit(STEP_6, tuple(free)))
        self.assertEqual((jumper_holes(after, STEP_6), again.refused), (free, {}))

    def test_join_off_group_names_the_row_the_new_end_stays_in_and_the_free_holes_of_it_for_the_page(self):
        # P1746: the drag sends the new hole first, so the second hole is the end that stays, and the new one belongs in the other group
        _, router = self.plan(JoinEdit(STEP_6, ("33t.c", "20b.j")))
        facts = router.refused[STEP_6_SUBJECT].facts
        self.assertEqual((facts["row"], facts["where"]), (32, "one of holes a to d"))

    def test_the_page_words_say_a_run_of_holes_as_a_range_and_holes_with_gaps_one_by_one(self):  # the P1746 review
        where = BreadboardJoinEditRules.where
        self.assertEqual([where(["a"]), where(["a", "b", "c", "d"]), where(["a", "e"]), where(["a", "c", "e"]), where(["a", "b"])],
                         ["hole a", "one of holes a to d", "one of holes a and e", "one of holes a, c and e", "one of holes a and b"])

    def test_join_off_group_has_no_page_facts_when_the_second_hole_is_in_neither_group_or_the_group_is_a_rail(self):
        for holes in (("20b.j", "31t.c"), ("33t.c", "9b.j"), ("20b.j", "30t.c")):  # the last: the new end belongs in the rail bn
            with self.subTest(holes=holes):
                _, router = self.plan(JoinEdit(STEP_9, holes))
                refused = router.refused[" to ".join(STEP_9)]
                self.assertEqual((refused.code, "row" in refused.facts), ("join_off_group", False))

    def test_the_page_words_name_the_one_hole_that_is_left_a_row_never_has_none_because_the_end_s_own_hole_is_free_for_it(self):
        join = next(one for one in self.fresh.jumpers if one.ends == STEP_6)  # 20b.j to 32t.a
        surface, rules = self.geometry.surface, BreadboardJoinEditRules()
        by_name = {hole.name: hole for hole in surface.holes}
        found = [by_name["33t.c"], by_name["20b.j"]]
        ledger = drawing.BreadboardHoleLedger(surface, {hole.name: "x" for hole in surface.holes if hole.group == "32t"})
        self.assertEqual(rules._page_facts(["20b", "32t"], found, join, ledger), {"row": 32, "where": "hole a"})

    def test_the_scene_lists_each_join_s_allowed_holes_and_none_a_pin_a_body_or_another_jumper_takes(self):
        # P1746: asked of the layout, not of `taken_by`, so the same without --holes all (14t.b to 14t.e lie under the board)
        for all_holes in (False, True):
            joins = BreadboardJsonScene().render(self.fresh, self.read.steps, all_holes)["joins"]
            by_step = {join["step"]: join for join in joins}
            self.assertEqual(by_step[5]["holes"], ["14t.a", "45b.f"])
            self.assertEqual(by_step[5]["allowed_holes"][0], ["14t.a"])
            self.assertEqual(by_step[6]["allowed_holes"][1], ["32t.a", "32t.b", "32t.c", "32t.d"])
            taken = {hole["name"] for hole in BreadboardJsonScene().render(self.fresh, self.read.steps, True)["holes"]
                     if hole["taken_by"] and "part" in hole["taken_by"]}  # a pin or under a body
            for join in joins:
                for end, hole in zip(join["allowed_holes"], join["holes"]):
                    others = {name for one in joins if one is not join for name in one["holes"]}
                    self.assertEqual((hole in end, set(end) & taken, set(end) & others), (True, set(), set()))

    def test_a_hole_under_the_body_or_a_pin_is_hole_taken_and_names_who_holds_it(self):
        _, router = self.plan(JoinEdit(STEP_6, ("20b.h", "32t.c")))
        refused = router.refused[STEP_6_SUBJECT]
        self.assertEqual((refused.code, refused.facts), ("hole_taken", {"hole": "20b.h", "by": "board, which covers it"}))
        _, router = self.plan(JoinEdit(STEP_6, ("20b.i", "32t.c")))
        self.assertEqual(router.refused[STEP_6_SUBJECT].facts["by"], "board D3")

    def test_a_jumper_that_ends_in_a_held_hole_goes_to_the_nearest_free_hole_of_its_row(self):
        layout, router = self.plan(JoinEdit(("board GND", "GND rail"), ("9b.j", "bn.25")))
        self.assertEqual((jumper_holes(layout, ("board GND", "GND rail")), router.refused), (["9b.j", "bn.25"], {}))
        moved = jumper_holes(layout, STEP_9)
        self.assertEqual((moved[0], moved[1] in ("bn.24", "bn.26")), ("30t.a", True))
        names = [name for one in layout.jumpers for name in (one.one.name, one.other.name)]
        self.assertEqual(len(names), len(set(names)))

    def test_the_router_s_ledger_walls_in_the_holes_the_planner_s_does(self):
        # C-4: a free hole a router picks passes over a hole that two bodies wall in, as the planner's own pick does
        seen = []

        class Recording(drawing.StepJumperJoinRouter):
            def route(self, wanted, ledger):
                seen.append(ledger)
                return wanted
        drawing.BreadboardPlanner(self.geometry, self.catalog, None, Recording()).plan(self.read.steps)
        self.assertTrue(all(seen[0].walled(hole) for hole in self.geometry.surface.holes if hole.name in ("2t.c", "2b.f")))
        self.assertFalse(seen[0].walled(next(hole for hole in self.geometry.surface.holes if hole.name == "32t.c")))

    def test_a_full_row_raises_row_full_and_never_a_hole_in_two_joins(self):
        router = EditKeepingJoinRouter(drawing.StepJumperJoinRouter(), (JoinEdit(("board GND", "GND rail"), ("9b.j", "bn.25")),),
                                       BreadboardJoinEditRules())
        ledger = drawing.BreadboardHoleLedger(self.geometry.surface)
        for hole in self.geometry.surface.holes:
            if hole.group == "bn" and hole.name != "bn.25":
                ledger.claim(hole, "a wire")
        with self.assertRaises(drawing.NotDrawnError) as said:
            router.route([one for one in self.fresh.jumpers if one.step in (7, 9)], ledger)
        self.assertEqual(said.exception.code, "row_full")


if __name__ == "__main__":
    unittest.main()
