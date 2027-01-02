"""
P1237 L3 (design row 12, the write half): `edit-layout`, `layout.py edit`, on a temp copy of button-light (the FireBeetle
2 ESP32-S3 fixture, which declines the Wokwi diagram) and of button-light-xiao (Wokwi's half board).

    python3 -m unittest tests.test_edit_layout
"""
# story: story-move-parts-on-the-board

import contextlib
import hashlib
import io
import json
import os
import re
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
from older_sheet import setUpModule, tearDownModule  # noqa: E402,F401  the sheets these tests were written for
from spark import operation_catalogue  # noqa: E402
from platform_base.core.cli import values_of  # noqa: E402
from spark.layout import layout_operations  # noqa: E402
from platform_base.core.result import Finding  # noqa: E402
from spark.breadboard import sheet  # noqa: E402
from spark.layout.edit_layout import EditLayout, changed_between, named_edit, tell_of, turn_now, why_not_standing  # noqa: E402
from spark.records import spark_store  # noqa: E402
from test_breadboard_keep import FULL, build, edit, move, new_project  # noqa: E402
from test_perfboard_kind import project_with_a_perfboard  # noqa: E402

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
        self.assertEqual(data["tell"], "Keep TactileButton, pin 1.l, in hole 50t.e on breadboard, turned 90. "
                         "It also moves LedRed5mm, R1 and 2 jumpers.")
        self.assertNotIn("6x6 mm tactile push button", json.dumps(data["tell"]))
        step = self.envelope["next"][0]
        self.assertEqual((step["op"], step["needs_yes"]), ("edit-layout", False))
        values, _ = values_of(EditLayout(), step["argv"])
        self.assertEqual((values["part"], values["pin"], values["hole"], values["turn"], values["dry_run"]),
                         ("TactileButton", "1.l", "50t.e", 90, False))
        self.assertEqual(values["project"].resolve(), self.project.resolve())

    def test_the_scene_shows_the_part_at_the_edited_holes_and_changed_names_its_holes_and_joins(self):
        data = self.envelope["data"]
        self.assertEqual(pins(data["scene"], "TactileButton")["A"], "50t.e")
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


class ASvgTest(unittest.TestCase):
    """P1491: --svg adds the picture of the plan after the edit, so the preview tool can hand it to the viewer."""

    def test_the_dry_run_with_svg_draws_the_edited_plan_and_without_it_draws_nothing(self):
        project = copied()
        _, plain = run_cli(["edit", "--project", str(project), "--dry-run"] + MOVE)
        _, drawn = run_cli(["edit", "--project", str(project), "--dry-run", "--svg"] + MOVE)
        self.assertNotIn("svg", plain["data"]["scene"])
        self.assertIn("<svg", drawn["data"]["scene"]["svg"])
        self.assertEqual(pins(drawn["data"]["scene"], "TactileButton")["A"], "50t.e")
        self.assertEqual(drawn["data"]["changed"], plain["data"]["changed"])
        self.assertEqual(drawn["next"], plain["next"])
        self.assertFalse((project / ".spark").exists())

    def test_the_dry_run_with_svg_carries_the_change_list_of_each_part_and_join_and_its_groups(self):
        """P1705: the golden move's preview holds the facts of the change list, for the viewer and for Claude."""
        _, drawn = run_cli(["edit", "--project", str(copied()), "--dry-run", "--svg"] + MOVE)
        preview = drawn["data"]["preview"]
        self.assertTrue(all({"rank", "words", "because"} <= set(one) for one in preview["parts"] + preview["joins"]))
        self.assertTrue(all({"subject", "parts"} <= set(one) for one in preview["joins"]) and all("rides" not in one for one in preview["joins"]))
        self.assertEqual([one["words"] for one in preview["groups"]], ["Moved 3", "Moved to fit 2", "Jumpers 2"])
        self.assertTrue(preview["words"].endswith(" Everything else stays."), preview["words"])

    def test_a_refused_edit_with_svg_draws_the_plan_as_it_stands(self):
        project = copied()
        run_cli(["edit", "--project", str(project), "--part", "LedRed5mm", "--pin", "A", "--hole", "39b.f"])
        _, refused = run_cli(["edit", "--project", str(project), "--dry-run", "--svg", "--part", "TactileButton", "--pin", "1.l",
                              "--hole", "39b.f", "--turn", "90"])
        self.assertEqual(refused["problems"][0]["code"], "hole_taken")
        self.assertIn("<svg", refused["data"]["scene"]["svg"])


class AWriteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.project = copied()
        cls.code, cls.envelope = run_cli(["edit", "--project", str(cls.project)] + MOVE)

    def test_it_writes_the_record_and_show_layout_shows_the_part_there(self):
        self.assertEqual(record(self.project)["surfaces"]["breadboard"]["parts"],
                         [{"part": "TactileButton", "pin": "1.l", "hole": "50t.e", "turn": 90}])
        code, shown = run_cli(["show", "--project", str(self.project)])
        self.assertEqual(pins(shown["data"], "TactileButton")["A"], "50t.e")
        self.assertEqual(shown["data"]["edits"][0]["kept"], True)

    def test_its_tell_its_note_and_its_next_the_build(self):
        data = self.envelope["data"]
        self.assertEqual((self.code, data["written"]), (0, True))
        self.assertEqual(data["tell"], "I kept TactileButton, pin 1.l, in hole 50t.e on breadboard, turned 90. "
                         "It also moved LedRed5mm, R1 and 2 jumpers.")
        self.assertEqual(self.envelope["notes"], [{"subject": "breadboard.md", "sentence": "show-layout draws this edit already; "
                         "the sheet's files (breadboard.md, breadboard.svg and the Wokwi diagram) are not rebuilt until the build runs"}])
        self.assertEqual([step["op"] for step in self.envelope["next"]], ["show-layout", "build-board"])

    def test_its_first_next_is_show_layout_and_runs_as_layout_py_with_the_kept_edit(self):
        # P1508: the picture is current at once, and show-layout is what Claude's MCP server serves; the build is not
        step = self.envelope["next"][0]
        self.assertEqual(step["effects"], ["reads"])
        code, shown = run_cli(step["argv"])
        self.assertEqual((code, shown["data"]["edits"][0]["kept"]), (0, True))
        from platform_base.core.renderers import step_command
        from platform_base.core.result import NextStep
        from spark.records.spark_app import TABLE
        line = step_command(NextStep(step["op"], step["argv"], step["why"]), TABLE)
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

    def test_a_pin_is_the_record_s_name_and_an_old_wokwi_name_still_reads_P1482(self):
        project = copied()
        for pin, wanted in (("K", None), ("C", None), ("Q", "pin_unknown")):
            with self.subTest(pin=pin):
                code, envelope = run_cli(["edit", "--project", str(project), "--dry-run", "--part", "LedRed5mm", "--pin", pin,
                                          "--hole", "20b.f"])  # P1513: a hole where the LED's K keeps every jumper a way (50t.e leaves jumper 8 none)
                self.assertEqual([problem["code"] for problem in envelope["problems"]], [wanted] if wanted else [])
                if wanted:
                    self.assertEqual(envelope["problems"][0]["fix"], "pick one of the part's pins: A, K")

    def test_a_module_pin_is_the_printed_word_the_sheet_says_and_the_record_s_key_reads_too_P1482(self):
        project = copied("epaper")
        for pin in ("D/C", "DC"):
            with self.subTest(pin=pin):
                code, envelope = run_cli(["edit", "--project", str(project), "--dry-run", "--part", "Epaper2in9BwrMhEtLive", "--pin", pin,
                                          "--hole", "22b.j"])  # P1513: 20b.j leaves the e-paper's GND wire no way
                self.assertEqual((code, envelope["problems"]), (0, []))
                scene = envelope["data"]["scene"]
                self.assertEqual([one["pin"] for part in scene["parts"] if part["id"] == "Epaper2in9BwrMhEtLive" for one in part["pins"]][5:8],
                                 ["D/C", "Reset", "Busy"])
        code, envelope = run_cli(["edit", "--project", str(project), "--dry-run", "--part", "Epaper2in9BwrMhEtLive", "--pin", "Q", "--hole", "20b.j"])
        self.assertEqual(envelope["problems"][0]["fix"], "pick one of the part's pins: VCC, GND, SDI, SCLK, CS, D/C, Reset, Busy")

    def test_an_unknown_part_pin_or_hole_is_a_problem_by_its_code(self):
        project = copied()
        for changed, wanted in ((["--part", "Fan"], "part_not_in_plan"), (["--pin", "9"], "pin_unknown"),
                                (["--hole", "99z.q"], "hole_unknown")):
            argv = list(MOVE)
            argv[argv.index(changed[0]) + 1] = changed[1]
            with self.subTest(wanted=wanted):
                code, envelope = run_cli(["edit", "--project", str(project), "--dry-run"] + argv)
                self.assertEqual((code, envelope["problems"][0]["code"]), (1, wanted))


