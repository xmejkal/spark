"""
P1500 S1b PR 1: `add-surface` (`layout.py add`) puts a perfboard in the project's layout record. It reads the board's part
record, asks each surface kind whether it is one, checks the kind can read it, and writes one entry
`{kind, record, parts: []}` to `.spark/layout-edits.json`. `--dry-run` writes nothing and its next is the exact write.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_add_surface
"""
# story: story-solder-on-a-perfboard

import contextlib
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
import parts  # noqa: E402
from spark import operation_catalogue  # noqa: E402
from spark.layout import layout_operations  # noqa: E402
from spark.layout import add_surface  # noqa: E402
from spark.records import record_kind  # noqa: E402
from spark.layout.add_surface import AddSurface  # noqa: E402
from spark.layout.layout_edits import LayoutEdits, SurfaceEdits  # noqa: E402
from spark.perfboard.perfboard_surface import PerfboardSurfaceMaker  # noqa: E402
from spark.sourcing import part_facts  # noqa: E402

DATA = ROOT / "tests" / "data"
RECORD_ID = "dfrobot-fit0193"
RECORD_FILE = Path(".spark") / "layout-edits.json"
#: What the first surface is in the record: the entry add-surface writes.
ENTRY = LayoutEdits({"perfboard": SurfaceEdits("perfboard", RECORD_ID, ())})


def run_cli(argv, main=layout.main):
    out, err = io.StringIO(), io.StringIO()
    with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}), contextlib.redirect_stdout(out), \
            contextlib.redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


def make_project(*records):
    """A scratch copy of button-light with the part records (file names under parts/) in parts/."""
    project = Path(tempfile.mkdtemp()) / "button-light"
    shutil.copytree(DATA / "breadboard" / "button-light", project)
    (project / "parts").mkdir(exist_ok=True)
    for record in records:
        shutil.copy(ROOT / "parts" / (record + ".json"), project / "parts")
    return project


def add(project, *more):
    code, out, _ = run_cli(["add", "--project", str(project), *more, "--json"])
    return code, json.loads(out)


class AFreshInstallTest(unittest.TestCase):
    """P1528: spark's library holds the FIT0193, so a project with no parts/ folder and an empty store can add it and show it."""

    def test_add_and_show_need_no_record_in_the_project_or_the_store(self):
        project = make_project()
        self.assertFalse((project / "parts" / (RECORD_ID + ".json")).exists())
        code, envelope = add(project, "--record", RECORD_ID, "--dry-run")
        self.assertEqual((code, envelope["status"], envelope["data"]["written"]), (0, "ok", False))
        code, envelope = add(project, "--record", RECORD_ID)
        self.assertEqual((code, envelope["data"]["written"]), (0, True))
        self.assertEqual((project / RECORD_FILE).read_text(), ENTRY.text())
        code, out, _ = run_cli(["show", "--project", str(project), "--surface", "perfboard", "--json"])
        self.assertEqual((code, json.loads(out)["status"]), (0, "ok"))


