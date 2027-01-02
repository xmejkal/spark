"""
P1237 L1: `show-layout`, the read half of design row 12. `ShowLayout` is thin over `kind_for` and a `SurfaceKind`; it
answers the scene of schema 1 (`surface_kind.SCENE_SCHEMA`), masks its paths through `privacy_for`, refuses a surface
id the project has no surface of, and prints one line per part and per join in its text view.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_show_layout
"""
# story: story-sheet-says-out-of-date

import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ElementTree
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import layout  # noqa: E402
from fakes import FakeOutsideWorld  # noqa: E402
from spark import operation_catalogue  # noqa: E402
from platform_base.core import outcomes  # noqa: E402
from platform_base.core.result import Finding  # noqa: E402
from spark.layout import layout_operations, surface_kind  # noqa: E402
from spark.breadboard import before_power, breadboard_kind, planned_layout, sheet, wire_routing  # noqa: E402
from platform_base.core.codes import BAD_ARGUMENT  # noqa: E402
from platform_base.core.errors import SparkError  # noqa: E402
from spark.breadboard import sheet_reading  # noqa: E402
from spark.layout.kind_for import SURFACE_KINDS, kind_for, kind_with, surface_of  # noqa: E402
from spark.perfboard.perfboard_kind import PerfboardSurfaceKind  # noqa: E402
from spark.layout.layout_edits import LayoutEdits, SurfaceEdits  # noqa: E402
from spark.layout.add_surface import AddSurface  # noqa: E402
from spark.layout.edit_layout import EditLayout  # noqa: E402
from spark.layout.undo_redo import RedoLayoutEdit, UndoLayoutEdit  # noqa: E402
from spark.layout.scene_fingerprint import SceneFingerprint  # noqa: E402
from spark.layout.show_layout import ShowLayout, View  # noqa: E402
from spark.layout.surface_kind import SurfaceKind, SurfaceRef  # noqa: E402
from spark.records import spark_store  # noqa: E402

DATA = ROOT / "tests" / "data" / "breadboard"
#: The words of JSON Schema the walker knows: SCENE_SCHEMA uses no other (`exclusiveMinimum` since P1892, `additionalProperties` since P1893, `minimum` and the note `description` since P2029).
WORDS = {"type", "required", "properties", "items", "enum", "const", "minItems", "maxItems", "exclusiveMinimum", "additionalProperties",
         "minimum", "description"}
TYPES = {"object": dict, "array": list, "string": str, "integer": int, "number": (int, float), "boolean": bool,
         "null": type(None)}


def schema_errors(value, schema, at="data"):
    """Each place where `value` breaks `schema`, read with the WORDS only; an unknown word is an error too."""
    errors = ["%s: the schema word %s is not known" % (at, word) for word in set(schema) - WORDS]
    kinds = schema.get("type")
    if kinds is not None:
        kinds = kinds if isinstance(kinds, list) else [kinds]
        held = [kind for kind in kinds if isinstance(value, TYPES[kind])
                and not (kind in ("integer", "number") and isinstance(value, bool))]
        if not held:
            return errors + ["%s: %r is no %s" % (at, value, "/".join(kinds))]
    if "const" in schema and value != schema["const"]:
        errors.append("%s: %r is not %r" % (at, value, schema["const"]))
    if "enum" in schema and value not in schema["enum"]:
        errors.append("%s: %r is not one of %r" % (at, value, schema["enum"]))
    if "exclusiveMinimum" in schema and isinstance(value, (int, float)) and value <= schema["exclusiveMinimum"]:
        errors.append("%s: %r is not above %r" % (at, value, schema["exclusiveMinimum"]))
    if "minimum" in schema and isinstance(value, (int, float)) and value < schema["minimum"]:
        errors.append("%s: %r is below %r" % (at, value, schema["minimum"]))
    if isinstance(value, dict):
        errors += ["%s: %s is missing" % (at, key) for key in schema.get("required", ()) if key not in value]
        for key, inner in schema.get("properties", {}).items():
            errors += schema_errors(value[key], inner, "%s.%s" % (at, key)) if key in value else []
        for key in sorted(set(value) - set(schema.get("properties", {}))) if "additionalProperties" in schema else ():
            errors += schema_errors(value[key], schema["additionalProperties"], "%s.%s" % (at, key))
    if isinstance(value, list):
        errors += ["%s: %d items, fewer than %d" % (at, len(value), schema["minItems"])
                   for _ in [0] if "minItems" in schema and len(value) < schema["minItems"]]
        errors += ["%s: %d items, more than %d" % (at, len(value), schema["maxItems"])
                   for _ in [0] if "maxItems" in schema and len(value) > schema["maxItems"]]
        for index, item in enumerate(value):
            errors += schema_errors(item, schema["items"], "%s[%d]" % (at, index)) if "items" in schema else []
    return errors


class FakeKind(SurfaceKind):
    """A SurfaceKind with a scene of one part and one join, and the findings and notes a test gives."""

    name = "fake"

    def __init__(self, findings=(), notes=()):
        self.given_findings, self.given_notes, self.asked = list(findings), list(notes), []

    def read(self, project, surface):
        return "read"

    def plan(self, project, read, edits=None):
        return "plan"

    def scene(self, read, plan, all_holes, svg):
        self.asked.append((all_holes, svg))
        return {"schema": 1, "surface": {"id": "fake", "kind": "fake", "record": None}, "surfaces": [],
                "holes": [{"name": "1t.a", "group": "1t", "at": [1.0, 2.0], "taken_by": {"part": "Btn"}}],
                "parts": [{"id": "Btn", "step": 2, "turn": 90, "pins": [{"pin": "1.l", "hole": "1t.a"}]},
                          {"id": "board", "step": 1, "turn": 0, "pins": []}],
                "joins": [{"kind": "jumper", "holes": ["14t.a", "45b.f"], "ends": ["board A5", "R1 end 1"], "step": 7}],
                "steps": [{"number": 1, "words": "place the board"}]}

    def findings(self, plan):
        return self.given_findings

    def notes(self, plan):
        return self.given_notes


def run(operation, **values):
    values = dict({"project": Path("."), "surface": "breadboard", "holes": "taken", "svg": False}, **values)
    return operation.run(outside=FakeOutsideWorld(), **values)


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}), contextlib.redirect_stdout(out), \
            contextlib.redirect_stderr(err):
        code = layout.main(argv)
    return code, out.getvalue(), err.getvalue()


