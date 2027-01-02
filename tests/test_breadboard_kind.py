"""
P1237 L1: the breadboard's SurfaceKind, `BreadboardSurfaceKind`, and its Renderer `BreadboardJsonScene`. It reads a
built project, plans its layout as the next build does (keeping the person's moves in Wokwi), and gives the scene as
data, schema 1: the taken holes or all of them, each part's pins and step, each join's holes and step, the steps, and
with `--svg` the view box and the sheet's own picture.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_breadboard_kind
"""

import json
import os
import re
import shutil
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from older_sheet import setUpModule, tearDownModule  # noqa: E402,F401  the sheets these tests were written for
from spark.breadboard import drawing, drawing_match, planned_layout, svg_diagram, wiring_steps  # noqa: E402
from spark.breadboard.breadboard_scene import BreadboardScene  # noqa: E402
from spark.breadboard.breadboard_kind import BreadboardSurfaceKind, NoWayJumpers  # noqa: E402
from spark.breadboard.spacing import BodyBox  # noqa: E402
from spark.breadboard.breadboard_codes import JOIN_NO_WAY, join_no_way_words  # noqa: E402
from spark.breadboard.breadboard_json_scene import BreadboardJsonScene  # noqa: E402
from platform_base.core import outcomes  # noqa: E402
from platform_base.core.errors import SparkError  # noqa: E402
from spark.layout import surface_kind  # noqa: E402
from spark.layout.layout_codes import NOT_JOINED  # noqa: E402
from spark.layout.layout_edits import LayoutEdits, PartEdit  # noqa: E402
from spark.layout.surface_kind import SurfaceRef  # noqa: E402
from test_breadboard_keep import (BUTTON_ONLY, FULL, PITCH_PX, build, change_requirements, diagram, edit, holes_of,  # noqa: E402
                                  keep_edits, move, new_project)
from test_breadboard_match import moved  # noqa: E402
import made_up_glb  # noqa: E402

DATA = ROOT / "tests" / "data" / "breadboard"
BREADBOARD_REF = SurfaceRef("breadboard", "breadboard", None)


def in_store():
    return mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()})


def shown(project, all_holes=False, svg=False, kind=None):
    """(scene, findings, notes) of the breadboard's kind on `project`, in an empty store."""
    kind = kind or BreadboardSurfaceKind()
    with in_store():
        read = kind.read(project, BREADBOARD_REF)
        plan = kind.plan(project, read)
        return kind.scene(read, plan, all_holes, svg), kind.findings(plan), kind.notes(plan)


def copied(fixture):
    project = Path(tempfile.mkdtemp()) / fixture
    shutil.copytree(DATA / fixture, project)
    return project


class TheKeptMoveTest(unittest.TestCase):
    """D2: after a person's move in Wokwi and a change of the requirements, the kind shows what the next build draws:
    each part's pins and each join are those of the rebuilt breadboard.json, and its picture is breadboard.svg."""

    @classmethod
    def setUpClass(cls):
        cls.project = new_project(BUTTON_ONLY)
        build(cls.project)
        edit(cls.project, move("TactileButton", dx=4 * PITCH_PX))
        change_requirements(cls.project, FULL)
        cls.scene, cls.findings, cls.notes = shown(cls.project, svg=True)
        with in_store():
            cls.alone = planned_layout.plan_layout(planned_layout.read_build(cls.project / "requirements.json"))
        cls.written = build(cls.project)

    def test_each_part_s_pins_are_the_holes_of_the_rebuilt_breadboard_json(self):
        self.assertEqual(self.written.not_kept, [])
        for part in self.scene["parts"]:
            with self.subTest(part=part["id"]):
                # P1482: the scene says the record's pin names, where breadboard.json keeps Wokwi's
                record = {"1.l": "A", "2.l": "B", "C": "K"}
                self.assertEqual({pin["pin"]: pin["hole"] for pin in part["pins"]},
                                 {record.get(pin, pin): hole.name for pin, hole in holes_of(self.project, part["id"]).items()})

    def test_each_join_s_holes_are_a_connection_of_the_rebuilt_breadboard_json(self):
        drawn = {frozenset(end.split(":", 1)[1] for end in connection[:2]) for connection in diagram(self.project)["connections"]}
        self.assertEqual({frozenset(join["holes"]) for join in self.scene["joins"]}, drawn)

    def test_the_svg_is_the_sheet_s_breadboard_svg_byte_for_byte(self):
        self.assertEqual(self.scene["svg"], (self.project / "breadboard.svg").read_text())

    def test_the_moved_button_is_not_where_a_plan_made_alone_puts_it(self):
        alone = next(part for part in self.alone.parts if part.id == "TactileButton")
        shown_pins = next(part for part in self.scene["parts"] if part["id"] == "TactileButton")["pins"]
        self.assertNotEqual({pin["pin"]: pin["hole"] for pin in shown_pins},
                            {pin: hole.name for pin, hole in alone.holes.items()})

    def test_the_plan_names_no_finding_and_no_note(self):
        self.assertEqual((self.findings, self.notes), ([], []))


