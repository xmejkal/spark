"""
P1500 S1b PR 1, P1359 S2 PR 2, P1501 S3a: the perfboard as a `SurfaceKind`. `show-layout --surface perfboard` places each part of
the build on the pads as data, and joins each point by solder trails: its holes and joins, a step for the board, one for each
part and one for each trail and each jumper (P1502: a connection with no way is a jumper on the back face), the same-pins check and the six assumptions. A part edit on it is
kept (P1527), or refused by the place check's code, a plan that stops is a problem or could-not-run, a project not built is refused, the breadboard build is not stopped by its entry, and a board whose record is gone is
refused, not crashed on.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_perfboard_kind
"""

import contextlib
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ElementTree
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import layout  # noqa: E402
from spark.breadboard import drawing, planned_layout  # noqa: E402
from spark.layout import surface_kind  # noqa: E402
from platform_base.core.codes import BAD_ARGUMENT  # noqa: E402
from platform_base.core.errors import SparkError  # noqa: E402
from spark.layout.edit_layout import EditLayout, save, why_not_standing  # noqa: E402
from spark.layout.show_layout import ShowLayout  # noqa: E402
from spark.layout.kind_for import SURFACE_KINDS, surface_of  # noqa: E402
from spark.layout.layout_edits import JoinEdit, LayoutEdits, PartEdit, SurfaceEdits, scene_join_edits  # noqa: E402
from spark.layout.surface_kind import SurfaceRef  # noqa: E402
from platform_base.core.outcomes import COULD_NOT_RUN  # noqa: E402
from spark.layout.layout_codes import HOLE_TAKEN, NO_TRAIL_THROUGH, LayoutError  # noqa: E402
from spark.layout.placement import NotHereResult  # noqa: E402
from spark.breadboard.spacing import BodyBox  # noqa: E402
from spark.perfboard.part_labels import PartLabels  # noqa: E402
from spark.perfboard.perfboard_planner import BODY_GAP_PX  # noqa: E402
from spark.perfboard.perfboard_kind import PerfboardPlan, PerfboardSurfaceKind  # noqa: E402
from spark.perfboard.svg_perfboard import COLORS  # noqa: E402
from test_show_layout import schema_errors  # noqa: E402

DATA = ROOT / "tests" / "data"
RECORD_ID = "dfrobot-fit0193"
GONE_ID = "gone-board"  # an id that no project, shelf or library holds


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}), contextlib.redirect_stdout(out), \
            contextlib.redirect_stderr(err):
        code = layout.main(argv)
    return code, out.getvalue(), err.getvalue()


def project_with_a_perfboard(surfaces=None, with_record=True):
    """A scratch copy of button-light, the board's record in its parts/ and the layout record naming the perfboard."""
    project = Path(tempfile.mkdtemp()) / "button-light"
    shutil.copytree(DATA / "breadboard" / "button-light", project)
    if with_record:
        (project / "parts").mkdir(exist_ok=True)
        shutil.copy(ROOT / "parts" / (RECORD_ID + ".json"), project / "parts")
    held = RECORD_ID if with_record else GONE_ID  # P1528: the library holds RECORD_ID now, so a record "gone" is an id nobody holds
    save(project, LayoutEdits({"perfboard": SurfaceEdits("perfboard", held, ())} if surfaces is None else surfaces))
    return project


def assumptions_with_colour(**change):
    """The assumptions of show-layout on a project whose perfboard record has `board_colour` set to `change["value"]`, or without the fact (no argument)."""
    project = project_with_a_perfboard()
    path = project / "parts" / (RECORD_ID + ".json")
    record = json.loads(path.read_text())
    if change:
        record["facts"]["board_colour"]["value"] = change["value"]
    else:
        del record["facts"]["board_colour"]
    path.write_text(json.dumps(record))
    code, out, _ = run_cli(["show", "--project", str(project), "--surface", "perfboard", "--json"])
    assert code == 0, out
    return json.loads(out)["assumptions"]


class TheColourAssumptionTest(unittest.TestCase):
    """P1522: a record that states no colour, or one spark has no look for, is drawn green, and show-layout says so as one assumption more."""

    def test_the_fit0193_states_black_so_it_keeps_the_six_and_the_leds_mark(self):
        self.assertEqual(len(assumptions_with_colour(value="black solder mask")), 7)  # the six, and the LED's mark (P1538)

    def test_a_record_without_the_fact_gets_a_seventh_that_says_the_board_is_drawn_green(self):
        said = assumptions_with_colour()
        self.assertEqual(len(said), 8)
        self.assertEqual(said[6], "the board is drawn green: its record states no board_colour that spark can read")

    def test_a_colour_with_no_look_gets_a_seventh_that_names_the_colour(self):
        for value in ("red solder mask", "matte black"):
            with self.subTest(value=value):
                said = assumptions_with_colour(value=value)
                self.assertEqual(len(said), 8)
                self.assertEqual(said[6], "the board is drawn green: spark has no look for its record's board_colour '%s'" % value)

    def test_a_value_that_is_no_string_or_is_blank_is_no_colour_spark_can_read(self):
        for value in (7, {}, ["black"], "", "   "):
            with self.subTest(value=value):
                self.assertEqual(assumptions_with_colour(value=value)[6:7], ["the board is drawn green: its record states no board_colour that spark can read"])

    def test_a_look_the_kind_knows_is_not_assumed_whatever_its_case(self):
        self.assertEqual(len(assumptions_with_colour(value="Green matte")), 7)

    def test_the_kind_counts_it_on_a_plan_that_stopped_and_without_the_picture(self):
        kind = PerfboardSurfaceKind()
        project = project_with_a_perfboard()
        read = kind.read(project, SurfaceRef("perfboard", "perfboard", RECORD_ID))
        stopped = PerfboardPlan(read, (), None, LayoutError("no room", "part_does_not_fit", "R1"), None)
        self.assertEqual(len(kind.assumptions(stopped)), 6)
        no_colour = read._replace(board=read.board.__class__(read.board.holes, read.board.record, read.board.name, read.board.grid, read.board.body))
        self.assertEqual(len(kind.assumptions(stopped._replace(read=no_colour))), 7)


class TheMarkAssumptionTest(unittest.TestCase):
    """P1538: only a mark that its record does not call verified is an assumption."""

    @staticmethod
    def said(verified):
        part = SimpleNamespace(id="L1", holes={"C": 1}, name_of=lambda pin: "K", record={"name": "An LED", "marks": {"K": "the flat", "verified": verified}})
        return PerfboardSurfaceKind._mark_assumptions(SimpleNamespace(layout=SimpleNamespace(parts=[part])))

    def test_an_unverified_mark_is_said_and_a_verified_one_is_not(self):
        self.assertEqual(self.said(False), ["the flat of An LED is by its K pin as its datasheet's drawing shows it, and nobody checked it on the part"])
        self.assertEqual(self.said(True), [])


class TheShowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.project = project_with_a_perfboard()
        cls.code, out, _ = run_cli(["show", "--project", str(cls.project), "--surface", "perfboard", "--holes", "all", "--json"])
        cls.envelope = json.loads(out)
        cls.data = cls.envelope["data"]

    def test_each_part_of_the_build_is_on_its_pads_and_each_connection_has_a_trail(self):
        data = self.data
        self.assertEqual((self.code, self.envelope["status"]), (0, "ok"))
        self.assertEqual((len(data["holes"]), len(data["joins"]), data["edits"]), (1004, 5, []))
        self.assertEqual([(join["kind"], join["step"]) for join in data["joins"]], [("bare-wire", number) for number in range(6, 11)])
        self.assertEqual([part["id"] for part in data["parts"]], ["board", "TactileButton", "LedRed5mm", "R1"])
        taken = {hole["name"]: hole["taken_by"] for hole in data["holes"]}
        self.assertEqual((taken["a1"], taken["a12"], taken["d19"], taken["a28"]),
                         ({"part": "board"}, {"part": "TactileButton"}, {"part": "LedRed5mm"}, {"part": "R1"}))
        self.assertEqual(taken["+30"], None)
        self.assertEqual(data["holes"][0], {"name": "a1", "group": "a1", "at": [20.976, 21.732], "taken_by": {"part": "board"}})

    def test_a_perfboard_names_what_to_check_before_power_as_the_breadboard_does(self):
        """P888: the items read the design's parts and supplies, never the surface, so the board's key is the build's."""
        from spark.breadboard import sheet
        held = sheet.wiring_data(self.project / "requirements.json").before_power
        self.assertEqual(self.data["before_power"], held.as_data())
        self.assertTrue(held.items)

    def test_the_surface_is_the_one_with_its_record_and_each_part_has_its_step_after_the_perfboard_s(self):
        self.assertEqual(self.data["surface"], {"id": "perfboard", "kind": "perfboard", "record": RECORD_ID, "title": "ProtoBoard Pro (100x75mm)"})
        steps = self.data["steps"]
        self.assertEqual([step["number"] for step in steps], list(range(1, 11)))
        self.assertEqual(steps[0]["words"], (
            "Lay the perfboard ProtoBoard Pro (100x75mm) on the bench, front face up: "
            "rows a to z from the top, columns 1 to 36 from the left."))
        self.assertEqual(steps[2]["words"], "Put TactileButton, a 6x6 mm tactile push button: A in pads a12 and a15, B in pads c12 and c15.")
        self.assertEqual([(part["id"], part["step"], {pin["step"] for pin in part["pins"]}) for part in self.data["parts"]],
                         [("board", 2, {2}), ("TactileButton", 3, {3}), ("LedRed5mm", 4, {4}), ("R1", 5, {5})])
        self.assertEqual(steps[5]["words"], "Solder a trail on the back face from pad c12 (TactileButton B) to pad o10 (board GND), "
                                            "turning at pad o12. Lay a tinned wire under it.")

    def test_each_step_after_the_first_says_what_it_is_about_for_the_veil(self):
        """P1631: the perfboard's steps carry `spotlight` as the breadboard's do: a part's step its pads and the part, a trail's step its pads."""
        steps = {step["number"]: step for step in self.data["steps"]}
        self.assertNotIn("spotlight", steps[1])
        self.assertEqual(steps[3]["spotlight"], {"holes": ["a12", "c12", "a15", "c15"], "parts": ["TactileButton"]})
        self.assertEqual(steps[6]["spotlight"]["parts"], [])
        self.assertEqual(steps[6]["spotlight"]["holes"][0], "c12")

    def test_a_link_inside_a_part_that_two_trails_reach_is_listed_on_the_part_and_said_by_the_later_trail_s_step(self):
        """P1540: the button joins c12 and c15 inside it, step 6's trail ends on c12 and step 7's on c15; its other pair has one trail only."""
        parts = {part["id"]: part for part in self.data["parts"]}
        self.assertEqual(parts["TactileButton"]["links"], [{"holes": ["c15", "c12"], "ends": ["TactileButton B", "TactileButton B"], "step": 7, "source": "joined_pins"}])
        self.assertEqual([part["id"] for part in parts.values() if "links" in part], ["TactileButton"])
        steps = {step["number"]: step["words"] for step in self.data["steps"]}
        self.assertIn(" TactileButton joins pads c15 and c12 inside it, so this trail reaches GND through step 6's trail. Keep TactileButton in place.", steps[7])
        self.assertNotIn("inside it", " ".join(words for number, words in steps.items() if number != 7))

    def test_a_trail_lists_the_tight_pads_it_makes_and_its_step_names_each(self):
        joins = {join["step"]: join for join in self.data["joins"]}
        self.assertEqual([joins[step]["tight"] for step in (6, 7, 9)], [[], [], []])
        self.assertEqual(joins[8]["tight"], [{"hole": "d11", "beside_hole": "d12"}])
        self.assertEqual(joins[10]["tight"], [{"hole": "d14", "beside_hole": "d15"}])
        steps = {step["number"]: step["words"] for step in self.data["steps"]}
        self.assertTrue(steps[8].endswith(" Pad d11 sits next to the GND trail at d12: solder it small and check for a bridge."))
        self.assertTrue(steps[10].endswith(" Pad d14 sits next to the GND trail at d15: solder it small and check for a bridge."))
        self.assertNotIn("sits next to", steps[6] + steps[7] + steps[9])

    def test_a_trail_under_a_part_says_so_by_the_part_s_id_and_one_that_runs_under_none_says_nothing(self):
        steps = {step["number"]: step["words"] for step in self.data["steps"]}
        self.assertIn(" Lay a tinned wire under it. It runs under TactileButton and LedRed5mm. Pad d14", steps[10])  # P1563: not under board, its own end
        self.assertNotIn("It runs under", steps[6] + steps[7] + steps[8] + steps[9])  # step 7 only leaves the LED's own pin (P1563)

    def test_the_scene_meets_the_schema_and_lists_the_other_surface(self):
        self.assertEqual(schema_errors(self.data, surface_kind.SCENE_SCHEMA), [])
        self.assertEqual(self.data["surfaces"], ["breadboard"])

    def test_the_one_note_names_the_tight_pads_and_the_assumptions_are_seven(self):
        self.assertEqual(self.envelope["notes"], [{"subject": "perfboard", "code": "tight_pads", "sentence":
                         "4 tight pads, in steps 8 and 10: each step names the pad to solder small and check for a bridge."}])
        self.assertEqual(len(self.envelope["assumptions"]), 7)
        self.assertEqual(self.envelope["assumptions"][6], "the flat of the rim of Kingbright L-7113ID 5 mm red LED is by its K pin as its "
                         "datasheet's drawing shows it, and nobody checked it on the part")
        self.assertIn("a body's size is its drawing's box", self.envelope["assumptions"][3])
        self.assertIn("a trail keeps one free pad from another net's trail where it can", self.envelope["assumptions"][4])
        self.assertIn("a longer trail, and every ground, power or unknown trail, is a bare wire", self.envelope["assumptions"][5])

    def test_the_text_view_lists_each_part_on_its_pads_and_each_trail(self):
        code, out, _ = run_cli(["show", "--project", str(self.project), "--surface", "perfboard"])
        self.assertEqual(code, 0)
        self.assertIn("perfboard: 4 parts, 5 joins, 118 holes taken", out)
        self.assertIn("  TactileButton, not turned: A in a12, B in c12, 1.r in a15, 2.r in c15", out)
        self.assertIn("  step 6, TactileButton B to board GND: c12, d12, e12, f12, g12, h12, i12, j12, k12, l12, m12, n12, o12, o11, o10", out)

    def test_with_svg_the_picture_holds_the_board_its_parts_and_a_dot_on_each_pin(self):
        code, out, _ = run_cli(["show", "--project", str(self.project), "--surface", "perfboard", "--svg", "--json"])
        data = json.loads(out)["data"]
        self.assertEqual(code, 0)
        self.assertEqual(data["view_box"], [-14, -24, 811.906, 361.785])
        self.assertTrue(data["svg"].startswith("<svg"))
        self.assertEqual(data["svg"].count('class="part"'), 4)
        self.assertEqual(data["svg"].count("data-pin="), 80)
        self.assertEqual(data["svg"].count("data-step="), 11)  # the 5 trails on each face, and the one part-link (P1540)
        self.assertEqual(schema_errors(data, surface_kind.SCENE_SCHEMA), [])
        # P2037: the 3D bodies are the breadboard's; a perfboard writes no body and says null for the notes
        self.assertIsNone(data["body_notes"])
        self.assertIsNone(data["flat_note"])
        self.assertIsNone(data["picture_note"])
        self.assertEqual([part for part in data["parts"] if "body" in part], [])

    def test_each_part_has_a_pill_that_covers_no_pin_no_ring_of_a_trail_and_no_other_label_and_a_part_with_no_free_place_has_a_leader(self):
        # P1537: the label's words are the part's caption words (the record's name, else the id), on the canvas's dark pill; the button's and the LED's long names find no free pads near them
        code, out, _ = run_cli(["show", "--project", str(self.project), "--surface", "perfboard", "--holes", "all", "--svg", "--json"])
        data = json.loads(out)["data"]
        at = {hole["name"]: hole["at"] for hole in data["holes"]}
        pads = {tuple(at[pin["hole"]]) for part in data["parts"] for pin in part["pins"]} | {tuple(at[name]) for join in data["joins"] for name in join["holes"]}
        labels = {part["id"]: part["label"] for part in data["parts"]}
        self.assertEqual(sorted(labels), ["LedRed5mm", "R1", "TactileButton", "board"])
        self.assertEqual([labels[name]["words"] for name in ("LedRed5mm", "R1")], ["Kingbright L-7113ID 5 mm red LED", "R1"])
        reach = PartLabels.PIN_REACH  # the pill keeps at least a pin's reach from every pad, a trail's ring's more
        for name, label in labels.items():
            x, y, width, height = label["box"]
            with self.subTest(part=name):
                self.assertFalse([pad for pad in pads if x - reach <= pad[0] <= x + width + reach and y - reach <= pad[1] <= y + height + reach])
                for other, one in labels.items():
                    ox, oy, ow, oh = one["box"]
                    self.assertTrue(other == name or x >= ox + ow or ox >= x + width or y >= oy + oh or oy >= y + height)
        self.assertEqual({name: label["leader"] is not None for name, label in labels.items()},
                         {"board": False, "TactileButton": True, "LedRed5mm": True, "R1": False})
        self.assertEqual(schema_errors(data, surface_kind.SCENE_SCHEMA), [])

    def test_a_label_is_drawn_as_a_pill_and_its_words_by_the_part_so_the_viewer_shows_it_with_its_part(self):
        code, out, _ = run_cli(["show", "--project", str(self.project), "--surface", "perfboard", "--svg", "--json"])
        root = ElementTree.fromstring(json.loads(out)["data"]["svg"])
        svg = "{http://www.w3.org/2000/svg}"
        label = [one for one in root.iter() if one.get("class") == "label"]
        self.assertEqual(sorted(one.tag.replace(svg, "") for one in label), ["rect"] * 4 + ["text"] * 4)
        self.assertEqual({(one.get("fill") if one.tag == svg + "rect" else None) for one in label} - {None}, {"#15181D"})
        self.assertEqual(sorted(one.get("data-part") for one in label if one.tag == svg + "rect"), ["LedRed5mm", "R1", "TactileButton", "board"])
        self.assertEqual({one.get("data-part") for one in root.iter() if one.get("class") == "leader"}, {"LedRed5mm", "TactileButton"})
        self.assertEqual({(one.get("class"), one.get("opacity")) for one in root.iter() if one.get("class") in ("label", "leader")},
                         {("label", "0"), ("leader", "0")})  # hidden until a viewer shows them
        self.assertFalse([one for one in root.iter() if one.tag == svg + "g" and one.get("class") in ("label", "leader")])  # no group: the picker takes g[data-part]
        self.assertFalse([one for one in label if one.get("data-step")])

    def test_the_breadboard_scene_of_the_same_project_lists_the_perfboard(self):
        code, out, _ = run_cli(["show", "--project", str(self.project), "--json"])
        self.assertEqual((code, json.loads(out)["data"]["surfaces"]), (0, ["perfboard"]))

    def test_a_second_perfboard_works_through_its_entry_s_kind(self):
        project = project_with_a_perfboard({"perfboard-2": SurfaceEdits("perfboard", RECORD_ID, ())})
        code, out, _ = run_cli(["show", "--project", str(project), "--surface", "perfboard-2", "--json"])
        data = json.loads(out)["data"]
        self.assertEqual((code, data["surface"]), (0, {"id": "perfboard-2", "kind": "perfboard", "record": RECORD_ID, "title": "ProtoBoard Pro (100x75mm)"}))
        self.assertEqual(data["surfaces"], ["breadboard"])