class TheOperationTest(unittest.TestCase):
    def test_it_hands_the_flags_to_the_kind_and_answers_its_scene(self):
        kind = FakeKind()
        result = run(ShowLayout(kind_for=lambda surface: kind), holes="all", svg=True)
        self.assertEqual((kind.asked, result.status(), result.data["parts"][0]["id"]), ([(True, True)], outcomes.OK, "Btn"))

    def test_the_text_view_lists_each_part_and_each_join(self):
        lines = run(ShowLayout(kind_for=lambda surface: FakeKind())).lines
        self.assertEqual(lines, ["fake: 2 parts, 1 joins, 1 holes taken", "  Btn, turned 90: 1.l in 1t.a",
                                 "  board, not turned: no pins", "  step 7, board A5 to R1 end 1: 14t.a, 45b.f"])

    def test_a_part_with_a_body_says_it_under_its_line_and_one_with_none_says_nothing(self):
        """P2037: the core's body of a breadboard part, under the part's line; a part with no `body` key (the fake kind's,
        a perfboard's) gets no line."""
        from spark.layout.show_layout import write_text_lines
        scene = {"surface": {"id": "breadboard"}, "holes": [], "joins": [], "parts": [
            {"id": "LedRed5mm", "turn": 0, "pins": [], "body": {"made_by": "family", "declines": []}},
            {"id": "R1", "turn": 0, "pins": [], "body": {"made_by": None, "declines": [
                {"maker": "family", "reason": "its family gives no verified height_mm", "missing": ["height_mm"]}]}},
            {"id": "board", "turn": 0, "pins": []}]}
        self.assertEqual(write_text_lines(scene)[1:], ["  LedRed5mm, not turned: no pins", "    body: family",
                                                        "  R1, not turned: no pins", "    body: flat; family declined: its family gives no verified height_mm",
                                                        "  board, not turned: no pins"])

    def test_a_stored_body_says_its_model_and_what_nobody_verified(self):
        from spark.layout.show_layout import write_text_lines
        body = {"made_by": "stored", "declines": [], "model": {"sha256": "ab" * 32, "bytes": 99, "triangles": 7946, "box_mm": {}},
                "seat": {"turn_deg": 0, "lift_mm": 0}, "not_verified": [{"words": "board thickness"}, {"words": "shield height"}]}
        scene = {"surface": {"id": "breadboard"}, "holes": [], "joins": [], "parts": [{"id": "board", "turn": 0, "pins": [], "body": body}]}
        self.assertEqual(write_text_lines(scene)[2], "    body: stored, model abababababab, 7946 triangles; not verified: board thickness, shield height")
        bare = dict(body, not_verified=[])
        scene["parts"][0]["body"] = bare
        self.assertEqual(write_text_lines(scene)[2], "    body: stored, model abababababab, 7946 triangles")

    def test_the_kind_s_findings_and_notes_reach_the_result(self):
        found = Finding(outcomes.PROBLEMS, "R1 end 1", "not_joined", "R1 end 1 is not joined", "wire from the sheet's steps")
        note = {"subject": "LedRed5mm", "code": "pin-off-holes", "sentence": "LedRed5mm: its pin A is not over a hole"}
        result = run(ShowLayout(kind_for=lambda surface: FakeKind([found], [note])))
        self.assertEqual((result.status(), result.notes), (outcomes.PROBLEMS, [note]))

    def test_the_keys_are_the_schema_s_and_the_schema_is_the_data_schema(self):
        self.assertEqual(ShowLayout.data_keys, tuple(surface_kind.SCENE_SCHEMA["properties"]))
        self.assertIs(ShowLayout().data_schema(), surface_kind.SCENE_SCHEMA)
        self.assertIs(operation_catalogue.CATALOGUE["show-layout"], ShowLayout)
        # P1237 L3: the table gains edit-layout, which test_operation_catalogue asks of every Operation
        self.assertEqual(layout_operations.OPERATIONS, {"show-layout": ShowLayout, "edit-layout": EditLayout, "add-surface": AddSurface,
                                                       "undo-layout-edit": UndoLayoutEdit, "redo-layout-edit": RedoLayoutEdit})


class FilesKind(FakeKind):
    """A FakeKind that reads one file of the project, `circuit.json`, as a real kind reads the build (P1579)."""

    def input_files(self, surface):
        return ("circuit.json",)