class TheSceneTest(unittest.TestCase):
    """D4: the keys of schema 1, the taken holes or all of them, a part's step and a join's step."""

    @classmethod
    def setUpClass(cls):
        cls.project = copied("button-light-xiao")
        cls.taken, _, _ = shown(cls.project)
        cls.every, _, _ = shown(cls.project, all_holes=True, svg=True)

    def test_the_default_answer_has_the_keys_of_schema_1_and_no_svg(self):
        self.assertEqual(list(self.taken), ["schema", "surface", "surfaces", "holes", "parts", "joins", "steps"])
        self.assertEqual((self.taken["schema"], self.taken["surface"], self.taken["surfaces"]),
                         (1, {"id": "breadboard", "kind": "breadboard", "record": "pololu-4000", "thickness_mm": 8.3, "title": "Breadboard"}, []))

    def test_with_svg_the_surface_says_its_body_as_drawn_and_a_board_with_no_record_says_none(self):
        # P1892: the half board stands for pololu-4000, so its outline is the record's body in the scene's px
        for got, want in zip(self.every["surface"]["outline"], [10.05, 3.64, 310.3, 200.31]):
            self.assertAlmostEqual(got, want, delta=0.01)
        full = shown(copied("button-light"), svg=True)[0]["surface"]
        self.assertEqual((full["record"], full["thickness_mm"], full["outline"], full["relief"]), (None, None, None, None))

    def test_with_svg_the_surface_says_its_relief_from_the_record_and_where_its_channel_and_every_hole_lie(self):
        """P2037 PR 7a-2: the sizes are the record's, the places the picture's px, and the words name what nobody verified."""
        from test_show_layout import schema_errors
        relief = self.every["surface"]["relief"]
        self.assertEqual(relief["channel"], {"y": 103.8, "width_mm": 2.2, "mouth_mm": 3.2, "depth_mm": 3.0})
        self.assertEqual({key: value for key, value in relief["holes"].items() if key != "at"},
                         {"mouth_mm": 2.1, "inside_mm": 0.93, "funnel_mm": 0.96, "depth_mm": 3.0})
        self.assertEqual(relief["corner_radius_mm"], 0)
        left, top, width, height = self.every["view_box"]
        note = svg_diagram.SvgBreadboardDiagram.NOTE_PX * self.every["svg"].count('class="note"')
        self.assertEqual(relief["table"][:3], [left, top, width])
        self.assertGreater(note, 0)
        self.assertAlmostEqual(relief["table"][3], height - note, places=2)  # the table is the picture without the note's room
        self.assertEqual(relief["words"], "Breadboard: channel mouth, hole mouth, hole inside, corners, hole depth and funnel not verified.")
        self.assertEqual(sorted(relief["holes"]["at"]), sorted(hole["at"] for hole in self.every["holes"]))  # every hole, taken or not
        taken = shown(self.project, svg=True)[0]
        self.assertEqual(taken["surface"]["relief"], relief)
        self.assertLess(len(taken["holes"]), len(relief["holes"]["at"]))
        self.assertEqual(schema_errors(taken["surface"], surface_kind.SCENE_SCHEMA["properties"]["surface"]), [])

    def test_a_projects_record_with_no_relief_facts_gives_no_relief_and_still_its_outline(self):
        project = copied("button-light-xiao")
        record = json.loads((ROOT / "parts" / "pololu-4000.json").read_text())
        record["facts"] = {}
        (project / "parts").mkdir(exist_ok=True)
        (project / "parts" / "pololu-4000.json").write_text(json.dumps(record))
        surface = shown(project, svg=True)[0]["surface"]
        self.assertIsNone(surface["relief"])
        self.assertIsNotNone(surface["outline"])

    def test_each_step_after_the_first_says_what_it_is_about_for_the_veil(self):
        """P1549: a place step holds the part's holes, a jumper step its two end holes; step 1 holds no key."""
        steps = shown(copied("button-light"))[0]["steps"]
        self.assertNotIn("spotlight", steps[0])
        self.assertEqual(steps[1]["spotlight"]["parts"], ["TactileButton"])
        self.assertEqual(steps[3]["spotlight"], {"holes": ["45b.g", "39b.g"], "parts": ["R1"]})
        self.assertEqual(steps[4]["spotlight"], {"holes": ["14t.a", "45b.f"], "parts": []})

    def test_the_svg_answer_adds_the_view_box_and_the_picture(self):
        # P1237 L3 (D15): `edits` is a key the top adds to the kind's scene (show_layout.plan_and_scene), and L4 adds `join_edits`;
        # P1579: show-layout's run adds `fingerprint` and `history`, optional keys, so the kind's own scene has neither;
        # P888: it adds `before_power` too, from `kind.before_power(read)`, so an edit's scene never repeats it
        # P1854: and `finished_words`, so a drag's scene never repeats the sentence
        self.assertEqual(list(self.every), [key for key in surface_kind.SCENE_SCHEMA["properties"] if key not in ("edits", "join_edits", "fingerprint", "history", "before_power", "finished_words")])
        self.assertEqual(len(self.every["view_box"]), 4)
        self.assertTrue(self.every["svg"].startswith("<svg"))

    def test_the_default_lists_only_the_taken_holes_and_all_holes_lists_every_one(self):
        self.assertTrue(all(hole["taken_by"] for hole in self.taken["holes"]))
        self.assertEqual(len(self.every["holes"]), 400)
        # P1237 L2: --holes all also marks the holes under a body ({"part": ID, "body": true}), which the default leaves out
        self.assertEqual([hole for hole in self.every["holes"] if hole["taken_by"] and not hole["taken_by"].get("body")],
                         self.taken["holes"])
        self.assertTrue(any(hole["taken_by"] and hole["taken_by"].get("body") is True for hole in self.every["holes"]))
        self.assertFalse(any("body" in hole["taken_by"] for hole in self.taken["holes"]))

    def test_a_part_s_hole_names_the_part_and_a_join_s_hole_names_its_step(self):
        taken = {hole["name"]: hole["taken_by"] for hole in self.taken["holes"]}
        for part in self.taken["parts"]:
            self.assertTrue(all(taken[pin["hole"]] == {"part": part["id"]} for pin in part["pins"]), part["id"])
        for join in self.taken["joins"]:
            self.assertTrue(all(taken[hole] == {"join": join["step"]} for hole in join["holes"]), join["step"])
        self.assertTrue(all(len(hole["at"]) == 2 for hole in self.taken["holes"]))

    def test_each_part_carries_the_step_that_puts_it_in_and_the_steps_count_from_1(self):
        steps = {part["id"]: part["step"] for part in self.taken["parts"]}
        self.assertEqual(steps, {wiring_steps.THE_BOARD: 1, "TactileButton": 2, "LedRed5mm": 3, "R1": 4})
        self.assertEqual([step["number"] for step in self.taken["steps"]], list(range(1, len(self.taken["steps"]) + 1)))
        self.assertTrue(all(join["kind"] == "jumper" and 1 <= len(join["ends"]) <= 2 for join in self.taken["joins"]))

    def test_each_pin_carries_the_step_that_puts_it_in(self):
        # P1503: a resistor's legs go in together, at one step, so both its pins carry it (P1464 had two steps)
        pins = {part["id"]: {pin["pin"]: pin["step"] for pin in part["pins"]} for part in self.taken["parts"]}
        self.assertEqual(pins["R1"], {"1": 4, "2": 4})
        for part in self.taken["parts"]:
            if part["id"] != "R1":
                self.assertEqual(set(pins[part["id"]].values()), {part["step"]}, part["id"])
        self.assertEqual({part["id"]: part["step"] for part in self.taken["parts"]}["R1"], 4)

    def test_a_resistor_names_the_part_whose_row_its_leg_is_in_and_no_other_part_names_one(self):
        """P1646: edit-layout refuses every resistor (resistor_not_editable), so the scene says which part R1 only moves with."""
        for name, part in (("button-light", "LedRed5mm"), ("button-light-xiao", "LedRed5mm"), ("wake-button", "WakeButton")):
            scene = shown(copied(name))[0]
            self.assertEqual({one["id"]: one["moves_with"] for one in scene["parts"] if "moves_with" in one}, {"R1": part}, name)
            r1 = next(one for one in scene["parts"] if one["id"] == "R1")  # the core says why there is no grab, in the words a pick and a hover read
            self.assertTrue(r1["words"].endswith(" · R1 moves with %s. Drag %s to move both." % (part, part)), r1["words"])
            self.assertEqual([one["id"] for one in scene["parts"] if " moves with " in one["words"]], ["R1"])

    def test_wake_button_s_resistor_carries_pin_1_at_step_6_and_pin_2_at_step_4(self):
        scene, _, _ = shown(copied("wake-button"))
        r1 = next(part for part in scene["parts"] if part["id"] == "R1")
        self.assertEqual(({pin["pin"]: pin["step"] for pin in r1["pins"]}, r1["step"]), ({"1": 6, "2": 4}, 4))