class TheRefusalsTest(unittest.TestCase):
    def test_a_surface_with_no_entry_is_unknown_and_the_fix_names_layout_py_add(self):
        project = project_with_a_perfboard({})
        code, out, _ = run_cli(["show", "--project", str(project), "--surface", "perfboard", "--json"])
        found = json.loads(out)["unchecked"][0]
        self.assertEqual((code, found["code"]), (2, "unknown_surface"))
        self.assertIn("layout.py add", found["fix"])

    def test_a_board_whose_record_is_gone_is_refused_by_its_code_by_show_and_by_edit(self):
        project = project_with_a_perfboard(with_record=False)
        for argv in (["show", "--surface", "perfboard"],
                     ["edit", "--surface", "perfboard", "--part", "TactileButton", "--pin", "1.l", "--hole", "a1", "--dry-run"]):
            with self.subTest(verb=argv[0]):
                code, out, _ = run_cli(argv[:1] + ["--project", str(project)] + argv[1:] + ["--json"])
                self.assertEqual((code, json.loads(out)["unchecked"][0]["code"]), (2, "no_such_part"))

    def test_a_record_that_is_no_json_is_refused_by_its_code_not_a_crash(self):
        project = project_with_a_perfboard()
        (project / "parts" / (RECORD_ID + ".json")).write_text("{ not json")
        code, out, _ = run_cli(["show", "--project", str(project), "--surface", "perfboard", "--json"])
        self.assertEqual((code, json.loads(out)["unchecked"][0]["code"]), (2, "part_contract_broken"))

    def test_the_breadboard_build_plans_as_before_with_a_perfboard_entry_in_the_record(self):
        project = project_with_a_perfboard()
        plain = Path(tempfile.mkdtemp()) / "button-light"
        shutil.copytree(DATA / "breadboard" / "button-light", plain)
        def read(folder):
            return planned_layout.read_build(folder / "requirements.json")

        planned = planned_layout.plan_in(read(project), project)
        before = planned_layout.plan_in(read(plain), plain)
        self.assertEqual(planned.planned.stopped, None)
        self.assertEqual(planned.planned.layout.parts, before.planned.layout.parts)


class TheUnbuiltProjectTest(unittest.TestCase):
    """Choice A (delegated, the PO can change it): a perfboard view needs the build, so a project not built with --keep is
    refused as the breadboard refuses it; the board's record is read first, so a missing record is named first."""

    def empty_project(self, with_record=True):
        project = Path(tempfile.mkdtemp()) / "unbuilt"
        project.mkdir()
        if with_record:
            (project / "parts").mkdir()
            shutil.copy(ROOT / "parts" / (RECORD_ID + ".json"), project / "parts")
        save(project, LayoutEdits({"perfboard": SurfaceEdits("perfboard", RECORD_ID if with_record else GONE_ID, ())}))
        return project

    def test_a_project_that_is_not_built_is_refused_with_the_build_s_own_code_and_no_bare_board(self):
        code, out, _ = run_cli(["show", "--project", str(self.empty_project()), "--surface", "perfboard", "--json"])
        envelope = json.loads(out)
        self.assertEqual((code, envelope["status"], envelope["data"]), (2, "could-not-run", None))
        self.assertEqual(envelope["unchecked"][0]["code"], "not_built")

    def test_a_missing_record_is_named_before_the_unbuilt_project(self):
        code, out, _ = run_cli(["show", "--project", str(self.empty_project(with_record=False)), "--surface", "perfboard", "--json"])
        self.assertEqual((code, json.loads(out)["unchecked"][0]["code"]), (2, "no_such_part"))