class TheFingerprintTest(unittest.TestCase):
    """P1579: the scene's `fingerprint` is the sha256 of what it is drawn from (the layout record, the kind's files, the view),
    and its `history` is the shown surface's counts of undo and redo."""

    def setUp(self):
        self.project = Path(tempfile.mkdtemp())
        (self.project / "circuit.json").write_text("[]")

    def tearDown(self):
        shutil.rmtree(self.project, ignore_errors=True)

    def shown(self, kind=None, **values):
        kind = kind or FilesKind()
        return run(ShowLayout(kind_for=lambda surface: kind), project=self.project, **values).data

    def test_the_scene_holds_a_sha256_and_the_history_in_the_schema_s_order(self):
        data = self.shown()
        self.assertRegex(data["fingerprint"], r"^[0-9a-f]{64}$")
        self.assertEqual(data["history"], {"last": None, "redo_last": None, "undo": 0, "redo": 0})
        self.assertEqual(list(data), [key for key in surface_kind.SCENE_SCHEMA["properties"] if key in data])
        self.assertEqual(schema_errors(data["history"], surface_kind.SCENE_SCHEMA["properties"]["history"]), [])

    def test_a_board_of_more_than_one_step_says_it_is_complete(self):
        class TwoSteps(FilesKind):
            def scene(self, read, plan, all_holes, svg):
                scene = super().scene(read, plan, all_holes, svg)
                return dict(scene, steps=scene["steps"] + [{"number": 2, "words": "put in Btn"}])

        data = self.shown(TwoSteps())
        self.assertEqual(data["finished_words"],
                         "The board is complete: 2 steps. Press Wire it step by step to wire it from step 1.")
        self.assertEqual(schema_errors(data["finished_words"], surface_kind.SCENE_SCHEMA["properties"]["finished_words"]), [])
        self.assertNotIn("finished_words", self.shown())  # one step: there is no step by step to press
        for shell in ("page.html", "app.html"):  # the sentence names the button that both shells show
            self.assertIn(">Wire it step by step</button>", (ROOT / "screens" / "shells" / shell).read_text())

    def test_a_board_with_a_finding_is_not_called_complete(self):
        class TwoSteps(FilesKind):
            def scene(self, read, plan, all_holes, svg):
                scene = super().scene(read, plan, all_holes, svg)
                return dict(scene, steps=scene["steps"] + [{"number": 2, "words": "put in Btn"}])

        found = Finding(outcomes.PROBLEMS, "R1 end 1", "not_joined", "R1 end 1 is not joined", "wire it")
        dropped = {"subject": "LedRed5mm", "code": "pin-off-holes", "sentence": "LedRed5mm: its pin A is not over a hole"}
        self.assertNotIn("finished_words", self.shown(TwoSteps([found])))


        class Dropped(TwoSteps):
            def moves_not_kept(self, plan):
                return [dropped]

        class Refused(TwoSteps):
            def refused_edits(self, plan):
                return {"LedRed5mm": found}

        self.assertNotIn("finished_words", self.shown(Dropped()))  # a move the plan could not keep
        self.assertNotIn("finished_words", self.shown(Refused()))  # an edit the plan did not keep
        self.assertIn("finished_words", self.shown(TwoSteps([], [dropped])))  # a note alone, as a tight pad, leaves it complete

    def test_the_same_inputs_give_the_same_fingerprint(self):
        self.assertEqual(self.shown()["fingerprint"], self.shown()["fingerprint"])

    def test_the_maker_alone_gives_the_scene_s_fingerprint_and_none_for_a_file_it_cannot_read(self):
        ref = SurfaceRef("breadboard", "fake", None)
        made = SceneFingerprint.of(self.project, FilesKind(), ref, View("breadboard", False, False), {})
        self.assertEqual(made, self.shown()["fingerprint"])
        (self.project / "circuit.json").chmod(0)
        try:
            self.assertIsNone(SceneFingerprint.of(self.project, FilesKind(), ref, View("breadboard", False, False), {}))
        finally:
            (self.project / "circuit.json").chmod(0o644)

    def test_a_change_of_the_layout_record_gives_a_new_fingerprint(self):
        before = self.shown()["fingerprint"]
        (self.project / ".spark").mkdir()
        (self.project / ".spark" / "layout-edits.json").write_text(json.dumps({"schema": 1, "surfaces": {}}))
        self.assertNotEqual(self.shown()["fingerprint"], before)

    def test_a_change_of_a_file_the_kind_reads_gives_a_new_fingerprint(self):
        before = self.shown()["fingerprint"]
        (self.project / "circuit.json").write_text("[1]")
        self.assertNotEqual(self.shown()["fingerprint"], before)

    def test_a_file_the_kind_does_not_name_changes_nothing(self):
        before = self.shown()["fingerprint"]
        (self.project / "other.json").write_text("[1]")
        self.assertEqual(self.shown()["fingerprint"], before)

    def test_another_kind_with_the_same_files_gives_another_fingerprint(self):
        class OtherKind(FilesKind):
            name = "other"

        self.assertNotEqual(self.shown(OtherKind())["fingerprint"], self.shown()["fingerprint"])

    def test_a_change_of_the_view_gives_another_fingerprint(self):
        plain = self.shown()["fingerprint"]
        prints = {plain, self.shown(holes="all")["fingerprint"], self.shown(svg=True)["fingerprint"]}
        self.assertEqual(len(prints), 3)

    def test_a_chosen_setting_gives_another_fingerprint_and_the_default_named_gives_the_same(self):
        class SettingKind(FilesKind):
            settings = (surface_kind.Setting("track-routing", ("one-pass", "rail-crossing"), "rail-crossing", "means"),)

        one_pass, default, none = (self.shown(SettingKind(), **values)["fingerprint"] for values in
                                   ({"track_routing": "one-pass"}, {"track_routing": "rail-crossing"}, {}))
        self.assertEqual(default, none)
        self.assertNotEqual(one_pass, none)

    def test_an_answer_with_a_finding_has_no_fingerprint(self):
        found = Finding(outcomes.PROBLEMS, "R1 end 1", "not_joined", "R1 end 1 is not joined", "wire it")
        data = self.shown(FilesKind([found]))
        self.assertNotIn("fingerprint", data)
        self.assertIn("history", data)

    def test_a_file_that_cannot_be_read_gives_no_fingerprint_and_the_plan_goes_on(self):
        (self.project / "circuit.json").chmod(0)  # read_bytes raises PermissionError, an OSError
        try:
            data = self.shown()
        finally:
            (self.project / "circuit.json").chmod(0o644)
        self.assertNotIn("fingerprint", data)
        self.assertEqual(data["parts"][0]["id"], "Btn")

    def test_the_history_is_the_shown_surface_s(self):
        row = {"label": {"part": "Btn", "pin": "1.l", "hole": "1t.a", "turn": 0}, "state": {"parts": [], "joins": []}}
        record = {"schema": 1, "surfaces": {"breadboard": {"kind": "fake", "record": None, "parts": []},
                                            "second": {"kind": "fake", "record": None, "parts": []}},
                  "history": {"second": {"past": [row, row], "future": [row]}}}
        (self.project / ".spark").mkdir()
        (self.project / ".spark" / "layout-edits.json").write_text(json.dumps(record))
        SURFACE_KINDS["fake"] = FilesKind
        self.addCleanup(SURFACE_KINDS.pop, "fake")
        shown = self.shown(surface="second")["history"]
        default = self.shown()["history"]
        self.assertEqual((shown["undo"], shown["redo"], default["undo"]), (2, 1, 0))


class TheSeenFingerprintTest(unittest.TestCase):
    """P1579: `--seen FINGERPRINT` with the fingerprint of the scene now answers that the scene is current, and plans nothing."""

    class Counting(FilesKind):
        def __init__(self, *given):
            super().__init__(*given)
            self.planned = 0

        def plan(self, project, read, edits=None):
            self.planned += 1
            return super().plan(project, read, edits)

    def setUp(self):
        self.project = Path(tempfile.mkdtemp())
        (self.project / "circuit.json").write_text("[]")
        self.kind = self.Counting()
        self.operation = ShowLayout(kind_for=lambda surface: self.kind)

    def tearDown(self):
        shutil.rmtree(self.project, ignore_errors=True)

    def shown(self, **values):
        return run(self.operation, project=self.project, **values)

    def test_the_fingerprint_now_gives_no_data_a_note_and_no_plan(self):
        seen = self.shown().data["fingerprint"]
        self.kind.planned = 0
        result = self.shown(seen=seen)
        self.assertEqual((result.data, result.status(), self.kind.planned), (None, outcomes.OK, 0))
        self.assertEqual([note["code"] for note in result.notes], ["scene_current"])
        self.assertEqual(result.lines, ["the layout is as you hold it"])

    def test_an_older_fingerprint_gives_the_whole_scene(self):
        seen = self.shown().data["fingerprint"]
        (self.project / "circuit.json").write_text("[1]")
        result = self.shown(seen=seen)
        self.assertEqual((result.data["parts"][0]["id"], self.kind.planned), ("Btn", 2))
        self.assertNotEqual(result.data["fingerprint"], seen)

    def test_a_fingerprint_of_another_view_gives_the_whole_scene(self):
        seen = self.shown(svg=True).data["fingerprint"]
        self.assertIsNotNone(self.shown(seen=seen).data)

    def test_a_record_that_cannot_be_read_is_still_refused(self):
        seen = self.shown().data["fingerprint"]
        (self.project / ".spark").mkdir()
        (self.project / ".spark" / "layout-edits.json").write_text("{")
        result = self.shown(seen=seen)
        self.assertEqual((result.data, result.status()), (None, outcomes.COULD_NOT_RUN))

    def test_a_seen_that_is_no_fingerprint_gives_the_whole_scene(self):
        self.assertIsNotNone(self.shown(seen="not a fingerprint").data)

    def test_the_cli_takes_the_flag_and_prints_the_status_line(self):
        shutil.copy(DATA / "button-light-xiao" / "requirements.json", self.project / "requirements.json")
        code, out, _ = run_cli(["show", "--project", str(self.project), "--seen", "abc"])
        self.assertEqual(code, 2)  # an unbuilt project, still refused: the flag is taken
        self.assertIn("nothing is built at", out)