class TheRefusalNamesItsEditTest(unittest.TestCase):
    """P1623: a refusal names the edit it refused, and its sentence ends before its fix, which `fix` holds once."""

    def test_a_resistor_move_is_refused_by_name_and_the_fix_is_not_in_the_sentence(self):
        code, envelope = run_cli(["edit", "--project", str(copied()), "--part", "R1", "--pin", "1", "--hole", "44b.g", "--dry-run"])
        problem = envelope["problems"][0]
        self.assertEqual(code, 1)
        self.assertEqual(problem["sentence"], "the edit R1, pin 1, in hole 44b.g, turned 180 is refused and the layout record is unchanged")
        self.assertIn("move the part R1 joins", problem["fix"])
        self.assertNotIn(problem["fix"], problem["sentence"])

    def test_the_hole_that_stands_refusal_names_its_edit_too(self):
        code, envelope = run_cli(["edit", "--project", str(copied()), "--part", "LedRed5mm", "--pin", "A", "--hole", "39b.k", "--dry-run"])
        problem = envelope["problems"][0]
        self.assertTrue(problem["sentence"].startswith("the edit LedRed5mm, pin A, in hole 39b.k"), problem["sentence"])
        self.assertTrue(problem["fix"].endswith("is free and the plan keeps it for pin A"), problem["fix"])
        self.assertTrue(problem["sentence"].endswith("is refused and the layout record is unchanged"), problem["sentence"])


class TheEditNameTest(unittest.TestCase):
    """P1623 review: the words of a join already start with "the", so no second "the edit" goes before them."""

    def test_a_join_edit_is_named_by_its_own_words_and_a_part_edit_after_the_edit(self):
        join = {"join": ["TactileButton A", "board D3"], "through": "a20", "holes": ["a20"], "clear": False}
        self.assertFalse(named_edit(join).startswith("the edit the"), named_edit(join))
        self.assertTrue(named_edit(join).startswith("the join "), named_edit(join))
        self.assertTrue(named_edit({"part": "R1", "pin": "1", "hole": "44b.g", "turn": 0, "clear": False}).startswith("the edit R1"))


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


STEP_6, GND = ["board D3", "TactileButton A"], ["board GND", "GND rail"]
JOIN_6 = ["--join", *STEP_6, "--holes", "20b.j", "32t.c"]


def jumper_of(scene, ends):
    return next(join["holes"] for join in scene["joins"] if set(join["ends"]) == set(ends))