class TheCrowdedBoardTest(unittest.TestCase):
    """A board of 31 by 10 pads: every part fits, and one connection has no way of pads left, so it gets a jumper."""

    @classmethod
    def setUpClass(cls):
        project = project_with_a_perfboard()
        record_path = project / "parts" / (RECORD_ID + ".json")
        record = json.loads(record_path.read_text())
        record.pop("body_mm", None)
        record["facts"]["holes"]["value"] = {"grid": dict(record["facts"]["holes"]["value"]["grid"], columns=31, rows=10), "rails": []}
        record_path.write_text(json.dumps(record))
        cls.code, out, _ = run_cli(["show", "--project", str(project), "--surface", "perfboard", "--svg", "--json"])
        cls.envelope = json.loads(out)

    def test_the_back_face_shows_the_jumper_whole_with_two_tips_and_no_part_picture_over_its_end_under_the_board(self):
        """P1385: the end j18 lies under the dev board, which the front face hides; the back face draws no part, so the arc and its tip show."""
        back = ElementTree.fromstring(self.envelope["data"]["svg"]).findall("{http://www.w3.org/2000/svg}g")[1]
        self.assertEqual(back.get("data-face"), "back")
        jumper, = [one for one in back.findall("{http://www.w3.org/2000/svg}g") if one.get("class") == "jumper" and one.get("data-step") == "10"]
        self.assertEqual(len(jumper.findall("{http://www.w3.org/2000/svg}path")), 1)
        self.assertEqual(len(jumper.findall("{http://www.w3.org/2000/svg}line")), 2)
        self.assertEqual([one for one in back.iter("{http://www.w3.org/2000/svg}g") if one.get("class") == "part"], [])

    def test_only_a_jumper_join_has_a_color_and_it_is_the_front_face_s_own_jumper_color(self):
        """P1697: one source, `svg_perfboard.COLORS`; a trail has none, the App draws it by its kind; a plan that stopped has none."""
        joins = [SimpleNamespace(step=step, kind=kind) for step, kind in ((1, "bare-wire"), (2, "bridge"), (3, "jumper"))]
        kind = PerfboardSurfaceKind()
        self.assertEqual(kind.join_colors(SimpleNamespace(layout=SimpleNamespace(joins=joins))), {3: COLORS["jumper"]})
        self.assertEqual(kind.join_colors(SimpleNamespace(layout=None)), {})

    def test_a_connection_with_no_way_is_a_jumper_and_the_check_passes(self):
        self.assertEqual((self.code, self.envelope["status"], self.envelope["problems"]), (0, "ok", []))
        joins = self.envelope["data"]["joins"]
        self.assertEqual(len(joins), 5)
        self.assertEqual({key: joins[-1][key] for key in ("kind", "holes", "ends", "step")},
                         {"kind": "jumper", "holes": ["a25", "j18"], "ends": ["TactileButton A", "board D3"], "step": 10})
        self.assertEqual(self.envelope["data"]["steps"][-1],
                         {"number": 10, "words": "Solder an insulated wire on the back face from the joint at pad a25 "
                                                 "(TactileButton A) to the joint at pad j18 (board D3).",
                          "spotlight": {"holes": ["a25", "j18"], "parts": []}})  # P1631: the perfboard's steps carry the spotlight
        self.assertEqual(len(self.envelope["data"]["parts"]), 4)


class TheTrailSpacingTest(unittest.TestCase):
    """P1523: the setting `perfboard-trail-spacing` reaches a person as `--trail-spacing` on show-layout and edit-layout, for one
    run, declared once in the kind's `settings`: strict gives another plan than the default, a breadboard refuses the flag."""

    @classmethod
    def setUpClass(cls):
        cls.project = project_with_a_perfboard()

    def show(self, *flags, surface="perfboard"):
        code, out, _ = run_cli(["show", "--project", str(self.project), "--surface", surface, "--json", *flags])
        return code, json.loads(out)

    def test_the_kind_declares_the_setting_with_its_members_and_default_and_a_breadboard_declares_none(self):
        setting, = PerfboardSurfaceKind.settings
        self.assertEqual((setting.name, setting.members, setting.default), ("trail-spacing", ("close", "one-free-pad", "strict"), "one-free-pad"))
        self.assertEqual([one.name for one in SURFACE_KINDS["breadboard"].settings], ["track-routing"])  # P1559: its one setting
        self.assertIs(SURFACE_KINDS["breadboard"]().with_settings({}).__class__, SURFACE_KINDS["breadboard"])

    def test_the_flag_is_built_from_the_declaration_on_both_verbs_and_takes_the_three_members(self):
        for operation in (ShowLayout, EditLayout):
            with self.subTest(operation.name):
                flag, = [one for one in operation.arguments if one.flags == ("--trail-spacing",)]
                self.assertEqual((flag.dest, flag.choices, flag.default), ("trail_spacing", ("close", "one-free-pad", "strict"), None))

    def test_strict_gives_another_plan_than_the_default_one_jumper_no_tight_pad_and_its_own_note(self):
        _, default = self.show()
        code, strict = self.show("--trail-spacing", "strict")
        self.assertEqual((code, strict["status"], strict["problems"]), (0, "ok", []))
        self.assertEqual([join["kind"] for join in default["data"]["joins"]], ["bare-wire"] * 5)
        self.assertEqual([join["kind"] for join in strict["data"]["joins"]], ["bare-wire"] * 4 + ["jumper"])
        self.assertEqual(strict["notes"], [{"subject": "perfboard", "code": "trail_spacing", "sentence":
                         "Strict spacing leaves 1 connection to an insulated wire; the solder trails are 130 pitches long, the insulated wires not counted."}])
        self.assertEqual([join["tight"] for join in strict["data"]["joins"]], [[]] * 5)

    def test_only_a_strict_spacing_says_what_it_took_whatever_the_jumpers(self):
        import collections
        joined = collections.namedtuple("J", "kind holes")
        plan = collections.namedtuple("P", "layout read")(collections.namedtuple("L", "joins")([joined("jumper", ("a", "b")), joined("bare-wire", ("a", "b", "c"))]),
                                                         collections.namedtuple("R", "ref")(collections.namedtuple("F", "id")("perfboard")))
        self.assertEqual(PerfboardSurfaceKind(spacing="one-free-pad")._strict_note(plan), [])
        self.assertEqual(PerfboardSurfaceKind(spacing="close")._strict_note(plan), [])
        self.assertEqual(len(PerfboardSurfaceKind(spacing="strict")._strict_note(plan)), 1)

    def test_one_free_pad_is_the_default_and_close_leaves_more_tight_pads(self):
        _, default = self.show()
        _, named = self.show("--trail-spacing", "one-free-pad")
        _, close = self.show("--trail-spacing", "close")
        self.assertEqual(default["data"], named["data"])
        self.assertIn("4 tight pads", default["notes"][0]["sentence"])
        self.assertIn("25 tight pads", close["notes"][0]["sentence"])

    def test_a_breadboard_refuses_the_flag_by_name_and_does_not_ignore_it(self):
        code, refused = self.show("--trail-spacing", "strict", surface="breadboard")
        self.assertEqual((code, refused["status"], refused["data"]), (2, "could-not-run", None))
        self.assertEqual(refused["unchecked"][0]["code"], "bad_argument")
        self.assertIn("--trail-spacing is no setting of a breadboard", refused["unchecked"][0]["sentence"])
        self.assertIn("perfboard", refused["unchecked"][0]["fix"])

    def test_a_member_that_is_none_is_refused_with_the_three_names(self):
        with self.assertRaises(SparkError) as refused:
            PerfboardSurfaceKind().with_settings({"trail-spacing": "tight"})
        self.assertEqual(refused.exception.code, BAD_ARGUMENT)
        self.assertEqual(refused.exception.fix, "give --trail-spacing one of: close, one-free-pad, strict")

    def test_the_cli_refuses_a_member_that_is_none(self):
        _, _, error = run_cli_failing(["show", "--project", str(self.project), "--surface", "perfboard", "--trail-spacing", "tight"])
        self.assertIn("invalid choice", error)

    def test_edit_layout_carries_the_flag_in_its_write_and_in_its_show_next_step(self):
        code, out, _ = run_cli(["edit", "--project", str(self.project), "--surface", "perfboard", "--clear", "--dry-run",
                                "--trail-spacing", "strict", "--json"])
        write, = json.loads(out)["next"]
        self.assertEqual((code, write["argv"][-3:]), (0, ["--trail-spacing", "strict", "--clear"]))
        copy = project_with_a_perfboard()
        code, out, _ = run_cli(["edit", "--project", str(copy), "--surface", "perfboard", "--clear", "--trail-spacing", "strict", "--json"])
        shown = json.loads(out)["next"][0]
        self.assertEqual((code, shown["op"], shown["argv"][-2:]), (0, "show-layout", ["--trail-spacing", "strict"]))

    def test_edit_layout_without_the_flag_adds_none_to_its_next_steps(self):
        code, out, _ = run_cli(["edit", "--project", str(self.project), "--surface", "perfboard", "--clear", "--dry-run", "--json"])
        self.assertNotIn("--trail-spacing", json.loads(out)["next"][0]["argv"])

    def test_the_help_says_what_the_flag_does_and_that_a_breadboard_refuses_it(self):
        _, out, _ = run_cli_failing(["show", "--help"])
        self.assertIn("--trail-spacing MEMBER", out)
        self.assertIn("one-free-pad", out)