class TheStaleSheetNoteTest(unittest.TestCase):
    """P1966: a kept sheet drawn from other layout edits than the record's now is said by a note, on the --seen path too, with the build as the next
    step. A build from other requirements is not here: show-layout refuses it already."""

    def project(self, drawn_parts):
        """button-light-xiao with a kept sheet whose built-from.json drew `drawn_parts`; the layout record holds none."""
        project = Path(tempfile.mkdtemp()) / "button-light-xiao"
        shutil.copytree(DATA / "button-light-xiao", project)
        self.addCleanup(shutil.rmtree, project.parent, True)
        (project / "breadboard.md").write_text("# the sheet\n")
        built_from = project / "dist" / "board" / "built-from.json"
        with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}):  # an empty store; P2111: the build's own writer, with the edits it drew
            sheet.record_built_from(project / "requirements.json", built_from)
        built_from.write_text(json.dumps(dict(json.loads(built_from.read_text()), layout_edits={"parts": drawn_parts})))
        return project

    def shown(self, project, *flags):
        return run_cli(["show", "--project", str(project), *flags])[1]

    def test_a_sheet_from_other_layout_edits_is_noted_and_offers_the_build(self):
        project = self.project([{"part": "R1"}])
        answer = json.loads(self.shown(project, "--json"))
        self.assertEqual((answer["status"], [note["code"] for note in answer["notes"]]), ("ok", ["sheet_stale"]))
        self.assertEqual([step["op"] for step in answer["next"]], ["build-board"])
        self.assertIn("Press Build the board.", answer["notes"][0]["sentence_on_page"])
        self.assertIn(answer["notes"][0]["sentence"], self.shown(project))

    def test_a_refusal_that_asks_to_build_again_offers_the_build_and_one_that_does_not_offers_none(self):
        project = self.project([])
        requirements = project / "requirements.json"
        requirements.write_text(json.dumps(dict(json.loads(requirements.read_text()), goal="other")))  # P1980: other requirements than the build drew
        answer = json.loads(self.shown(project, "--json"))
        self.assertEqual(answer["status"], "could-not-run")
        self.assertEqual([step["op"] for step in answer["next"]], ["build-board"])
        self.assertIn("Press Build the board.", answer["unchecked"][0]["fix_on_page"])
        (project / ".spark").mkdir(exist_ok=True)
        (project / ".spark" / "layout-edits.json").write_text("{")
        unusable = json.loads(self.shown(project, "--json"))
        self.assertEqual((unusable["status"], unusable.get("next") or []), ("could-not-run", []))

    def test_a_current_sheet_has_no_note_and_no_next(self):
        answer = json.loads(self.shown(self.project([]), "--json"))
        self.assertEqual((answer.get("notes") or [], answer.get("next") or []), ([], []))

    def test_a_scene_the_caller_holds_still_says_the_sheet_is_stale(self):
        project = self.project([{"part": "R1"}])
        seen = json.loads(self.shown(project, "--json"))["data"]["fingerprint"]
        answer = json.loads(self.shown(project, "--json", "--seen", seen))
        self.assertEqual([note["code"] for note in answer["notes"]], ["scene_current", "sheet_stale"])
        self.assertEqual([step["op"] for step in answer["next"]], ["build-board"])

    def test_a_kept_sheet_with_no_built_from_record_is_stale_not_a_crash(self):
        project = self.project([])
        (project / "dist" / "board" / "built-from.json").unlink()
        self.assertIsNotNone(sheet_reading.why_sheet_stale(project))

    def test_a_requirements_file_that_is_no_json_leaves_the_sheet_stale_with_the_sentence(self):
        project = self.project([])
        (project / "requirements.json").write_text("{")
        self.assertEqual(sheet_reading.why_sheet_stale(project), (None, "breadboard.md is from other requirements than requirements.json"))


class TheNotesStayInsideThePictureTest(unittest.TestCase):
    """P1574 #2236: every note and caption line ends inside the picture's right edge, before and after a part moves (pad labels are P2149)."""

    def drawn(self, project):
        data = json.loads(run_cli(["show", "--project", str(project), "--svg", "--json"])[1])["data"]
        left, _, width, _ = data["view_box"]
        root = ElementTree.fromstring(data["svg"])
        texts = [one for one in root.findall("{http://www.w3.org/2000/svg}text") if one.get("class") in ("note", "caption") and not one.get("transform")]
        return texts, left + width

    def test_a_note_line_ends_inside_the_right_edge_before_and_after_the_led_moves(self):
        project = Path(tempfile.mkdtemp()) / "button-light-xiao"
        shutil.copytree(DATA / "button-light-xiao", project)
        self.addCleanup(shutil.rmtree, project.parent, True)
        for moved in (False, True):
            if moved:
                code = run_cli(["edit", "--project", str(project), "--part", "LedRed5mm", "--pin", "A", "--hole", "20t.e"])[0]
                self.assertEqual(code, 0)
            texts, edge = self.drawn(project)
            self.assertTrue([one for one in texts if one.get("class") == "note"], moved)
            for one in texts:
                end = float(one.get("x")) + 0.55 * float(one.get("font-size")) * len(one.text)
                self.assertLessEqual(end, edge, (moved, one.text))


class TheFilesOfTheRealKindsTest(unittest.TestCase):
    """P1579: each real kind names the files its plan reads, so a rebuild, a Wokwi move, a wiring change or a changed part record changes the fingerprint."""

    NAMED = ("requirements.json", "dist/board/circuit.json", "dist/board/built-from.json", "breadboard.json", "wiring-record.json",
             "parts", "boards", "spark:parts", "spark:boards", "spark:data/part-families.json", "spark:data/breadboards.json",
             "spark:data/wokwi-geometry.json", "store:shelf")

    def test_the_breadboard_names_the_build_the_diagram_the_wiring_record_and_every_layer_of_records(self):
        self.assertEqual(SURFACE_KINDS["breadboard"]().input_files(SurfaceRef("breadboard", "breadboard", None)), self.NAMED)

    def test_the_perfboard_names_the_same_and_its_own_record_is_among_them(self):
        self.assertEqual(SURFACE_KINDS["perfboard"]().input_files(SurfaceRef("perfboard", "perfboard", "FIT0193")), self.NAMED)

    def test_each_data_file_the_scene_reads_is_named_and_exists(self):
        """P1893: the scene reads three files of spark's data/ (the families' sizes, the breadboards, the Wokwi geometry), so a
        spark update that changes one gives a new fingerprint."""
        named = SURFACE_KINDS["breadboard"]().input_files(SurfaceRef("breadboard", "breadboard", None))
        for name in ("part-families.json", "breadboards.json", "wokwi-geometry.json"):
            with self.subTest(file=name):
                self.assertIn("spark:data/" + name, named)
                self.assertTrue((ROOT / "data" / name).is_file())


