"""
The breadboard's record (P1892, #2709): the cited body and thickness of Pololu's 400-point board, which spark's drawing of
Wokwi's half board stands for, and `SurfaceRecord`, the small value that reads them (scripts/spark/layout/surface_record.py).

    python3 -m unittest tests.test_surface_record
"""

import copy
import json
import os
import re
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

from spark.breadboard import board_marks, label_measure, sheet  # noqa: E402
from spark.core.errors import SparkError  # noqa: E402
from spark.layout import surface_record  # noqa: E402
from spark.sourcing import part_records  # noqa: E402

XIAO = ROOT / "tests" / "data" / "breadboard" / "button-light-xiao"


def in_store():
    return mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()})


class TheRecordTest(unittest.TestCase):
    def test_the_half_board_s_record_loads_and_cites_its_drawing(self):
        with in_store():
            record = part_records.load("pololu-4000")
        self.assertEqual((record["body_mm"]["width"], record["body_mm"]["height"], record["physical"]["thickness_mm"]),
                         (82.1, 53.0, 8.3))
        drawing = record["documents"]["pololu-4000-drawing"]
        self.assertRegex(drawing["sha256"], re.compile(r"^[0-9a-f]{64}$"))
        self.assertEqual(record["body_mm"]["cites"]["document"], "pololu-4000-drawing")


class TheBoardRecordTest(unittest.TestCase):
    """`SurfaceRecord.of` reads a loaded record and nothing else: no default, and its own code for a body it cannot use."""

    @classmethod
    def setUpClass(cls):
        with in_store():
            cls.record = part_records.load("pololu-4000")

    def test_it_reads_the_body_and_the_thickness(self):
        self.assertEqual(surface_record.SurfaceRecord.of(self.record), ("pololu-4000", 82.1, 53.0, 8.3, 6.7))

    def test_it_reads_the_rails_place(self):
        self.assertEqual(surface_record.SurfaceRecord.of(self.record).rails_from_row_mm, 6.7)

    def test_a_record_with_no_rails_mm_gives_none(self):
        record = {key: value for key, value in self.record.items() if key != "rails_mm"}
        self.assertIsNone(surface_record.SurfaceRecord.of(record).rails_from_row_mm)

    def test_a_rails_place_of_0_is_refused_with_its_own_code(self):
        record = copy.deepcopy(self.record)
        record["rails_mm"]["from_row"] = 0
        with self.assertRaises(SparkError) as refused:
            surface_record.SurfaceRecord.of(record)
        self.assertEqual(refused.exception.code, "surface_record_broken")
        self.assertIn("rails_mm", refused.exception.fix)

    def test_a_record_with_no_physical_gives_no_thickness(self):
        record = {key: value for key, value in self.record.items() if key not in ("physical", "physical_proof")}
        self.assertIsNone(surface_record.SurfaceRecord.of(record).thickness_mm)

    def test_a_body_of_width_0_is_refused_with_its_own_code(self):
        record = copy.deepcopy(self.record)
        record["body_mm"]["width"] = 0
        with self.assertRaises(SparkError) as refused:
            surface_record.SurfaceRecord.of(record)
        self.assertEqual(refused.exception.code, "surface_record_broken")
        self.assertIn("pololu-4000", refused.exception.fix)


class TheProjectsCopyTest(unittest.TestCase):
    """The record is loaded with the project, so a copy in the project's parts/ wins with no code (A2), and a copy that
    cannot be read stops the plan with surface_record_broken and the record's id (A3)."""

    def project_with(self, text):
        folder = Path(tempfile.mkdtemp()) / "button-light-xiao"
        shutil.copytree(XIAO, folder)
        (folder / "parts").mkdir(exist_ok=True)
        (folder / "parts" / "pololu-4000.json").write_text(text)
        return folder

    def test_a_project_s_own_copy_of_another_width_changes_the_body_in_the_same_process(self):
        with in_store():
            record = part_records.load("pololu-4000")
        record["body_mm"]["width"] = 100
        folder = self.project_with(json.dumps(record))
        with in_store():
            layout = sheet._plan_layout(sheet._read_build(folder / "requirements.json"))
        box = board_marks.BoardMarks(layout.geometry.surface, board_marks.BoardPalette.load().sizes,
                                     label_measure.PxLabelMeasure(7)).box()
        self.assertAlmostEqual(box.right - box.left, 377.95, delta=0.01)

    def test_a_body_narrower_than_the_holes_stops_the_plan_with_surface_record_broken(self):
        with in_store():
            record = part_records.load("pololu-4000")
        record["body_mm"]["width"] = 10
        folder = self.project_with(json.dumps(record))
        with in_store(), self.assertRaises(SparkError) as refused:
            sheet._plan_layout(sheet._read_build(folder / "requirements.json"))
        self.assertEqual(refused.exception.code, "surface_record_broken")
        self.assertIn("smaller than the span of the holes", str(refused.exception))

    def test_a_broken_copy_in_the_project_stops_the_plan_with_surface_record_broken(self):
        folder = self.project_with("{ not json")
        with in_store(), self.assertRaises(SparkError) as refused:
            sheet._plan_layout(sheet._read_build(folder / "requirements.json"))
        self.assertEqual(refused.exception.code, "surface_record_broken")
        self.assertIn("pololu-4000", str(refused.exception))


if __name__ == "__main__":
    unittest.main()
