"""
The next build keeps a person's moves (P273, #309): a part moved in breadboard.json stays where it was put across a
rebuild after a requirements change, or the build names it and says why.

    python3 -m unittest tests.test_breadboard_keep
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

import breadboard  # noqa: E402

from plug_towards_parts import setUpModule, tearDownModule  # noqa: E402,F401  the XIAO sheet these tests were written for
from spark.breadboard import sheet  # noqa: E402
from spark.breadboard import drawing  # noqa: E402
from spark.breadboard import kept_moves  # noqa: E402
from spark.breadboard import planned_layout  # noqa: E402
from spark.layout.layout_edits import PartEdit  # noqa: E402
import check_spine  # noqa: E402
from spark.build import kept_files  # noqa: E402
from spark.build.stages import Stage  # noqa: E402

DATA = ROOT / "tests" / "data" / "breadboard"
FULL = DATA / "button-light-xiao"
BUTTON_ONLY = DATA / "button-only-xiao"
LED_ONLY = DATA / "led-only-xiao"
GEOMETRY = drawing.WokwiGeometry.load()
PITCH_PX = GEOMETRY.data["breadboard"]["pitch"]


def new_project(variant):
    """A copy of one fixture, in a scratch folder."""
    project = Path(tempfile.mkdtemp()) / "xiao"
    shutil.copytree(FULL, project)
    change_requirements(project, variant)
    return project


def change_requirements(project, variant):
    """The project as if its requirements changed and it was built again: the variant's requirements and circuit."""
    shutil.copy(variant / "requirements.json", project / "requirements.json")
    shutil.rmtree(project / "dist")
    shutil.copytree(variant / "dist", project / "dist")


def build(project, acted_at=None):
    with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}):
        return sheet.write(project / "requirements.json", project / "breadboard.md", acted_at=acted_at)


def diagram(project):
    return json.loads((project / "breadboard.json").read_text())


def part(project, part_id):
    return next(one for one in diagram(project)["parts"] if one["id"] == part_id)


def edit(project, change):
    """What a person does in the editor: change the diagram's file."""
    drawn = diagram(project)
    change(drawn)
    (project / "breadboard.json").write_text(json.dumps(drawn, indent=2) + "\n")


def move(part_id, dx=0.0, dy=0.0):
    def change(drawn):
        found = next(one for one in drawn["parts"] if one["id"] == part_id)
        found["left"] = round(found["left"] + dx, 3)
        found["top"] = round(found["top"] + dy, 3)
    return change


def place_of(project, part_id):
    found = part(project, part_id)
    return found["left"], found["top"], found.get("rotate", 0)


def holes_of(project, part_id):
    """{Wokwi pin: Hole} of one part as the diagram holds it."""
    found = part(project, part_id)
    shape = GEOMETRY.part(found["type"])
    turned = drawing.rotate(shape["pins"], shape["center"], found.get("rotate", 0))
    return {pin: GEOMETRY.hole_at(found["left"] + x, found["top"] + y) for pin, (x, y) in turned.items()}


def put_led(project, hole_a):
    """Move the LED so its pin A is over a hole (its pin C then lies one column to the left)."""
    pins = GEOMETRY.part("wokwi-led")["pins"]
    edit(project, lambda drawn: next(one for one in drawn["parts"] if one["id"] == "LedRed5mm")
         .update(left=round(hole_a.x - pins["A"][0], 3), top=round(hole_a.y - pins["A"][1], 3)))


def codes(written):
    return {one.subject: one.code for one in written.not_kept}


def part_codes(written):
    """codes() without the jumpers: a part and its old jumpers moved together can leave named jumpers (P287)."""
    return {subject: code for subject, code in codes(written).items() if not subject.startswith("jumper ")}


