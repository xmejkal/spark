"""
P1237 L3 (design row 12, the write half): `edit-layout`, `layout.py edit`, on a temp copy of button-light (the FireBeetle
2 ESP32-S3 fixture, which declines the Wokwi diagram) and of button-light-xiao (Wokwi's half board).

    python3 -m unittest tests.test_edit_layout
"""

import contextlib
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import layout  # noqa: E402
from spark import operation_catalogue  # noqa: E402
from spark.core.cli import values_of  # noqa: E402
from spark.layout import layout_operations  # noqa: E402
from spark.core.result import Finding  # noqa: E402
from spark.layout.edit_layout import EditLayout, why_not_standing  # noqa: E402
from spark.records.paths_privacy import paths_privacy  # noqa: E402
from test_breadboard_keep import FULL, build, edit, move, new_project  # noqa: E402

DATA = ROOT / "tests" / "data" / "breadboard"
MOVE = ["--part", "TactileButton", "--pin", "1.l", "--hole", "50t.e", "--turn", "90"]


def copied(fixture="button-light"):
    project = Path(tempfile.mkdtemp()) / fixture
    shutil.copytree(DATA / fixture, project)
    return project


def run_cli(argv):
    """(exit code, the envelope) of `layout.py <argv> --json`, in an empty store."""
    out = io.StringIO()
    with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}), contextlib.redirect_stdout(out), \
            contextlib.redirect_stderr(io.StringIO()):
        code = layout.main(list(argv) + ["--json"])
    return code, json.loads(out.getvalue())


def text_of(argv):
    out = io.StringIO()
    with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}), contextlib.redirect_stdout(out), \
            contextlib.redirect_stderr(io.StringIO()):
        layout.main(list(argv))
    return out.getvalue()


def shas(project):
    return {str(found.relative_to(project)): hashlib.sha256(found.read_bytes()).hexdigest()
            for found in sorted(project.rglob("*")) if found.is_file()}


def record(project):
    return json.loads((project / ".spark" / "layout-edits.json").read_text())


def pins(scene, part):
    return {pin["pin"]: pin["hole"] for pin in next(one for one in scene["parts"] if one["id"] == part)["pins"]}


class ADryRunTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.project = copied()
        cls.before = shas(cls.project)
        cls.code, cls.envelope = run_cli(["edit", "--project", str(cls.project), "--dry-run"] + MOVE)

    def test_it_leaves_every_file_s_bytes(self):
        self.assertEqual(shas(self.project), self.before)
        self.assertFalse((self.project / ".spark").exists())

    def test_its_tell_keeps_the_part_and_its_next_is_the_write(self):
        data = self.envelope["data"]
        self.assertEqual((self.code, data["written"]), (0, False))
        self.assertEqual(data["tell"], "Keep TactileButton, pin 1.l, in hole 50t.e on breadboard, turned 90.")
        self.assertNotIn("6x6 mm tactile push button", json.dumps(data["tell"]))
        step = self.envelope["next"][0]
        self.assertEqual((step["op"], step["needs_yes"]), ("edit-layout", False))
        values, _ = values_of(EditLayout(), step["argv"])
        self.assertEqual((values["part"], values["pin"], values["hole"], values["turn"], values["dry_run"]),
                         ("TactileButton", "1.l", "50t.e", 90, False))
        self.assertEqual(values["project"].resolve(), self.project.resolve())

    def test_the_scene_shows_the_part_at_the_edited_holes_and_changed_names_its_holes_and_joins(self):
        data = self.envelope["data"]
        self.assertEqual(pins(data["scene"], "TactileButton")["1.l"], "50t.e")
        moved = {part["id"]: part for part in data["changed"]["parts"]}
        self.assertEqual(moved["TactileButton"]["before"], ["32t.e", "30t.e", "32b.f", "30b.f"])
        self.assertEqual(moved["TactileButton"]["after"], ["50t.e", "48t.e", "50b.f", "48b.f"])
        self.assertTrue({6, 9} <= {join["step"] for join in data["changed"]["joins"]})

    def test_the_text_view_ends_with_the_write_with_no_dry_run(self):
        # the review of #2031: the text view shows the exact write in its Next block
        lines = [line.strip() for line in text_of(["edit", "--project", str(self.project), "--dry-run"] + MOVE).splitlines()
                 if line.strip()]
        self.assertTrue(lines[-1].endswith("layout.py edit --project %s --surface breadboard --part TactileButton --pin 1.l "
                                           "--hole 50t.e --turn 90" % self.project.resolve()) or
                        lines[-1].endswith("--part TactileButton --pin 1.l --hole 50t.e --turn 90"), lines[-1])
        self.assertIn("layout.py edit", lines[-1])
        self.assertNotIn("--dry-run", lines[-1])

    def test_the_text_view_s_tell_line_is_data_tell_byte_for_byte(self):
        lines = text_of(["edit", "--project", str(self.project), "--dry-run"] + MOVE).splitlines()
        self.assertIn(self.envelope["data"]["tell"], lines)


class AWriteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.project = copied()
        cls.code, cls.envelope = run_cli(["edit", "--project", str(cls.project)] + MOVE)

    def test_it_writes_the_record_and_show_layout_shows_the_part_there(self):
        self.assertEqual(record(self.project)["surfaces"]["breadboard"]["parts"],
                         [{"part": "TactileButton", "pin": "1.l", "hole": "50t.e", "turn": 90}])
        code, shown = run_cli(["show", "--project", str(self.project)])
        self.assertEqual(pins(shown["data"], "TactileButton")["1.l"], "50t.e")
        self.assertEqual(shown["data"]["edits"][0]["kept"], True)

    def test_its_tell_its_note_and_its_next_the_build(self):
        data = self.envelope["data"]
        self.assertEqual((self.code, data["written"]), (0, True))
        self.assertEqual(data["tell"], "I kept TactileButton, pin 1.l, in hole 50t.e on breadboard, turned 90.")
        self.assertEqual(self.envelope["notes"], [{"subject": "breadboard.md", "sentence": "show-layout draws this edit already; "
                         "the sheet's files (breadboard.md, breadboard.svg and the Wokwi diagram) are not rebuilt until the build runs"}])
        self.assertEqual([step["op"] for step in self.envelope["next"]], ["show-layout", "build-board"])

    def test_its_first_next_is_show_layout_and_runs_as_layout_py_with_the_kept_edit(self):
        # P1508: the picture is current at once, and show-layout is what Claude's MCP server serves; the build is not
        step = self.envelope["next"][0]
        self.assertEqual(step["effects"], ["reads"])
        code, shown = run_cli(step["argv"])
        self.assertEqual((code, shown["data"]["edits"][0]["kept"]), (0, True))
        from spark.core.renderers import step_command
        from spark.core.result import NextStep
        line = step_command(NextStep(step["op"], step["argv"], step["why"]))
        self.assertRegex(line, r"/scripts/layout\.py --project \S+ --surface breadboard$")