def run_cli_failing(argv):
    """(code, stdout, stderr) of a run that may exit through argparse (a --help or a bad choice), with the code of its SystemExit."""
    out, err = io.StringIO(), io.StringIO()
    with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = layout.main(argv)
        except SystemExit as stopped:
            code = stopped.code
    return code, out.getvalue(), err.getvalue()


class TheStoppedPlanTest(unittest.TestCase):
    def small_board(self):
        """The project whose board's record is cut to 5 by 5 pads and no rail, which no part of button-light fits."""
        project = project_with_a_perfboard()
        path = project / "parts" / (RECORD_ID + ".json")
        record = json.loads(path.read_text())
        record.pop("body_mm", None)
        record["facts"]["holes"]["value"] = {"grid": dict(record["facts"]["holes"]["value"]["grid"], columns=5, rows=5), "rails": []}
        path.write_text(json.dumps(record))
        return project

    def test_a_part_with_no_place_is_a_problem_that_names_the_part_and_no_layout_is_shown(self):
        code, out, _ = run_cli(["show", "--project", str(self.small_board()), "--surface", "perfboard", "--json"])
        envelope = json.loads(out)
        self.assertEqual((code, envelope["status"]), (1, "problems"))
        self.assertEqual((envelope["problems"][0]["code"], envelope["problems"][0]["subject"]), ("part_does_not_fit", "board"))
        self.assertIn("a perfboard with more room", envelope["problems"][0]["fix"])
        data = envelope["data"]
        self.assertEqual((data["holes"], data["parts"], data["joins"]), (None, None, None))
        self.assertEqual([step["number"] for step in data["steps"]], [1])

    def test_a_part_with_no_drawing_is_could_not_run_with_the_record_to_research(self):
        stopped = LayoutError("nothing says how to draw Mystery", drawing.NO_DRAWING_FACT, "Mystery", record="mystery-part")
        found, = PerfboardSurfaceKind().findings(PerfboardPlan(None, (), None, stopped, None))
        self.assertEqual((found.severity, found.code, found.subject), (COULD_NOT_RUN, "no_drawing_fact", "Mystery"))
        self.assertIn("mystery-part", found.fix)

    def test_any_other_stop_is_could_not_run_with_the_steps_as_the_fix(self):
        stopped = LayoutError("no pin", "no_pin_position", "wokwi-x")
        found, = PerfboardSurfaceKind().findings(PerfboardPlan(None, (), None, stopped, None))
        self.assertEqual((found.severity, found.code), (COULD_NOT_RUN, "no_pin_position"))
        self.assertIn("breadboard.md", found.fix)

    def test_a_kept_edit_of_the_surface_is_shown_kept_and_the_stopped_plan_says_nothing_of_it(self):
        project = self.small_board()
        save(project, LayoutEdits({"perfboard": SurfaceEdits("perfboard", RECORD_ID, (PartEdit("R1", "1", "a1", 0),))}))
        code, out, _ = run_cli(["show", "--project", str(project), "--surface", "perfboard", "--json"])
        self.assertEqual(json.loads(out)["data"]["edits"], [{"part": "R1", "pin": "1", "hole": "a1", "turn": 0, "kept": None}])
        project = project_with_a_perfboard({"perfboard": SurfaceEdits("perfboard", RECORD_ID, (PartEdit("R1", "1", "a1", 0),))})
        code, out, _ = run_cli(["show", "--project", str(project), "--surface", "perfboard", "--json"])
        self.assertEqual(json.loads(out)["data"]["edits"], [{"part": "R1", "pin": "1", "hole": "a1", "turn": 0, "kept": True}])


def show_with(edits, shape=None):
    """(exit code, the envelope) of show-layout on the perfboard of a project whose layout record keeps `edits`, on a board cut to
    `shape` = (columns, rows) when given (no rail, no body_mm)."""
    project = project_with_a_perfboard({"perfboard": SurfaceEdits("perfboard", RECORD_ID, tuple(edits))})
    if shape:
        path = project / "parts" / (RECORD_ID + ".json")
        record = json.loads(path.read_text())
        record.pop("body_mm", None)
        record["facts"]["holes"]["value"] = {"grid": dict(record["facts"]["holes"]["value"]["grid"], columns=shape[0], rows=shape[1]), "rails": []}
        path.write_text(json.dumps(record))
    code, out, _ = run_cli(["show", "--project", str(project), "--surface", "perfboard", "--json"])
    return code, json.loads(out)


def pads_of(envelope, part):
    found = next(one for one in envelope["data"]["parts"] if one["id"] == part)
    return {pin["pin"]: pin["hole"] for pin in found["pins"]}


def plan_with(*edits):
    """(the kind, its plan) of the perfboard of a button-light project that keeps `edits`."""
    project, kind = project_with_a_perfboard(), PerfboardSurfaceKind()
    read = kind.read(project, SurfaceRef("perfboard", "perfboard", RECORD_ID))
    return kind, kind.plan(project, read, LayoutEdits({"perfboard": SurfaceEdits("perfboard", RECORD_ID, edits)}))


class TheTrailsOfAPlanTest(unittest.TestCase):
    def test_a_trail_runs_under_no_part_it_starts_or_ends_at_and_carries_the_board_pin_of_its_point(self):
        """P1563: `under` leaves out the parts that hold an end pad of the trail, and `net` is the board pin of its point, None with no board end."""
        _, plan = plan_with()
        joins = plan.layout.joins
        parts = {part.id: set(part.holes.values()) for part in plan.layout.parts}
        for join in joins:
            self.assertFalse([one for one in join.under if {join.holes[0], join.holes[-1]} & parts[one]], join)
        self.assertEqual([(join.step, join.net, join.under) for join in joins],
                         [(6, "GND", ()), (7, "GND", ()), (8, "D3", ()), (9, None, ()), (10, "A5", ("TactileButton", "LedRed5mm"))])


