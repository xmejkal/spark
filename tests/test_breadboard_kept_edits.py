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
from spark.breadboard.kept_edits import BreadboardPartEditRules, edit_findings, name_edits_not_kept  # noqa: E402
from spark.layout.layout_edits import EditKeepingPartPlacement, PartEdit  # noqa: E402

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
        self.assertEqual(placement.refused["LedRed5mm"].facts, {"hole": "50t.e", "by": "TactileButton 1.l"})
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


if __name__ == "__main__":
    unittest.main()
