"""
P1500 S1b PR 1: `PerfboardSurfaceMaker` makes the surface of a perfboard from its part record: the pads a1 to z36, each its
own group, and the rail holes +1 to +34 and -1 to -34, which are holes and take no pin. A record with no hole facts
is refused with its Code and its fix.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_perfboard_surface
"""

import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.core.errors import SparkError  # noqa: E402
from spark.perfboard.perfboard_surface import PerfboardSurfaceMaker  # noqa: E402

RECORD = json.loads((ROOT / "tests" / "data" / "perfboard" / "dfrobot-fit0193.json").read_text())
PX_PER_MM = 9.6 / 2.54


class ThePadsTest(unittest.TestCase):
    def setUp(self):
        self.surface = PerfboardSurfaceMaker().make(RECORD)
        self.by_name = {hole.name: hole for hole in self.surface.holes}

    def test_there_are_936_pads_and_68_rail_holes_in_all_1004(self):
        self.assertEqual((len(self.surface.pin_holes), len(self.surface.holes)), (936, 1004))

    def test_the_first_pad_is_a1_at_the_first_hole_in_px_and_the_last_is_z36(self):
        a1, a36, z36 = (self.by_name[name] for name in ("a1", "a36", "z36"))
        self.assertEqual([round(a1.x, 3), round(a1.y, 3)], [round(5.55 * PX_PER_MM, 3), round(5.75 * PX_PER_MM, 3)])
        self.assertAlmostEqual(a36.x, (5.55 + 35 * 2.54) * PX_PER_MM, places=6)
        self.assertAlmostEqual(z36.y, (5.75 + 25 * 2.54) * PX_PER_MM, places=6)
        self.assertEqual((a1.column, a36.column, z36.column), (1, 36, 36))

    def test_the_cells_count_whole_pitches_from_the_least_x_and_y(self):
        cells = {name: self.by_name[name].cell for name in ("a1", "z36", "+1", "+34", "-1")}
        self.assertEqual(cells, {"a1": (0, 1), "z36": (35, 26), "+1": (1, 0), "+34": (34, 0), "-1": (1, 27)})

    def test_the_rail_holes_are_holes_and_take_no_pin(self):
        self.assertIsNone(self.surface.pin_hole_at((1, 0)))
        self.assertEqual(self.surface.hole_at_cell((1, 0)).name, "+1")
        self.assertEqual(self.surface.pin_hole_at((0, 1)).name, "a1")
        self.assertEqual(self.by_name["+1"].column, 0)

    def test_each_group_is_one_pad_or_one_rail_hole(self):
        groups = [hole.group for hole in self.surface.holes]
        self.assertEqual((len(set(groups)), self.by_name["e12"].group), (1004, "e12"))

    def test_the_surface_keeps_its_record_name_and_pitch_in_px(self):
        self.assertEqual((self.surface.record, self.surface.name, self.surface.pitch), (
            "dfrobot-fit0193", "ProtoBoard Pro - Double Sided (100x75mm)", 9.6))

    def test_the_same_record_gives_the_same_holes(self):
        again = PerfboardSurfaceMaker().make(copy.deepcopy(RECORD))
        self.assertEqual(again.holes, self.surface.holes)


class TheRefusalTest(unittest.TestCase):
    def refused(self, record):
        with self.assertRaises(SparkError) as raised:
            PerfboardSurfaceMaker().make(record)
        return raised.exception

    def test_a_record_with_no_hole_grid_is_refused_and_the_fix_names_the_command_and_the_record(self):
        record = copy.deepcopy(RECORD)
        del record["facts"]["holes"]["value"]["grid"]
        found = self.refused(record)
        self.assertEqual(found.code, "no_hole_facts")
        self.assertIn("parts.py --fact-set dfrobot-fit0193", found.fix)

    def test_a_record_with_no_pitch_or_no_facts_is_refused_the_same_way(self):
        for drop in (lambda r: r["facts"].pop("hole_pitch_mm"), lambda r: r.pop("facts"),
                     lambda r: r["facts"].pop("holes")):
            with self.subTest(drop=drop):
                record = copy.deepcopy(RECORD)
                drop(record)
                self.assertEqual(self.refused(record).code, "no_hole_facts")


if __name__ == "__main__":
    unittest.main()