class TheJoinEditTest(unittest.TestCase):
    """P1237 L4, the done line, on button-light with `--holes all`: step 6 (board D3 to TactileButton A) runs from 20b.j to 32t.a, the
    free holes 32t.b to 32t.d beside it; the board's body covers 20b.f to 20b.h; step 7 (board GND to GND rail) runs 9b.j to bn.7 and
    step 9 takes bn.25, with bn.24 and bn.26 free."""

    def test_1_held_a_dry_run_stands_changes_step_6_and_writes_no_byte(self):
        project = copied()
        before = shas(project)
        code, envelope = run_cli(["edit", "--project", str(project), "--dry-run"] + JOIN_6)
        self.assertEqual((code, envelope["problems"], envelope["data"]["written"]), (0, [], False))
        self.assertEqual(shas(project), before)
        self.assertEqual(envelope["data"]["tell"], "Keep the join board D3 to TactileButton A in holes 20b.j and 32t.c on breadboard.")
        step_6 = [one for one in envelope["data"]["changed"]["joins"] if one["step"] == 6]
        self.assertEqual([(one["ends"], one["before"], one["after"]) for one in step_6],
                         [(["board D3", "TactileButton A"], ["20b.j", "32t.a"], ["20b.j", "32t.c"])])
        self.assertEqual(envelope["data"]["changed"]["parts"], [])
        self.assertEqual(jumper_of(envelope["data"]["scene"], STEP_6), ["20b.j", "32t.c"])
        self.assertEqual(envelope["data"]["edit"]["join"], STEP_6)
        self.assertEqual(envelope["data"]["edit"]["holes"], ["20b.j", "32t.c"])
        values, _ = values_of(EditLayout(), envelope["next"][0]["argv"])
        self.assertEqual((values["join"], values["holes"], values["dry_run"]), (STEP_6, ["20b.j", "32t.c"], False))

    def test_2_kept_after_the_write_the_sheet_names_the_holes_twice_and_the_scene_says_kept(self):
        project = copied()
        code, envelope = run_cli(["edit", "--project", str(project)] + JOIN_6)
        self.assertEqual((code, envelope["data"]["written"], envelope["data"]["tell"]),
                         (0, True, "I kept the join board D3 to TactileButton A in holes 20b.j and 32t.c on breadboard."))
        self.assertEqual(record(project)["surfaces"]["breadboard"]["joins"], [{"ends": STEP_6, "holes": ["20b.j", "32t.c"]}])
        with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}):
            for _ in range(2):
                sheet.write(project / "requirements.json", project / "breadboard.md")
                self.assertIn("6. Run a jumper from board D3 to the row of 6x6 mm tactile push button A. Holes: from j20 to c32.",
                              (project / "breadboard.md").read_text())
        code, shown = run_cli(["show", "--project", str(project), "--holes", "all"])
        self.assertEqual((code, shown["data"]["join_edits"]), (0, [{"ends": STEP_6, "holes": ["20b.j", "32t.c"], "kept": True}]))

    def test_3_rerouted_around_a_held_hole_step_9_leaves_it_and_no_hole_is_in_two_joins(self):
        project = copied()
        code, envelope = run_cli(["edit", "--project", str(project), "--join", *GND, "--holes", "9b.j", "bn.25", "--dry-run"])
        self.assertEqual((code, envelope["problems"]), (0, []))
        scene = envelope["data"]["scene"]
        self.assertEqual(jumper_of(scene, GND), ["9b.j", "bn.25"])
        moved = jumper_of(scene, ["TactileButton B", "GND rail"])
        self.assertEqual((moved[0], moved[1] in ("bn.24", "bn.26")), ("30t.a", True))
        names = [name for join in scene["joins"] for name in join["holes"]]
        self.assertEqual(len(names), len(set(names)))
        step_9 = [one for one in envelope["data"]["changed"]["joins"] if one["step"] == 9]
        self.assertEqual([(one["before"], one["after"][0]) for one in step_9], [(["30t.a", "bn.25"], "30t.a")])

    def test_4_refused_off_group_with_a_fix_whose_holes_stand_and_taken_names_the_board(self):
        project = copied()
        before = shas(project)
        code, envelope = run_cli(["edit", "--project", str(project), "--join", *STEP_6, "--holes", "20b.j", "31t.c"])
        self.assertEqual((code, envelope["problems"][0]["code"], envelope["data"]["written"]), (1, "join_off_group", False))
        self.assertEqual(shas(project), before)
        fix = envelope["problems"][0]["fix"]
        self.assertIn("20b and 32t", fix)
        found = re.search(r"such as (\S+) and (\S+)", fix)
        self.assertTrue(found, fix)
        code, envelope = run_cli(["edit", "--project", str(project), "--join", *STEP_6, "--holes", found.group(1), found.group(2)])
        self.assertEqual((code, envelope["problems"], envelope["data"]["written"]), (0, [], True))
        code, envelope = run_cli(["edit", "--project", str(project), "--join", *STEP_6, "--holes", "20b.h", "32t.c"])
        self.assertEqual((code, envelope["problems"][0]["code"]), (1, "hole_taken"))
        self.assertIn("20b.h holds board", envelope["problems"][0]["fix"])
        self.assertEqual(record(project)["surfaces"]["breadboard"]["joins"][0]["holes"], [found.group(1), found.group(2)])

    def test_a_refused_end_has_the_page_words_beside_the_chat_words_and_a_second_hole_in_no_group_has_none(self):
        # P1746: the drag sends the new hole first; the end that stays is the second, and the new one belongs in the other row
        project = copied()
        code, envelope = run_cli(["edit", "--project", str(project), "--join", *STEP_6, "--holes", "33t.c", "20b.j", "--dry-run"])
        found = envelope["problems"][0]
        self.assertEqual((code, found["code"]), (1, "join_off_group"))
        self.assertEqual((found["sentence_on_page"], found["fix_on_page"]), ("This end stays in row 32", "put it in one of holes a to d"))
        self.assertIn("is refused and the layout record is unchanged", found["sentence"])
        code, envelope = run_cli(["edit", "--project", str(project), "--join", *STEP_6, "--holes", "20b.j", "31t.c", "--dry-run"])
        self.assertNotIn("sentence_on_page", envelope["problems"][0])

    def test_every_allowed_hole_the_scene_lists_passes_the_hold_rule_and_a_hole_of_another_row_is_off_group(self):
        # P1746: the lit holes are a subset of the legal ones (the agreement of the fact and the rule), never the reverse
        project = copied()
        code, envelope = run_cli(["edit", "--project", str(project), "--join", *STEP_6, "--holes", "20b.j", "32t.a", "--dry-run"])
        join = next(one for one in envelope["data"]["scene"]["joins"] if one["step"] == 6)
        for hole in join["allowed_holes"][1]:
            code, envelope = run_cli(["edit", "--project", str(project), "--join", *STEP_6, "--holes", "20b.j", hole, "--dry-run"])
            self.assertEqual((hole, code, envelope["problems"]), (hole, 0, []))
        code, envelope = run_cli(["edit", "--project", str(project), "--join", *STEP_6, "--holes", "20b.j", "31t.a", "--dry-run"])
        self.assertEqual(envelope["problems"][0]["code"], "join_off_group")

    def test_a_join_that_is_not_in_the_plan_and_a_hole_the_board_lacks_are_refused_by_their_codes(self):
        project = copied()
        code, envelope = run_cli(["edit", "--project", str(project), "--join", "board D9", "Fan", "--holes", "20b.j", "32t.c"])
        self.assertEqual((code, envelope["problems"][0]["code"]), (1, "join_not_in_plan"))
        self.assertIn("board D3 to TactileButton A", envelope["problems"][0]["fix"])
        code, envelope = run_cli(["edit", "--project", str(project), "--join", *STEP_6, "--holes", "20b.j", "99z.z"])
        self.assertEqual((code, envelope["problems"][0]["code"]), (1, "hole_unknown"))
        code, envelope = run_cli(["edit", "--project", str(project), "--join", *STEP_6, "--holes", "20b.j"])
        self.assertEqual((code, envelope["problems"][0]["code"]), (1, "jumper_holes"))
        self.assertFalse((project / ".spark").exists())

    def test_clear_one_join_then_a_second_clear_finds_no_kept_edit_and_clear_alone_puts_back_part_and_join(self):
        project = copied()
        run_cli(["edit", "--project", str(project)] + JOIN_6)
        run_cli(["edit", "--project", str(project), "--part", "LedRed5mm", "--pin", "A", "--hole", "55b.f"])
        code, envelope = run_cli(["edit", "--project", str(project), "--clear", "--join", "TactileButton A", "board D3", "--dry-run"])
        self.assertEqual((code, envelope["data"]["tell"]), (0, "Put the join TactileButton A to board D3 back in spark's place on breadboard."))
        code, envelope = run_cli(["edit", "--project", str(project), "--clear", "--join", *STEP_6])
        self.assertEqual((code, envelope["data"]["tell"]), (0, "I put the join board D3 to TactileButton A back in spark's place on breadboard."))
        self.assertEqual(record(project)["surfaces"]["breadboard"].get("joins", []), [])
        code, envelope = run_cli(["edit", "--project", str(project), "--clear", "--join", *STEP_6])
        self.assertEqual((code, envelope["problems"][0]["code"]), (1, "no_kept_edit"))
        run_cli(["edit", "--project", str(project)] + JOIN_6)
        code, envelope = run_cli(["edit", "--project", str(project), "--clear"])
        self.assertEqual((code, envelope["data"]["tell"]), (0, "I put every part and join on breadboard back in spark's place."))
        self.assertEqual(record(project)["surfaces"]["breadboard"].get("parts"), [])
        self.assertNotIn("joins", record(project)["surfaces"]["breadboard"])

    def test_a_part_move_that_leaves_a_kept_join_not_kept_says_to_put_the_join_back_first(self):
        # R-4: the join is held in 32t holes, the button's pin A moves to another row, so the join is off its group
        project = copied()
        run_cli(["edit", "--project", str(project)] + JOIN_6)
        before = shas(project)
        code, envelope = run_cli(["edit", "--project", str(project)] + MOVE)
        self.assertEqual((code, envelope["problems"][0]["subject"]), (1, "board D3 to TactileButton A"))
        fix = envelope["problems"][0]["fix"]
        self.assertIn("put the join board D3 to TactileButton A back in spark's place first (--clear for that join), then move TactileButton", fix)
        self.assertEqual(shas(project), before)
        run_cli(["edit", "--project", str(project), "--clear", "--join", *STEP_6])
        code, envelope = run_cli(["edit", "--project", str(project)] + MOVE)
        self.assertEqual((code, envelope["problems"]), (0, []))

    def test_a_perfboard_refuses_a_join_edit_by_holes_and_writes_nothing(self):
        project = project_with_a_perfboard()
        before = shas(project)
        code, envelope = run_cli(["edit", "--project", str(project), "--surface", "perfboard", "--join", *STEP_6, "--holes", "a1", "a2"])
        self.assertEqual((code, envelope["problems"][0]["code"]), (1, "through_one_pad"))
        self.assertIn("--through PAD", envelope["problems"][0]["fix"])
        self.assertEqual(shas(project), before)

    def test_a_join_edit_on_the_half_board_that_writes_a_wokwi_diagram_stands(self):
        project = new_project(FULL)
        build(project)
        code, envelope = run_cli(["edit", "--project", str(project), "--join", *GND, "--holes", "8b.j", "bn.5"])
        self.assertEqual((code, envelope["problems"], envelope["data"]["written"]), (0, [], True))
        self.assertEqual(jumper_of(envelope["data"]["scene"], GND), ["8b.j", "bn.5"])