class TheKeptEditsTest(unittest.TestCase):
    """P1527 S1: the perfboard keeps a part edit: the part stays at its pads, and the rest is placed and routed around it."""
    BUTTON_AT_K20 = PartEdit("TactileButton", "1.l", "k20", 0)

    @classmethod
    def setUpClass(cls):
        cls.code, cls.envelope = show_with([cls.BUTTON_AT_K20])

    def test_the_edit_is_kept_and_its_pins_lie_on_its_pads(self):
        self.assertEqual((self.code, self.envelope["status"], self.envelope["data"]["edits"]),
                         (0, "ok", [{"part": "TactileButton", "pin": "1.l", "hole": "k20", "turn": 0, "kept": True}]))
        self.assertEqual(pads_of(self.envelope, "TactileButton"), {"A": "k20", "B": "m20", "1.r": "k23", "2.r": "m23"})

    def test_the_other_parts_are_placed_around_it_and_the_connections_are_joined_with_the_check_passing(self):
        self.assertEqual(pads_of(self.envelope, "LedRed5mm"), {"A": "d15", "K": "d14"})
        self.assertEqual(pads_of(self.envelope, "R1"), {"1": "a18", "2": "a24"})
        joins = self.envelope["data"]["joins"]
        self.assertEqual(sorted(join["kind"] for join in joins), ["bare-wire"] * 4 + ["jumper"])
        self.assertEqual(self.envelope["problems"], [])

    def test_no_two_parts_share_a_pad(self):
        names = [pin["hole"] for part in self.envelope["data"]["parts"] for pin in part["pins"]]
        self.assertEqual(len(names), len(set(names)))

    def test_with_no_edit_the_plan_is_the_one_it_was(self):
        code, envelope = show_with([])
        self.assertEqual(pads_of(envelope, "TactileButton"), {"A": "a12", "B": "c12", "1.r": "a15", "2.r": "c15"})
        self.assertEqual(pads_of(envelope, "R1"), {"1": "a22", "2": "a28"})
        self.assertEqual(envelope["data"]["edits"], [])

    def test_an_edit_on_a_pad_a_kept_part_holds_is_refused_and_first_fit_places_the_part(self):
        code, envelope = show_with([self.BUTTON_AT_K20, PartEdit("LedRed5mm", "A", "k20", 0)])
        self.assertEqual([one["kept"] for one in envelope["data"]["edits"]], [True, False])
        self.assertNotIn("k20", pads_of(envelope, "LedRed5mm").values())
        kind, plan = plan_with(self.BUTTON_AT_K20, PartEdit("LedRed5mm", "A", "k20", 0))
        refused = kind.refused_edits(plan)
        self.assertEqual((refused["LedRed5mm"].code, refused["LedRed5mm"].fix), ("hole_taken", "pick a free hole: k20 holds TactileButton A"))

    def test_a_second_edit_a_pitch_from_the_kept_body_is_refused_for_its_body(self):
        # C-1: the kept part's body is in the list that the next edit is checked against, before that check
        kind, plan = plan_with(self.BUTTON_AT_K20, PartEdit("LedRed5mm", "A", "o21", 0))
        self.assertEqual(plan.refused["LedRed5mm"].code, "body_off_bounds")
        self.assertEqual(plan.refused["LedRed5mm"].facts["side"], "away")

    def test_an_edit_whose_body_lies_off_the_board_is_refused_with_the_way_in(self):
        kind, plan = plan_with(PartEdit("LedRed5mm", "A", "a2", 0))
        self.assertEqual((plan.refused["LedRed5mm"].code, plan.refused["LedRed5mm"].facts), ("body_off_bounds", {"side": "down", "why": "the board's top edge"}))

    def test_an_edit_whose_pins_lie_off_the_board_and_a_hole_the_board_lacks_are_refused_by_their_codes(self):
        kind, plan = plan_with(PartEdit("TactileButton", "1.l", "z36", 0), PartEdit("R1", "1", "50t.e", 0))
        self.assertEqual((plan.refused["TactileButton"].code, plan.refused["R1"].code), ("pin_off_hole", "hole_unknown"))
        self.assertEqual(plan.layout is not None, True)

    def test_an_edit_the_plan_did_not_keep_is_a_note_with_its_code_and_a_kept_one_is_none(self):
        code, envelope = show_with([self.BUTTON_AT_K20, PartEdit("LedRed5mm", "A", "k20", 0)])
        notes = [note for note in envelope["notes"] if note["subject"] == "LedRed5mm"]
        self.assertEqual([(note["code"], note["sentence"]) for note in notes], [("hole_taken",
                         "your layout edit is not kept, so spark placed it: pick a free hole: k20 holds TactileButton A")])
        self.assertNotIn("TactileButton", [note["subject"] for note in self.envelope.get("notes", [])])

    def test_an_edit_on_a_rail_hole_says_a_rail_hole_takes_no_pin(self):
        project, kind = project_with_a_perfboard(), PerfboardSurfaceKind()
        rail = next(hole.name for hole in kind.read(project, SurfaceRef("perfboard", "perfboard", RECORD_ID)).board.holes if not hole.column)
        kind, plan = plan_with(PartEdit("R1", "1", rail, 0))
        self.assertEqual(plan.refused["R1"].code, "hole_unknown")
        self.assertIn("%s is none; a rail hole takes no pin; the pads are a1 to z36" % rail, kind.refused_edits(plan)["R1"].fix)

    def test_the_first_fit_parts_keep_a_pitch_from_the_kept_one_whatever_their_order(self):
        # the kept body and the first fit share one list, so the board, placed after R1, keeps a pitch from it
        kind, plan = plan_with(PartEdit("R1", "1", "a1", 0))
        boxes = [BodyBox.of(part, plan.geometry.part(part.type)) for part in plan.layout.parts]
        self.assertTrue(all(not box.meets(other, BODY_GAP_PX) for index, box in enumerate(boxes) for other in boxes[:index]))

    def test_a_resistor_edit_is_kept_on_a_perfboard(self):
        code, envelope = show_with([PartEdit("R1", "1", "v5", 0)])
        self.assertEqual((envelope["data"]["edits"][0]["kept"], pads_of(envelope, "R1")), (True, {"1": "v5", "2": "v11"}))

    def test_an_edit_that_leaves_no_room_stops_the_plan_and_the_fix_names_the_kept_part(self):
        self.assertEqual(show_with([], (22, 18))[0], 0)
        code, envelope = show_with([PartEdit("TactileButton", "1.l", "k8", 0)], (22, 18))
        self.assertEqual((code, envelope["problems"][0]["code"]), (1, "part_does_not_fit"))
        self.assertIn("use a perfboard with more room", envelope["problems"][0]["fix"])
        self.assertIn("layout.py edit --clear --part ID (kept: TactileButton)", envelope["problems"][0]["fix"])
        self.assertEqual(envelope["data"]["edits"][0]["kept"], None)

    def test_a_stop_that_no_kept_edit_is_behind_names_no_kept_part(self):
        stopped = LayoutError("board does not fit", "part_does_not_fit", "board")
        refused = {"R1": NotHereResult(HOLE_TAKEN, {"hole": "a1", "by": "x"})}
        found, = PerfboardSurfaceKind().findings(PerfboardPlan(None, (PartEdit("R1", "1", "a1", 0),), None, stopped, None, refused=refused))
        self.assertNotIn("kept", found.fix)