class ThreeCasesTest(unittest.TestCase):
    def test_a_a_moved_part_survives_a_requirements_change(self):
        project = new_project(BUTTON_ONLY)
        build(project)
        edit(project, move("TactileButton", dx=4 * PITCH_PX))
        moved = place_of(project, "TactileButton")
        change_requirements(project, FULL)
        written = build(project)
        self.assertEqual(place_of(project, "TactileButton"), moved)
        self.assertEqual(written.not_kept, [])
        self.assertEqual({one["id"] for one in diagram(project)["parts"]},
                         {"bb1", "board", "TactileButton", "LedRed5mm", "R1"})
        self.assertEqual(len(diagram(project)["connections"]), 5)  # P953: ground through the - rail (it was 4)

    def test_b_a_moved_part_the_circuit_lost_is_named(self):
        project = new_project(FULL)
        build(project)
        edit(project, move("LedRed5mm", dx=2 * PITCH_PX))
        edit(project, move("R1", dx=2 * PITCH_PX))
        change_requirements(project, BUTTON_ONLY)
        written = build(project)
        self.assertEqual(part_codes(written), {"LedRed5mm": "not-in-circuit",
                                               "R1": "not-in-circuit"})
        self.assertEqual({one["id"] for one in diagram(project)["parts"]}, {"bb1", "board", "TactileButton"})

    def test_c_a_moved_part_that_cannot_stay_is_named_and_placed_fresh(self):
        project = new_project(FULL)
        build(project)
        fresh = place_of(project, "LedRed5mm")
        edit(project, move("LedRed5mm", dy=-500))
        written = build(project)
        self.assertEqual(codes(written), {"LedRed5mm": "pin-off-holes"})
        self.assertEqual(place_of(project, "LedRed5mm"), fresh)
        self.assertIn("pin", written.not_kept[0].why)