PAD = "e11"  # a free pad on button-light's perfboard that the D3 trail can run through


class ATrailThroughAPadTest(unittest.TestCase):
    """P1552: on a perfboard a join is a solder trail, kept through one pad by `--through`."""

    @classmethod
    def setUpClass(cls):
        cls.project = project_with_a_perfboard()
        cls.base = ["edit", "--project", str(cls.project), "--surface", "perfboard", "--join", *STEP_6, "--through"]
        cls.before = shas(cls.project)
        cls.code, cls.envelope = run_cli(cls.base + [PAD, "--dry-run"])

    def test_the_dry_run_lists_the_trail_with_its_pads_before_and_after_and_writes_nothing(self):
        self.assertEqual((self.code, self.envelope["problems"], shas(self.project)), (0, [], self.before))
        row = next(one for one in self.envelope["data"]["changed"]["joins"] if set(one["ends"]) == set(STEP_6))
        self.assertEqual(row["before"], ["a12", "a11", "b11", "c11", "d11", "d10"])
        self.assertIn(PAD, row["after"])
        self.assertEqual((row["after"][0], row["after"][-1]), ("a12", "d10"))
        self.assertIn("Keep the join board D3 to TactileButton A through pad %s on perfboard" % PAD, self.envelope["data"]["tell"])

    def test_its_next_is_the_same_edit_with_through_and_no_dry_run_and_it_writes_the_pad_and_draws_it(self):
        step = self.envelope["next"][0]
        values, _ = values_of(EditLayout(), step["argv"])
        self.assertEqual((values["through"], values["join"], values["dry_run"], values["holes"]), (PAD, STEP_6, False, None))
        project = project_with_a_perfboard()
        code, envelope = run_cli(["edit", "--project", str(project)] + step["argv"][2:])
        self.assertEqual((code, envelope["data"]["written"]), (0, True))
        self.assertEqual(record(project)["surfaces"]["perfboard"]["joins"], [{"ends": STEP_6, "holes": [PAD]}])
        code, shown = run_cli(["show", "--project", str(project), "--surface", "perfboard"])
        self.assertEqual((code, shown["data"]["join_edits"]), (0, [{"ends": STEP_6, "holes": [PAD], "kept": True}]))
        self.assertTrue(any(PAD in join["holes"] for join in shown["data"]["joins"]))
        self.assertEqual(shown["problems"], [])

    def test_a_reorder_keeps_the_match_every_row_pairs_the_same_ends_and_an_unchanged_trail_is_not_listed(self):
        _, plain = run_cli(["show", "--project", str(self.project), "--surface", "perfboard"])
        steps = lambda scene: {frozenset(join["ends"]): join["step"] for join in scene["joins"]}  # noqa: E731
        self.assertNotEqual(steps(self.envelope["data"]["scene"]), steps(plain["data"]))  # the held trail took its point's place
        was = {frozenset(join["ends"]): join["holes"] for join in plain["data"]["joins"]}
        rows = self.envelope["data"]["changed"]["joins"]
        self.assertTrue(rows)
        for row in rows:
            self.assertEqual(row["before"], was[frozenset(row["ends"])])
            self.assertNotEqual(row["before"], row["after"])

    def test_a_taken_pad_and_an_unknown_pad_are_refused_and_write_nothing(self):
        for pad, why in (("a12", "hole_taken"), ("zz9", "hole_unknown")):
            with self.subTest(pad):
                code, envelope = run_cli(self.base + [pad])
                self.assertEqual((code, envelope["problems"][0]["code"]), (1, why))
                self.assertEqual(shas(self.project), self.before)

    def test_each_kind_takes_one_argument_and_refuses_the_other_by_a_code_that_names_the_right_flag(self):
        perfboard = project_with_a_perfboard()
        code, envelope = run_cli(["edit", "--project", str(perfboard), "--surface", "perfboard", "--join", *STEP_6, "--holes", "a1"])
        self.assertEqual((code, envelope["problems"][0]["code"]), (1, "through_one_pad"))
        self.assertIn("--through PAD", envelope["problems"][0]["fix"])
        breadboard = copied()
        code, envelope = run_cli(["edit", "--project", str(breadboard), "--join", *STEP_6, "--through", "20b.j"])
        self.assertEqual((code, envelope["problems"][0]["code"]), (1, "join_holes_not_through"))
        self.assertIn("--holes HOLE HOLE", envelope["problems"][0]["fix"])
        self.assertFalse((breadboard / ".spark").exists())

    def test_through_with_holes_or_with_clear_is_a_bad_argument(self):
        for extra in (["--holes", "a1"], ["--clear"]):
            with self.subTest(extra):
                code, envelope = run_cli(self.base + [PAD] + extra)
                self.assertEqual((code, envelope["unchecked"][0]["code"]), (2, "bad_argument"))
        self.assertEqual(shas(self.project), self.before)


class TheJoinArgumentsTest(unittest.TestCase):
    def test_each_bad_mix_could_not_run_with_bad_argument_and_the_fix_names_holes(self):
        project = copied()
        for argv in (["--join", *STEP_6], ["--holes", "20b.j", "32t.c"], ["--join", *STEP_6, "--holes", "20b.j", "32t.c", "--part", "TactileButton"],
                     ["--join", *STEP_6, "--holes", "20b.j", "32t.c", "--pin", "1.l"], ["--join", *STEP_6, "--holes", "20b.j", "32t.c", "--turn", "90"],
                     ["--join", "a", "b", "c", "--holes", "20b.j", "32t.c"], ["--clear", "--holes", "20b.j", "32t.c"],
                     ["--clear", "--part", "TactileButton", "--join", *STEP_6], ["--part", "TactileButton", "--pin", "1.l", "--hole", "50t.e", "--holes", "1.a", "2.a"]):
            with self.subTest(argv=argv):
                code, envelope = run_cli(["edit", "--project", str(project)] + argv)
                self.assertEqual((code, envelope["unchecked"][0]["code"]), (2, "bad_argument"))
                self.assertIn("--holes", envelope["unchecked"][0]["fix"])
        self.assertFalse((project / ".spark").exists())

    def test_a_join_of_one_end_is_read_as_one_end(self):
        code, envelope = run_cli(["edit", "--project", str(copied()), "--join", "board D9", "--holes", "20b.j", "32t.c", "--dry-run"])
        self.assertEqual((code, envelope["problems"][0]["code"]), (1, "join_not_in_plan"))

    def test_the_arguments_are_a_list_of_names_and_a_list_of_holes_in_the_schema(self):
        properties = EditLayout().input_schema()["properties"]
        self.assertEqual((properties["join"]["type"], properties["holes"]["type"]), ("array", "array"))