class TheEditOnAPerfboardTest(unittest.TestCase):
    """P1527 S1: `edit-layout --surface perfboard` keeps a part, and says nothing that is a breadboard's."""
    MOVE = ["--surface", "perfboard", "--part", "TactileButton", "--pin", "1.l", "--hole", "k20", "--json"]

    def edit(self, project, *argv):
        code, out, _ = run_cli(["edit", "--project", str(project)] + list(argv))
        return code, json.loads(out)

    def test_a_dry_run_stands_with_the_tell_and_the_exact_write_as_its_next(self):
        project = project_with_a_perfboard()
        code, envelope = self.edit(project, "--dry-run", *self.MOVE)
        self.assertEqual((code, envelope["status"], envelope["data"]["written"]), (0, "ok", False))
        self.assertEqual(envelope["data"]["tell"], "Keep TactileButton, pin 1.l, in hole k20 on perfboard, not turned. "
                         "It also moves LedRed5mm, R1 and 2 trails.")
        self.assertEqual(pads_of({"data": envelope["data"]["scene"]}, "TactileButton"), {"A": "k20", "B": "m20", "1.r": "k23", "2.r": "m23"})
        self.assertEqual([step["op"] for step in envelope["next"]], ["edit-layout"])
        self.assertEqual(json.loads((project / ".spark" / "layout-edits.json").read_text())["surfaces"]["perfboard"]["parts"], [])

    def test_the_write_keeps_the_record_and_its_only_next_step_is_show_layout_with_no_rebuild_note(self):
        project = project_with_a_perfboard()
        code, envelope = self.edit(project, *self.MOVE)
        self.assertEqual((code, envelope["data"]["written"]), (0, True))
        self.assertEqual(json.loads((project / ".spark" / "layout-edits.json").read_text())["surfaces"]["perfboard"]["parts"],
                         [{"part": "TactileButton", "pin": "1.l", "hole": "k20", "turn": 0}])
        self.assertEqual([step["op"] for step in envelope["next"]], ["show-layout"])
        self.assertNotIn("breadboard.md", json.dumps(envelope.get("notes", [])))

    def test_the_status_line_of_a_write_says_no_build_draws_a_perfboard(self):
        code, out, _ = run_cli(["edit", "--project", str(project_with_a_perfboard())] + [one for one in self.MOVE if one != "--json"])
        self.assertIn("the edit is kept in .spark/layout-edits.json: show-layout draws it now", out)
        self.assertNotIn("the next build draws the sheet", out)

    def test_the_breadboard_keeps_its_rebuild_note_and_build_step(self):
        kind, no_sheet = SURFACE_KINDS["breadboard"](), Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, no_sheet, True)
        self.assertEqual([note["subject"] for note in kind.rebuild_notes(no_sheet).notes], ["breadboard.md"])
        self.assertEqual(kind.rebuild_notes(no_sheet).headline, ", the next build draws the sheet")
        self.assertEqual(PerfboardSurfaceKind().rebuild_notes(no_sheet), ([], ""))

    def test_a_pad_a_kept_part_holds_is_refused_by_the_place_check_and_nothing_is_written(self):
        project = project_with_a_perfboard({"perfboard": SurfaceEdits("perfboard", RECORD_ID, (PartEdit("TactileButton", "1.l", "k20", 0),))})
        before = (project / ".spark" / "layout-edits.json").read_text()
        code, envelope = self.edit(project, "--surface", "perfboard", "--part", "LedRed5mm", "--pin", "A", "--hole", "k20", "--json")
        self.assertEqual((code, envelope["problems"][0]["code"]), (1, "hole_taken"))
        self.assertEqual(envelope["problems"][0]["fix"], "pick a free hole: k20 holds TactileButton A")
        self.assertEqual((project / ".spark" / "layout-edits.json").read_text(), before)

    def test_a_hole_the_board_lacks_is_refused_and_its_fix_names_the_pads(self):
        code, envelope = self.edit(project_with_a_perfboard(), "--surface", "perfboard", "--part", "TactileButton", "--pin", "1.l",
                                   "--hole", "50t.e", "--json")
        self.assertEqual((code, envelope["problems"][0]["code"]), (1, "hole_unknown"))
        self.assertIn("50t.e is none; the pads are a1 to z36: rows a to z from the top, columns 1 to 36", envelope["problems"][0]["fix"])

    def test_the_breadboard_still_names_its_rows(self):
        self.assertEqual(drawing.BreadboardSurface.load_full().hole_words, "the rows are a to e on the top half t and f to j on the bottom half b")

    def test_a_move_that_leaves_the_board_no_room_is_refused_with_pick_another_place_not_put_it_back(self):
        project = project_with_a_perfboard()
        path = project / "parts" / (RECORD_ID + ".json")
        record = json.loads(path.read_text())
        record.pop("body_mm", None)
        record["facts"]["holes"]["value"] = {"grid": dict(record["facts"]["holes"]["value"]["grid"], columns=22, rows=18), "rails": []}
        path.write_text(json.dumps(record))
        code, envelope = self.edit(project, "--surface", "perfboard", "--part", "TactileButton", "--pin", "1.l", "--hole", "k8", "--json")
        self.assertEqual((code, envelope["problems"][0]["code"]), (1, "part_does_not_fit"))
        self.assertEqual(envelope["problems"][0]["fix"], "pick another place for TactileButton: the board has no room with it kept there")
        self.assertEqual(json.loads((project / ".spark" / "layout-edits.json").read_text())["surfaces"]["perfboard"]["parts"], [])

    def test_a_move_whose_plan_adds_a_note_the_plan_without_it_lacks_still_stands(self):
        # R1 of the plan: the note is no move not kept, so it never refuses the move
        kind = PerfboardSurfaceKind()
        note = {"subject": "perfboard", "code": "tight_pads", "sentence": "1 tight pad, in step 8"}
        kind.notes = lambda plan: [note] if plan == "after" else []
        kind.refused_edits, kind.findings = lambda plan: {}, lambda plan: []
        before, after = ("before", {"parts": []}), ("after", {"parts": []})
        self.assertEqual(kind.notes("after"), [note])
        self.assertEqual(kind.moves_not_kept("after"), [])
        self.assertIsNone(why_not_standing(kind, "TactileButton", before, after))


class TheKindTest(unittest.TestCase):
    def test_it_is_a_kind_of_the_map_and_accepts_a_perfboard_record_only(self):
        self.assertIs(SURFACE_KINDS["perfboard"], PerfboardSurfaceKind)
        self.assertTrue(PerfboardSurfaceKind.accepts({"kind": "perfboard"}))
        self.assertFalse(PerfboardSurfaceKind.accepts({"kind": "module"}))

    def test_surface_of_gives_the_entry_s_ref_else_the_id_as_its_kind(self):
        edits = LayoutEdits({"perfboard-2": SurfaceEdits("perfboard", RECORD_ID, ())})
        self.assertEqual(surface_of(edits, "perfboard-2"), SurfaceRef("perfboard-2", "perfboard", RECORD_ID))
        self.assertEqual(surface_of(edits, "breadboard"), SurfaceRef("breadboard", "breadboard", None))