class OtherEditsTest(unittest.TestCase):
    def test_a_rebuild_with_no_move_names_nothing_and_writes_the_same_bytes(self):
        project = new_project(FULL)
        build(project)
        first = (project / "breadboard.json").read_bytes()
        written = build(project)
        self.assertEqual(written.not_kept, [])
        self.assertEqual((project / "breadboard.json").read_bytes(), first)

    def test_a_build_after_a_kept_move_names_nothing_when_nothing_moved_since(self):
        project = new_project(FULL)
        build(project)
        edit(project, move("TactileButton", dx=3 * PITCH_PX))
        build(project)
        self.assertEqual(build(project).not_kept, [])

    def test_a_breadboard_dragged_away_from_the_corner_makes_the_file_unreadable(self):
        project = new_project(FULL)
        build(project)
        edit(project, move("bb1", dx=PITCH_PX))
        self.assertEqual(codes(build(project)), {"breadboard.json": "unreadable"})

    def test_a_first_build_has_no_earlier_diagram_to_name(self):
        project = new_project(FULL)
        self.assertEqual(build(project).not_kept, [])

    def test_a_moved_part_stays_when_the_requirements_did_not_change(self):
        project = new_project(FULL)
        build(project)
        edit(project, move("TactileButton", dx=2 * PITCH_PX))
        moved = place_of(project, "TactileButton")
        self.assertEqual(build(project).not_kept, [])
        self.assertEqual(place_of(project, "TactileButton"), moved)

    def test_a_changed_wokwi_type_is_named(self):
        project = new_project(FULL)
        build(project)
        edit(project, lambda drawn: next(one for one in drawn["parts"] if one["id"] == "TactileButton")
             .update(type="wokwi-slide-switch"))
        self.assertEqual(codes(build(project)), {"TactileButton": "type-changed"})
        self.assertEqual(part(project, "TactileButton")["type"], "wokwi-pushbutton-6mm")

    def test_a_turn_that_is_not_a_quarter_turn_is_named(self):
        project = new_project(FULL)
        build(project)
        edit(project, lambda drawn: next(one for one in drawn["parts"] if one["id"] == "LedRed5mm")
             .update(rotate=45))
        self.assertEqual(codes(build(project)), {"LedRed5mm": "turn-unknown"})
        self.assertNotIn("rotate", part(project, "LedRed5mm"))

    def test_a_part_moved_onto_a_hole_another_part_holds_is_named_and_the_first_in_the_file_wins(self):
        project = new_project(FULL)
        build(project)
        led = part(project, "LedRed5mm")
        target = holes_of(project, "TactileButton")["1.l"]
        # the LED's pin A (the right one) goes on the button's pin hole
        put_led(project, target)
        before = place_of(project, "TactileButton")
        written = build(project)
        self.assertEqual(place_of(project, "TactileButton"), before)
        self.assertEqual(codes(written), {"LedRed5mm": "hole-taken"})
        self.assertEqual(place_of(project, "LedRed5mm")[:2], (led["left"], led["top"]))

    def test_a_part_moved_into_a_row_another_part_holds_is_named(self):
        project = new_project(FULL)
        build(project)
        button = holes_of(project, "TactileButton")
        taken = {hole.name for held in ("TactileButton", "LedRed5mm", "board") for hole in holes_of(project, held).values()}
        beside = next(hole for hole in GEOMETRY.surface.holes if hole.group == button["1.l"].group
                      and hole.name not in taken)
        put_led(project, beside)
        self.assertEqual(codes(build(project)), {"LedRed5mm": "row-shared"})

    def test_a_part_whose_body_covers_a_hole_another_part_holds_is_named(self):
        project = new_project(FULL)
        build(project)
        board = part(project, "board")
        shape = GEOMETRY.part(board["type"])
        covered = drawing.FirstFitPartPlacement(GEOMETRY)._covered(
            shape, board["rotate"], board["left"], board["top"], holes_of(project, "board"))
        under = next((one, two) for one in covered for two in covered
                     if abs(two.x - one.x - PITCH_PX) < 0.5 and one.y == two.y)
        # the LED goes first in the file, with both pins under the board's body: the board must be refused
        put_led(project, under[1])
        edit(project, lambda drawn: drawn["parts"].insert(1, drawn["parts"].pop(
            next(i for i, one in enumerate(drawn["parts"]) if one["id"] == "LedRed5mm"))))
        self.assertEqual(codes(build(project)), {"board": "hole-taken", "R1": "pin-off-row"})

    def test_a_part_with_two_pins_in_one_row_is_named(self):
        project = new_project(FULL)
        build(project)
        free = next(hole for hole in GEOMETRY.surface.terminal if hole.column == 25 and hole.name.endswith("t.b"))
        # turned 90 degrees, the LED's pin A lies 10 px below its pin C: both in column 25, above the gap
        edit(project, lambda drawn: next(one for one in drawn["parts"] if one["id"] == "LedRed5mm")
             .update(rotate=90, left=round(free.x - 3, 3), top=round(free.y - 30, 3)))
        self.assertEqual(codes(build(project)), {"LedRed5mm": "row-shared"})

    def test_the_first_of_two_parts_with_one_id_is_the_one_kept(self):
        project = new_project(FULL)
        build(project)
        edit(project, move("LedRed5mm", dx=2 * PITCH_PX))
        moved = place_of(project, "LedRed5mm")
        edit(project, lambda drawn: drawn["parts"].append(dict(next(one for one in drawn["parts"] if one["id"] == "R1"),
                                                               id="LedRed5mm", type="wokwi-led")))
        build(project)
        self.assertEqual(place_of(project, "LedRed5mm"), moved)

    def test_a_kept_part_far_right_leaves_room_for_a_new_part(self):
        project = new_project(BUTTON_ONLY)
        build(project)
        edit(project, move("TactileButton", dx=14 * PITCH_PX))
        moved = place_of(project, "TactileButton")
        change_requirements(project, FULL)
        written = build(project)
        self.assertEqual(place_of(project, "TactileButton"), moved)
        self.assertEqual(written.not_kept, [])
        self.assertIsNotNone(part(project, "LedRed5mm"))

    def test_when_the_kept_plan_has_no_room_the_fresh_plan_is_drawn_and_the_move_is_named(self):
        project = new_project(BUTTON_ONLY)
        build(project)
        edit(project, move("TactileButton", dx=12 * PITCH_PX))
        moved = place_of(project, "TactileButton")
        change_requirements(project, FULL)
        with mock.patch.object(kept_moves.KeepMovesFirstFitPartPlacement, "place",
                               side_effect=drawing.NotDrawnError("no room", drawing.NO_HOLE_LEFT)):
            written = build(project)
        self.assertEqual(codes(written), {"TactileButton": "no-room"})
        self.assertNotEqual(place_of(project, "TactileButton"), moved)

    def test_an_unreadable_earlier_file_is_named_and_the_build_goes_on(self):
        project = new_project(FULL)
        (project / "breadboard.json").write_text("{not json")
        written = build(project)
        self.assertEqual(codes(written), {"breadboard.json": "unreadable"})
        self.assertIn("LedRed5mm", {one["id"] for one in diagram(project)["parts"]})

    def test_an_earlier_diagram_on_another_breadboard_is_named_not_kept(self):
        project = new_project(FULL)
        build(project)
        edit(project, lambda drawn: drawn["parts"][0].update(type="wokwi-breadboard"))
        self.assertEqual(codes(build(project)), {"breadboard.json": "unreadable"})

    def test_a_position_that_is_not_a_number_makes_the_file_unreadable(self):
        project = new_project(FULL)
        build(project)
        edit(project, lambda drawn: drawn["parts"][2].update(left="nan"))
        self.assertEqual(codes(build(project)), {"breadboard.json": "unreadable"})

    def test_every_code_has_a_message(self):
        self.assertEqual(set(kept_moves.MESSAGES), set(kept_moves.CODES))
        self.assertEqual(len(kept_moves.CODES), len(set(kept_moves.CODES)))

    def test_the_picture_shows_the_kept_place(self):
        project = new_project(FULL)
        build(project)
        edit(project, move("TactileButton", dx=2 * PITCH_PX))
        build(project)
        svg = (project / "breadboard.svg").read_text()
        self.assertIn("translate(%s " % _px(part(project, "TactileButton")["left"]), svg)