class TheBodyTest(unittest.TestCase):
    """P2037: each part carries the core's `body`, with and without --svg, and --svg adds `body_notes`, the flat parts but the board."""

    @classmethod
    def setUpClass(cls):
        project = copied("button-light")
        cls.plain, _, _ = shown(project)
        cls.drawn, _, _ = shown(project, svg=True)

    def test_the_three_parts_stand_by_their_family_and_the_board_lies_flat(self):
        for scene in (self.plain, self.drawn):
            bodies = {part["id"]: part["body"] for part in scene["parts"]}
            self.assertEqual({id_ for id_, body in bodies.items() if body["made_by"] == "family"}, {"TactileButton", "LedRed5mm", "R1"})
            self.assertEqual(bodies["board"], {"made_by": None, "declines": [{"maker": "family", "reason": "the part names no family", "missing": []}]})

    def test_the_resistor_s_family_carries_its_band_names(self):
        resistor = next(part for part in self.plain["parts"] if part["id"] == "R1")
        self.assertEqual(resistor["family"]["bands"], ["orange", "orange", "brown", "gold"])

    def test_the_notes_come_with_svg_only_and_name_no_board(self):
        self.assertNotIn("body_notes", self.plain)
        self.assertEqual(self.drawn["body_notes"], [])

    def test_the_picture_s_note_comes_as_one_sentence_with_svg_only(self):
        self.assertNotIn("picture_note", self.plain)
        painted = re.findall(r'<text [^>]*class="note"[^>]*>([^<]*)</text>', self.drawn["svg"])
        self.assertTrue(painted)
        said = self.drawn["picture_note"]
        self.assertTrue(said.startswith("The sheet's note: ") and said.endswith("."), said)
        for line in painted:
            self.assertIn(line.removesuffix("."), said)

    def test_the_note_s_sentence_doubles_no_full_stop(self):
        def said(*lines):
            return BreadboardScene.note_words(types.SimpleNamespace(NOTE_LABEL=BreadboardScene.NOTE_LABEL, notes=lambda: list(lines)))

        self.assertEqual(said("A: not verified.", "B: no top view", "wire 5 is not drawn."),
                         "The sheet's note: A: not verified; B: no top view; wire 5 is not drawn.")
        self.assertIsNone(said())

    def test_the_flat_note_is_the_core_s_words_with_the_parts_named_once_and_comes_with_svg_only(self):
        self.assertNotIn("flat_note", self.plain)
        self.assertEqual(self.drawn["flat_note"], "Flat on this screen, as its model is not shown: {parts}.")

    def test_a_resistor_with_no_bands_lies_flat_and_the_note_names_it_in_the_schema(self):
        """Review R2: a non-empty `body_notes` through the scene and its schema, with and without --svg."""
        from test_show_layout import schema_errors
        project = copied("button-light")
        circuit_file = project / "dist" / "board" / "circuit.json"
        circuit = json.loads(circuit_file.read_text())
        for element in circuit:
            if element.get("ftype") == "simple_resistor":
                element["display_resistance"] = ""  # a resistor with no value: no bands, so it lies flat
        circuit_file.write_text(json.dumps(circuit))
        plain, _, _ = shown(project)
        drawn, _, _ = shown(project, svg=True)
        for scene in (plain, drawn):
            resistor = next(part for part in scene["parts"] if part["id"] == "R1")
            self.assertIsNone(resistor["body"]["made_by"])
            self.assertEqual(resistor["body"]["declines"][0]["missing"], ["family.parameters.ohms"])
        self.assertEqual(drawn["body_notes"], [{"words": "Flat, as its shape or size is not known: {parts}.", "parts": ["R1"]}])
        for key in ("parts", "body_notes"):  # `edits` and `join_edits` are the top's keys (show_layout.plan_and_scene), not the kind's
            self.assertEqual(schema_errors(drawn[key], surface_kind.SCENE_SCHEMA["properties"][key], key), [])

    def test_a_stopped_plan_writes_no_body_and_no_note(self):
        kind = BreadboardSurfaceKind()
        with in_store():
            read = kind.read(copied("button-light"), BREADBOARD_REF)
        scene = kind.scene(read, planned_layout.PlannedLayout(None, drawing.NotDrawnError("no room", drawing.NO_HOLE_LEFT, "R1"), []), False, True)
        self.assertEqual((scene["parts"], scene["body_notes"], scene["flat_note"], scene["picture_note"]), (None, None, None, None))


