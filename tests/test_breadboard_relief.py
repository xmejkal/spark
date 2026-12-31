"""
The breadboard's relief facts (P2037 #2894, PR 7a-1): the half board's record holds the sizes of its channel, its holes and its
corners, each as cited, scaled or a guess; `relief_problems` is the one rule that refuses a record whose relief cannot be, and
`BreadboardRelief` (scripts/spark/sourcing/breadboard_relief.py) reads them.

    python3 -m unittest tests.test_breadboard_relief
"""

import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_temp  # noqa: E402,F401

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from platform_base.core.errors import SparkError  # noqa: E402
from spark.breadboard import planned_layout  # noqa: E402
from spark.sourcing import breadboard_relief, part_records  # noqa: E402

RECORD = ROOT / "parts" / "pololu-4000.json"
DRAWING = "https://www.pololu.com/file/0J1701/pololu-400pt-breadboard-dimensions.pdf"
#: The facts in record order, each with its kind (section 2 of the plan): the cited, the scaled, the guesses.
HALF_BOARD = (("channel_width_mm", 2.2, "cited"), ("channel_depth_mm", 3.0, "cited"), ("channel_mouth_mm", 3.2, "scaled"),
              ("hole_mouth_mm", 2.1, "scaled"), ("hole_inside_mm", 0.93, "scaled"), ("corner_radius_mm", 0, "scaled"),
              ("hole_depth_mm", 3.0, "guess"), ("hole_funnel_mm", 0.96, "scaled"))
RELIEF_NAMES = [name for name, _, _ in HALF_BOARD]


def scratch(test):
    """A temp folder that the test removes at its end, even when it fails."""
    folder = tempfile.mkdtemp()
    test.addCleanup(shutil.rmtree, folder, True)
    return folder


def in_store(test):
    return mock.patch.dict(os.environ, {"SPARK_HOME": scratch(test)})


def half_board():
    return json.loads(RECORD.read_text())


def refused_with(**facts):
    """The problems of the half board's record with these facts' values changed (`thickness_mm` and `height` change theirs)."""
    record = half_board()
    for name, value in facts.items():
        if name == "thickness_mm":
            record["physical"][name] = value
        elif name == "height":
            record["body_mm"][name] = value
        else:
            record["facts"][name]["value"] = value
    return breadboard_relief.relief_problems(record, None)


class TheHalfBoardTest(unittest.TestCase):
    def test_the_record_holds_each_fact_of_the_drawing_with_its_kind(self):
        facts = half_board()["facts"]
        self.assertEqual([name for name in facts if name in RELIEF_NAMES], RELIEF_NAMES)
        for name, value, kind in HALF_BOARD:
            fact = facts[name]
            with self.subTest(name):
                self.assertEqual(fact["value"], value)
                self.assertEqual(fact["verified"], kind == "cited")
                self.assertEqual("cites" in fact, kind != "guess")
                if kind != "cited":
                    self.assertTrue(fact["why_it_matters"])
                if kind != "guess":
                    self.assertEqual(fact["cites"]["document"], "pololu-4000-drawing")
        self.assertNotIn("key_out_mm", facts)  # the keys are PR 7c's

    def test_the_relief_reads_the_values(self):
        relief = breadboard_relief.BreadboardRelief.of(half_board())
        self.assertEqual(relief[:8], (2.2, 3.0, 3.2, 2.1, 0.93, 0, 3.0, 0.96))
        self.assertEqual(relief._fields[:8], ("channel_width_mm", "channel_depth_mm", "channel_mouth_mm", "hole_mouth_mm",
                                              "hole_inside_mm", "corner_radius_mm", "hole_depth_mm", "hole_funnel_mm"))

    def test_not_verified_holds_a_row_for_each_scaled_or_guessed_fact_in_record_order(self):
        rows = breadboard_relief.BreadboardRelief.of(half_board()).not_verified
        self.assertEqual([row["name"] for row in rows],
                         ["channel_mouth_mm", "hole_mouth_mm", "hole_inside_mm", "corner_radius_mm", "hole_depth_mm", "hole_funnel_mm"])
        self.assertEqual([row["words"] for row in rows], ["channel mouth", "hole mouth", "hole inside", "corners", "hole depth", "funnel"])
        scaled, guess = rows[0], rows[-2]
        self.assertEqual(set(scaled), {"name", "words", "value", "origin", "cites"})
        self.assertEqual((scaled["value"], scaled["cites"]["document"]), (3.2, "pololu-4000-drawing"))
        self.assertTrue(scaled["origin"].startswith(DRAWING))
        self.assertEqual(guess, {"name": "hole_depth_mm", "words": "hole depth", "value": 3.0, "origin": guess["origin"]})
        self.assertTrue(guess["origin"])

    def test_the_rows_hold_relief_names_only(self):
        record = half_board()
        record["facts"]["something_else"] = {"value": 1, "verified": False, "source": "a guess", "why_it_matters": "a test"}
        rows = breadboard_relief.BreadboardRelief.of(record).not_verified
        self.assertNotIn("something_else", [row["name"] for row in rows])
        self.assertEqual(len(rows), 6)

    def test_the_record_check_stays_clean_and_finds_the_cited_document(self):
        with in_store(self):
            self.assertEqual(part_records.validate(half_board(), RECORD), [])
            record = half_board()
            record["facts"]["corner_radius_mm"]["cites"]["document"] = "no-such-document"
            self.assertTrue([p for p in part_records.validate(record, RECORD) if "corner_radius_mm" in p and "no-such-document" in p])

    def test_a_scaled_fact_with_no_why_is_refused_by_the_record_check(self):
        record = half_board()
        del record["facts"]["channel_mouth_mm"]["why_it_matters"]
        with in_store(self):
            self.assertTrue([p for p in part_records.validate(record, RECORD) if "channel_mouth_mm" in p and "why_it_matters" in p])