class TheBuildSaysItTest(unittest.TestCase):
    def test_keep_breadboard_carries_each_name_as_a_move_not_kept_entry(self):
        project = new_project(FULL)
        build(project)
        edit(project, move("LedRed5mm", dy=-500))
        stages = [Stage("build", check_spine.OK, "built")]
        with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}):
            kept = kept_files.keep_breadboard(project / "requirements.json", project, stages)
        named = [entry for entry in kept if entry["did"] == "move not kept"]
        self.assertEqual(len(named), 1)
        self.assertIn("LedRed5mm", named[0]["line"])
        self.assertEqual(named[0]["file"], str(project / "breadboard.json"))
        self.assertEqual((named[0]["subject"], named[0]["code"]), ("LedRed5mm", "pin-off-holes"))

    def test_the_command_prints_each_name_on_stderr(self):
        import io
        from contextlib import redirect_stderr, redirect_stdout
        project = new_project(FULL)
        build(project)
        edit(project, move("LedRed5mm", dy=-500))
        errors = io.StringIO()
        with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}), redirect_stderr(errors), \
                redirect_stdout(io.StringIO()):
            self.assertEqual(breadboard.main([str(project / "requirements.json")]), breadboard.EXIT_OK)
        self.assertIn("LedRed5mm", errors.getvalue())
        self.assertIn("its pin", errors.getvalue())


def keep_joins(project, *joins):
    """What `edit-layout --join` writes: the layout record with one join edit per (ends, holes)."""
    (project / ".spark").mkdir(exist_ok=True)
    (project / ".spark" / "layout-edits.json").write_text(json.dumps({"schema": 1, "surfaces": {"breadboard": {
        "kind": "breadboard", "record": None, "parts": [], "joins": [{"ends": list(ends), "holes": list(holes)} for ends, holes in joins]}}}))