class TheOperationTest(unittest.TestCase):
    def setUp(self):
        self.project = make_project(RECORD_ID)

    def test_it_is_in_the_table_and_the_catalogue(self):
        self.assertIs(layout_operations.OPERATIONS["add-surface"], AddSurface)
        self.assertIs(operation_catalogue.CATALOGUE["add-surface"], AddSurface)

    def test_a_dry_run_writes_nothing_and_its_next_is_the_exact_write(self):
        code, envelope = add(self.project, "--record", RECORD_ID, "--dry-run")
        self.assertEqual((code, envelope["status"], envelope["data"]["written"]), (0, "ok", False))
        self.assertFalse((self.project / RECORD_FILE).exists())
        step = envelope["next"][0]
        self.assertEqual(step["op"], "add-surface")
        self.assertNotIn("--dry-run", step["argv"])
        self.assertEqual(step["argv"][step["argv"].index("--record") + 1], RECORD_ID)
        self.assertEqual(step["argv"][step["argv"].index("--surface") + 1], "perfboard")
        self.assertEqual(run_cli(["add", *step["argv"]])[0], 0)
        self.assertEqual((self.project / RECORD_FILE).read_text(), ENTRY.text())

    def test_the_write_keeps_the_entry_and_its_next_is_show_layout(self):
        code, envelope = add(self.project, "--record", RECORD_ID)
        self.assertEqual((code, envelope["data"]["written"]), (0, True))
        self.assertEqual(envelope["data"]["surface"], {"id": "perfboard", "kind": "perfboard", "record": RECORD_ID})
        self.assertEqual((self.project / RECORD_FILE).read_text(), ENTRY.text())
        self.assertEqual((envelope["next"][0]["op"], envelope["next"][0]["argv"][-2:]), ("show-layout", ["--surface", "perfboard"]))
        self.assertEqual(run_cli(["show", *envelope["next"][0]["argv"], "--json"])[0], 0)

    def test_the_surface_id_is_the_one_asked_for(self):
        code, envelope = add(self.project, "--record", RECORD_ID, "--surface", "perfboard-2")
        self.assertEqual((code, envelope["data"]["surface"]["id"]), (0, "perfboard-2"))
        self.assertEqual(json.loads((self.project / RECORD_FILE).read_text())["surfaces"],
                         {"perfboard-2": {"kind": "perfboard", "parts": [], "record": RECORD_ID}})

    def test_a_second_run_is_ok_and_writes_nothing(self):
        add(self.project, "--record", RECORD_ID)
        before = (self.project / RECORD_FILE).read_text()
        code, envelope = add(self.project, "--record", RECORD_ID)
        self.assertEqual((code, envelope["data"]["written"]), (0, False))
        self.assertEqual((self.project / RECORD_FILE).read_text(), before)

    def test_another_kind_s_name_or_another_entry_s_id_is_taken(self):
        code, envelope = add(self.project, "--record", RECORD_ID, "--surface", "breadboard")
        self.assertEqual((code, envelope["problems"][0]["code"]), (1, "surface_taken"))
        self.assertIn("--surface", envelope["problems"][0]["fix"])
        self.assertFalse((self.project / RECORD_FILE).exists())
        other = make_project(RECORD_ID)
        (other / "parts" / "other-board.json").write_text((other / "parts" / (RECORD_ID + ".json")).read_text().replace(RECORD_ID, "other-board"))
        add(other, "--record", RECORD_ID)
        code, envelope = add(other, "--record", "other-board")
        self.assertEqual((code, envelope["problems"][0]["code"]), (1, "surface_taken"))

    def test_a_record_that_is_no_board_of_holes_is_refused(self):
        module = json.loads((ROOT / "parts" / (RECORD_ID + ".json")).read_text())
        module.update(id="a-module", kind="module")
        (self.project / "parts" / "a-module.json").write_text(json.dumps(module))
        code, envelope = add(self.project, "--record", "a-module")
        self.assertEqual((code, envelope["unchecked"][0]["code"]), (2, "record_not_a_surface"))
        self.assertIn("perfboard", envelope["unchecked"][0]["fix"])
        self.assertFalse((self.project / RECORD_FILE).exists())

    def test_a_record_that_is_no_json_is_refused_by_its_code_not_a_crash(self):
        (self.project / "parts" / "broken-board.json").write_text("{ not json")
        code, envelope = add(self.project, "--record", "broken-board")
        self.assertEqual((code, envelope["unchecked"][0]["code"]), (2, "part_contract_broken"))
        self.assertFalse((self.project / RECORD_FILE).exists())

    def test_a_surface_id_that_is_no_plain_key_is_refused_and_nothing_is_written(self):
        for bad in ("a b/../x", "Perf"):
            with self.subTest(surface=bad):
                code, envelope = add(self.project, "--record", RECORD_ID, "--surface", bad)
                self.assertEqual((code, envelope["unchecked"][0]["code"]), (2, "bad_argument"))
                self.assertFalse((self.project / RECORD_FILE).exists())

    def test_a_record_nobody_has_is_refused_by_its_code(self):
        code, envelope = add(self.project, "--record", "no-such-board")
        self.assertEqual((code, envelope["unchecked"][0]["code"]), (2, "no_such_part"))
        self.assertFalse((self.project / RECORD_FILE).exists())

    def test_a_board_with_no_hole_facts_is_refused_and_nothing_is_written(self):
        bare = json.loads((ROOT / "parts" / (RECORD_ID + ".json")).read_text())
        bare["facts"].pop("holes")
        (self.project / "parts" / (RECORD_ID + ".json")).write_text(json.dumps(bare))
        code, envelope = add(self.project, "--record", RECORD_ID)
        self.assertEqual((code, envelope["unchecked"][0]["code"]), (2, "no_hole_facts"))
        self.assertFalse((self.project / RECORD_FILE).exists())

    def test_the_tell_is_ids_only_and_passes_through_printable(self):
        _, envelope = add(self.project, "--record", RECORD_ID, "--dry-run")
        self.assertEqual(envelope["data"]["tell"], "Add the board dfrobot-fit0193 as the surface perfboard.")
        _, envelope = add(self.project, "--record", RECORD_ID)
        self.assertEqual(envelope["data"]["tell"], "I added the board dfrobot-fit0193 as the surface perfboard.")

    def test_a_call_with_no_record_takes_the_nearest_board(self):
        """P1791 (the PO, 2026-12-09, intended change): `--record` is optional; no record is no longer a bad argument."""
        code, envelope = add(self.project, "--dry-run")
        self.assertEqual((code, envelope["data"]["surface"]["record"]), (0, RECORD_ID))

    def test_a_dry_run_with_svg_draws_the_board_the_keep_adds_and_every_other_run_answers_null(self):
        """P1968: --svg on a dry run is the picture that show-layout draws after the Keep; off by default, and a write or a held surface answers null."""
        _, envelope = add(self.project, "--record", RECORD_ID, "--dry-run")
        self.assertIsNone(envelope["data"]["svg"])
        _, envelope = add(self.project, "--record", RECORD_ID, "--dry-run", "--svg")
        preview = envelope["data"]["svg"]
        self.assertTrue(preview.startswith("<svg"))
        self.assertFalse((self.project / RECORD_FILE).exists())
        _, envelope = add(self.project, "--record", RECORD_ID, "--svg")
        self.assertIsNone(envelope["data"]["svg"])
        _, out, _ = run_cli(["show", "--project", str(self.project), "--surface", "perfboard", "--svg", "--json"])
        self.assertEqual(json.loads(out)["data"]["svg"], preview)
        _, envelope = add(self.project, "--record", RECORD_ID, "--dry-run", "--svg")  # held already: show-layout draws it
        self.assertIsNone(envelope["data"]["svg"])

    def test_the_effects_are_a_read_for_a_dry_run_and_a_write_otherwise(self):
        self.assertEqual(AddSurface().effects_of({"dry_run": True}), ("reads",))
        self.assertEqual(AddSurface().effects_of({}), ("reads", "writes"))