class TheFindingsTest(unittest.TestCase):
    """D11: a plan that stops, a drawing that joins differently, a move not kept and a build that cannot be read."""

    def setUp(self):
        self.project = copied("button-light-xiao")

    def planned(self, layout=None, stopped=None):
        """(read, a PlannedLayout made by hand): the layout given, or what stopped it, with each end it joins differently
        from the points, as `plan_once` checks it."""
        kind = BreadboardSurfaceKind()
        with in_store():
            read = kind.read(self.project, BREADBOARD_REF)
            if stopped:
                return read, planned_layout.PlannedLayout(None, stopped, [])
            _, catalog = planned_layout.load_drawing_inputs(read)
            differs = drawing_match.DrawnNets(layout.parts, layout.jumpers, layout.geometry).differences(read.steps.points, catalog)
        return read, planned_layout.PlannedLayout(layout, None, [], layout, differs)

    def test_no_hole_left_is_a_problem_and_its_layout_keys_are_null(self):
        kind = BreadboardSurfaceKind()
        read, plan = self.planned(stopped=drawing.NotDrawnError("no room", drawing.NO_HOLE_LEFT, "R1"))
        self.assertEqual([(found.severity, found.code, found.subject) for found in kind.findings(plan)],
                         [(outcomes.PROBLEMS, drawing.NO_HOLE_LEFT, "R1")])
        scene = kind.scene(read, plan, False, True)
        self.assertEqual([scene[key] for key in ("holes", "parts", "joins", "view_box", "svg")], [None] * 5)

    def test_another_stop_could_not_run_and_a_missing_drawing_fact_names_its_record(self):
        kind = BreadboardSurfaceKind()
        _, plan = self.planned(stopped=drawing.NotDrawnError("no facts", drawing.NO_DRAWING_FACT, "Motor", "dc-motor"))
        _, bare = self.planned(stopped=drawing.NotDrawnError("no facts", drawing.NO_DRAWING_FACT, "Motor"))
        self.assertEqual([(found.severity, found.code, found.fix) for found in kind.findings(plan)],
                         [(outcomes.COULD_NOT_RUN, drawing.NO_DRAWING_FACT, drawing.NO_DRAWING_FACT.fix % "dc-motor")])
        self.assertEqual([found.fix for found in kind.findings(bare)], ["wire from the steps in breadboard.md: spark draws no layout of this circuit"])

    def test_a_planted_difference_is_one_problem_with_its_code(self):
        with in_store():
            layout = planned_layout.plan_layout(planned_layout.read_build(self.project / "requirements.json"))
        _, plan = self.planned(layout=moved(layout, 5, "29b.f"))
        self.assertEqual([(found.severity, found.code, found.subject) for found in BreadboardSurfaceKind().findings(plan)],
                         [(outcomes.PROBLEMS, NOT_JOINED, "R1 end 1")])

    def test_a_move_that_cannot_stay_is_one_note_with_its_code(self):
        build(self.project)
        edit(self.project, move("LedRed5mm", dy=-500))
        _, findings, notes = shown(self.project)
        self.assertEqual(findings, [])
        self.assertEqual([(note["subject"], note["code"]) for note in notes], [("LedRed5mm", "pin-off-holes")])
        self.assertTrue(notes[0]["sentence"].startswith("LedRed5mm: "))

    def test_a_project_with_no_build_could_not_run_with_its_code(self):
        shutil.rmtree(self.project / "dist")
        with self.assertRaises(SparkError) as raised:
            shown(self.project)
        self.assertEqual((raised.exception.code, raised.exception.status), ("not_built", outcomes.COULD_NOT_RUN))

    def test_a_requirements_file_that_cannot_be_loaded_could_not_run_with_its_code(self):
        (self.project / "requirements.json").write_text(json.dumps({"board": "no-such-board", "parts": []}))
        with self.assertRaises(SparkError) as raised:
            shown(self.project)
        self.assertIn(raised.exception.code, ("requirements_unusable", "built_from_other_requirements"))
        self.assertTrue(raised.exception.fix)