def planned_jumper(project, ends):
    """[one, other] hole names of the jumper of `ends` as the next build plans it in `project`."""
    planned = planned_layout.plan_in(planned_layout.read_build(project / "requirements.json"), project).planned
    found = next(one for one in planned.layout.jumpers if set(one.ends) == set(ends))
    return [found.one.name, found.other.name]


STEP_6 = ("board D3", "TactileButton A")


class TheJoinEditsTest(unittest.TestCase):
    """P1237 L4: the plan keeps the layout record's join edits, also where no Wokwi diagram is written, keeps them across a
    rebuild and never names an earlier Wokwi jumper on an edited join as a move not kept."""

    def test_a_join_edit_is_kept_on_button_light_which_declines_the_wokwi_diagram(self):
        project = Path(tempfile.mkdtemp()) / "button-light"
        shutil.copytree(DATA / "button-light", project)
        keep_joins(project, (STEP_6, ("20b.j", "32t.c")))
        read = planned_layout.read_build(project / "requirements.json")
        for _ in range(2):  # the first plan and the next, as two rebuilds
            planned = planned_layout.plan_in(read, project).planned
            self.assertEqual((planned.not_kept, planned.edit_findings), ([], {}))
            self.assertEqual(planned_jumper(project, STEP_6), ["20b.j", "32t.c"])
        with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}):
            for _ in range(2):
                sheet.write(project / "requirements.json", project / "breadboard.md")
                self.assertIn("Holes: from j20 to c32.", (project / "breadboard.md").read_text())  # 20b.j to 32t.c

    def test_a_join_edit_that_is_refused_is_named_in_the_layout_record_and_the_plan_stays_as_planned(self):
        project = Path(tempfile.mkdtemp()) / "button-light"
        shutil.copytree(DATA / "button-light", project)
        keep_joins(project, (STEP_6, ("20b.j", "31t.c")))
        planned = planned_layout.plan_in(planned_layout.read_build(project / "requirements.json"), project).planned
        self.assertEqual(list(planned.edit_findings), ["board D3 to TactileButton A"])
        self.assertEqual(planned.edit_findings["board D3 to TactileButton A"].code, "join_off_group")
        self.assertEqual([(one.subject, one.code, one.file) for one in planned.not_kept],
                         [("board D3 to TactileButton A", "join_off_group", ".spark/layout-edits.json")])
        self.assertEqual(planned_jumper(project, STEP_6), ["20b.j", "32t.a"])

    def test_a_join_edit_with_an_earlier_wokwi_jumper_names_no_move_not_kept(self):
        project = new_project(FULL)
        build(project)
        self.assertEqual(planned_jumper(project, ("board GND", "GND rail")), ["8b.j", "bn.6"])

        def move_the_wire(drawn):  # the person moved this jumper's rail end in Wokwi, to a hole spark did not draw it in
            wire = next(one for one in drawn["connections"] if one[0].endswith("8b.j") and ":bn." in one[1])
            wire[1] = "bb1:bn.8"
        edit(project, move_the_wire)
        keep_joins(project, (("board GND", "GND rail"), ("8b.j", "bn.5")))
        written = build(project)
        self.assertEqual(written.not_kept, [])
        self.assertEqual(planned_jumper(project, ("board GND", "GND rail")), ["8b.j", "bn.5"])

    def test_with_no_join_edit_the_earlier_wokwi_jumper_is_kept_as_before(self):
        project = new_project(FULL)
        build(project)
        self.assertEqual(planned_jumper(project, ("board GND", "GND rail")), ["8b.j", "bn.6"])
        self.assertEqual(build(project).not_kept, [])


