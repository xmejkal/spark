"""
P1500 S1b PR 1: `PerfboardSurfaceMaker` makes the surface of a perfboard from its part record: the pads a1 to z36, each its
own group, and the rail holes +1 to +34 and -1 to -34, which are holes and take no pin. A record with no hole facts
is refused with its Code and its fix.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_perfboard_surface
"""

import copy
import json
import os
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from platform_base.core.errors import SparkError  # noqa: E402
from spark.perfboard.perfboard_surface import PerfboardSurfaceMaker  # noqa: E402
from spark.sourcing import part_records  # noqa: E402

RECORD = json.loads((ROOT / "parts" / "dfrobot-fit0193.json").read_text())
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


class TheBoardColourTest(unittest.TestCase):
    """P1522: the surface keeps the record's `facts.board_colour` as the words the record gives, and nothing it cannot read."""

    @staticmethod
    def with_colour(value):
        record = copy.deepcopy(RECORD)
        record["facts"]["board_colour"]["value"] = value
        return PerfboardSurfaceMaker().make(record)

    def test_the_test_record_s_fact_is_a_verified_one_with_a_url_source_that_names_the_photo_only(self):
        fact = RECORD["facts"]["board_colour"]
        self.assertIs(fact["verified"], True)
        self.assertRegex(fact["source"], r"^https://\S+FIT0193_TOP_03\.jpg$")
        self.assertIn(fact["source"], RECORD["sources"])
        self.assertIn("FIT0193_TOP_03.jpg", fact["note"])
        self.assertNotIn("photos", fact["note"])
        self.assertIn("board's colour", RECORD["//"])

    def test_the_surface_holds_the_words_of_the_record_s_fact(self):
        self.assertEqual(PerfboardSurfaceMaker().make(RECORD).board_colour, "black solder mask")

    def test_a_record_without_the_fact_gives_none(self):
        bare = copy.deepcopy(RECORD)
        del bare["facts"]["board_colour"]
        self.assertIsNone(PerfboardSurfaceMaker().make(bare).board_colour)

    def test_a_value_that_is_no_string_gives_none_and_a_string_is_kept_as_it_is(self):
        for value in (7, None, {}, ["black"], True):
            with self.subTest(value=value):
                self.assertIsNone(self.with_colour(value).board_colour)
        self.assertEqual(self.with_colour("Black solder mask").board_colour, "Black solder mask")

    def test_a_fact_that_is_no_object_gives_none(self):
        record = copy.deepcopy(RECORD)
        record["facts"]["board_colour"] = "black"
        self.assertIsNone(PerfboardSurfaceMaker().make(record).board_colour)


class TheLibraryRecordTest(unittest.TestCase):
    """P1528: spark's library holds the FIT0193, so a fresh install (an empty store, a project with no parts/) can add it."""

    def test_the_loader_finds_it_in_the_library_with_an_empty_store_and_it_validates(self):
        with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}):
            self.assertEqual(part_records.load("dfrobot-fit0193"), RECORD)
            self.assertEqual(part_records.validate(RECORD, ROOT / "parts" / "dfrobot-fit0193.json"), [])

    def test_it_makes_the_1004_holes_and_keeps_the_colour(self):
        surface = PerfboardSurfaceMaker().make(RECORD)
        self.assertEqual((len(surface.holes), surface.board_colour), (1004, "black solder mask"))

    def test_the_short_name_is_the_top_level_field_and_says_whose_choice_it_is(self):
        self.assertEqual(RECORD["short_name"], "ProtoBoard Pro (100x75mm)")
        self.assertIn("2026-12-03", RECORD["//short_name"])
        self.assertIn("P1539", RECORD["//short_name"])

    def test_it_names_no_document_spark_made_and_ships_no_file(self):
        self.assertNotIn("top-drawing", RECORD["documents"])
        for name, document in RECORD["documents"].items():
            with self.subTest(document=name):
                self.assertRegex(document["url"], r"^https://")
                self.assertRegex(document["sha256"], r"^[0-9a-f]{64}$")
        self.assertFalse(list((ROOT / "parts").glob("*.pdf")) + list((ROOT / "parts").glob("*.png")))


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

    def test_each_gap_in_the_hole_facts_is_refused_as_no_hole_facts_and_never_crashes(self):
        def grid(record):
            return record["facts"]["holes"]["value"]["grid"]

        def rail(record):
            return record["facts"]["holes"]["value"]["rails"][0]

        gaps = {
            "no first_mm": lambda r: grid(r).pop("first_mm"),
            "first_mm of one number": lambda r: grid(r).update(first_mm=[5.55]),
            "first_mm of strings": lambda r: grid(r).update(first_mm=["5", "6"]),
            "columns a string": lambda r: grid(r).update(columns="36"),
            "rows missing": lambda r: grid(r).pop("rows"),
            "rows over 26": lambda r: grid(r).update(rows=27),
            "no rows": lambda r: grid(r).update(rows=0),
            "a rail with no row_y_mm": lambda r: rail(r).pop("row_y_mm"),
            "a rail with no name": lambda r: rail(r).pop("name"),
            "a rail that is no object": lambda r: r["facts"]["holes"]["value"]["rails"].append(7),
            "rails that are no list": lambda r: r["facts"]["holes"]["value"].update(rails={"a": 1}),
            "the pitch a string": lambda r: r["facts"]["hole_pitch_mm"].update(value="2.54"),
            "the pitch a bool": lambda r: r["facts"]["hole_pitch_mm"].update(value=True),
            "holes no object": lambda r: r["facts"].update(holes=[1]),
            "the holes' value no object": lambda r: r["facts"]["holes"].update(value=[1]),
            "the grid no object": lambda r: r["facts"]["holes"]["value"].update(grid=[1]),
        }
        for name, gap in gaps.items():
            with self.subTest(gap=name):
                record = copy.deepcopy(RECORD)
                gap(record)
                found = self.refused(record)
                self.assertEqual(found.code, "no_hole_facts")
                self.assertIn("dfrobot-fit0193", found.fix)

    def test_a_record_with_no_pitch_or_no_facts_is_refused_the_same_way(self):
        for drop in (lambda r: r["facts"].pop("hole_pitch_mm"), lambda r: r.pop("facts"),
                     lambda r: r["facts"].pop("holes")):
            with self.subTest(drop=drop):
                record = copy.deepcopy(RECORD)
                drop(record)
                self.assertEqual(self.refused(record).code, "no_hole_facts")


if __name__ == "__main__":
    unittest.main()