def _fact(value, why):
    return {"value": value, "verified": False, "source": "counted on the board: not measured", "why_it_matters": why}


def a_perfboard_record(project, board_id, folder="parts"):
    """The library's perfboard under another id and name in `project`'s `folder`."""
    record = json.loads((ROOT / "parts" / (RECORD_ID + ".json")).read_text())
    record.update(id=board_id, name="Board " + board_id)
    (project / folder).mkdir(exist_ok=True)
    (project / folder / (board_id + ".json")).write_text(json.dumps(record))


class TheNearestBoardTest(unittest.TestCase):
    """P1791: no --record takes the nearest part record that a surface kind accepts (project, shelf, library), and the
    preview carries a fingerprint that guards the Keep (P1696)."""

    def setUp(self):
        self.project = make_project()

    def test_the_dry_run_names_the_board_its_name_and_a_fingerprint_and_its_next_is_the_exact_write(self):
        code, envelope = add(self.project, "--dry-run")
        data = envelope["data"]
        self.assertEqual((code, data["surface"]["record"], data["name"], data["written"]),
                         (0, RECORD_ID, "ProtoBoard Pro - Double Sided (100x75mm)", False))
        self.assertRegex(data["fingerprint"], "^[0-9a-f]{64}$")
        self.assertEqual(envelope["next"][0]["argv"][-4:], ["--record", RECORD_ID, "--surface", "perfboard"])
        self.assertFalse((self.project / RECORD_FILE).exists())

    def test_the_project_s_own_board_beats_the_library_s_whatever_its_id(self):
        a_perfboard_record(self.project, "zz-board")
        module = json.loads((ROOT / "parts" / (RECORD_ID + ".json")).read_text())
        module.update(id="aa-module", kind="module")  # sorts first and is no board: never offered
        (self.project / "parts" / "aa-module.json").write_text(json.dumps(module))
        self.assertEqual(add(self.project, "--dry-run")[1]["data"]["surface"]["record"], "zz-board")

    def test_a_nearer_record_that_breaks_the_contract_never_hides_the_library_s_board(self):
        (self.project / "parts").mkdir(exist_ok=True)
        (self.project / "parts" / "aaa-board.json").write_text((ROOT / "parts" / (RECORD_ID + ".json")).read_text())  # its id is not its file's
        self.assertEqual(add(self.project, "--dry-run")[1]["data"]["surface"]["record"], RECORD_ID)

    def test_a_dry_run_is_never_refused_for_its_seen(self):
        code, envelope = add(self.project, "--dry-run", "--seen", "bogus")
        self.assertEqual((code, envelope["status"], envelope["data"]["written"]), (0, "ok", False))

    def test_the_shelf_beats_the_library_and_an_unreadable_record_is_skipped(self):
        home = Path(tempfile.mkdtemp())
        shelf = home / "shelf"
        shelf.mkdir()
        (shelf / "aa-broken.json").write_text("{ not json")
        (shelf / "zz-shelf.json").write_text((ROOT / "parts" / (RECORD_ID + ".json")).read_text().replace(RECORD_ID, "zz-shelf"))
        with mock.patch.dict(os.environ, {"SPARK_HOME": str(home)}):
            self.assertEqual(add_surface.nearest_surface_record(self.project), "zz-shelf")

    def test_no_board_anywhere_is_refused_by_its_code_and_nothing_is_written(self):
        self.addCleanup(setattr, record_kind, "LIBRARY", record_kind.LIBRARY)
        record_kind.LIBRARY = Path(tempfile.mkdtemp())
        code, envelope = add(self.project, "--dry-run")
        self.assertEqual((code, envelope["unchecked"][0]["code"]), (2, "no_surface_record"))
        code, envelope = add(self.project)
        self.assertEqual((code, envelope["unchecked"][0]["code"]), (2, "no_surface_record"))
        self.assertFalse((self.project / RECORD_FILE).exists())

    def test_a_seen_that_is_the_dry_run_s_fingerprint_writes_with_or_without_the_record(self):
        for more in (("--record", RECORD_ID), ()):
            with self.subTest(more=more):
                project = make_project()
                seen = add(project, "--dry-run")[1]["data"]["fingerprint"]
                code, envelope = add(project, *more, "--seen", seen)
                self.assertEqual((code, envelope["data"]["written"]), (0, True))
                self.assertEqual((project / RECORD_FILE).read_text(), ENTRY.text())

    def test_any_other_seen_writes_nothing_and_says_the_page_s_words(self):
        code, envelope = add(self.project, "--seen", "0" * 64)
        self.assertEqual((code, envelope["problems"][0]["code"]), (1, "changed_since_preview"))
        self.assertEqual(envelope["problems"][0]["sentence_on_page"],
                         "Not kept. Your layout changed since this preview, so nothing was written.")
        self.assertFalse((self.project / RECORD_FILE).exists())

    def test_no_seen_writes_as_before_and_a_write_has_no_fingerprint(self):
        code, envelope = add(self.project, "--record", RECORD_ID)
        self.assertEqual((code, envelope["data"]["written"], envelope["data"]["fingerprint"]), (0, True, None))

    def test_a_changed_layout_makes_the_old_fingerprint_stale(self):
        seen = add(self.project, "--dry-run")[1]["data"]["fingerprint"]
        add(self.project, "--record", RECORD_ID, "--surface", "perfboard-2")
        code, envelope = add(self.project, "--seen", seen)
        self.assertEqual((code, envelope["problems"][0]["code"]), (1, "changed_since_preview"))