class NoReliefTest(unittest.TestCase):
    def test_a_record_with_no_relief_facts_gives_none_and_no_problem(self):
        record = half_board()
        record["facts"] = {}
        self.assertIsNone(breadboard_relief.BreadboardRelief.of(record))
        self.assertEqual(breadboard_relief.relief_problems(record, None), [])
        del record["facts"]
        self.assertIsNone(breadboard_relief.BreadboardRelief.of(record))
        self.assertEqual(breadboard_relief.relief_problems(record, None), [])

    def test_the_rule_runs_for_a_breadboard_only(self):
        record = half_board()
        record["kind"] = "module"
        del record["facts"]["hole_depth_mm"]
        self.assertEqual(breadboard_relief.relief_problems(record, None), [])


class SomeFactsTest(unittest.TestCase):
    def test_a_record_with_only_some_names_each_missing_fact(self):
        record = half_board()
        del record["facts"]["hole_depth_mm"], record["facts"]["channel_mouth_mm"]
        problems = breadboard_relief.relief_problems(record, None)
        self.assertEqual(len(problems), 1)
        self.assertIn("hole_depth_mm", problems[0])
        self.assertIn("channel_mouth_mm", problems[0])
        self.assertNotIn("hole_mouth_mm", problems[0])

    def test_a_projects_copy_with_some_stops_the_plan_with_surface_record_broken(self):
        record = half_board()
        del record["facts"]["hole_funnel_mm"]
        folder = Path(scratch(self)) / "made-up-test-board"
        (folder / "parts").mkdir(parents=True)
        (folder / "parts" / "pololu-4000.json").write_text(json.dumps(record))
        with in_store(self), self.assertRaises(SparkError) as refused:
            planned_layout.record_of("wokwi-breadboard-half", folder)
        self.assertEqual(refused.exception.code, "surface_record_broken")
        self.assertIn("hole_funnel_mm", str(refused.exception) + str(refused.exception.fix))

    def test_a_projects_copy_with_none_loads_and_draws_no_relief(self):
        record = half_board()
        record["facts"] = {}
        folder = Path(scratch(self)) / "made-up-test-board"
        (folder / "parts").mkdir(parents=True)
        (folder / "parts" / "pololu-4000.json").write_text(json.dumps(record))
        with in_store(self):
            self.assertEqual(planned_layout.record_of("wokwi-breadboard-half", folder).id, "pololu-4000")