class TheTextViewWhenItStopsTest(unittest.TestCase):
    """The review of #2014: a run that stops says why in its text view, not 0 bytes or one bare line."""

    def test_an_unbuilt_project_says_why_and_its_fix_in_the_text_view(self):
        project = Path(tempfile.mkdtemp())
        shutil.copy(DATA / "button-light-xiao" / "requirements.json", project / "requirements.json")
        code, out, _ = run_cli(["show", "--project", str(project)])
        self.assertEqual(code, 2)
        self.assertIn("nothing is built at", out)
        self.assertIn("check_spine.py", out)
        self.assertNotIn(str(project), out)

    def test_a_stopped_plan_and_a_note_are_in_the_text_view_with_the_fix(self):
        class Stopped(FakeKind):
            def scene(self, read, plan, all_holes, svg):
                return dict(super().scene(read, plan, all_holes, svg), holes=None, parts=None, joins=None)

        found = Finding(outcomes.COULD_NOT_RUN, "Motor", "no_drawing_fact", "nothing says how to draw Motor",
                        "research.py --part dc-motor --project . asks for the physical facts that draw it")
        note = {"subject": "LedRed5mm", "code": "pin-off-holes", "sentence": "LedRed5mm: its pin A is not over a hole"}
        lines = run(ShowLayout(kind_for=lambda surface: Stopped([found], [note]))).lines
        self.assertEqual(lines, ["fake: no layout planned", "  Motor: nothing says how to draw Motor",
                                 "    fix: research.py --part dc-motor --project . asks for the physical facts that draw it",
                                 "  LedRed5mm: its pin A is not over a hole"])


def shown_json(fixture, *flags):
    """The scene of one copied fixture of tests/data/breadboard, through layout.py show --json."""
    project = Path(tempfile.mkdtemp()) / fixture
    shutil.copytree(DATA / fixture, project)
    code, out, _ = run_cli(["show", "--project", str(project), "--json"] + list(flags))
    return json.loads(out)["data"], project


class TheHolesUnderABodyTest(unittest.TestCase):
    """P1237 L2: with --holes all, each hole under a part's body is {"part": ID, "body": true}, rail holes too; the
    default call lists none, and the text view's count is the same in both."""

    @classmethod
    def setUpClass(cls):
        cls.firebeetle, cls.project = shown_json("button-light", "--holes", "all")
        cls.firebeetle_taken, _ = shown_json("button-light")
        cls.epaper, _ = shown_json("epaper", "--holes", "all")

    @staticmethod
    def bodies(scene):
        return {hole["name"]: hole for hole in scene["holes"] if hole["taken_by"] and hole["taken_by"].get("body")}

    def test_a_hole_under_the_board_s_body_is_marked_with_the_board(self):
        pins = {pin["hole"] for part in self.firebeetle["parts"] for pin in part["pins"]}
        under = self.bodies(self.firebeetle)
        self.assertTrue(under)
        self.assertIn({"part": "board", "body": True}, [hole["taken_by"] for hole in under.values()])
        self.assertEqual(set(under) & pins, set())

    def test_a_rail_hole_under_the_e_paper_is_marked_the_same_way(self):
        rails = [hole for hole in self.bodies(self.epaper).values() if hole["group"] in ("tp", "tn", "bp", "bn")]
        self.assertTrue(rails)
        self.assertEqual(rails[0]["taken_by"], {"part": "Epaper2in9BwrMhEtLive", "body": True})

    def test_the_default_call_holds_no_hole_under_a_body(self):
        self.assertEqual(self.bodies(self.firebeetle_taken), {})

    def test_the_text_view_counts_the_same_holes_in_both_modes(self):
        _, default, _ = run_cli(["show", "--project", str(self.project)])
        _, every, _ = run_cli(["show", "--project", str(self.project), "--holes", "all"])
        count = [line for line in default.splitlines() if line.endswith("holes taken")]
        self.assertEqual(count, [line for line in every.splitlines() if line.endswith("holes taken")])
        self.assertEqual(count[0].split(", ")[-1], "%d holes taken" % len(self.firebeetle_taken["holes"]))


class TheSceneEditsTest(unittest.TestCase):
    """P1237 L3 (D15): the scene holds the layout record's part edits of its surface, each with `kept`."""

    def test_the_scene_holds_each_edit_with_kept_and_meets_the_schema(self):
        project = Path(tempfile.mkdtemp()) / "button-light"
        shutil.copytree(DATA / "button-light", project)
        (project / ".spark").mkdir()
        parts = [{"part": "TactileButton", "pin": "1.l", "hole": "50t.e", "turn": 90},
                 {"part": "LedRed5mm", "pin": "A", "hole": "50t.e", "turn": 0}]
        (project / ".spark" / "layout-edits.json").write_text(json.dumps({"schema": 1, "surfaces": {"breadboard": {
            "kind": "breadboard", "record": None, "parts": parts}}}))
        code, out, _ = run_cli(["show", "--project", str(project), "--json"])
        data = json.loads(out)["data"]
        self.assertEqual(code, 0)  # an edit not kept is a note, as a move not kept is
        self.assertEqual(data["edits"], [dict(parts[0], kept=True), dict(parts[1], kept=False)])
        left_out = ("view_box", "svg", "undrawn", "picture_note", "body_notes", "flat_note", "finished_words")  # P1854: a board with an edit not kept is not called complete
        self.assertEqual(tuple(data), tuple(key for key in ShowLayout.data_keys if key not in left_out))
        self.assertEqual(schema_errors(data, surface_kind.SCENE_SCHEMA), [])
        tactile = next(part for part in data["parts"] if part["id"] == "TactileButton")
        self.assertEqual(tactile["pins"][0], {"pin": "A", "hole": "50t.e", "step": 2})

    def test_the_schema_refuses_a_pin_with_no_step(self):
        # P1464: a pin's step is required (it may be null, but it is there)
        part = {"id": "R1", "step": 4, "turn": 0, "pins": [{"pin": "1", "hole": "24b.g", "step": None}]}
        self.assertEqual(schema_errors(part, surface_kind._PART), [])
        del part["pins"][0]["step"]
        self.assertEqual(schema_errors(part, surface_kind._PART), ["data.pins[0]: step is missing"])

    def test_with_no_record_the_scene_s_edits_are_empty(self):
        self.assertEqual(run(ShowLayout(kind_for=lambda surface: FakeKind())).data["edits"], [])