class ARefusalTest(unittest.TestCase):
    def test_a_taken_hole_is_a_problem_with_its_code_and_fix_writes_nothing_and_shows_the_scene_before(self):
        # the edits are claimed before spark's own parts, so a move loses a hole only to an older edit: the LED is kept
        # at 39b.f first
        project = copied()
        run_cli(["edit", "--project", str(project), "--part", "LedRed5mm", "--pin", "A", "--hole", "39b.f"])
        kept = (project / ".spark" / "layout-edits.json").read_bytes()
        code, before = run_cli(["show", "--project", str(project)])
        code, envelope = run_cli(["edit", "--project", str(project), "--part", "TactileButton", "--pin", "1.l",
                                  "--hole", "39b.f", "--turn", "90"])
        self.assertEqual((code, envelope["problems"][0]["code"]), (1, "hole_taken"))
        self.assertEqual(envelope["problems"][0]["fix"], "pick a free hole: 39b.f holds LedRed5mm A")
        self.assertEqual((envelope["data"]["tell"], envelope["data"]["written"], envelope["next"]), (None, False, []))
        self.assertEqual((project / ".spark" / "layout-edits.json").read_bytes(), kept)
        self.assertEqual(envelope["data"]["scene"]["parts"], before["data"]["parts"])

    def test_an_edit_that_moves_a_part_kept_in_wokwi_does_not_stand(self):
        project = new_project(FULL)
        build(project)
        edit(project, move("LedRed5mm", dx=-4 * 9.6))  # the LED kept 4 columns left, in Wokwi
        code, shown = run_cli(["show", "--project", str(project)])
        led = pins(shown["data"], "LedRed5mm")
        code, envelope = run_cli(["edit", "--project", str(project), "--part", "TactileButton", "--pin", "1.l",
                                  "--hole", led["A"].replace("b.f", "t.e"), "--turn", "90"])
        self.assertEqual((code, envelope["data"]["written"]), (1, False))
        self.assertEqual(envelope["problems"][0]["fix"],
                         "pick another place for TactileButton: this one moves a part or join the person keeps")
        self.assertFalse((project / ".spark").exists())

    def test_an_unknown_part_pin_or_hole_is_a_problem_by_its_code(self):
        project = copied()
        for changed, wanted in ((["--part", "Fan"], "part_not_in_plan"), (["--pin", "9"], "pin_unknown"),
                                (["--hole", "99z.q"], "hole_unknown")):
            argv = list(MOVE)
            argv[argv.index(changed[0]) + 1] = changed[1]
            with self.subTest(wanted=wanted):
                code, envelope = run_cli(["edit", "--project", str(project), "--dry-run"] + argv)
                self.assertEqual((code, envelope["problems"][0]["code"]), (1, wanted))


class TheUnknownHoleWordsTest(unittest.TestCase):
    """P1507: the sentence of a hole the surface does not hold, from the PO's test drive of 2026-12-01."""

    @classmethod
    def setUpClass(cls):
        cls.project = copied()
        run_cli(["edit", "--project", str(cls.project), "--part", "LedRed5mm", "--pin", "A", "--hole", "19b.f"])
        cls.code, cls.envelope = run_cli(["edit", "--project", str(cls.project), "--part", "LedRed5mm", "--pin", "A",
                                          "--hole", "18b.e", "--dry-run"])
        cls.problem = cls.envelope["problems"][0]

    def test_it_does_not_say_the_edit_is_not_kept_when_an_earlier_edit_is_kept(self):
        self.assertEqual((self.code, self.problem["code"]), (1, "hole_unknown"))
        self.assertNotIn("not kept", self.problem["sentence"])
        self.assertIn("refused", self.problem["sentence"])
        self.assertEqual(record(self.project)["surfaces"]["breadboard"]["parts"][0]["hole"], "19b.f")

    def test_it_names_the_valid_rows(self):
        self.assertIn("the rows are a to e on the top half t", self.problem["fix"])
        self.assertIn("f to j on the bottom half b", self.problem["fix"])
        self.assertIn("18b.e is none", self.problem["fix"])

    def test_the_hole_it_suggests_is_free_and_stands_as_the_edit(self):
        example = self.problem["fix"].split("; ")[-1].split(" ")[0]
        self.assertRegex(example, r"^\d+[tb]\.[a-j]$")
        self.assertLessEqual(abs(int(example.split(".")[0][:-1]) - 18), 2)  # near the column the person named
        code, shown = run_cli(["show", "--project", str(self.project), "--holes", "all"])
        taken = {hole["name"]: hole["taken_by"] for hole in shown["data"]["holes"]}
        self.assertIn(taken[example], (None, {"part": "LedRed5mm"}))  # free, or this part's own
        code, envelope = run_cli(["edit", "--project", str(self.project), "--part", "LedRed5mm", "--pin", "A",
                                  "--hole", example, "--dry-run"])
        self.assertEqual((code, envelope["data"]["written"], envelope["problems"]), (0, False, []))


