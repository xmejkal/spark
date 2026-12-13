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

from spark.layout.json_scene import JsonScene, SceneLayout, part_words  # noqa: E402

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


class ThePartsWordsTest(unittest.TestCase):
    """P1483: `parts[].words`, what the viewer shows and Claude is told of a picked part, written once."""

    PINS = [{"pin": "A", "hole": "18b.f"}, {"pin": "K", "hole": "17b.f"}]

    def test_the_words_are_the_id_the_record_s_whole_name_and_each_pin_in_its_hole(self):
        self.assertEqual(part_words("LedRed5mm", {"name": "Kingbright L-7113ID 5 mm red LED, 5 mm"}, self.PINS),
                         "LedRed5mm \u00b7 Kingbright L-7113ID 5 mm red LED, 5 mm \u00b7 A in 18b.f, K in 17b.f")

    def test_a_part_with_no_record_name_has_no_invented_title(self):
        for record in (None, {}, {"name": ""}, {"name": 5}, "text"):
            with self.subTest(record=record):
                self.assertEqual(part_words("Btn", record, self.PINS), "Btn \u00b7 A in 18b.f, K in 17b.f")

    def test_a_part_with_no_pins_has_no_list(self):
        self.assertEqual(part_words("board", {"name": "A board"}, []), "board \u00b7 A board")
        self.assertEqual(part_words("board", None, []), "board")

    def test_a_button_reads_its_two_pins_in_the_pin_order(self):
        pins = [{"pin": "A", "hole": "5t.e"}, {"pin": "B", "hole": "7t.e"}]
        self.assertEqual(part_words("Btn", {"name": "Tactile button"}, pins), "Btn \u00b7 Tactile button \u00b7 A in 5t.e, B in 7t.e")

    def test_a_part_with_many_pins_gives_their_count_not_the_list(self):
        eight = [{"pin": str(n), "hole": "a%d" % n} for n in range(8)]
        self.assertEqual(part_words("U", None, eight), "U \u00b7 " + ", ".join("%d in a%d" % (n, n) for n in range(8)))
        nine = eight + [{"pin": "8", "hole": "a8"}]
        self.assertEqual(part_words("board", {"name": "A board"}, nine), "board \u00b7 A board \u00b7 9 pins")

    def test_the_scene_writes_it_on_each_part_with_the_record_and_the_pin_names_of_the_part(self):
        Named = collections.namedtuple("Named", "id rotate holes covered record names")
        layout = SceneLayout(LAYOUT.surface, [Named("R1", 0, {"1": A, "2": C}, [], {"name": "A resistor"}, (("1", "A"),))], [])
        self.assertEqual(render(layout)["parts"][0]["words"], "R1 \u00b7 A resistor \u00b7 A in a1, 2 in b1")

    def test_a_part_that_holds_no_record_still_has_words(self):
        self.assertEqual(render()["parts"][0]["words"], "R1 \u00b7 1 in a1, 2 in b1")


def _picked(family):
    """A scene family's id, parameters and assumed, without the numbers (P1893) that another test pins."""
    return {key: value for key, value in family.items() if key in ("id", "parameters", "assumed")}