class TheBuiltFromEditsTest(unittest.TestCase):
    """P1413: the build records the breadboard's layout edits beside the requirements, for the flow to compare."""

    def recorded(self, project):
        out = project / "dist" / "board" / "built-from.json"
        with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}):  # an empty store: no `store:` name
            sheet.record_built_from(project / "requirements.json", out)
        return json.loads(out.read_text())

    def test_each_record_the_build_read_is_in_the_record(self):
        """P2111: the build keeps the sha256 of each part and board record, by the name of the layer that won."""
        written = self.recorded(new_project(FULL))["records_sha256"]
        self.assertEqual(sorted(written), ["boards/xiao-esp32-c6-fresh.json", "spark:parts/led-red-5mm.json",
                                           "spark:parts/tactile-button.json"])
        self.assertTrue(all(len(digest) == 64 for digest in written.values()))

    def test_a_part_edit_is_in_the_record(self):
        project = new_project(FULL)
        keep_edits(project, ("TactileButton", "1.l", "28t.e", 90))
        self.assertEqual(self.recorded(project)["layout_edits"],
                         {"parts": [{"part": "TactileButton", "pin": "1.l", "hole": "28t.e", "turn": 90}]})

    def test_no_layout_record_records_no_parts(self):
        self.assertEqual(self.recorded(new_project(FULL))["layout_edits"], {"parts": []})

    def test_a_perfboard_entry_is_not_in_the_record(self):
        project = new_project(FULL)
        (project / ".spark").mkdir()
        (project / ".spark" / "layout-edits.json").write_text(json.dumps(
            {"schema": 1, "surfaces": {"perfboard": {"kind": "perfboard", "record": "dfrobot-fit0193", "parts": []}}}))
        self.assertEqual(self.recorded(project)["layout_edits"], {"parts": []})

    def test_a_layout_record_that_is_not_json_gives_null_and_the_requirements_are_still_written(self):
        project = new_project(FULL)
        (project / ".spark").mkdir()
        (project / ".spark" / "layout-edits.json").write_text("not json")
        written = self.recorded(project)
        self.assertIsNone(written["layout_edits"])
        self.assertEqual(written["requirements"], json.loads((project / "requirements.json").read_text()))


def keep_edits(project, *edits):
    """What `edit-layout` writes: the layout record with one part edit per (part, pin, hole, turn)."""
    parts = [{"part": part, "pin": pin, "hole": hole, "turn": turn} for part, pin, hole, turn in edits]
    (project / ".spark").mkdir(exist_ok=True)
    (project / ".spark" / "layout-edits.json").write_text(json.dumps(
        {"schema": 1, "surfaces": {"breadboard": {"kind": "breadboard", "record": None, "parts": parts}}}))


def planned_holes(project, part_id):
    """{Wokwi pin: hole name} of one part as the next build plans it in `project`."""
    planned = planned_layout.plan_in(planned_layout.read_build(project / "requirements.json"), project).planned
    found = next(one for one in planned.layout.parts if one.id == part_id)
    return {pin: hole.name for pin, hole in found.holes.items()}


