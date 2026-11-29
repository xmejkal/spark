"""
P1378: the layout area, what every board of holes shares. Its error is one class with an old name in the breadboard,
and a code is required to make one.

    python3 -m unittest tests.test_layout_surface
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.breadboard import drawing, part_shape  # noqa: E402
from spark.layout import layout_codes  # noqa: E402


class TheLayoutErrorTest(unittest.TestCase):
    def test_the_old_name_is_the_same_class(self):
        self.assertIs(drawing.NotDrawnError, layout_codes.LayoutError)
        self.assertIs(part_shape.NotDrawnError, layout_codes.LayoutError)

    def test_a_layout_error_made_without_its_code_is_a_type_error(self):
        with self.assertRaises(TypeError):
            layout_codes.LayoutError("no room")

    def test_a_layout_error_keeps_its_code_subject_and_record(self):
        error = layout_codes.LayoutError("no room", "planner_fault", "1t.a", "rec")
        self.assertEqual((str(error), error.code, error.subject, error.record),
                         ("no room", "planner_fault", "1t.a", "rec"))


if __name__ == "__main__":
    unittest.main()
