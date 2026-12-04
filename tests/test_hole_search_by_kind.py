"""
P1566: the search for a hole that stands is the surface kind's (`SurfaceKind.holes_that_may_stand`), not edit-layout's.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_hole_search_by_kind
"""

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from spark.breadboard.breadboard_kind import BreadboardSurfaceKind  # noqa: E402
from spark.layout import edit_layout  # noqa: E402
from spark.layout.surface_kind import SurfaceKind  # noqa: E402
from spark.perfboard.perfboard_kind import PerfboardSurfaceKind  # noqa: E402

HOLES = [{"name": "%d%s.%s" % (column, half, row), "taken_by": None if column != 17 else {"part": "X"}}
         for column in (17, 18, 19, 25, 30, 31, 32, 33) for half in "t" for row in "ab"]


class TheKindSearchesTest(unittest.TestCase):
    def test_edit_layout_holds_no_breadboard_constant(self):
        self.assertFalse(hasattr(edit_layout, "TERMINAL_HOLE"))
        self.assertFalse(hasattr(edit_layout, "MOST_TRIES"))

    def test_a_kind_with_no_search_gives_none_and_reads_no_hole(self):
        for kind in (SurfaceKind(), PerfboardSurfaceKind()):
            with mock.patch.object(kind, "scene", side_effect=AssertionError("a hole was read"), create=True):
                self.assertEqual(kind.holes_that_may_stand(None, None, "18b.e"), [])

    def test_the_breadboard_gives_its_free_terminal_holes_nearest_in_column_first_at_most_six(self):
        kind = BreadboardSurfaceKind()
        with mock.patch.object(kind, "scene", return_value={"holes": HOLES}) as scene:
            names = kind.holes_that_may_stand("read", "plan", "18b.e")
        scene.assert_called_once_with("read", "plan", True, False)
        self.assertEqual(names, ["18t.a", "18t.b", "19t.a", "19t.b", "25t.a", "25t.b"])  # 17 is taken, 30 and over are cut

    def test_a_scene_with_no_holes_gives_none(self):
        kind = BreadboardSurfaceKind()
        with mock.patch.object(kind, "scene", return_value={"holes": None}):
            self.assertEqual(kind.holes_that_may_stand("read", "plan", "18b.e"), [])


if __name__ == "__main__":
    unittest.main()
