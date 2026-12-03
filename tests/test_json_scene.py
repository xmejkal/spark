"""
P1499: `JsonScene`, the layout area's one writer of the scene of schema 1, over a layout of any kind of board. The tests
hand it a small fake layout, so no kind of board is in them; the breadboard's own scene is pinned by test_breadboard_kind.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_json_scene
"""

import collections
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.layout.json_scene import JsonScene, SceneLayout  # noqa: E402

Hole = collections.namedtuple("Hole", "name group x")
Part = collections.namedtuple("Part", "id rotate holes covered")
Join = collections.namedtuple("Join", "kind holes ends step")
Step = collections.namedtuple("Step", "number words")
SURFACE = {"id": "perfboard-2", "kind": "perfboard", "record": "a-board"}


class Steps:
    def numbered(self):
        return [Step(1, "put the part in"), Step(2, "join it")]


A, B, C = Hole("a1", "a", 1), Hole("a2", "a", 2), Hole("b1", "b", 3)
LAYOUT = SceneLayout(collections.namedtuple("Surface", "holes")([A, B, C]),
                     [Part("R1", 90, {"1": A, "2": C}, [B])], [Join("trail", [C], ["R1.2"], 2)])
PUT_IN = {("R1", "1"): 1, ("R1", None): 1}


def render(layout=LAYOUT, all_holes=False):
    return JsonScene(lambda hole: [hole.x, 0]).render(SURFACE, layout, Steps(), PUT_IN, all_holes)


class TheSceneTest(unittest.TestCase):
    def test_the_keys_are_those_of_schema_1_and_the_surface_is_the_one_handed_in(self):
        data = render()
        self.assertEqual(list(data), ["schema", "surface", "surfaces", "holes", "parts", "joins", "steps"])
        self.assertEqual((data["schema"], data["surface"]), (1, SURFACE))
        self.assertEqual(data["steps"], [{"number": 1, "words": "put the part in"}, {"number": 2, "words": "join it"}])

    def test_a_join_with_tight_pairs_lists_them_and_a_join_with_none_has_no_such_key(self):
        """P1523: the optional `tight` of a join, as `contacts` is optional of a wanted one."""
        tight = collections.namedtuple("Tight", "kind holes ends step tight")
        layout = SceneLayout(LAYOUT.surface, LAYOUT.parts, [tight("trail", [C], ["R1.2"], 2, ((B, A),)), tight("jumper", [A, C], ["R1.1"], 3, ())])
        joins = render(layout)["joins"]
        self.assertEqual(joins[0]["tight"], [{"hole": "a2", "beside_hole": "a1"}])
        self.assertEqual(joins[1]["tight"], [])
        self.assertNotIn("tight", render()["joins"][0])

    def test_a_plan_that_stopped_has_no_holes_no_parts_and_no_joins(self):
        data = render(None)
        self.assertEqual((data["holes"], data["parts"], data["joins"], len(data["steps"])), (None, None, None, 2))

    def test_the_default_lists_the_taken_holes_with_the_point_handed_in(self):
        self.assertEqual(render()["holes"], [
            {"name": "a1", "group": "a", "at": [1, 0], "taken_by": {"part": "R1"}},
            {"name": "b1", "group": "b", "at": [3, 0], "taken_by": {"part": "R1"}}])

    def test_all_holes_lists_each_one_and_marks_the_hole_under_a_body(self):
        taken = {hole["name"]: hole["taken_by"] for hole in render(all_holes=True)["holes"]}
        self.assertEqual(taken, {"a1": {"part": "R1"}, "a2": {"part": "R1", "body": True}, "b1": {"part": "R1"}})

    def test_a_join_marks_only_a_hole_no_pin_takes(self):
        free = SceneLayout(LAYOUT.surface, LAYOUT.parts, [Join("trail", [B], ["R1.2"], 2)])
        taken = {hole["name"]: hole["taken_by"] for hole in render(free)["holes"]}
        self.assertEqual(taken["a2"], {"join": 2})
        self.assertEqual(render()["joins"], [{"kind": "trail", "holes": ["b1"], "ends": ["R1.2"], "step": 2}])

    def test_a_pin_reads_its_own_step_else_the_part_s_and_the_part_the_first(self):
        part = render()["parts"][0]
        self.assertEqual((part["id"], part["step"], part["turn"]), ("R1", 1, 90))
        self.assertEqual(part["pins"], [{"pin": "1", "hole": "a1", "step": 1}, {"pin": "2", "hole": "b1", "step": 1}])


if __name__ == "__main__":
    unittest.main()