class TheRuleTest(unittest.TestCase):
    def test_the_half_board_passes(self):
        self.assertEqual(breadboard_relief.relief_problems(half_board(), None), [])

    def test_a_depth_equal_to_the_thickness_is_refused_and_a_smaller_one_passes(self):
        for name in ("channel_depth_mm", "hole_depth_mm"):
            with self.subTest(name):
                self.assertTrue(refused_with(**{name: 8.3}))
                self.assertTrue(refused_with(**{name: 9}))
                self.assertEqual(refused_with(**{name: 8.2}), [])

    def test_a_channel_width_not_less_than_the_body_s_height_is_refused(self):
        self.assertTrue(refused_with(channel_width_mm=53.0, channel_mouth_mm=54))

    def test_a_channel_mouth_not_less_than_the_body_s_height_is_refused(self):
        self.assertTrue(refused_with(channel_mouth_mm=54))
        self.assertTrue(refused_with(channel_mouth_mm=53.0))
        self.assertTrue(refused_with(channel_mouth_mm=5, height=5))  # it misses the rows, and leaves no board
        self.assertEqual(refused_with(channel_mouth_mm=4.9, height=5), [])

    def test_a_channel_that_cuts_into_the_holes_beside_it_is_refused(self):
        # P2037 PR 7a-2: rows e and f are 7.62 apart, and their mouths are 2.1 wide: 5.52 is left between them
        self.assertTrue(refused_with(channel_mouth_mm=6))
        self.assertTrue(refused_with(channel_mouth_mm=5.53))
        self.assertEqual(refused_with(channel_mouth_mm=5.51), [])
        self.assertTrue(refused_with(channel_mouth_mm=5.51, hole_mouth_mm=2.2))

    def test_a_huge_integer_is_a_size_and_never_a_traceback(self):
        # json reads a whole number of any length; no float holds this one (P434)
        for name in RELIEF_NAMES:
            with self.subTest(name):
                self.assertTrue(refused_with(**{name: 10 ** 400}))
        self.assertEqual(refused_with(thickness_mm=10 ** 400, height=10 ** 400), [])

    def test_a_mouth_narrower_than_the_width_is_refused_and_an_equal_one_passes(self):
        self.assertTrue(refused_with(channel_mouth_mm=2.1))
        self.assertEqual(refused_with(channel_mouth_mm=2.2), [])

    def test_an_inside_wider_than_the_mouth_is_refused_and_an_equal_one_passes(self):
        self.assertTrue(refused_with(hole_inside_mm=2.2))
        self.assertEqual(refused_with(hole_inside_mm=2.1), [])

    def test_a_funnel_deeper_than_the_hole_is_refused_and_an_equal_one_passes(self):
        self.assertTrue(refused_with(hole_funnel_mm=3.1))
        self.assertTrue(refused_with(hole_funnel_mm=-0.1))
        self.assertEqual(refused_with(hole_funnel_mm=3.0), [])

    def test_a_corner_below_0_or_over_half_the_shorter_side_is_refused_and_0_passes(self):
        self.assertTrue(refused_with(corner_radius_mm=-0.1))
        self.assertTrue(refused_with(corner_radius_mm=26.6))
        self.assertEqual(refused_with(corner_radius_mm=26.5), [])
        self.assertEqual(refused_with(corner_radius_mm=0), [])

    def test_a_size_that_is_a_bool_or_not_a_number_is_refused(self):
        for name in RELIEF_NAMES:
            for bad in (True, False, "2.2", None, float("nan"), float("inf")):
                with self.subTest(name=name, bad=bad):
                    self.assertTrue(refused_with(**{name: bad}))

    def test_a_size_of_0_or_less_is_refused_but_the_corner_and_the_funnel_take_0(self):
        for name in ("channel_width_mm", "channel_depth_mm", "channel_mouth_mm", "hole_mouth_mm", "hole_inside_mm", "hole_depth_mm"):
            with self.subTest(name):
                self.assertTrue(refused_with(**{name: 0}))
        self.assertEqual(refused_with(hole_funnel_mm=0), [])

    def test_a_hole_mouth_not_narrower_than_the_pitch_is_refused(self):
        self.assertTrue(refused_with(hole_mouth_mm=2.6))
        self.assertTrue(refused_with(hole_mouth_mm=2.54))
        self.assertEqual(refused_with(hole_mouth_mm=2.1), [])

    def test_a_record_with_no_thickness_or_no_body_number_says_so(self):
        for where, key in (("physical", None), ("body_mm", None), ("body_mm", "width"), ("body_mm", "height")):
            record = half_board()
            if key is None:
                del record[where]
            else:
                record[where][key] = "wide"
            with self.subTest(where=where, key=key):
                problems = breadboard_relief.relief_problems(record, None)
                self.assertEqual(len(problems), 1)
                self.assertIn("physical.thickness_mm and body_mm to hold numbers", problems[0])


if __name__ == "__main__":
    unittest.main()