class TheTrackRoutingTest(unittest.TestCase):
    """P1559 stage 2: the setting `breadboard-track-routing` is `--track-routing` on show-layout and edit-layout, for one run."""

    @classmethod
    def setUpClass(cls):
        cls.project = Path(tempfile.mkdtemp()) / "walk-c6"
        shutil.copytree(DATA / "walk-c6", cls.project)

    def show(self, *flags):
        code, out, _ = run_cli(["show", "--project", str(self.project), "--svg", "--json", *flags])
        return code, json.loads(out)

    def test_the_kind_declares_the_setting_with_its_members_and_the_default_rail_crossing(self):
        setting, = SURFACE_KINDS["breadboard"].settings
        self.assertEqual((setting.name, setting.members, setting.default), ("track-routing", ("one-pass", "rail-crossing", "bus-together"), "rail-crossing"))

    def test_the_default_is_rail_crossing_and_one_pass_is_the_way_back_in_the_picture_alone(self):
        code, default = self.show()
        _, named = self.show("--track-routing", "rail-crossing")
        code_off, off = self.show("--track-routing", "one-pass")
        self.assertEqual((code, code_off, off["status"]), (0, 0, "ok"))
        self.assertEqual(default["data"], named["data"])
        self.assertNotIn("passes_over", json.dumps(default["data"]))
        self.assertEqual(schema_errors(off["data"], surface_kind.SCENE_SCHEMA), [])
        for key in ("holes", "parts", "joins", "steps", "edits", "join_edits"):
            self.assertEqual(off["data"][key], default["data"][key], key)
        self.assertNotEqual(off["data"]["svg"], default["data"]["svg"])

    def test_the_default_kind_routes_rail_crossing_as_the_sheet_does_and_one_pass_does_not(self):
        self.assertTrue(SURFACE_KINDS["breadboard"]().json_scene.maker.router.rail_crossing)
        self.assertTrue(sheet.SCENE_MAKER.router.rail_crossing)
        off = SURFACE_KINDS["breadboard"]().with_settings({"track-routing": "one-pass"})
        self.assertFalse(off.json_scene.maker.router.rail_crossing)

    def test_bus_together_is_another_picture_of_the_same_holes_parts_joins_steps_and_edits(self):
        code, default = self.show()
        code_bus, bus = self.show("--track-routing", "bus-together")
        self.assertEqual((code, code_bus, bus["status"]), (0, 0, "ok"))
        self.assertEqual(schema_errors(bus["data"], surface_kind.SCENE_SCHEMA), [])
        for key in ("holes", "parts", "joins", "steps", "edits", "join_edits"):
            self.assertEqual(bus["data"][key], default["data"][key], key)
        self.assertNotEqual(bus["data"]["svg"], default["data"]["svg"])

    def test_bus_together_routes_rail_crossing_with_its_two_weights_and_the_bus_finder(self):
        # P1587 decision 6: the member keeps the rail crossing, and adds the weights and the finder
        router = SURFACE_KINDS["breadboard"]().with_settings({"track-routing": "bus-together"}).json_scene.maker.router
        self.assertTrue(router.rail_crossing)
        self.assertEqual(router.weights, wire_routing.BUS_TOGETHER_WEIGHTS)
        self.assertIsInstance(router.buses, wire_routing.SamePartsBusFinder)

    def test_one_pass_and_rail_crossing_have_no_weights_of_their_own_and_find_no_bus(self):
        for member in ("one-pass", "rail-crossing"):
            router = planned_layout.scene_maker_for(member).router
            self.assertEqual((router.weights, router.buses), (None, None), member)

    def test_the_sheet_s_default_stays_rail_crossing_and_each_member_is_one_router_of_the_table(self):
        self.assertEqual(planned_layout.DEFAULT_TRACK_ROUTING, "rail-crossing")
        self.assertEqual(planned_layout.TRACK_ROUTINGS, tuple(planned_layout.TRACK_ROUTER_OF))
        self.assertEqual(planned_layout.TRACK_ROUTINGS, ("one-pass", "rail-crossing", "bus-together"))
        for member, router in planned_layout.TRACK_ROUTER_OF.items():
            self.assertIs(planned_layout.scene_maker_for(member).router, router, member)

    def test_every_member_is_named_in_the_means_the_help_and_the_agents_page(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit):
            layout.main(["show", "--help"])
        help_text, page = " ".join(out.getvalue().split()), (ROOT / "docs" / "guide" / "agents" / "layout.md").read_text()
        for member in planned_layout.TRACK_ROUTINGS:
            with self.subTest(member):
                self.assertIn(member, breadboard_kind.TRACK_ROUTING_MEANS)
                self.assertIn(member, help_text)
                self.assertIn(member, page)
        self.assertIn("`--track-routing rail-crossing|one-pass|bus-together`", page)

    def test_one_maker_for_a_member_the_sheet_and_the_kind_build_the_same_way(self):
        self.assertIs(type(planned_layout.scene_maker_for("rail-crossing")), type(sheet.SCENE_MAKER))
        self.assertIs(type(planned_layout.scene_maker_for("one-pass").router), type(sheet.SCENE_MAKER.router))
        off = SURFACE_KINDS["breadboard"]().with_settings({"track-routing": "one-pass"}).json_scene.maker
        self.assertIs(off.pictures, sheet.SCENE_MAKER.pictures)
        self.assertIs(off.colors, sheet.SCENE_MAKER.colors)

    def test_a_member_that_is_none_is_refused_with_the_three_names(self):
        with self.assertRaises(SparkError) as refused:
            SURFACE_KINDS["breadboard"]().with_settings({"track-routing": "two-pass"})
        self.assertEqual((refused.exception.code, refused.exception.fix), (BAD_ARGUMENT, "give --track-routing one of: one-pass, rail-crossing, bus-together"))

    def test_a_breadboard_still_refuses_the_trail_spacing_and_a_perfboard_the_track_routing(self):
        code, out, _ = run_cli(["show", "--project", str(self.project), "--trail-spacing", "strict", "--json"])
        self.assertEqual((code, json.loads(out)["unchecked"][0]["code"]), (2, "bad_argument"))
        self.assertIn("--trail-spacing is no setting of a breadboard", json.loads(out)["unchecked"][0]["sentence"])
        with self.assertRaises(SparkError) as refused:
            kind_with(PerfboardSurfaceKind(), {"track-routing": "rail-crossing"}, "perfboard")
        self.assertIn("--track-routing is no setting of a perfboard", str(refused.exception))

    def test_edit_layout_repeats_the_flag_in_its_next_steps(self):
        code, out, _ = run_cli(["edit", "--project", str(self.project), "--clear", "--dry-run", "--track-routing", "one-pass", "--json"])
        write, = json.loads(out)["next"]
        self.assertEqual((code, write["argv"][-3:]), (0, ["--track-routing", "one-pass", "--clear"]))

    def test_the_help_says_the_sheet_follows_the_default(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit):
            layout.main(["show", "--help"])
        text = " ".join(out.getvalue().split())
        self.assertIn("--track-routing MEMBER", text)
        self.assertIn("The sheet follows the default", text)


class TheProjectRecordsAreInputsTest(unittest.TestCase):
    """P1579 review: the design loader reads the project's own parts/ and boards/, so a change there is a change of the scene."""

    def setUp(self):
        self.project = Path(tempfile.mkdtemp()) / "button-light-xiao"
        shutil.copytree(DATA / "button-light-xiao", self.project)
        self.addCleanup(shutil.rmtree, self.project.parent, True)

    def show(self, *flags):
        code, out, _ = run_cli(["show", "--project", str(self.project), "--json", *flags])
        return json.loads(out)

    def assert_refused(self, record):
        """P2111: a record that differs from the one the build read refuses the scene, so no fingerprint is given for it.
        (The fingerprint tests here passed only because the restamped built-from.json changed; the P2111 refuter showed it.)"""
        answer = self.show()
        self.assertEqual((answer["status"], answer["data"], [item["code"] for item in answer["unchecked"]]),
                         ("could-not-run", None, ["built_from_other_records"]))
        self.assertIn(record, answer["unchecked"][0]["sentence"])

    def test_a_changed_part_record_of_the_project_refuses_the_scene(self):
        (self.project / "parts").mkdir()
        (self.project / "parts" / "tactile-button.json").write_text((ROOT / "parts" / "tactile-button.json").read_text() + "\n")
        self.assert_refused("tactile-button")

    def test_a_changed_board_record_of_the_project_refuses_the_scene(self):
        board = self.project / "boards" / "xiao-esp32-c6-fresh.json"
        board.write_text(board.read_text() + "\n")
        self.assert_refused("xiao-esp32-c6-fresh")

    def test_a_broken_part_record_with_seen_is_could_not_run_never_current(self):
        seen = self.show()["data"]["fingerprint"]
        (self.project / "parts").mkdir()
        (self.project / "parts" / "tactile-button.json").write_text("{")
        answer = self.show("--seen", seen)
        self.assertEqual((answer["status"], answer["data"]), ("could-not-run", None))
        self.assertNotIn("scene_current", json.dumps(answer))