class TheChangedJoinsTest(unittest.TestCase):
    """P1237 L4: a join of `changed` is found by its ends as a set, not by its step, so a step renumbered is no change."""

    @staticmethod
    def scene(*joins):
        return {"parts": [], "joins": [{"step": step, "ends": ends, "holes": holes, "kind": "jumper"} for step, ends, holes in joins]}

    def test_a_join_is_matched_by_its_ends_in_either_order_whatever_its_step(self):
        before = self.scene((5, ["a", "b"], ["1.a", "2.a"]), (6, ["c"], ["3.a", "4.a"]))
        after = self.scene((7, ["b", "a"], ["1.a", "2.a"]), (8, ["c"], ["3.a", "4.b"]))
        self.assertEqual(changed_between(before, after)["joins"], [{"step": 8, "ends": ["c"], "before": ["3.a", "4.a"], "after": ["3.a", "4.b"], "moved": "holes"}])

    def test_a_step_number_that_is_reused_for_other_ends_is_no_match(self):
        before = self.scene((5, ["a", "b"], ["1.a", "2.a"]))
        after = self.scene((5, ["x", "y"], ["1.a", "2.a"]))
        self.assertEqual(changed_between(before, after)["joins"], [{"step": 5, "ends": ["x", "y"], "before": None, "after": ["1.a", "2.a"], "moved": "holes"}])

    def test_two_joins_of_the_same_ends_are_told_apart_by_their_step(self):
        before = self.scene((5, ["a", "b"], ["1.a", "2.a"]), (6, ["a", "b"], ["3.a", "4.a"]))
        after = self.scene((5, ["a", "b"], ["1.a", "2.a"]), (6, ["a", "b"], ["3.a", "4.b"]))
        self.assertEqual([one["step"] for one in changed_between(before, after)["joins"]], [6])

    def test_a_join_that_keeps_its_holes_and_changes_its_way_is_listed_as_moved_by_way_P1573(self):
        scene = self.scene((5, ["a", "b"], ["1.a", "2.a"]), (6, ["c"], ["3.a", "4.a"]))
        ways = ({5: ((0, 0), (0, 9)), 6: ((1, 1), (1, 9))}, {5: ((0, 0), (4, 9), (0, 9)), 6: ((1, 1), (1, 9))})
        self.assertEqual(changed_between(scene, scene, ways)["joins"],
                         [{"step": 5, "ends": ["a", "b"], "before": ["1.a", "2.a"], "after": ["1.a", "2.a"], "moved": "way"}])

    def test_a_join_with_the_same_holes_and_the_same_way_is_not_listed_P1573(self):
        scene = self.scene((5, ["a", "b"], ["1.a", "2.a"]))
        self.assertEqual(changed_between(scene, scene, ({5: ((0, 0), (0, 9))}, {5: ((0, 0), (0, 9))}))["joins"], [])

    def test_a_renumbered_join_with_the_same_way_is_no_change_P1573(self):
        before, after = self.scene((5, ["a", "b"], ["1.a", "2.a"]), (7, ["c"], ["3.a", "4.a"])), self.scene((7, ["a", "b"], ["1.a", "2.a"]), (5, ["c"], ["3.a", "4.a"]))
        ways = ({5: ((0, 0), (0, 9)), 7: ((1, 1), (1, 9))}, {7: ((0, 0), (0, 9)), 5: ((1, 1), (1, 9))})
        self.assertEqual(changed_between(before, after, ways)["joins"], [])

    def test_a_join_that_the_ways_do_not_hold_is_compared_by_its_holes_alone_P1573(self):
        before, after = self.scene((5, ["a", "b"], ["1.a", "2.a"])), self.scene((5, ["a", "b"], ["1.a", "2.a"]))
        self.assertEqual(changed_between(before, after, ({}, {5: ((0, 0), (0, 9))}))["joins"], [])
        self.assertEqual(changed_between(before, after)["joins"], [])

    def test_a_join_whose_holes_and_way_both_change_is_moved_by_holes_P1573(self):
        before, after = self.scene((5, ["a", "b"], ["1.a", "2.a"])), self.scene((5, ["a", "b"], ["1.a", "3.a"]))
        rows = changed_between(before, after, ({5: ((0, 0),)}, {5: ((1, 1),)}))["joins"]
        self.assertEqual([one["moved"] for one in rows], ["holes"])


class TheWayOfAJoinTest(unittest.TestCase):
    """P1573: `changed` lists a join whose holes stay and whose route moves, when the picture is asked for (each plan's scene is made once for
    the picture and the ways share it; a way on its own costs 4 s more on walk-c6, so a dry run with no --svg keeps the holes alone)."""
    LED = ["--part", "LedRed5mm", "--pin", "A", "--hole", "20b.f"]

    @classmethod
    def setUpClass(cls):
        cls.project = copied("button-light-xiao")
        cls.code, cls.envelope = run_cli(["edit", "--project", str(cls.project), "--dry-run", "--svg"] + cls.LED)
        cls.rows = cls.envelope["data"]["changed"]["joins"]

    def test_the_card_s_case_lists_steps_5_6_8_and_9_and_the_two_of_a_way_say_way(self):
        self.assertEqual((self.code, self.envelope["problems"]), (0, []))
        self.assertEqual([(one["step"], one["moved"]) for one in self.rows], [(5, "holes"), (6, "way"), (8, "holes"), (9, "way")])
        self.assertTrue(all(one["before"] == one["after"] for one in self.rows if one["moved"] == "way"))
        self.assertTrue(all(one["before"] != one["after"] for one in self.rows if one["moved"] == "holes"))

    def test_ways_compared_is_true_with_svg_and_false_without_and_for_a_refusal(self):
        self.assertTrue(self.envelope["data"]["ways_compared"])
        code, envelope = run_cli(["edit", "--project", str(self.project), "--dry-run"] + self.LED)
        self.assertIs(envelope["data"]["ways_compared"], False)
        code, envelope = run_cli(["edit", "--project", str(self.project), "--dry-run", "--part", "LedRed5mm", "--pin", "A", "--hole", "99z.q"])
        self.assertIs(envelope["data"]["ways_compared"], False)

    def test_a_row_has_the_keys_step_ends_before_after_and_moved(self):
        self.assertEqual(sorted(self.rows[0]), ["after", "before", "ends", "moved", "step"])

    def test_a_dry_run_with_no_svg_keeps_the_holes_alone_and_says_so_in_moved(self):
        code, envelope = run_cli(["edit", "--project", str(self.project), "--dry-run"] + self.LED)
        self.assertEqual([(one["step"], one["moved"]) for one in envelope["data"]["changed"]["joins"]], [(5, "holes"), (8, "holes")])

    def test_a_part_put_where_it_is_lists_no_join_even_with_the_ways(self):
        code, envelope = run_cli(["edit", "--project", str(self.project), "--dry-run", "--svg", "--part", "LedRed5mm", "--pin", "A", "--hole", "18b.f"])
        self.assertEqual((code, envelope["problems"], envelope["data"]["changed"]), (0, [], {"parts": [], "joins": []}))

    def test_the_written_edit_lists_what_the_dry_run_did(self):
        project = copied("button-light-xiao")
        code, envelope = run_cli(["edit", "--project", str(project), "--svg"] + self.LED)
        self.assertEqual((code, envelope["data"]["written"], envelope["data"]["changed"]["joins"]), (0, True, self.rows))

    def test_a_perfboard_dry_run_lists_its_rows_with_moved_holes_only(self):
        project = project_with_a_perfboard()
        code, envelope = run_cli(["edit", "--project", str(project), "--surface", "perfboard", "--dry-run", "--svg",
                                  "--part", "LedRed5mm", "--pin", "A", "--hole", "e19"])
        self.assertEqual((code, envelope["problems"]), (0, []))
        rows = envelope["data"]["changed"]["joins"]
        self.assertTrue(rows)
        self.assertEqual({one["moved"] for one in rows}, {"holes"})

    def test_a_refused_edit_lists_no_join(self):
        code, envelope = run_cli(["edit", "--project", str(self.project), "--dry-run", "--svg", "--part", "LedRed5mm", "--pin", "A", "--hole", "99z.q"])
        self.assertEqual((code, envelope["data"]["changed"]), (1, {"parts": [], "joins": []}))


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
        self.assertNotIn("default", turn)  # P1515: no turn named keeps the part's own

    def test_an_absolute_project_shows_no_home_path_and_its_data_no_project_path(self):
        # the next step is runnable, so its argv keeps the project; the data and the text are masked (spark_store.privacy_for)
        project = copied()
        self.assertIs(EditLayout.privacy_for, spark_store.privacy_for)
        out = io.StringIO()
        with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}), contextlib.redirect_stdout(out):
            layout.main(["edit", "--project", str(project), "--dry-run", "--json"] + MOVE)
        self.assertNotIn(str(Path.home()), out.getvalue())
        self.assertNotIn(str(project), json.dumps(json.loads(out.getvalue())["data"]))