class TheJoinEditOnAPerfboardTest(unittest.TestCase):
    """P1552: a perfboard plan keeps a join edit, a trail through one pad, or refuses it by a code in a note; a refused one leaves the plan as it was."""
    JOIN = JoinEdit(("board D3", "TactileButton A"), ("e11",))
    SUBJECT = "board D3 to TactileButton A"

    def show(self, *joins):
        project = project_with_a_perfboard({"perfboard": SurfaceEdits("perfboard", RECORD_ID, (), joins)})
        return json.loads(run_cli(["show", "--project", str(project), "--surface", "perfboard", "--json"])[1])

    def test_a_join_edit_is_kept_through_its_pad_and_the_other_connections_are_joined(self):
        plain, shown = self.show(), self.show(self.JOIN)
        self.assertEqual(shown["data"]["join_edits"], [{"ends": list(self.JOIN.ends), "holes": ["e11"], "kept": True}])
        self.assertEqual([note for note in shown.get("notes", []) if note["subject"] == self.SUBJECT], [])
        held = next(join for join in shown["data"]["joins"] if set(join["ends"]) == set(self.JOIN.ends))
        self.assertIn("e11", held["holes"])
        self.assertEqual(len(shown["data"]["joins"]), len(plain["data"]["joins"]))
        self.assertEqual(shown["problems"], [])  # the same-pins check passes

    def test_a_bad_pad_is_a_note_by_its_code_and_first_fit_lays_the_trail_as_it_was(self):
        plain = self.show()
        for pad, code in ((("a12",), "hole_taken"), (("a1", "a2"), "through_one_pad")):
            with self.subTest(pad):
                shown = self.show(JoinEdit(self.JOIN.ends, pad))
                notes = [note for note in shown["notes"] if note["subject"] == self.SUBJECT]
                self.assertEqual([note["code"] for note in notes], [code])
                self.assertEqual(shown["data"]["join_edits"][0]["kept"], False)
                self.assertEqual((shown["data"]["parts"], shown["data"]["joins"]), (plain["data"]["parts"], plain["data"]["joins"]))

    def test_the_refusal_is_by_the_join_s_subject_next_to_a_part_edit_s(self):
        kind, plan = plan_with()
        plan = plan._replace(joins=(self.JOIN,), edits=(PartEdit("R1", "1", "a1", 0),), refused={self.SUBJECT: NotHereResult(HOLE_TAKEN, {"hole": "e11", "by": "x"})})
        self.assertEqual(sorted(kind.refused_edits(plan)), [self.SUBJECT])
        self.assertEqual(kind.refused_edits(plan)[self.SUBJECT].code, "hole_taken")

    def test_a_trail_with_no_way_reaches_the_person_with_its_fix_filled_in(self):
        kind, plan = plan_with()
        plan = plan._replace(joins=(self.JOIN,), edits=(), refused={self.SUBJECT: NotHereResult(NO_TRAIL_THROUGH, {"ends": self.SUBJECT, "pad": "e11"})})
        found = kind.refused_edits(plan)[self.SUBJECT]
        self.assertEqual(found.code, "no_trail_through")
        self.assertIn("through e11", found.fix)
        self.assertNotIn("%(", found.fix)

    def test_a_stopped_plan_never_runs_the_router_so_a_join_edit_has_no_refusal_of_its_own_and_is_not_kept(self):
        stopped = LayoutError("no room", "part_does_not_fit", "R1")
        plan = PerfboardPlan(None, (), None, stopped, None, joins=(self.JOIN,))
        kind = PerfboardSurfaceKind()
        self.assertEqual(kind.refused_edits(plan), {})
        self.assertEqual([found.code for found in kind.findings(plan)], ["part_does_not_fit"])
        self.assertEqual(scene_join_edits(plan.joins, plan.refused, plan.stopped), [{"ends": list(self.JOIN.ends), "holes": ["e11"], "kept": None}])

    def test_a_stopped_plan_with_a_join_edit_keeps_the_part_fix_and_never_reads_the_join_as_a_part(self):
        stopped = LayoutError("no room", "part_does_not_fit", "R1")
        found, = PerfboardSurfaceKind().findings(PerfboardPlan(None, (PartEdit("R1", "1", "a1", 0),), None, stopped, None, joins=(self.JOIN,)))
        self.assertEqual(found.code, "part_does_not_fit")
        self.assertIn("R1", found.fix)
        self.assertNotIn("board D3", found.fix)


class TheLinkPictureTest(unittest.TestCase):
    """P1540: the back face draws each link as one dotted line between its pads, shown at its step; the front face draws none."""

    @classmethod
    def setUpClass(cls):
        project = project_with_a_perfboard()
        cls.svg = json.loads(run_cli(["show", "--project", str(project), "--surface", "perfboard", "--svg", "--json"])[1])["data"]["svg"]
        cls.front, cls.back = cls.svg.split('data-face="back"')

    def test_the_back_face_holds_one_link_at_step_7_and_the_front_face_none(self):
        self.assertEqual(re.findall(r'<g class="part-link" data-step="(\d+)"', self.back), ["7"])
        self.assertNotIn("part-link", self.front)

    def test_it_is_a_line_of_round_dots_in_the_pin_colour_a_quarter_pitch_wide(self):
        found = re.search(r'<g class="part-link"[^>]*>(<polyline[^>]*>)', self.back)
        self.assertIsNotNone(found)
        line = found.group(1)
        self.assertIn('stroke="#f2c94c"', line)
        self.assertIn('stroke-linecap="round"', line)
        self.assertIn('stroke-width="2.4"', line)  # 0.25 pitch of 9.6
        self.assertRegex(line, r'stroke-dasharray="0 3\.84"')  # a dot each 0.4 pitch

    def test_it_runs_between_the_two_pads_as_the_back_face_draws_them(self):
        pad = lambda name: re.search(r'<circle cx="([^"]+)" cy="([^"]+)" r="[\d.]+" data-hole="%s"' % name, self.back).groups()  # noqa: E731
        points = re.search(r'<g class="part-link"[^>]*><polyline points="([^"]+)"', self.back).group(1).split()
        self.assertEqual(points, ["%s,%s" % pad("c15"), "%s,%s" % pad("c12")])


class TheTrailPreviewTest(unittest.TestCase):
    """P1642: a trail dragged through a pad shows its old and new way in the preview, in the back face's points, with its own kind."""

    @classmethod
    def setUpClass(cls):
        cls.project = project_with_a_perfboard()
        argv = ["edit", "--project", str(cls.project), "--surface", "perfboard", "--join", "TactileButton A", "board D3", "--through", "e9", "--dry-run", "--svg", "--json"]
        cls.data = json.loads(run_cli(argv)[1])["data"]
        cls.back = cls.data["scene"]["svg"][cls.data["scene"]["svg"].index('data-face="back"'):]

    def pad(self, name):
        """[cx, cy] of the back face's circle for `name`, as the picture draws it."""
        found = re.search(r'<circle cx="([^"]+)" cy="([^"]+)" r="[\d.]+" data-hole="%s"' % name, self.back)
        return [float(found.group(1)), float(found.group(2))]

    def test_each_changed_trail_has_its_old_and_new_way_and_its_kind(self):
        joins = self.data["preview"]["joins"]
        self.assertTrue(joins)
        for join in joins:
            self.assertGreater(len(join["way_before"]), 1)
            self.assertGreater(len(join["way_after"]), 1)
            self.assertIn(join["kind"], ("bridge", "bare-wire"))

    def test_the_way_is_the_back_face_s_points_through_the_pad(self):
        moved = next(join for join in self.data["preview"]["joins"] if join["tag"] == "moved")
        self.assertIn(self.pad("e9"), moved["way_after"])
        self.assertEqual(moved["way_after"][0], self.pad("a12"))  # the trail starts at the button's pad, mirrored on the back face
        self.assertGreater(min(point[0] for point in moved["way_after"]), 100)  # right of the front face

    def test_the_preview_says_the_pitch_the_marks_are_drawn_by(self):
        self.assertEqual(self.data["preview"]["pitch"], 9.6)
        self.assertTrue(all("pitch" not in join for join in self.data["preview"]["joins"]))


if __name__ == "__main__":
    unittest.main()