class TheJoinWithNoWayTest(unittest.TestCase):
    """P1513: a jumper that finds no way around the parts is a problem of its own, with the parts in its way named."""

    @classmethod
    def setUpClass(cls):
        cls.kind = BreadboardSurfaceKind()
        cls.project = copied("button-light-xiao")
        with in_store():
            read = cls.kind.read(cls.project, BREADBOARD_REF)
            cls.fresh = cls.kind.plan(cls.project, read)
            edits = LayoutEdits({}).with_part("breadboard", "breadboard", PartEdit("LedRed5mm", "A", "12b.j", 0))
            cls.walled = cls.kind.plan(cls.project, read, edits)
            cls.read = read
            cls.epaper_project = copied("epaper")
            read = cls.kind.read(cls.epaper_project, BREADBOARD_REF)
            edits = LayoutEdits({}).with_part("breadboard", "breadboard", PartEdit("Epaper2in9BwrMhEtLive", "D/C", "20b.j", 0))
            cls.epaper = cls.kind.plan(cls.epaper_project, read, edits)

    def no_way(self, plan):
        return [one for one in self.kind.findings(plan) if one.code == JOIN_NO_WAY]

    def test_a_fresh_plan_has_no_jumper_with_no_way(self):
        self.assertEqual(self.no_way(self.fresh), [])

    def test_the_led_in_12b_j_leaves_a_jumper_with_no_way_and_the_problem_names_the_step_its_ends_and_the_led(self):
        found = self.no_way(self.walled)
        self.assertTrue(found)
        self.assertEqual([one.severity for one in found], [outcomes.PROBLEMS] * len(found))
        self.assertTrue(any("LedRed5mm" in one.sentence for one in found), [one.sentence for one in found])
        self.assertTrue(all(one.sentence.startswith("the jumper of step %s (%s)" % (one.sentence.split()[4], one.subject)) for one in found))
        self.assertEqual(len(found), len({one.subject for one in found}))

    def test_the_scene_says_in_its_own_key_that_the_steps_still_give_the_holes_and_the_join_words_do_not(self):
        """P1717: the line under the picture is the scene's `undrawn` (only with the picture), null when every jumper is drawn; the refusal's
        words, the finding's sentence, stay as they were, because a refused move shows them while it says to pick another hole."""
        steps = sorted(int(one.sentence.split()[4]) for one in self.no_way(self.walled))
        said = "Step %d still gives its two holes, so wire it from the steps." % steps[0]
        with in_store():
            walled = self.kind.scene(self.read, self.walled, False, True)
            plain = self.kind.scene(self.read, self.walled, False, False)
            fresh = self.kind.scene(self.read, self.fresh, False, True)
        self.assertEqual((len(steps), walled["undrawn"], fresh["undrawn"]), (1, said, None))
        self.assertNotIn("undrawn", plain)
        self.assertTrue(all("still give" not in one.sentence + one.fix for one in self.no_way(self.walled)))

    def test_the_epaper_that_lies_across_the_way_to_the_rail_is_named_though_no_end_is_next_to_it(self):
        found = [one for one in self.no_way(self.epaper) if "step 10 " in one.sentence]
        self.assertEqual(len(found), 1)
        self.assertIn("Epaper2in9BwrMhEtLive", found[0].sentence)
        self.assertIn("Epaper2in9BwrMhEtLive", found[0].fix)

    def test_the_words_with_a_part_name_it_and_the_words_with_none_say_a_fix_of_their_own_in_plain_words(self):
        said, fix = join_no_way_words(4, "board D3 to R1 A", ["LedRed5mm", "R1"])
        self.assertEqual(said, "the jumper of step 4 (board D3 to R1 A) finds no way around the parts and is not drawn, because of LedRed5mm and R1")
        self.assertIn("LedRed5mm and R1", fix)
        none_said, none_fix = join_no_way_words(4, "board D3 to R1 A", [])
        self.assertNotIn("because", none_said)
        self.assertNotEqual(fix, none_fix)
        for text in (fix, none_fix):
            self.assertNotRegex(text, r"wall|body|bodies")

    def test_a_jumper_drawn_dashed_for_its_bends_is_no_problem_and_one_with_no_way_names_the_part_across_its_way(self):
        from types import SimpleNamespace as Fake
        def jumper(step, fallback, x):
            return Fake(jumper=Fake(step=step, ends=("a", "b"), holes=(Fake(x=x, y=0), Fake(x=x + 40, y=0))), path=Fake(fallback=fallback))
        across, away = BodyBox(10, -3, 20, 3), BodyBox(100, -3, 110, 3)
        scene = Fake(layout=Fake(geometry=Fake(surface=Fake(pitch=9.6))), jumpers=[jumper(1, "bends", 0), jumper(2, "no_way", 0)],
                     parts=[Fake(part=Fake(id="Across"), body=across), Fake(part=Fake(id="Away"), body=away)])
        found = NoWayJumpers(scene).findings()
        self.assertEqual([(one.code, one.subject) for one in found], [(JOIN_NO_WAY, "a to b")])
        self.assertEqual(found[0].sentence, join_no_way_words(2, "a to b", ["Across"])[0])