class TheTurnNowTest(unittest.TestCase):
    """P1515: a part move with no --turn keeps the part's current turn; an explicit --turn 0 still turns it to 0."""

    PIN_A = ["--part", "TactileButton", "--pin", "A", "--hole", "20t.e"]

    def test_a_move_with_no_turn_keeps_the_turn_the_button_has(self):
        code, envelope = run_cli(["edit", "--project", str(copied()), "--dry-run"] + self.PIN_A[:-1] + ["29t.e"])  # P1513: 20t.e leaves jumper 8 no way
        self.assertEqual((code, envelope["status"], envelope["data"]["edit"]["turn"]), (0, "ok", 90))
        self.assertEqual(envelope["next"][0]["argv"][-2:], ["--turn", "90"])

    def test_an_explicit_turn_0_still_turns_it_to_0(self):
        code, envelope = run_cli(["edit", "--project", str(copied()), "--dry-run"] + self.PIN_A + ["--turn", "0"])
        self.assertEqual((envelope["status"], envelope["data"]["edit"]["turn"]), ("problems", 0))

    def test_a_perfboard_move_with_no_turn_keeps_a_kept_turn(self):
        project = project_with_a_perfboard()
        first = ["edit", "--project", str(project), "--surface", "perfboard", "--part", "TactileButton", "--pin", "A"]
        code, _ = run_cli(first + ["--hole", "a12", "--turn", "90"])
        self.assertEqual(code, 0)
        code, envelope = run_cli(first + ["--hole", "a13", "--dry-run"])
        self.assertEqual(envelope["data"]["edit"]["turn"], 90)
        self.assertIn("turned 90", envelope["data"]["tell"])

    def test_turn_now_is_0_for_a_join_a_clear_no_parts_and_an_unknown_part(self):
        scene = {"parts": [{"id": "TactileButton", "turn": 90}]}
        base = {"clear": False, "join": None, "part": "TactileButton"}
        self.assertEqual(turn_now(scene, base), 90)
        self.assertEqual(turn_now(scene, dict(base, join=["a", "b"])), 0)
        self.assertEqual(turn_now(scene, dict(base, clear=True)), 0)
        self.assertEqual(turn_now({"parts": None}, base), 0)
        self.assertEqual(turn_now(scene, dict(base, part="Nope")), 0)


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

    def test_the_plan_before_is_asked_for_its_problems_only_when_the_plan_after_has_one(self):
        """P1513: a breadboard routes a plan to find a jumper with no way, so a move that adds no problem costs one plan, not two."""
        asked = []

        class Counting(StubKind):
            def findings(self, plan):
                asked.append(plan)
                return super().findings(plan)

        why_not_standing(Counting(), "TactileButton", self.BEFORE, self.AFTER)
        self.assertEqual(asked, ["after"])
        differs = Finding.of("problems", "R1 end 1", "not_joined", "an end is joined elsewhere", "wire from the steps")
        asked.clear()
        why_not_standing(Counting([differs]), "TactileButton", self.BEFORE, self.AFTER)
        self.assertEqual(asked, ["after", "before"])

    def test_a_note_that_is_no_move_not_kept_does_not_refuse_a_move(self):
        # P1527 S1: a perfboard's tight_pads note is read as a move not kept no more
        note = {"subject": "perfboard", "code": "tight_pads", "sentence": "4 tight pads, in steps 8 and 10"}
        self.assertIsNone(why_not_standing(StubKind(notes=[note], moves=False), "TactileButton", self.BEFORE, self.AFTER))
        found = why_not_standing(StubKind(notes=[note]), "TactileButton", self.BEFORE, self.AFTER)
        self.assertEqual((found.code, found.subject), ("tight_pads", "perfboard"))


class TheCatalogueTest(unittest.TestCase):
    def test_the_verb_runs_the_op_and_the_entry_builds_with_no_argument(self):
        from spark.records.spark_app import TABLE
        for op, verb in TABLE.verbs.items():
            self.assertEqual(layout.VERBS[verb]().name, op)
        self.assertIs(operation_catalogue.CATALOGUE["edit-layout"], EditLayout)
        self.assertIs(layout_operations.OPERATIONS["edit-layout"], EditLayout)

    def test_the_data_keys_are_a_real_answer_s(self):
        code, envelope = run_cli(["edit", "--project", str(copied()), "--dry-run"] + MOVE)
        self.assertEqual(tuple(envelope["data"]), EditLayout.data_keys)


LED_A = ["--part", "LedRed5mm", "--pin", "A", "--hole", "19b.f"]
LED_TELL = "Keep LedRed5mm, pin A, in hole 19b.f on breadboard, not turned."