class ADrawerPerfboardTest(unittest.TestCase):
    """P1358: a perfboard the person owns with no record gets one: skeleton, fact-set, add-surface."""

    def test_a_perfboard_with_no_record_gets_one_that_fact_set_fills_and_add_surface_reads(self):
        project, board = make_project(), "perfboard-5-x-7-cm-blue"
        payload = project / "facts.json"
        payload.write_text(json.dumps({
            "body_mm": {"width": 70, "height": 50, "verified": False, "source": "the maker's 5 x 7 cm", "why_it_matters": "the board's size"},
            "facts": {"hole_pitch_mm": _fact(2.54, "pads sit on this pitch"),
                      "holes": _fact({"grid": {"columns": 24, "rows": 18, "first_mm": [3.0, 3.0]}}, "the pad count")}}))
        record = project / "parts" / (board + ".json")

        def cli(*argv):
            code, out, _ = run_cli([*argv, "--project", str(project), "--json"], main=parts.main)
            return code, json.loads(out)
        self.assertEqual(cli("--skeleton", board, "--kind", "perfboard")[0], 0)
        before = record.read_bytes()
        code, envelope = cli("--fact-set", board, str(payload), "--dry-run")
        self.assertEqual((code, envelope["op"], envelope["data"]["written"], record.read_bytes()), (0, "fact-set", False, before))
        code, envelope = cli("--fact-set", board, str(payload))
        self.assertEqual((code, envelope["data"]["written"]), (0, True))
        drawer = project / "drawer.json"
        drawer.write_text(json.dumps([{"entry": "blue-5x7", "label": "Blue perfboard 5 x 7 cm", "is": {"part": board}}]))
        code, envelope = cli("--drawer-set", str(drawer))
        self.assertEqual(code, 0, envelope)
        code, envelope = add(project, "--record", board)
        self.assertEqual((code, envelope["data"]["written"]), (0, True))
        code, out, _ = run_cli(["show", "--project", str(project), "--surface", "perfboard", "--json"])
        envelope = json.loads(out)
        self.assertEqual((code, envelope["status"], envelope["data"]["surface"]["record"]), (0, "ok", board))
        made = json.loads(record.read_text())
        self.assertEqual(PerfboardSurfaceMaker().make(made).grid, (24, 18))
        for fact in (made["body_mm"], made["facts"]["hole_pitch_mm"], made["facts"]["holes"]):
            self.assertFalse(fact["verified"])

    def test_a_board_of_holes_skeleton_owes_no_pin_order_and_a_module_s_still_does(self):
        self.assertNotIn("pin_order", part_facts.skeleton("x", "perfboard"))
        self.assertEqual(part_facts.skeleton("x", "sensor")["pin_order"], [])


if __name__ == "__main__":
    unittest.main()