class TheLayoutEditsTest(unittest.TestCase):
    """P1237 L3 (D8): the plan keeps the layout record's part edits, also where no Wokwi diagram is written, keeps
    them across a rebuild, and never names an edited part as a move not kept."""

    def test_an_edit_is_kept_on_button_light_which_declines_the_wokwi_diagram(self):
        project = Path(tempfile.mkdtemp()) / "button-light"
        shutil.copytree(DATA / "button-light", project)
        keep_edits(project, ("TactileButton", "1.l", "50t.e", 90))
        planned = planned_layout.plan_in(planned_layout.read_build(project / "requirements.json"), project).planned
        self.assertEqual(planned.edits, (PartEdit("TactileButton", "1.l", "50t.e", 90),))
        self.assertEqual(planned.not_kept, [])
        self.assertEqual(planned_holes(project, "TactileButton"),
                         {"1.l": "50t.e", "2.l": "48t.e", "1.r": "50b.f", "2.r": "48b.f"})

    def test_an_edit_holds_its_part_after_a_second_rebuild(self):
        project = new_project(FULL)
        keep_edits(project, ("TactileButton", "1.l", "28t.e", 90))
        build(project)
        written = build(project)
        self.assertEqual(written.not_kept, [])
        self.assertEqual({pin: hole.name for pin, hole in holes_of(project, "TactileButton").items()},
                         {"1.l": "28t.e", "2.l": "26t.e", "1.r": "28b.f", "2.r": "26b.f"})

    def test_an_edited_part_with_an_earlier_wokwi_place_is_not_named_as_a_move_not_kept(self):
        project = new_project(FULL)
        build(project)
        edit(project, move("TactileButton", dx=4 * PITCH_PX))
        moved = planned_holes(project, "TactileButton")
        self.assertEqual(moved["1.l"], "18t.e")
        keep_edits(project, ("TactileButton", "1.l", moved["1.l"], 90))
        written = build(project)
        self.assertNotIn("TactileButton", part_codes(written))
        self.assertEqual(planned_holes(project, "TactileButton"), moved)



    def test_a_kept_plan_with_no_room_names_each_edit_in_the_layout_record(self):
        # on the half board, the button kept at 28t.e leaves the LED, refused on its hole, and R1 no room
        project = new_project(FULL)
        keep_edits(project, ("TactileButton", "1.l", "28t.e", 90), ("LedRed5mm", "A", "28b.f", 0))
        planned = planned_layout.plan_in(planned_layout.read_build(project / "requirements.json"), project).planned
        self.assertIs(planned.layout, planned.fresh)
        self.assertEqual([(one.subject, one.code, one.file) for one in planned.not_kept],
                         [("TactileButton", "no-room", ".spark/layout-edits.json"),
                          ("LedRed5mm", "hole_taken", ".spark/layout-edits.json")])

    def test_the_build_s_entry_of_an_edit_not_kept_names_the_layout_record(self):
        project = Path(tempfile.mkdtemp()) / "button-light"
        shutil.copytree(DATA / "button-light", project)
        keep_edits(project, ("TactileButton", "1.l", "50t.e", 90), ("LedRed5mm", "A", "50t.e", 0))
        stages = [Stage("build", check_spine.OK, "built")]
        with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}):
            entries = kept_files.keep_breadboard(project / "requirements.json", project, stages)
        named = [entry for entry in entries if entry["did"] == "move not kept"]
        self.assertEqual([(entry["subject"], entry["code"], entry["file"]) for entry in named],
                         [("LedRed5mm", "hole_taken", str(project / ".spark" / "layout-edits.json"))])


    def test_a_broken_record_stops_the_sheet_with_its_code_and_never_crashes(self):
        # the council's open choice 7, approved by spark-main: the sheet stops, breadboard.py exits 2
        import io
        from contextlib import redirect_stderr, redirect_stdout
        project = Path(tempfile.mkdtemp()) / "button-light"
        shutil.copytree(DATA / "button-light", project)
        (project / ".spark").mkdir()
        (project / ".spark" / "layout-edits.json").write_text("{")
        errors = io.StringIO()
        with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}), redirect_stderr(errors), \
                redirect_stdout(io.StringIO()):
            self.assertEqual(breadboard.main([str(project / "requirements.json")]), 2)
        # the review of #2031: the message names the file, and the fix says to move it aside
        self.assertIn(".spark/layout-edits.json is no JSON", errors.getvalue())
        self.assertIn("fix: move .spark/layout-edits.json aside", errors.getvalue())
        stages = [Stage("build", check_spine.OK, "built")]
        with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}):
            entries = kept_files.keep_breadboard(project / "requirements.json", project, stages)
        self.assertEqual([(entry["did"], entry["code"]) for entry in entries if entry["file"].endswith("breadboard.md")],
                         [("not written", "layout_record_unreadable")])
        self.assertIn(".spark/layout-edits.json", next(entry["why"] for entry in entries if entry["file"].endswith("breadboard.md")))


def _px(value):
    return str(int(value)) if value == int(value) else str(value)


if __name__ == "__main__":
    unittest.main()