class TheTellNamesWhatMovedTest(unittest.TestCase):
    """P1496 (#2127): the tell says which other parts and how many joins move with the edit, so a person who keeps one hole
    sees R1 move too. The edit's own part and the joins that end on it are not counted."""

    @classmethod
    def setUpClass(cls):
        cls.project = copied("button-light-xiao")
        cls.code, cls.dry = run_cli(["edit", "--project", str(cls.project), "--dry-run"] + LED_A)

    def test_the_test_drive_s_move_names_r1_and_the_one_join_that_does_not_end_on_the_led(self):
        self.assertEqual(self.dry["data"]["tell"], LED_TELL + " It also moves R1 and 1 jumper.")
        self.assertEqual([part["id"] for part in self.dry["data"]["changed"]["parts"]], ["LedRed5mm", "R1"])

    def test_the_same_move_has_the_same_tell_with_and_without_svg(self):
        code, drawn = run_cli(["edit", "--project", str(self.project), "--dry-run", "--svg"] + LED_A)
        self.assertEqual(drawn["data"]["tell"], self.dry["data"]["tell"])

    def test_the_text_line_is_data_tell_byte_for_byte(self):
        self.assertIn(self.dry["data"]["tell"], text_of(["edit", "--project", str(self.project), "--dry-run"] + LED_A).splitlines())

    def test_the_write_says_moved_and_kept(self):
        project = copied("button-light-xiao")
        code, envelope = run_cli(["edit", "--project", str(project)] + LED_A)
        self.assertEqual(envelope["data"]["tell"], "I kept LedRed5mm, pin A, in hole 19b.f on breadboard, not turned. It also moved R1 and 1 jumper.")

    def test_clearing_one_part_names_what_moves_back_with_it(self):
        project = copied("button-light-xiao")
        run_cli(["edit", "--project", str(project)] + LED_A)
        code, envelope = run_cli(["edit", "--project", str(project), "--clear", "--part", "LedRed5mm", "--dry-run"])
        self.assertEqual(envelope["data"]["tell"], "Put LedRed5mm back in spark's place on breadboard. It also moves R1 and 1 jumper.")

    def test_a_move_that_moves_nothing_else_keeps_its_words(self):
        self.assertEqual(run_cli(["edit", "--project", str(copied()), "--dry-run"] + JOIN_6)[1]["data"]["tell"],
                         "Keep the join board D3 to TactileButton A in holes 20b.j and 32t.c on breadboard.")

    def test_the_words_of_one_clause(self):
        def part(name):
            return {"id": name, "before": ["1a.a"], "after": ["2a.a"]}

        def join(*ends, moved="holes"):
            return {"step": 1, "ends": list(ends), "before": ["1a.a"], "after": ["2a.a"], "moved": moved}

        edit = {"surface": "breadboard", "part": "LedRed5mm", "pin": "A", "hole": "9b.f", "turn": 0, "clear": False, "join": None, "holes": None}
        moved = {"parts": [part("LedRed5mm")] + [part("R%d" % number) for number in range(1, 8)],
                 "joins": [join("LedRed5mm K", "GND rail"), join("board D8", "R1 end 1"), join("board D9", "R2 end 1")]}
        self.assertEqual(tell_of(edit, False, moved, "jumper"), LED_TELL.replace("19b.f", "9b.f") + " It also moves R1, R2, R3, R4, R5, R6, 1 more and 2 jumpers.")
        self.assertEqual(tell_of(edit, False, {"parts": moved["parts"][:2], "joins": []}, "jumper"),
                         LED_TELL.replace("19b.f", "9b.f") + " It also moves R1.")
        self.assertEqual(tell_of(edit, False, {"parts": moved["parts"][:6], "joins": []}, "jumper"),
                         LED_TELL.replace("19b.f", "9b.f") + " It also moves R1, R2, R3, R4 and R5.")
        self.assertEqual(tell_of(edit, False, {"parts": moved["parts"][:7], "joins": []}, "jumper"),
                         LED_TELL.replace("19b.f", "9b.f") + " It also moves R1, R2, R3, R4, R5 and R6.")
        self.assertEqual(tell_of(edit, False, {"parts": [], "joins": [join("GND rail", "LedRed5mm K")]}, "jumper"), LED_TELL.replace("19b.f", "9b.f"))
        self.assertEqual(tell_of(edit, False, {"parts": [], "joins": [join("board D8", "R1 end 1", moved="way")]}, "jumper"),
                         LED_TELL.replace("19b.f", "9b.f"))
        self.assertEqual(tell_of(edit, False, {"parts": [], "joins": moved["joins"][1:]}, "trail"),
                         LED_TELL.replace("19b.f", "9b.f") + " It also moves 2 trails.")
        back = dict(edit, part=None, pin=None, hole=None, clear=True)
        self.assertEqual(tell_of(back, True, moved, "jumper"), "I put every part and join on breadboard back in spark's place.")
        self.assertEqual(tell_of(edit, False, {"parts": [], "joins": moved["joins"][1:2]}, "jumper"),
                         LED_TELL.replace("19b.f", "9b.f") + " It also moves 1 jumper.")
        join_edit = dict(edit, part=None, pin=None, hole=None, join=["board D8", "R1 end 1"], holes=["1a.a", "2a.a"])
        self.assertEqual(tell_of(join_edit, False, {"parts": [], "joins": moved["joins"][1:]}, "jumper"),
                         "Keep the join board D8 to R1 end 1 in holes 1a.a and 2a.a on breadboard. It also moves 1 jumper.")


class TheSeenGuardTest(unittest.TestCase):
    """P1577: a dry run with --svg carries show-layout's fingerprint, and a write that is given --seen keeps nothing when that is not the
    fingerprint of the inputs now (scene_changed)."""

    def setUp(self):
        self.project = copied()
        self.show = ["show", "--project", str(self.project), "--svg"]
        self.preview = ["edit", "--project", str(self.project), "--svg"] + MOVE

    def test_a_dry_run_with_svg_carries_the_fingerprint_of_the_preview_which_is_not_the_one_show_layout_gives(self):
        _, shown = run_cli(self.show)  # P1662: the preview hashes the edit's values too, so show-layout --seen never takes it for the held board's
        _, envelope = run_cli(self.preview + ["--dry-run"])
        self.assertRegex(shown["data"]["fingerprint"], r"^[0-9a-f]{64}$")
        self.assertRegex(envelope["data"]["fingerprint"], r"^[0-9a-f]{64}$")
        self.assertNotEqual(envelope["data"]["fingerprint"], shown["data"]["fingerprint"])
        self.assertEqual(run_cli(self.preview + ["--seen", shown["data"]["fingerprint"]])[1]["data"]["written"], True)  # the held board's still guards a write

    def test_a_write_with_the_current_seen_keeps_the_edit_and_carries_the_fingerprint_of_the_kept_board(self):
        seen = run_cli(self.preview + ["--dry-run"])[1]["data"]["fingerprint"]
        code, envelope = run_cli(self.preview + ["--seen", seen])
        self.assertEqual((code, envelope["data"]["written"]), (0, True))
        self.assertTrue(record(self.project))
        self.assertNotEqual(envelope["data"]["fingerprint"], seen)  # the board changed
        self.assertEqual(envelope["data"]["fingerprint"], run_cli(self.show)[1]["data"]["fingerprint"])  # and show-layout gives the same one now

    def test_a_dry_run_with_svg_on_a_board_with_a_finding_carries_no_fingerprint(self):
        from spark.breadboard.breadboard_kind import BreadboardSurfaceKind

        class FindingKind(BreadboardSurfaceKind):
            def findings(self, plan):
                return [Finding.of("problems", None, "x", "x", "x")]

        answer = EditLayout(kind_for=lambda name: FindingKind()).run(
            outside=None, project=self.project, surface="breadboard", dry_run=True, svg=True, part="TactileButton", pin="1.l", hole="50t.e", turn=90)
        self.assertIsNone(answer.data["fingerprint"])

    def test_a_write_with_a_seen_from_before_another_kept_edit_keeps_nothing(self):
        seen = run_cli(self.preview + ["--dry-run"])[1]["data"]["fingerprint"]
        self.assertEqual(run_cli(["edit", "--project", str(self.project), "--svg"] + MOVE[:-4] + ["--hole", "49t.e"])[0], 0)
        before = shas(self.project)
        code, envelope = run_cli(self.preview + ["--seen", seen])
        self.assertEqual(code, 1)
        self.assertEqual((envelope["status"], envelope["data"], envelope["problems"][0]["code"]), ("problems", None, "scene_changed"))
        self.assertEqual(shas(self.project), before)

    def test_an_input_file_changed_between_the_preview_and_the_write_is_caught(self):
        seen = run_cli(self.preview + ["--dry-run"])[1]["data"]["fingerprint"]
        needs = self.project / "requirements.json"  # one of the kind's inputs, read before the plan
        needs.write_text(needs.read_text() + "\n")
        before = shas(self.project)
        code, envelope = run_cli(self.preview + ["--seen", seen])
        self.assertEqual((code, envelope["problems"][0]["code"], shas(self.project)), (1, "scene_changed", before))

    def test_the_guard_refuses_a_seen_when_the_fingerprint_is_none_and_lets_a_missing_or_equal_seen_pass(self):
        from spark.records.check_record import stale_refusal
        from spark.layout.edit_layout import CHANGED_HEADLINE
        from spark.layout.layout_codes import SCENE_CHANGED
        refusal_if_stale = lambda seen, fingerprint, headline=CHANGED_HEADLINE, fix=None: stale_refusal(  # noqa: E731
            seen, fingerprint, SCENE_CHANGED, (headline, SCENE_CHANGED.meaning, fix))
        self.assertEqual(refusal_if_stale("0" * 64, None).findings[0].code, "scene_changed")
        self.assertIsNone(refusal_if_stale(None, None))
        self.assertIsNone(refusal_if_stale("a", "a"))
        self.assertEqual(refusal_if_stale("a", "b").headline.sentence, "nothing is kept: the layout changed since the preview you hold")

    def test_the_guard_takes_a_headline_and_a_fix_of_its_own_for_undo(self):
        from spark.records.check_record import stale_refusal
        from spark.layout.layout_codes import SCENE_CHANGED
        found = stale_refusal("a", "b", SCENE_CHANGED, ("H", SCENE_CHANGED.meaning, "F"))
        self.assertEqual((found.headline.sentence, found.findings[0].fix), ("H", "F"))

    def test_no_seen_writes_as_before(self):
        code, envelope = run_cli(self.preview)
        self.assertEqual((code, envelope["data"]["written"]), (0, True))

    def test_a_fingerprint_is_shown_only_over_no_finding_and_none_stays_none(self):
        from spark.layout.scene_fingerprint import SceneFingerprint
        self.assertEqual([SceneFingerprint.unless_finding("f", []), SceneFingerprint.unless_finding("f", [object()]), SceneFingerprint.unless_finding(None, [])], ["f", None, None])