class TheRefusedEditsTest(unittest.TestCase):
    """P1237 L3 (D9): the kind gives a Finding per layout edit the plan did not keep, with its Code and filled fix, and
    a rebuild's note names it in the layout record."""

    def test_an_edit_on_another_edit_s_hole_is_one_finding_and_one_note(self):
        project = copied("button-light")
        keep_edits(project, ("TactileButton", "1.l", "50t.e", 90), ("LedRed5mm", "A", "50t.e", 0))
        kind = BreadboardSurfaceKind()
        with in_store():
            plan = kind.plan(project, kind.read(project, BREADBOARD_REF))
        refused = kind.refused_edits(plan)
        self.assertEqual(list(refused), ["LedRed5mm"])
        self.assertEqual((refused["LedRed5mm"].severity, refused["LedRed5mm"].code, refused["LedRed5mm"].fix),
                         (outcomes.PROBLEMS, "hole_taken", "pick a free hole: 50t.e holds TactileButton A"))
        self.assertEqual([(note["subject"], note["code"]) for note in kind.notes(plan)], [("LedRed5mm", "hole_taken")])
        self.assertEqual(kind.notes(plan)[0]["sentence"], "LedRed5mm: your layout edit is not kept, so spark placed it: "
                         "pick a free hole: 50t.e holds TactileButton A")

    def test_a_broken_record_read_by_the_kind_could_not_run_with_its_filled_fix(self):
        project = copied("button-light")
        (project / ".spark").mkdir()
        (project / ".spark" / "layout-edits.json").write_text("[]")
        kind = BreadboardSurfaceKind()
        with in_store(), self.assertRaises(SparkError) as raised:
            kind.plan(project, kind.read(project, BREADBOARD_REF))
        self.assertEqual((raised.exception.code, raised.exception.status), ("layout_record_unreadable", outcomes.COULD_NOT_RUN))
        self.assertEqual(raised.exception.fix, "move .spark/layout-edits.json aside, and spark plans without your edits: "
                         ".spark/layout-edits.json is no object")

    def test_edits_given_to_the_plan_stand_for_the_record_in_the_folder(self):
        project = copied("button-light")
        kind = BreadboardSurfaceKind()
        edits = LayoutEdits({}).with_part("breadboard", "breadboard", PartEdit("TactileButton", "1.l", "50t.e", 90))
        with in_store():
            plan = kind.plan(project, kind.read(project, BREADBOARD_REF), edits)
        self.assertEqual(plan.edits, (PartEdit("TactileButton", "1.l", "50t.e", 90),))
        self.assertEqual(kind.refused_edits(plan), {})