class TheClearTest(unittest.TestCase):
    def test_clear_one_part_then_every_part_and_no_kept_edit(self):
        project = copied()
        run_cli(["edit", "--project", str(project)] + MOVE)
        run_cli(["edit", "--project", str(project), "--part", "LedRed5mm", "--pin", "A", "--hole", "55b.f"])
        code, envelope = run_cli(["edit", "--project", str(project), "--clear", "--part", "TactileButton", "--dry-run"])
        self.assertEqual((code, envelope["data"]["tell"]), (0, "Put TactileButton back in spark's place on breadboard."))
        code, envelope = run_cli(["edit", "--project", str(project), "--clear", "--part", "TactileButton"])
        self.assertEqual(envelope["data"]["tell"], "I put TactileButton back in spark's place on breadboard.")
        self.assertEqual([one["part"] for one in record(project)["surfaces"]["breadboard"]["parts"]], ["LedRed5mm"])
        code, envelope = run_cli(["edit", "--project", str(project), "--clear", "--part", "TactileButton"])
        self.assertEqual((code, envelope["problems"][0]["code"]), (1, "no_kept_edit"))
        code, envelope = run_cli(["edit", "--project", str(project), "--clear", "--dry-run"])
        self.assertEqual(envelope["data"]["tell"], "Put every part and join on breadboard back in spark's place.")
        code, envelope = run_cli(["edit", "--project", str(project), "--clear"])
        self.assertEqual((code, envelope["data"]["tell"]), (0, "I put every part and join on breadboard back in spark's place."))
        self.assertEqual(record(project)["surfaces"]["breadboard"]["parts"], [])


class TheArgumentsTest(unittest.TestCase):
    def test_each_bad_mix_could_not_run_with_bad_argument(self):
        project = copied()
        for argv in (["--clear", "--pin", "1.l"], ["--clear", "--hole", "50t.e"], ["--part", "TactileButton"],
                     ["--part", "TactileButton", "--pin", "1.l"], []):
            with self.subTest(argv=argv):
                code, envelope = run_cli(["edit", "--project", str(project)] + argv)
                self.assertEqual((code, envelope["unchecked"][0]["code"]), (2, "bad_argument"))
                self.assertIn("--clear", envelope["unchecked"][0]["fix"])

    def test_a_record_refusal_could_not_run_by_its_code_clear_too(self):
        project = copied()
        (project / ".spark").mkdir()
        (project / ".spark" / "layout-edits.json").write_text(json.dumps({"schema": 2}))
        for argv in (MOVE, ["--clear"]):
            with self.subTest(argv=argv):
                code, envelope = run_cli(["edit", "--project", str(project)] + argv)
                self.assertEqual((code, envelope["unchecked"][0]["code"]), (2, "layout_record_newer"))
                self.assertIn("move .spark/layout-edits.json aside", envelope["unchecked"][0]["fix"])

    def test_effects_and_the_input_schema(self):
        self.assertEqual(EditLayout().effects_of({"dry_run": True}), ("reads",))
        self.assertEqual(EditLayout().effects_of({"dry_run": False}), ("reads", "writes"))
        turn = EditLayout().input_schema()["properties"]["turn"]
        self.assertEqual((turn["type"], turn["enum"]), ("integer", [0, 90, 180, 270]))

    def test_an_absolute_project_shows_no_home_path_and_its_data_no_project_path(self):
        # the next step is runnable, so its argv keeps the project; the data and the text are masked (paths_privacy)
        project = copied()
        self.assertIs(EditLayout.privacy_for, paths_privacy)
        out = io.StringIO()
        with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}), contextlib.redirect_stdout(out):
            layout.main(["edit", "--project", str(project), "--dry-run", "--json"] + MOVE)
        self.assertNotIn(str(Path.home()), out.getvalue())
        self.assertNotIn(str(project), json.dumps(json.loads(out.getvalue())["data"]))


