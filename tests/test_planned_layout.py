"""
P1359 S2 PR 1: `planned_layout.load_part_inputs(read)`, the part of `load_drawing_inputs` the perfboard shares: Wokwi's
geometry with every part's px, and the catalog. It chooses no surface, and it adds the board's px from its record only
for a board drawn on the whole breadboard (`full_surface`), as `load_drawing_inputs` always did.
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.breadboard import drawing, planned_layout, wiring_steps  # noqa: E402

DATA = ROOT / "tests" / "data" / "breadboard"


def inputs_of(project):
    read = planned_layout.read_build(DATA / project / "requirements.json")
    return read, planned_layout.load_part_inputs(read)


class ThePartInputsTest(unittest.TestCase):
    def test_a_board_drawn_on_the_whole_breadboard_brings_its_record_px(self):
        read, (geometry, catalog) = inputs_of("button-light")
        board = geometry.part(catalog[wiring_steps.THE_BOARD].type)
        self.assertTrue(board.get("full_surface"))
        self.assertNotIn(catalog[wiring_steps.THE_BOARD].type, drawing.WokwiGeometry.load().data["parts"])

    def test_it_chooses_no_surface_and_load_drawing_inputs_adds_it(self):
        read, (geometry, catalog) = inputs_of("button-light")
        self.assertEqual(geometry.surface.type, drawing.WokwiGeometry.load().surface.type)
        full, _ = planned_layout.load_drawing_inputs(read)
        self.assertEqual(full.surface.type, "spark-breadboard-full")

    def test_a_board_wokwi_measured_keeps_wokwi_s_px_and_its_half_breadboard(self):
        read, (geometry, catalog) = inputs_of("button-light-xiao")
        board_type = catalog[wiring_steps.THE_BOARD].type
        self.assertFalse(geometry.part(board_type).get("full_surface"))
        self.assertEqual(geometry.part(board_type), drawing.WokwiGeometry.load().part(board_type))
        kept, _ = planned_layout.load_drawing_inputs(read)
        self.assertEqual(kept.surface.type, "wokwi-breadboard-half")

    def test_each_part_of_the_catalog_has_its_px(self):
        for project in ("button-light", "button-light-xiao"):
            _, (geometry, catalog) = inputs_of(project)
            for drawn in catalog.values():
                self.assertIn("pins", geometry.part(drawn.type), project)


class TheSharedPartsTest(unittest.TestCase):
    def test_a_pin_the_geometry_does_not_know_is_refused_with_its_code(self):
        read, (geometry, catalog) = inputs_of("button-light")
        drawn = catalog["TactileButton"]
        with self.assertRaises(drawing.NotDrawnError) as stopped:
            drawing.refuse_unknown_pins(drawn._replace(pins={"x": "no-such-pin"}), geometry.part(drawn.type))
        self.assertEqual(stopped.exception.code, drawing.NO_PIN_POSITION)
        drawing.refuse_unknown_pins(drawn, geometry.part(drawn.type))

    def test_an_outside_error_is_refused_as_could_not_run_with_its_code(self):
        error = planned_layout.refused(OSError("gone"))
        self.assertEqual(error.status, "could-not-run")
        self.assertEqual(error.code, planned_layout.refusal_code(OSError("gone")))

    def test_the_one_part_pictures_make_the_scene_s_pictures(self):
        self.assertIs(planned_layout.SCENE_MAKER.pictures, planned_layout.PART_PICTURES)


if __name__ == "__main__":
    unittest.main()