class TheUndrawnJumperIsSaidTest(unittest.TestCase):
    """P1662: an edit over a jumper that the record left undrawn (the LED's A in 12b.j: join_no_way) stands and says so; a fixing edit and a clear carry
    a fingerprint, one that show-layout --seen cannot take for the broken board's; a write is kept with it only over a plan with no finding."""

    def setUp(self):
        from spark.layout.edit_layout import save
        from spark.layout.layout_edits import LayoutEdits, PartEdit
        self.project = copied("button-light-xiao")
        save(self.project, LayoutEdits({}).with_part("breadboard", "breadboard", PartEdit("LedRed5mm", "A", "12b.j", 0)))
        self.argv = ["edit", "--project", str(self.project), "--svg"]
        self.still = ["--part", "TactileButton", "--pin", "A", "--hole", "20t.e"]
        self.fix = ["--part", "LedRed5mm", "--pin", "A", "--hole", "12b.i"]

    def dry(self, *argv):
        return run_cli(self.argv + list(argv) + ["--dry-run"])[1]

    def test_a_move_that_leaves_the_old_jumper_undrawn_stands_and_the_tell_and_the_strip_say_so_and_it_carries_no_fingerprint(self):
        envelope = self.dry(*self.still)
        self.assertEqual((envelope["status"], envelope["problems"]), ("ok", []))
        self.assertIn("The plan still holds a problem: the jumper of step 8", envelope["data"]["tell"])
        self.assertIn("LedRed5mm K to GND rail", envelope["data"]["tell"])
        self.assertIn("not drawn", envelope["data"]["tell"])
        self.assertIn("1 jumper is rewired, and 1 is not drawn", envelope["data"]["preview"]["words"])
        self.assertEqual([one["tag"] for one in envelope["data"]["preview"]["joins"]].count("not drawn"), 1)
        self.assertIsNone(envelope["data"]["fingerprint"])

    def test_the_undrawn_jumper_that_no_edit_moved_takes_its_ends_from_the_scene_for_its_words(self):
        """P1705, spark-main's decision 2: the jumper of step 8 has no `changed` row, so its words, why and parts come from the scenes."""
        undrawn = [one for one in self.dry(*self.still)["data"]["preview"]["joins"] if one["tag"] == "not drawn"]
        self.assertEqual([(one["step"], one["rank"], one["because"], one["parts"]) for one in undrawn], [(8, 5, None, ["LedRed5mm"])])
        self.assertTrue(undrawn[0]["words"].startswith("LedRed5mm K to GND rail: was "), undrawn[0]["words"])

    def test_the_write_of_that_move_is_kept_and_its_tell_says_the_problem_and_no_fingerprint_is_given(self):
        code, envelope = run_cli(self.argv + self.still)
        self.assertEqual((code, envelope["data"]["written"]), (0, True))
        self.assertIn("The plan still holds a problem: the jumper of step 8", envelope["data"]["tell"])
        self.assertIsNone(envelope["data"]["fingerprint"])

    def test_a_fixing_edit_and_a_clear_stand_with_a_clean_tell_and_a_fingerprint(self):
        for argv in (self.fix, ["--clear"], ["--clear", "--part", "LedRed5mm"]):
            envelope = self.dry(*argv)
            self.assertEqual(envelope["status"], "ok", argv)
            self.assertNotIn("still holds", envelope["data"]["tell"], argv)
            self.assertRegex(envelope["data"]["fingerprint"], r"^[0-9a-f]{64}$", argv)

    def test_after_the_fixing_write_show_layout_has_no_problem(self):
        seen = self.dry(*self.fix)["data"]["fingerprint"]
        code, envelope = run_cli(self.argv + self.fix + ["--seen", seen])
        self.assertEqual((code, envelope["data"]["written"]), (0, True))
        self.assertEqual(run_cli(["show", "--project", str(self.project), "--svg"])[1]["problems"], [])

    def test_the_fixing_preview_fingerprint_is_not_the_broken_boards_so_show_layout_seen_does_not_say_current(self):
        seen = self.dry(*self.fix)["data"]["fingerprint"]
        shown = run_cli(["show", "--project", str(self.project), "--svg", "--seen", seen])[1]
        self.assertIn("join_no_way", [one["code"] for one in shown["problems"]])

    def test_the_fingerprint_hashes_the_edits_values_so_another_edit_cannot_use_it(self):
        seen = self.dry(*self.fix)["data"]["fingerprint"]
        before = shas(self.project)
        code, envelope = run_cli(self.argv + self.still + ["--seen", seen])
        self.assertEqual((code, envelope["problems"][0]["code"], shas(self.project)), (1, "scene_changed", before))

    def test_keep_never_writes_a_plan_that_still_holds_join_no_way_even_with_a_seen_rebuilt_by_hand(self):
        from spark.layout import kind_for as kinds
        from spark.layout.edit_layout import read_edits
        from spark.layout.scene_fingerprint import SceneFingerprint
        from spark.layout.show_layout import View
        ref = kinds.surface_of(read_edits(self.project), "breadboard")
        raw = SceneFingerprint.of(self.project, kinds.kind_for(ref.kind), ref, View("breadboard", svg=True), {})
        asked = {"surface": "breadboard", "part": "TactileButton", "pin": "A", "hole": "20t.e", "turn": None, "clear": False, "join": None, "holes": None, "through": None}
        before = shas(self.project)
        code, envelope = run_cli(self.argv + self.still + ["--seen", SceneFingerprint.previewed(raw, asked)])
        self.assertEqual((code, envelope["problems"][0]["code"], shas(self.project)), (1, "scene_changed", before))

    def test_a_stale_preview_fingerprint_is_still_refused(self):
        seen = self.dry(*self.fix)["data"]["fingerprint"]
        needs = self.project / "requirements.json"
        needs.write_text(needs.read_text() + "\n")
        before = shas(self.project)
        code, envelope = run_cli(self.argv + self.fix + ["--seen", seen])
        self.assertEqual((code, envelope["problems"][0]["code"], shas(self.project)), (1, "scene_changed", before))


if __name__ == "__main__":
    unittest.main()