class ThePartsFamilyTest(unittest.TestCase):
    """P1889: `parts[].family`, the family the 2D picture draws a part by (`picture_makers.family_of`), for the 3D view's shapes, with its
    numbers since P1893 (`picture_makers.scene_family_of`)."""

    Recorded = collections.namedtuple("Recorded", "id rotate holes covered record attrs")

    def scene_part(self, record, attrs=None):
        from spark.breadboard.picture_makers import scene_family_of
        layout = SceneLayout(LAYOUT.surface, [self.Recorded("P", 0, {"1": A}, [], record, attrs)], [])
        return JsonScene(lambda hole: [hole.x, 0], family=scene_family_of).render(SURFACE, layout, Steps(), PUT_IN)["parts"][0]

    def test_the_family_rule_is_made_once_a_scene_for_every_part(self):
        """P1893 (A1): one read of the families file a scene, not one a part."""
        from spark.breadboard.picture_makers import scene_family_of
        made = []
        layout = SceneLayout(LAYOUT.surface, [self.Recorded(name, 0, {"1": A}, [], None, {"value": "330"}) for name in ("R1", "R2")], [])
        JsonScene(lambda hole: [hole.x, 0], family=lambda: made.append(1) or scene_family_of()).render(SURFACE, layout, Steps(), PUT_IN)
        self.assertEqual(made, [1])

    def test_the_led_record_s_family_is_the_key(self):
        import json
        led = json.loads((ROOT / "parts" / "led-red-5mm.json").read_text())
        self.assertEqual(self.scene_part(led)["family"], {
            "id": "led-round-5mm", "parameters": {"lens_color": "red"},
            "sizes": {"lens_diameter_mm": 5.0, "flange_diameter_mm": 5.9, "lead_spacing_mm": 2.54, "lead_size_mm": 0.5,
                      "height_mm": 8.6, "flange_thickness_mm": 1.0},
            "conventions": {"flat_from_center_mm": 2.5}})

    def test_the_resistor_s_family_carries_the_names_of_its_bands(self):
        """P2037: the scene's family rule gives the four band colours by name, never a hex; a family with none has no key."""
        self.assertEqual(self.scene_part(None, {"value": "330"})["family"]["bands"], ["orange", "orange", "brown", "gold"])
        self.assertNotIn("bands", self.scene_part(None, {"value": "4.75k"})["family"])

    def test_a_family_the_file_lacks_has_no_numbers(self):
        """P1893: the numbers come from the families file; a family it lacks gives none, and the 3D view lays the part flat."""
        family = self.scene_part({"family": {"id": "no-such-family", "parameters": {}}})["family"]
        self.assertEqual(family, {"id": "no-such-family", "parameters": {}})

    def test_a_record_with_no_family_block_or_a_broken_one_has_no_key(self):
        for record in ({"name": "A board"}, {"family": {"id": "x"}}, {"family": "led"}):
            with self.subTest(record=record):
                self.assertNotIn("family", self.scene_part(record))

    def test_only_the_value_resistor_carries_assumed(self):
        """The circuit's resistor has no record: spark chose its 1/4 W family, as the 2D sheet says; a recorded part's is its own."""
        self.assertEqual(_picked(self.scene_part(None, {"value": "330"})["family"]),
                         {"id": "resistor-axial-quarter-watt", "parameters": {"ohms": "330"}, "assumed": True})
        self.assertNotIn("assumed", self.scene_part({"family": {"id": "tactile-button-6mm", "parameters": {}}})["family"])
        self.assertNotIn("family", self.scene_part(None, {}))

    def test_a_record_that_is_no_dict_is_no_record_as_the_2d_picture_reads_it(self):
        """The 2D picture reads a broken record as none (picture_makers.MadePartPictures), so a part with a value is the assumed resistor."""
        self.assertEqual(_picked(self.scene_part("led", {"value": "330"})["family"]),
                         {"id": "resistor-axial-quarter-watt", "parameters": {"ohms": "330"}, "assumed": True})

    def test_a_kind_with_no_family_rule_writes_no_key(self):
        self.assertNotIn("family", render()["parts"][0])


class TheSpotlightTest(unittest.TestCase):
    """P1549: `steps[].spotlight`, the holes and parts that one step is about, for the App's veil; never on step 1."""

    STEPS = {("R1", "1"): 1, ("R1", "2"): 2, ("R1", None): 2}

    def lit(self, layout=LAYOUT, put_in=STEPS, spotlight=True):
        data = JsonScene(lambda hole: [hole.x, 0], spotlight).render(SURFACE, layout, Steps(), put_in)
        return [step.get("spotlight") for step in data["steps"]]

    def test_a_pin_s_step_holds_its_hole_and_its_part_and_the_first_step_holds_nothing(self):
        self.assertEqual(self.lit(), [None, {"holes": ["b1"], "parts": ["R1"]}])

    def test_a_join_s_step_holds_its_holes_after_the_pins_each_once(self):
        layout = SceneLayout(LAYOUT.surface, LAYOUT.parts, [Join("jumper", [A, B], ["R1.1"], 2)])
        put_in = {("R1", "1"): 1, ("R1", "2"): 2}
        self.assertEqual(self.lit(layout, put_in), [None, {"holes": ["b1", "a1", "a2"], "parts": ["R1"]}])
        self.assertEqual(self.lit(layout, {("R1", "1"): 1, ("R1", "2"): 1}), [None, {"holes": ["a1", "a2"], "parts": []}])

    def test_a_step_that_opens_nothing_has_no_key(self):
        self.assertEqual(self.lit(SceneLayout(LAYOUT.surface, LAYOUT.parts, []), {("R1", "1"): 1, ("R1", "2"): 1}), [None, None])

    def test_with_the_flag_off_or_a_plan_that_stopped_no_step_has_the_key(self):
        self.assertEqual(self.lit(spotlight=False), [None, None])
        self.assertEqual(self.lit(None), [None, None])


if __name__ == "__main__":
    unittest.main()