class TheJoinWaysTest(unittest.TestCase):
    """P1573: `join_ways(plan)` is {step: the points of the jumper's path} of the scene the plan makes, so a join whose holes stay
    and whose route changes is told apart; a stopped plan has none, and the plan's scene is made once."""

    @classmethod
    def setUpClass(cls):
        cls.project = copied("button-light-xiao")
        cls.kind = BreadboardSurfaceKind()
        with in_store():
            cls.read = cls.kind.read(cls.project, BREADBOARD_REF)
            cls.before = cls.kind.plan(cls.project, cls.read)
            edits = LayoutEdits({}).with_part("breadboard", "breadboard", PartEdit("LedRed5mm", "A", "20b.f", 0))
            cls.after = cls.kind.plan(cls.project, cls.read, edits)

    def test_a_moved_led_reroutes_the_jumpers_of_steps_5_6_8_and_9(self):
        before, after = self.kind.join_ways(self.before), self.kind.join_ways(self.after)
        self.assertEqual(sorted(before), sorted(after))
        self.assertEqual([step for step in sorted(before) if before[step] != after[step]], [5, 6, 8, 9])
        self.assertTrue(all(before[step] for step in before))

    def test_a_stopped_plan_has_no_ways(self):
        stopped = planned_layout.PlannedLayout(None, drawing.NotDrawnError("no room", drawing.NO_HOLE_LEFT, "R1"), [])
        self.assertEqual(self.kind.join_ways(stopped), {})

    def test_the_default_kind_has_no_ways(self):
        self.assertEqual(surface_kind.SurfaceKind().join_ways(self.before), {})

    def test_the_ways_are_those_of_the_scene_the_picture_draws(self):
        with in_store():
            scene = self.kind.json_scene.maker.make(self.before.layout)
        self.assertEqual(self.kind.join_ways(self.before), {one.jumper.step: tuple(map(tuple, one.path.points)) for one in scene.jumpers})

    def test_one_plan_makes_its_scene_once_for_the_ways_and_the_picture(self):
        real = self.kind.json_scene.maker

        class Counting:
            made = 0

            def make(self, layout):
                self.made += 1
                return real.make(layout)

        counting = Counting()
        kind = BreadboardSurfaceKind(BreadboardJsonScene(maker=counting))
        with in_store():
            kind.join_ways(self.after)
            kind.scene(self.read, self.after, False, True)
            kind.join_ways(self.after)
        self.assertEqual(counting.made, 1)


