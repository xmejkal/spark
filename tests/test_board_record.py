"""
The breadboard's record (P1892, #2709): the cited body and thickness of Pololu's 400-point board, which spark's drawing of
Wokwi's half board stands for, and `BoardRecord`, the small value that reads them (scripts/spark/layout/board_record.py).

    python3 -m unittest tests.test_board_record
"""

import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_temp  # noqa: E402,F401

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.layout import board_record  # noqa: E402
from spark.sourcing import part_records  # noqa: E402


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


if __name__ == "__main__":
    unittest.main()