class StubKind:
    """A SurfaceKind whose plan with the edit ("after") has the findings and notes a test gives, and the plan without
    it ("before") none, or the same with `both`: a difference after a passed place check is a planner fault, which no
    fixture makes."""

    def __init__(self, findings=(), notes=(), both=False, moves=True):
        self.given_findings, self.given_notes, self.both, self.moves = list(findings), list(notes), both, moves

    def refused_edits(self, plan):
        return {}

    def findings(self, plan):
        return self.given_findings if plan == "after" or self.both else []

    def notes(self, plan):
        return self.given_notes if plan == "after" or self.both else []

    def moves_not_kept(self, plan):
        """The notes, unless `moves` is False: then they are notes of another sort (a perfboard's tight pads)."""
        return self.notes(plan) if self.moves else []


class TheStandRuleTest(unittest.TestCase):
    """D9: a move stands only when the plan with it adds no difference and no move not kept, by code and subject."""

    BEFORE, AFTER = ("before", {"parts": []}), ("after", {"parts": []})

    def test_an_edit_that_adds_a_difference_does_not_stand(self):
        differs = Finding.of("problems", "R1 end 1", "not_joined", "an end is joined elsewhere", "wire from the steps")
        found = why_not_standing(StubKind([differs]), "TactileButton", self.BEFORE, self.AFTER)
        self.assertEqual((found.code, found.subject), ("not_joined", "R1 end 1"))
        self.assertIsNone(why_not_standing(StubKind(), "TactileButton", self.BEFORE, self.AFTER))

    def test_a_difference_and_a_move_not_kept_the_plan_without_the_edit_holds_too_let_it_stand(self):
        # the review of #2031: the comparison with the plan without the edit is pinned
        differs = Finding.of("problems", "R1 end 1", "not_joined", "an end is joined elsewhere", "wire from the steps")
        note = {"subject": "LedRed5mm", "code": "hole-taken", "sentence": "LedRed5mm: hole 20t.e is taken"}
        self.assertIsNone(why_not_standing(StubKind([differs], [note], both=True), "TactileButton", self.BEFORE,
                                           self.AFTER))

    def test_an_edit_that_adds_a_move_not_kept_does_not_stand(self):
        note = {"subject": "LedRed5mm", "code": "hole-taken", "sentence": "LedRed5mm: hole 20t.e is taken"}
        found = why_not_standing(StubKind(notes=[note]), "TactileButton", self.BEFORE, self.AFTER)
        self.assertEqual((found.code, found.subject, found.fix), ("hole-taken", "LedRed5mm",
                         "pick another place for TactileButton: this one moves a part or join the person keeps"))

    def test_a_note_that_is_no_move_not_kept_does_not_refuse_a_move(self):
        # P1527 S1: a perfboard's tight_pads note is read as a move not kept no more
        note = {"subject": "perfboard", "code": "tight_pads", "sentence": "4 tight pads, in steps 8 and 10"}
        self.assertIsNone(why_not_standing(StubKind(notes=[note], moves=False), "TactileButton", self.BEFORE, self.AFTER))
        found = why_not_standing(StubKind(notes=[note]), "TactileButton", self.BEFORE, self.AFTER)
        self.assertEqual((found.code, found.subject), ("tight_pads", "perfboard"))


class TheCatalogueTest(unittest.TestCase):
    def test_the_verb_runs_the_op_and_the_entry_builds_with_no_argument(self):
        from spark.core import renderers
        for op, verb in renderers.OP_VERBS.items():
            self.assertEqual(layout.VERBS[verb]().name, op)
        self.assertIs(operation_catalogue.CATALOGUE["edit-layout"], EditLayout)
        self.assertIs(layout_operations.OPERATIONS["edit-layout"], EditLayout)

    def test_the_data_keys_are_a_real_answer_s(self):
        code, envelope = run_cli(["edit", "--project", str(copied()), "--dry-run"] + MOVE)
        self.assertEqual(tuple(envelope["data"]), EditLayout.data_keys)


if __name__ == "__main__":
    unittest.main()