class TheFreshPlanTest(unittest.TestCase):
    def test_a_second_plan_of_the_same_project_gives_its_own_scene(self):
        project, kind = copied("button-light-xiao"), BreadboardSurfaceKind()
        with in_store():
            read = kind.read(project, BREADBOARD_REF)
            first, second = kind.plan(project, read), kind.plan(project, read)
            self.assertIsNot(kind.json_scene.made(first.layout), kind.json_scene.made(second.layout))
            self.assertEqual(kind.join_ways(first), kind.join_ways(second))


class TheStoredBodyTest(unittest.TestCase):
    """P2037 PR 2b-1: a board record that keeps a model gives the board a stored body: facts and seat, no path and no file's bytes."""

    def test_a_board_that_keeps_a_model_is_stored_and_the_scene_holds_no_path_and_no_base64(self):
        project, store = copied("button-light-xiao"), tempfile.mkdtemp()
        sha = made_up_glb.keep_model(project, store)
        with mock.patch.dict(os.environ, {"SPARK_HOME": store}):
            kind = BreadboardSurfaceKind()
            read = kind.read(project, BREADBOARD_REF)
            scene = kind.scene(read, kind.plan(project, read), False, True)
        board = next(part for part in scene["parts"] if part["id"] == "board")
        self.assertEqual((board["body"]["made_by"], board["body"]["declines"]), ("stored", []))
        self.assertEqual(board["body"]["model"]["sha256"], sha)
        self.assertEqual(board["body"]["model"]["part_id"], "xiao-esp32-c6-fresh")  # the record's id, which show-model takes, not the scene's part id "board"
        self.assertEqual((board["body"]["seat"]["lift_mm"], board["body"]["seat"]["turn_deg"]), (0, board["turn"] % 360))  # the frame's half turn and the model's cancel
        self.assertEqual([each["name"] for each in board["body"]["not_verified"]], ["thickness_mm", "shield_height_mm"])
        others = [part["body"] for part in scene["parts"] if part["id"] != "board"]
        self.assertTrue(others and all(body["declines"] == [] or body["made_by"] is None for body in others))
        text = json.dumps(scene)
        self.assertNotIn("rough.glb", text)
        self.assertNotIn("base64", text)
        self.assertIn("board thickness and shield height not verified", json.dumps(scene["body_notes"]))

    def test_a_record_with_a_new_models_block_is_refused_until_the_next_build_and_the_refusal_says_so(self):
        project, store = copied("button-light-xiao"), tempfile.mkdtemp()
        made_up_glb.keep_model(project, store, restamp=False)  # what the person did: the block, and no build yet
        with mock.patch.dict(os.environ, {"SPARK_HOME": store}), self.assertRaises(SparkError) as refused:
            BreadboardSurfaceKind().read(project, BREADBOARD_REF)
        self.assertIn("xiao-esp32-c6-fresh", str(refused.exception))
        self.assertIn("differs", str(refused.exception))
        self.assertIn("build again in the project folder: `check_spine.py requirements.json --keep .`", str(refused.exception))

    def test_a_part_gets_its_own_record_by_id_whatever_the_order_of_the_layout(self):
        project, store = copied("button-light-xiao"), tempfile.mkdtemp()
        made_up_glb.keep_model(project, store)
        with mock.patch.dict(os.environ, {"SPARK_HOME": store}):
            kind = BreadboardSurfaceKind()
            read = kind.read(project, BREADBOARD_REF)
            plan = kind.plan(project, read)
            parts = list(plan.layout.parts)
            reversed_plan = plan._replace(layout=plan.layout._replace(parts=parts[::-1])) if hasattr(plan.layout, "_replace") else None
            if reversed_plan is None:
                self.skipTest("the layout is no namedtuple")
            scene = kind.scene(read, reversed_plan, False, True)
        made = {part["id"]: part["body"]["made_by"] for part in scene["parts"]}
        self.assertEqual(made["board"], "stored")
        self.assertNotIn("stored", [by for part_id, by in made.items() if part_id != "board"])

    def test_a_board_that_keeps_none_is_not_stored(self):
        scene, _, _ = shown(copied("button-light-xiao"), svg=True)
        self.assertNotIn("stored", [part["body"]["made_by"] for part in scene["parts"]])


class TheRendererTest(unittest.TestCase):
    def test_the_renderer_draws_the_picture_with_the_sheet_s_svg_renderer(self):
        self.assertIs(BreadboardJsonScene().picture, planned_layout.DRAWING_RENDERERS[1])


if __name__ == "__main__":
    unittest.main()