class TheBeforePowerTest(unittest.TestCase):
    """P888 (#1258): the scene holds `before_power`, the items to check before power and the records, which the sheet prints
    under "Before you power it": the same value, `wiring_data`'s. A project the plan cannot read gives no scene, so no key."""

    def copy(self, name):
        project = Path(tempfile.mkdtemp()) / name
        shutil.copytree(DATA / name, project)
        return project

    def shown(self, project):
        code, out, _ = run_cli(["show", "--project", str(project), "--json"])
        return code, json.loads(out)

    def test_the_scene_holds_what_the_sheet_prints_on_the_two_fixtures(self):
        for name in ("button-light", "motor"):
            with self.subTest(fixture=name):
                project = self.copy(name)
                with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}):
                    held = sheet.wiring_data(project / "requirements.json").before_power
                code, envelope = self.shown(project)
                # the motor is not drawn (a drawing fact is missing), so it answers could-not-run, and still names what to check
                self.assertEqual(code, 0 if name == "button-light" else 2)
                self.assertEqual(envelope["data"]["before_power"], held.as_data())
                self.assertEqual(schema_errors(envelope["data"], surface_kind.SCENE_SCHEMA), [])
                self.assertEqual(tuple(envelope["data"]), tuple(key for key in ShowLayout.data_keys if key in envelope["data"]))
                self.assertTrue(held.items)

    def test_the_steps_of_the_answer_are_the_steps_wiring_data_holds(self):
        # the card's done-when: the answer's steps equal sheet.wiring_data's; the answer's words end with the step's holes (P1267), wiring_data's do not
        project = self.copy("button-light")
        with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}):
            steps = sheet.wiring_data(project / "requirements.json").steps
        _, envelope = self.shown(project)
        self.assertEqual([(step["number"], step["words"].partition(" Holes: ")[0]) for step in envelope["data"]["steps"]], [(step.number, step.words) for step in steps])

    def test_each_item_holds_the_fields_of_a_before_power_item(self):
        _, envelope = self.shown(self.copy("motor"))
        items = envelope["data"]["before_power"]["items"]
        self.assertEqual({tuple(item) for item in items}, {before_power.BeforePowerItem._fields})
        self.assertIsInstance(items[0]["users"], list)

    def test_the_agents_page_names_the_key_and_each_field_of_an_item(self):
        # the card asks for the contract to be written down: layout.md's paragraph on `before_power` names items, records and each field
        page = (ROOT / "docs" / "guide" / "agents" / "layout.md").read_text().splitlines()
        paragraph = next(line for line in page if line.startswith("`before_power` ("))
        self.assertTrue(any(line.startswith("| `before_power` |") for line in page))
        for word in ("items", "records", *before_power.BeforePowerItem._fields):
            self.assertIn("`%s`" % word, paragraph)

    def test_a_fake_kind_with_no_before_power_leaves_the_key_out(self):
        self.assertNotIn("before_power", run(ShowLayout(kind_for=lambda surface: FakeKind())).data)

    def test_a_project_the_build_cannot_be_read_from_refuses_with_its_own_code_and_writes_nothing(self):
        def no_build(project):
            shutil.rmtree(project / "dist")

        def unreadable(project):
            (project / "dist" / "board" / "circuit.json").write_text("{")

        def failed(project):
            circuit = project / "dist" / "board" / "circuit.json"
            circuit.write_text(json.dumps(json.loads(circuit.read_text()) + [{"type": "source_trace_error"}]))

        def other_requirements(project):
            requirements = project / "requirements.json"
            requirements.write_text(json.dumps(dict(json.loads(requirements.read_text()), changed_since_the_build=True)))

        def other_records(project):  # P2111: the folder is a project whose copy of the button, edited after the build, now wins
            (project / ".spark").mkdir()
            (project / "parts").mkdir()
            record = json.loads((ROOT / "parts" / "tactile-button.json").read_text())
            record["power"][0]["rail"] = "logic"
            (project / "parts" / "tactile-button.json").write_text(json.dumps(record))

        def no_record_hashes(project):
            kept = project / "dist" / "board" / "built-from.json"
            kept.write_text(json.dumps({key: value for key, value in json.loads(kept.read_text()).items() if key != "records_sha256"}))

        for code, spoil in (("not_built", no_build), ("build_unreadable", unreadable), ("build_failed", failed),
                            ("built_from_other_requirements", other_requirements), ("built_from_other_records", other_records),
                            ("built_from_unknown_records", no_record_hashes)):
            with self.subTest(code=code):
                project = self.copy("button-light")
                spoil(project)
                before = {path.relative_to(project): path.read_bytes() for path in project.rglob("*") if path.is_file()}
                exit_code, envelope = self.shown(project)
                after = {path.relative_to(project): path.read_bytes() for path in project.rglob("*") if path.is_file()}
                self.assertEqual((exit_code, envelope["status"], envelope["data"], [item["code"] for item in envelope["unchecked"]]),
                                 (2, "could-not-run", None, [code]))
                self.assertEqual(after, before)
                said = {"built_from_other_records": "the part record tactile-button (the project copy parts/tactile-button.json) differs",
                        "built_from_unknown_records": "was built before spark kept record fingerprints"}
                if code in said:
                    self.assertIn(said[code], envelope["unchecked"][0]["sentence"])
                    self.assertIn("build again in the project folder", envelope["unchecked"][0]["sentence"])
                    self.assertIn("build again in the project folder", envelope["unchecked"][0]["fix"])


class TheBreadboardThroughTheCliTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.project = Path(tempfile.mkdtemp()) / "button-light-xiao"
        shutil.copytree(DATA / "button-light-xiao", cls.project)
        cls.code, out, _ = run_cli(["show", "--project", str(cls.project), "--svg", "--json"])
        cls.envelope = json.loads(out)

    def test_a_real_svg_answer_holds_every_data_key_and_meets_the_schema(self):
        self.assertEqual((self.code, self.envelope["status"], self.envelope["op"]), (0, "ok", "show-layout"))
        self.assertEqual(tuple(self.envelope["data"]), ShowLayout.data_keys)
        self.assertEqual(schema_errors(self.envelope["data"], surface_kind.SCENE_SCHEMA), [])

    def test_each_part_says_who_drew_its_top_view_or_what_a_missing_one_lacks(self):
        # P1450 L4: the key comes with --svg; a drawn part has `missing: []`, a part with no top view has made_by null
        parts = {part["id"]: part["picture"] for part in self.envelope["data"]["parts"]}
        self.assertEqual(parts["R1"]["made_by"], "family")
        self.assertEqual(parts["R1"]["missing"], [])
        self.assertIsNone(parts["board"]["made_by"])
        self.assertTrue(any("physical.header.doubtful_pads" in one for one in parts["board"]["missing"]), parts["board"])
        plain, _ = shown_json("button-light-xiao")
        self.assertTrue(all("picture" not in part for part in plain["parts"]))

    def test_a_kept_top_view_names_its_maker_and_how_near_it_is(self):
        data, _ = shown_json("button-light", "--svg")
        board = next(part["picture"] for part in data["parts"] if part["id"] == "board")
        self.assertEqual((board["made_by"], board["likeness"], board["missing"]), ("the PO", "near", []))
        self.assertIn("6954d56a", board["credit"])

    def test_the_walker_refuses_a_number_at_or_below_an_exclusive_minimum(self):
        # P1892: the walker knows exclusiveMinimum
        bound = {"type": "number", "exclusiveMinimum": 0}
        self.assertEqual((schema_errors(0, bound), schema_errors(0.1, bound)), (["data: 0 is not above 0"], []))

    def test_a_family_s_sizes_hold_numbers_lists_and_nulls_never_words(self):
        # P1893: the walker knows additionalProperties, and the real _FAMILY refuses a size in words
        family = {"id": "led-round-5mm", "parameters": {}}
        self.assertEqual([schema_errors(dict(family, sizes=sizes), surface_kind._FAMILY) for sizes in
                          ({"x_mm": "8.6"}, {"x_mm": None}, {"x_mm": [1, 2]})],
                         [["data.sizes.x_mm: '8.6' is no number/array/null"], [], []])
        self.assertEqual(schema_errors(dict(family, conventions={"x_mm": None}), surface_kind._FAMILY),
                         ["data.conventions.x_mm: None is no number/array"])

    def test_a_real_scene_with_a_thickness_of_0_breaks_the_scene_schema(self):
        # P1892, row 8's killer (L1): the real SCENE_SCHEMA, not a schema the test wrote
        broken = dict(self.envelope["data"], surface=dict(self.envelope["data"]["surface"], thickness_mm=0))
        self.assertEqual(schema_errors(broken, surface_kind.SCENE_SCHEMA), ["data.surface.thickness_mm: 0 is not above 0"])

    def test_the_walker_sees_a_broken_answer(self):
        broken = dict(self.envelope["data"], schema=2, joins=[{"kind": "rope", "holes": [], "ends": [], "step": "7"}])
        self.assertEqual(schema_errors(broken, surface_kind.SCENE_SCHEMA),
                         ["data.schema: 2 is not 1", "data.joins[0].kind: 'rope' is not one of ['jumper', 'bare-wire', 'bridge']",
                          "data.joins[0].ends: 0 items, fewer than 1", "data.joins[0].step: '7' is no integer"])

    def test_an_absolute_project_with_no_build_shows_no_home_path_and_the_run_is_masked(self):
        # D9: the CLI masks through privacy_for, the paths mask the audit and the flow share; a server reaches the
        # Operation only through a runner that passes it (R1, R2)
        self.assertIs(ShowLayout.privacy_for, spark_store.privacy_for)
        project = Path(tempfile.mkdtemp())
        shutil.copy(DATA / "button-light-xiao" / "requirements.json", project / "requirements.json")
        code, out, _ = run_cli(["show", "--project", str(project), "--json"])
        envelope = json.loads(out)
        self.assertEqual((code, envelope["status"], [item["code"] for item in envelope["unchecked"]]),
                         (2, "could-not-run", ["not_built"]))
        self.assertNotIn(str(Path.home()), out)
        self.assertNotIn(str(project), out)
        masked = ShowLayout.privacy_for(project).mask_text("%s/dist/board/circuit.json" % project)
        self.assertEqual(masked, "dist/board/circuit.json")

    def test_an_unreadable_layout_record_could_not_run_by_its_code_with_its_filled_fix(self):
        project = Path(tempfile.mkdtemp()) / "button-light"
        shutil.copytree(DATA / "button-light", project)
        (project / ".spark").mkdir()
        (project / ".spark" / "layout-edits.json").write_text("{")
        code, out, _ = run_cli(["show", "--project", str(project), "--json"])
        envelope = json.loads(out)
        self.assertEqual((code, envelope["unchecked"][0]["code"]), (2, "layout_record_unreadable"))
        self.assertIn("move .spark/layout-edits.json aside", envelope["unchecked"][0]["fix"])
        self.assertNotIn("%(", envelope["unchecked"][0]["fix"])

    def test_an_unknown_surface_could_not_run_with_its_code(self):
        code, out, _ = run_cli(["show", "--project", str(self.project), "--surface", "perfboard", "--json"])
        envelope = json.loads(out)
        self.assertEqual((code, [item["code"] for item in envelope["unchecked"]]), (2, ["unknown_surface"]))

    def test_a_record_entry_of_another_kind_does_not_stop_the_breadboard_build(self):
        # P1499: the breadboard cannot import kind_for, so it reads the record without a map of kinds and keeps to its entry
        from spark.breadboard import planned_layout
        project = Path(tempfile.mkdtemp())
        (project / ".spark").mkdir()
        (project / ".spark" / "layout-edits.json").write_text(json.dumps({"schema": 1, "surfaces": {
            "perfboard-2": {"kind": "perfboard", "record": "a-board", "parts": []}}}))
        self.assertEqual(planned_layout.read_edits(project).surfaces["perfboard-2"].kind, "perfboard")

    def test_the_top_reads_the_kind_of_a_surface_id_from_the_record_else_the_id(self):
        edits = LayoutEdits({"perfboard-2": SurfaceEdits("perfboard", "a-board", ())})
        self.assertEqual(surface_of(edits, "perfboard-2"), SurfaceRef("perfboard-2", "perfboard", "a-board"))
        self.assertEqual(surface_of(edits, "breadboard"), SurfaceRef("breadboard", "breadboard", None))
        self.assertEqual(surface_of(LayoutEdits({}), "perfboard"), SurfaceRef("perfboard", "perfboard", None))

    def test_the_top_refuses_an_entry_of_a_kind_it_has_not_in_its_map(self):
        project = Path(tempfile.mkdtemp()) / "button-light"
        shutil.copytree(DATA / "button-light", project)
        (project / ".spark").mkdir()
        (project / ".spark" / "layout-edits.json").write_text(json.dumps({"schema": 1, "surfaces": {
            "perfboard-2": {"kind": "stripboard", "record": None, "parts": []}}}))
        code, out, _ = run_cli(["show", "--project", str(project), "--surface", "perfboard-2", "--json"])
        self.assertEqual((code, json.loads(out)["unchecked"][0]["code"]), (2, "layout_record_unreadable"))

    def test_kind_for_gives_the_breadboard_and_refuses_another_id(self):
        self.assertEqual(kind_for("breadboard").name, "breadboard")
        with self.assertRaises(Exception) as raised:
            kind_for("stripboard")
        self.assertEqual((raised.exception.code, raised.exception.fix), ("unknown_surface", "give --surface one of: breadboard, perfboard"))


if __name__ == "__main__":
    unittest.main()
