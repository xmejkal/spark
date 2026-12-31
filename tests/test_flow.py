"""
The flow reader (P825, #1183): `flow.py show` says where a project stands, phase by phase, from the files the earlier
stages wrote, and offers the next steps as keys. On five projects (no needs, picked, built by hand with no needs, a build
that ended in could-not-run, requirements changed after the build) each test pins all nine phases' status and offer keys
from `flow.py show --json`, and `stands_at`. More tests pin one phase each.
It covers the area's modules `show_flow`, `phase_readers`, `deploy_reading` (P1043, the deploy phase) and `flow_codes`, and the
build record `build_record`.

    python3 -m unittest tests.test_flow
"""
# story: story-agent-reads-the-same-state
# story: story-see-what-comes-next

import contextlib
import datetime
import hashlib
import html
import io
import json
import os
import re
import shlex
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import check_all  # noqa: E402
import check_firmware  # noqa: E402
import flow  # noqa: E402
from fakes import FakeClock, FakeOutsideWorld, FakeTextFileWriter, patch_environ  # noqa: E402
from spark.records.build_record import BUILD_RECORD_FILE, EARLIER_DIST, BuildRecordStore, sha256_of  # noqa: E402
from platform_base.core import zone_time  # noqa: E402
from spark.flow.phase_readers import Offer, PartsNeed, Phase, SimulateReader  # noqa: E402
from spark.breadboard.sheet import have_of  # noqa: E402
from spark.flow.flow_codes import RAILS_MESSAGE, effect_lines, picked_sentence  # noqa: E402
from spark.flow import flow_codes, page_script_words  # noqa: E402
from spark.flow import flow_page, run_request  # noqa: E402
from spark.flow import checks_reading, deploy_reading, page_words, wired_board  # noqa: E402
from spark.breadboard import bench_changes, sheet as sheet_module  # noqa: E402
from spark.design import pin_map_writer  # noqa: E402
import golden_breadboard  # noqa: E402
from spark.bench import board_log  # noqa: E402
from spark.flow.deploy_reading import DeployState  # noqa: E402
from spark.flow.guide import NO_IMAGE_FACT, ImageFact, chat_offer_of, guide_of, job_offer, names_at, requirements_now  # noqa: E402
from spark.flow.guide import stations_of, who_and_sentence, with_after_stale, with_start_not_seen, with_steps, with_words  # noqa: E402
from spark.flow.show_flow import ShowFlow, need_lines, read_flow  # noqa: E402
from spark.flow.flow_reading import flow_and_guide, with_command  # noqa: E402
from spark.flow.fingerprint import fingerprint_of  # noqa: E402
from spark.flow.pick_notes import own_part_of, pick_notes  # noqa: E402
from platform_base.core.cli import run_operation  # noqa: E402
from platform_base.core.outcomes import OK, PROBLEMS  # noqa: E402
from spark.design import needs  # noqa: E402
from spark.design.entry_origin import EntryOriginStore  # noqa: E402
from spark.design.pick_parts import NO_PASSED_OVER, PickParts  # noqa: E402
from spark.design.write_requirements import WriteRequirements  # noqa: E402
from spark.firmware.free_path import LOOK_WHY  # noqa: E402
from spark.flow.flow_codes import SCENARIO_FIRST_WHY, SCENARIO_WHY, SIM_FILES_NOW, STALE  # noqa: E402
from spark.flow.flow_codes import LINE_TO_TYPE_LABEL, NO_LINE_TO_TYPE_SAYS  # noqa: E402
from spark.flow.page_file import write_page  # noqa: E402
from spark.records.check_record import CheckRecordStore  # noqa: E402
from spark.flow.flow_codes import WIRED_BUILD_MESSAGE, WIRED_SHEET_MESSAGE, WIRED_STEP_MESSAGE  # noqa: E402
from spark.flow.wired_board import day_of  # noqa: E402
from spark.flow.phase_steps import PIN_NAMES_WHY, REWIRE_WHY, SCENARIO_PLACEHOLDER  # noqa: E402
from spark.records import store  # noqa: E402
from spark.records.spark_app import TABLE  # noqa: E402
from platform_base.core.result import NextStep  # noqa: E402

#: A built project: requirements.json, the board it names and the circuit a finished build kept with its built-from.json.
BUILT = ROOT / "tests" / "data" / "breadboard" / "button-light-xiao"
PHASES = ["idea", "needs", "parts", "requirements", "build", "breadboard", "firmware", "simulate", "deploy"]
#: A value of a project's secrets file (P1060), MIN_SECRET characters or more, and a value whose file does not parse (D5).
SECRET, HALF_TYPED = "wifipass1234", "half-typed-value-31337"


def show(project, *argv):
    """`flow.py show --project <project> --json`: (the envelope, the exit code)."""
    with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
        code = flow.main(["show", "--project", str(project), "--json", *argv])
    return json.loads(out.getvalue()), code


def table(envelope):
    """{phase: (status, [offer keys])} for all nine phases."""
    return {phase["phase"]: (phase["status"], [offer["key"] for offer in phase["offers"]]) for phase in envelope["data"]["phases"]}


def statuses(envelope):
    return {phase["phase"]: phase["status"] for phase in envelope["data"]["phases"]}


def marks(envelope):
    return {phase["phase"]: phase["mark"] for phase in envelope["data"]["phases"]}


def offers(envelope, phase):
    return [offer["key"] for offer in next(each for each in envelope["data"]["phases"] if each["phase"] == phase)["offers"]]


def says(envelope, phase):
    return next(each for each in envelope["data"]["phases"] if each["phase"] == phase)["says"]


def needs_of(envelope):
    """{need: (its picked names, its lines)} of the parts phase's `needs` (P1135), in their order."""
    parts = next(each for each in envelope["data"]["phases"] if each["phase"] == "parts")
    return {each["need"]: (each["picked"], each["says"]) for each in parts["needs"]}


def need_says(envelope, need):
    """The lines of one need of the parts phase (P1135): they left the phase's `says`."""
    return needs_of(envelope)[need][1]


def a_store():
    """A scratch store: three soil probes in the catalog, each owned once in the drawer — 3 held by another project, many,
    and a count nobody gave."""
    home = Path(tempfile.mkdtemp())
    for folder in ("catalog", "drawer"):
        (home / folder).mkdir()
    for part in ("x-held", "x-many", "x-unknown"):
        (home / "catalog" / (part + ".json")).write_text(json.dumps({"schema": 1, "id": part, "name": "A soil probe", "kind": "sensor",
                                                                     "function": [{"does": "sense", "what": "soil-moisture"}]}))
    entries = {"held": {"label": "three probes", "count": 3, "is": {"part": "x-held"}, "used_in": {"smartbin-local": 3}},
               "many": {"label": "a bag of probes", "count": "many", "is": {"part": "x-many"}},
               "unknown": {"label": "some probes", "is": {"part": "x-unknown"}}}
    for key, entry in entries.items():
        (home / "drawer" / (key + ".json")).write_text(json.dumps(dict({"schema": 1}, **entry)))
    return home


def with_needs(project, needs):
    (project / ".spark").mkdir(parents=True, exist_ok=True)
    (project / ".spark" / "needs.json").write_text(json.dumps({"schema": 1, "needs": needs}))
    return project


def a_built_project(status="ok", stages=None, where=None, source=BUILT):
    """A copy of the built fixture with its breadboard sheet and the record of a build that ended in `status`. `stages` are
    the record's {name: status}, in order (None: a board and a build that ended in `status`). `where` is the folder it is
    made in (None: the temp folder). `source` is the fixture it copies."""
    project = Path(tempfile.mkdtemp(dir=where)) / "xiao"
    shutil.copytree(source, project)
    (project / "breadboard.md").write_text("# the sheet\n")
    stages = [{"name": name, "status": ended} for name, ended in (stages or {"board": "ok", "build": status}).items()]
    BuildRecordStore(project, clock=FakeClock()).write({"status": status, "stages": stages, "missing_facts": [],
                                                       "requirements": "requirements.json",
                                                       "requirements_sha256": sha256_of(project / "requirements.json")})
    return project


def a_board_only_project(simulation="ok"):
    """A project built on the board alone, as `build_service.board_alone` records it: four skipped stages and a simulation
    that ended in `simulation`. A board-only build keeps no sheet."""
    project = a_built_project(simulation, {"board": "ok", "parts": "skipped", "schematic": "skipped", "footprint": "skipped",
                                           "build": "skipped", "simulation": simulation})
    (project / "breadboard.md").unlink()
    return project


def lines_of(project):
    """The lines `flow.py show` prints for a person."""
    with contextlib.redirect_stdout(io.StringIO()) as out:
        flow.main(["show", "--project", str(project)])
    return out.getvalue().splitlines()


def sheet_at(project):
    """The time of the project's breadboard.md, with its zone, as `data.guide.wired.sheet_at` holds it (P1044)."""
    return zone_time.stamp(datetime.datetime.fromtimestamp((project / "breadboard.md").stat().st_mtime))


def wired_line(project):
    """The parts phase's first line on a project whose only witness is its sheet (P1044)."""
    return " ".join((WIRED_SHEET_MESSAGE % day_of(sheet_at(project)), WIRED_STEP_MESSAGE))


def a_built_project_with_a_sheet_from(requirements):
    """A built project whose built-from.json names `requirements`."""
    project = a_built_project()
    (project / "dist" / "board" / "built-from.json").write_text(json.dumps({"requirements": requirements}))
    return project


NS = "not-started"
#: The simulate's NOW sentence (P1738): the free path first, then the paid run.
FREE_PATH_SAYS = ("Test the firmware for free first: ask Claude to run the free checks, to make the image and to look at the board. "
                  "Or ask Claude for the scenario command, and run it in your terminal. It uses Wokwi CI minutes.")
#: The says lines' close, and the a_store probe that smartbin-local holds, as a refused pick names it (P991 review).
LIST = " Claude can list them with parts.py --match."
HELD = "“A soil probe” (none free, held by smartbin-local)"
#: A project built by hand: requirements.json and no needs, its build and its sheet current, no firmware yet. Spark
#: compared the requirements with nothing and does not judge the wiring, so neither has a status (P878).
BUILT_TABLE = {"idea": (None, []), "needs": (None, []), "parts": (None, []), "requirements": (None, []), "build": ("ok", ["build"]),
               "breadboard": (None, []), "firmware": (NS, []), "simulate": (NS, []), "deploy": (NS, [])}


class FlowTest(unittest.TestCase):
    def setUp(self):
        # P1034: HOME is a folder of the test's own, so a test can put a project under the home folder (Path.home reads it)
        self.home, self.user_home = a_store(), Path(tempfile.mkdtemp())
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": str(self.home), "HOME": str(self.user_home)})
        patcher.start()
        self.addCleanup(patcher.stop)


class ThePhasesTest(FlowTest):
    def test_a_project_with_no_needs_stands_at_the_idea(self):
        project = Path(tempfile.mkdtemp()) / "plant-alarm"
        project.mkdir()
        said, code = show(project)
        self.assertEqual((code, said["status"], said["tool"], said["op"]), (0, "ok", "flow", "show-flow"))
        self.assertEqual([phase["phase"] for phase in said["data"]["phases"]], PHASES)
        self.assertEqual(table(said), {"idea": (None, []), "needs": (NS, []), "parts": (NS, []), "requirements": (NS, []),
                                       "build": (NS, []), "breadboard": (NS, []), "firmware": (NS, []), "simulate": (NS, []),
                                       "deploy": (NS, [])})
        self.assertEqual(said["data"]["stands_at"], "idea")  # P1030: the guide's now, the one rule
        self.assertEqual(says(said, "idea"), ["the brief holds no goal"])
        # P979: the hints name the command and who acts, with no placeholder and no path
        self.assertEqual(says(said, "firmware"), ["No firmware/main.py yet. Ask Claude to write it in the chat. Keep main.py "
                                                   "thin, with the code in modules it calls, so the free checks can import them."])
        self.assertEqual(says(said, "simulate"), ["No simulation files yet (sim/wokwi.toml). Ask Claude to build the board."])
        self.assertEqual(says(said, "deploy"), ["Ask Claude to look at the board first (/spark:deploy).",
                                                "Claude then gives you the deploy line. Run it in your terminal and type yes, unless you gave Claude a standing yes for this board."])
        self.assertEqual([phase["by"] for phase in said["data"]["phases"]],
                         ["you", "claude", "you", "claude", "claude", "you", "claude", "your terminal", "your terminal"])

    def test_a_project_with_one_of_two_needs_picked_offers_each_pick_with_what_it_does(self):
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [
            {"id": "soil", "does": "sense", "what": "soil-moisture", "pick": [{"part": "x-many"}]},
            {"id": "wet", "does": "sense", "what": "soil-moisture"}])
        said, code = show(project)
        self.assertEqual(code, 0)
        # P976 (the PO, 2026-11-21): no refused pick (x-held), not the current pick (x-many for soil), and nothing with
        # none of the need's words (the rangefinder) is offered.
        picks = ["pick:soil:x-unknown", "pick:wet:x-many", "pick:wet:x-unknown"]
        self.assertEqual(table(said), {"idea": (None, []), "needs": ("ok", ["needs-drop:soil", "needs-drop:wet"]), "parts": ("partial", picks),
                                       "requirements": (NS, []), "build": (NS, []), "breadboard": (NS, []),
                                       "firmware": (NS, []), "simulate": (NS, []), "deploy": (NS, [])})  # P993: no board is picked, so no parts list
        self.assertEqual(said["data"]["stands_at"], "parts")
        # P976: the refused pick is no offer; the says line counts it for each need. P991: the pick is named, and the
        # review: a refused pick is named, with who holds it. P1135: the mark and the short line come from the parts
        # reader's data, so each need's pick and lines are its own.
        self.assertEqual(says(said, "parts"), ["1 of 2 needs picked"])
        self.assertEqual(needs_of(said), {"soil": (["A soil probe"], ["Not shown for soil, refused: %s.%s" % (HELD, LIST)]),
                                          "wet": ([], ["Not shown for wet, refused: %s.%s" % (HELD, LIST)])})
        effects = {offer["key"]: offer["effect"] for offer in said["data"]["phases"][2]["offers"]}
        self.assertEqual(effects["pick:wet:x-many"], "Saves “A soil probe” as the pick for the wet need in this project. Uses 1 of your “A soil "
                                                     "probe” for the wet. Adds this project to your list of projects. May note the choice in your history.")
        self.assertEqual(effects["pick:wet:x-unknown"], "Saves “A soil probe” as the pick for the wet need in this project. Uses 1 of your “A "
                                                        "soil probe” for the wet, if you have one: spark does not know how many you have. Adds "
                                                        "this project to your list of projects. May note the choice in your history.")
        self.assertEqual(said["data"]["phases"][1]["offers"][0]["effect"], "To drop this need, tell Claude: “drop the soil need”.")
        labels = {offer["key"]: offer["label"] for offer in said["data"]["phases"][2]["offers"]}
        self.assertEqual(labels["pick:wet:x-many"], "Pick “A soil probe” for wet")

    def test_every_need_picked_makes_the_parts_ok(self):
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [
            {"id": "soil", "does": "sense", "what": "soil-moisture", "pick": [{"part": "x-many"}]}])
        said, _ = show(project)
        self.assertEqual(statuses(said)["parts"], "ok")
        self.assertEqual(said["data"]["stands_at"], "requirements")

    def test_needs_with_no_pick_leave_the_parts_not_started(self):
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [{"id": "soil", "does": "sense", "what": "soil-moisture"}])
        self.assertEqual(statuses(show(project)[0])["parts"], NS)

    def test_a_need_with_no_what_gives_the_parts_problems_and_exit_1(self):
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [{"id": "soil", "does": "sense"}])
        said, code = show(project)
        self.assertEqual((code, said["status"], statuses(said)["parts"]), (1, "problems", "problems"))
        self.assertIn("soil: a need with no `what` cannot be matched", says(said, "parts")[0])
        self.assertEqual([(item["subject"], item["code"]) for item in said["problems"]], [("parts", "phase_problems")])

    def test_problems_beside_a_phase_that_could_not_run_give_problems_and_exit_1(self):
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [{"id": "soil", "does": "sense"}])
        (project / ".spark" / "build.json").write_text("{not json")
        said, code = show(project)
        self.assertEqual((code, said["status"], statuses(said)["build"]), (1, "problems", "could-not-run"))
        self.assertEqual([item["subject"] for item in said["unchecked"]], ["build"])

    def an_unreadable_record_is_one_sentence(self, text):
        """Show a built project whose build record holds `text`; assert the build phase is could-not-run with the one sentence."""
        project = a_built_project()
        (project / BUILD_RECORD_FILE).write_text(text)
        said, code = show(project)
        self.assertEqual((code, said["status"]), (2, "could-not-run"), text)
        self.assertEqual(len(said["data"]["phases"]), 9, text)
        self.assertEqual(statuses(said)["build"], "could-not-run", text)
        self.assertEqual(len(says(said, "build")), 1, text)
        self.assertEqual(says(said, "build"), [".spark/build.json is no build record: build again with --keep"], text)
        self.assertEqual({item["code"] for item in said["unchecked"]}, {"phase_could_not_run"}, text)
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            flow.main(["show", "--project", str(project)])
        self.assertNotIn("Traceback", out.getvalue() + err.getvalue(), text)

    def test_a_record_whose_stages_is_no_list_is_could_not_run_in_one_sentence(self):
        self.an_unreadable_record_is_one_sentence('{"status": "ok", "stages": 5}')

    def test_a_stages_entry_that_is_no_object_is_the_same_sentence(self):
        for text in ('{"stages": [5]}', '{"stages": "ab"}', '{"stages": {"a": 1}}'):
            with self.subTest(text=text):
                self.an_unreadable_record_is_one_sentence(text)

    def test_a_missing_facts_that_is_no_list_is_the_same_sentence(self):
        self.an_unreadable_record_is_one_sentence('{"status": "ok", "missing_facts": 5}')

    def test_a_requirements_that_is_no_string_is_the_same_sentence(self):
        self.an_unreadable_record_is_one_sentence('{"status": "ok", "requirements": 5}')

    def test_a_record_that_is_no_object_is_the_same_sentence(self):
        # A pin: the shape was refused before P886; it is here for the same sentence at the flow's level.
        for text in ("[]", '"text"', "5"):
            with self.subTest(text=text):
                self.an_unreadable_record_is_one_sentence(text)

    def test_a_project_built_by_hand_with_no_needs_stands_at_the_firmware(self):
        said, code = show(a_built_project())
        self.assertEqual(code, 0)
        self.assertEqual(table(said), BUILT_TABLE)
        self.assertEqual(said["data"]["stands_at"], "firmware")
        self.assertEqual(says(said, "needs"), ["a hand-written project: requirements.json and no needs"])
        self.assertIn(zone_time.stamp(FakeClock().now()), " ".join(says(said, "build")))

    def test_a_project_whose_last_need_was_dropped_says_so_and_is_no_hand_written_project(self):
        # P984: needs.json holds no need and requirements.json was written from picks: nothing was written by hand.
        project = with_needs(a_built_project(), [])
        said, code = show(project)
        self.assertEqual(code, 0)
        self.assertEqual(says(said, "needs"), ["no need is left: the last one was dropped"])
        # P1044: the fixture keeps a sheet, so the parts phase's first line is the wired line
        self.assertEqual(says(said, "parts"), [wired_line(project), "no need or pick is behind the parts list"])
        self.assertEqual(table(said), BUILT_TABLE)

    def test_a_build_that_could_not_run_says_so_and_exits_2(self):
        said, code = show(a_built_project("could-not-run"))
        self.assertEqual((code, said["status"]), (2, "could-not-run"))
        self.assertEqual(table(said), dict(BUILT_TABLE, build=("could-not-run", ["build"])))
        self.assertEqual(said["data"]["stands_at"], "build")
        self.assertEqual([(item["subject"], item["code"]) for item in said["unchecked"]], [("build", "phase_could_not_run")])
        self.assertIn("build: could-not-run", says(said, "build"))

    def test_a_build_that_did_not_write_dist_says_so_in_the_build_phase(self):
        # P1088: the record's dist_written false (P816) over a dist/ that is there names it as an earlier build's
        project = a_built_project("could-not-run")
        BuildRecordStore(project, clock=FakeClock()).write({"status": "could-not-run", "stages": [{"name": "board", "status": "ok"}, {"name": "build", "status": "could-not-run"}],
                                                           "missing_facts": [], "requirements": "requirements.json",
                                                           "requirements_sha256": sha256_of(project / "requirements.json"), "dist_written": False})
        self.assertTrue((project / "dist").is_dir())
        said, _ = show(project)
        self.assertIn(EARLIER_DIST % BuildRecordStore(project).read()["at"], says(said, "build"))
        said, _ = show(a_built_project())
        self.assertEqual([line for line in says(said, "build") if "did not write dist/" in line], [])

    def test_a_reference_build_says_so_in_the_build_phase(self):
        # P1095: a record with requirements null is the reference design's build, not one of requirements.json
        project = a_built_project()
        BuildRecordStore(project, clock=FakeClock()).write({"status": "ok", "stages": [{"name": "board", "status": "ok"}, {"name": "build", "status": "ok"}],
                                                           "missing_facts": [], "requirements": None, "requirements_sha256": None})
        said, _ = show(project)
        self.assertEqual(statuses(said)["build"], STALE)
        self.assertEqual(says(said, "build")[0], "the last build was spark's reference design, not requirements.json")

    def test_a_record_without_the_requirements_key_is_read_as_built_from_requirements_json(self):
        # P1095: only a record that holds requirements null is the reference design's; one that lacks the key keeps the old reading
        project = a_built_project()
        BuildRecordStore(project, clock=FakeClock()).write({"status": "ok", "stages": [{"name": "board", "status": "ok"}, {"name": "build", "status": "ok"}],
                                                           "missing_facts": []})
        said, _ = show(project)
        self.assertEqual(says(said, "build")[0], "requirements.json changed after the build")

    def test_requirements_changed_after_the_build_make_the_build_and_the_sheet_stale(self):
        project = a_built_project()
        (project / "requirements.json").write_text(json.dumps({"board": "xiao-esp32-c6-fresh", "parts": ["tactile-button"]}))
        said, code = show(project)
        self.assertEqual(code, 0)
        self.assertEqual(table(said), dict(BUILT_TABLE, build=("stale", ["build"]), breadboard=("stale", [])))
        self.assertEqual(said["data"]["stands_at"], "build")

    def test_a_sheet_built_from_other_requirements_is_stale_while_the_build_record_is_current(self):
        said, _ = show(a_built_project_with_a_sheet_from({"board": "x", "parts": []}))
        self.assertEqual((statuses(said)["build"], statuses(said)["breadboard"]), ("ok", "stale"))

    def test_a_stale_sheet_says_its_sentence_as_the_literal(self):
        sentence = "breadboard.md is from other requirements than requirements.json"
        changed = a_built_project()
        (changed / "requirements.json").write_text(json.dumps({"board": "xiao-esp32-c6-fresh", "parts": ["tactile-button"]}))
        for project in (changed, a_built_project_with_a_sheet_from({"board": "x", "parts": []})):  # the stale build's way, and the stale sheet's
            with self.subTest(project=project):
                self.assertEqual(says(show(project)[0], "breadboard"), [sentence])

    def test_the_same_requirements_written_again_in_other_bytes_make_the_build_and_its_sheet_stale(self):
        project = a_built_project()
        written = json.loads((project / "requirements.json").read_text())
        (project / "requirements.json").write_text(json.dumps(written, indent=4))
        said, _ = show(project)
        self.assertEqual({phase: statuses(said)[phase] for phase in ("requirements", "build", "breadboard")},
                         {"requirements": None, "build": "stale", "breadboard": "stale"})

    def test_a_board_only_build_gets_no_tick_and_the_project_stands_at_the_firmware(self):
        project = a_board_only_project()
        said, code = show(project)
        self.assertEqual(code, 0)
        self.assertEqual((table(said)["build"], table(said)["breadboard"]), ((None, []), (None, [])))
        self.assertEqual((marks(said)["build"], marks(said)["breadboard"]), ("·", "·"))
        self.assertEqual(says(said, "build"), ["board only: nothing to wire, no board was built"])
        self.assertEqual(says(said, "breadboard"), ["board only: nothing to wire"])
        self.assertEqual(said["data"]["stands_at"], "firmware")
        self.assertIn("  · build: board only: nothing to wire, no board was built (claude)", lines_of(project))

    def test_a_board_only_build_whose_requirements_changed_is_stale_and_its_sheet_not_started(self):
        project = a_board_only_project()
        (project / "requirements.json").write_text(json.dumps({"board": "xiao-esp32-c6-fresh", "parts": ["tactile-button"]}))
        said, _ = show(project)
        self.assertEqual((statuses(said)["build"], statuses(said)["breadboard"]), ("stale", NS))
        self.assertEqual(said["data"]["stands_at"], "build")

    def test_a_board_only_build_whose_simulation_could_not_run_stays_could_not_run(self):
        said, code = show(a_board_only_project("could-not-run"))
        self.assertEqual((code, statuses(said)["build"], said["data"]["stands_at"]), (2, "could-not-run", "build"))
        self.assertIn("simulation: could-not-run", says(said, "build"))
        self.assertEqual(offers(said, "build"), ["build"])
        self.assertEqual((statuses(said)["breadboard"], says(said, "breadboard")), (None, ["board only: nothing to wire"]))

    def test_a_build_whose_simulation_alone_was_skipped_gets_no_tick_and_says_why(self):
        project = a_built_project(stages={"board": "ok", "build": "ok", "simulation": "skipped"})
        said, code = show(project)
        self.assertEqual((code, statuses(said)["build"], marks(said)["build"]), (0, None, "·"))
        self.assertEqual(says(said, "build")[1:], ["simulation: skipped", "every part is skipped from the simulation, so spark did not judge the diagram",
                                                   "Design checks: not run yet. Ask Claude to run them, for free."])
        self.assertEqual(said["data"]["stands_at"], "firmware")
        self.assertFalse([line for line in lines_of(project) if "✓ build" in line])

    def test_a_simulation_skipped_for_a_pin_the_wokwi_part_lacks_says_its_codes_meaning(self):
        # P999: the build phase says why, in the code's own words, and has no status, as any skipped simulation alone
        said, code = show(a_project_built_with_no_simulation_now("pin_not_in_wokwi_part"))
        self.assertEqual((code, statuses(said)["build"]), (0, None))
        self.assertEqual(says(said, "build")[-2], "not simulated: the design wires a board pin that the board's Wokwi part has "
                                                  "no pin for, so no diagram is written; the board built")

    def test_every_part_skipped_and_a_code_the_build_does_not_know_keep_the_every_part_line(self):
        for skipped in ("every_part_skipped", "no_such_code"):
            with self.subTest(code=skipped):
                said, _ = show(a_project_built_with_no_simulation_now(skipped))
                self.assertEqual(says(said, "build")[-2], "every part is skipped from the simulation, so spark did not judge the diagram")

    def test_any_other_skipped_stage_makes_the_build_partly_done(self):
        for stages in ({"board": "ok", "footprint": "skipped", "build": "ok"},
                       {"board": "ok", "footprint": "skipped", "build": "ok", "simulation": "skipped"}):
            with self.subTest(stages=stages):
                project = a_built_project(stages=stages)
                said, code = show(project)
                self.assertEqual((code, statuses(said)["build"], marks(said)["build"]), (0, "partial", "◐"))
                self.assertIn("footprint: skipped", says(said, "build"))
                self.assertEqual(said["data"]["stands_at"], "build")
                self.assertTrue([line for line in lines_of(project) if line.startswith("  ◐ build: partly done, ")])

    def test_a_current_sheet_gets_no_tick_because_spark_does_not_judge_the_wiring(self):
        said, _ = show(a_built_project())
        self.assertEqual((statuses(said)["breadboard"], marks(said)["breadboard"]), (None, "·"))
        self.assertEqual(says(said, "breadboard"), ["breadboard.md, spark does not judge the wiring"])

    def test_a_missing_sheet_beside_a_build_record_that_cannot_be_read_is_not_started(self):
        project = a_built_project()
        (project / "breadboard.md").unlink()
        (project / BUILD_RECORD_FILE).write_text("{not json")
        self.assertEqual(statuses(show(project)[0])["breadboard"], NS)

    def test_requirements_with_no_needs_get_no_tick_because_nothing_was_compared(self):
        said, _ = show(a_built_project())
        self.assertEqual((statuses(said)["requirements"], marks(said)["requirements"]), (None, "·"))
        self.assertEqual(says(said, "requirements"), ["requirements.json, with no needs to compare it with, so spark did not judge it"])

    def test_requirements_that_are_what_the_picks_give_are_ok(self):
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [
            {"id": "board", "does": "compute", "what": "microcontroller", "pick": [{"board": "xiao-esp32-c6"}]}])
        (project / "requirements.json").write_text(json.dumps({"board": "xiao-esp32-c6", "parts": [], "board_only": True}))
        said, _ = show(project)
        self.assertEqual(table(said)["requirements"], ("ok", ["requirements"]))
        self.assertEqual(said["data"]["stands_at"], "build")

    def test_requirements_that_differ_from_the_picks_are_stale(self):
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [
            {"id": "board", "does": "compute", "what": "microcontroller", "pick": [{"board": "xiao-esp32-c6"}]}])
        (project / "requirements.json").write_text(json.dumps({"board": "firebeetle2-esp32s3", "parts": []}))
        said, _ = show(project)
        self.assertEqual(table(said)["requirements"], ("stale", ["requirements"]))

    def test_requirements_with_no_board_picked_have_problems(self):
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [
            {"id": "soil", "does": "sense", "what": "soil-moisture", "pick": [{"part": "x-many"}]}])
        (project / "requirements.json").write_text(json.dumps({"board": "xiao-esp32-c6", "parts": []}))
        said, _ = show(project)
        self.assertEqual(statuses(said)["requirements"], "problems")
        self.assertIn("board: pick one board", says(said, "requirements")[0])

    def test_a_broken_needs_file_makes_each_phase_that_reads_it_could_not_run_and_the_rest_answer(self):
        project = Path(tempfile.mkdtemp()) / "plant-alarm"
        (project / ".spark").mkdir(parents=True)
        (project / ".spark" / "needs.json").write_text("{not json")
        said, code = show(project)
        self.assertEqual(code, 2)
        self.assertEqual({phase: statuses(said)[phase] for phase in ("needs", "parts", "requirements", "build", "deploy")},
                         {"needs": "could-not-run", "parts": "could-not-run", "requirements": "could-not-run", "build": NS,
                          "deploy": NS})
        self.assertIn("is not JSON", says(said, "needs")[0])
        self.assertEqual(sorted(item["subject"] for item in said["unchecked"]), ["needs", "parts", "requirements"])

    def test_a_requirements_file_that_is_no_json_is_could_not_run(self):
        project = Path(tempfile.mkdtemp()) / "plant-alarm"
        project.mkdir()
        (project / "requirements.json").write_text("{not json")
        said, _ = show(project)
        self.assertEqual(statuses(said)["requirements"], "could-not-run")
        self.assertIn("is not JSON", says(said, "requirements")[0])

    def test_the_firmware_s_time_is_said_in_the_machine_s_zone(self):
        project = a_built_project()
        (project / "firmware").mkdir()
        (project / "firmware" / "main.py").write_text("print(1)\n")
        os.utime(project / "firmware" / "main.py", (1_700_000_000, 1_700_000_000))
        said, _ = show(project)
        self.assertIsNone(statuses(said)["firmware"])
        self.assertEqual(says(said, "firmware"), ["firmware/main.py written %s" % zone_time.stamp(datetime.datetime.fromtimestamp(1_700_000_000))])
        self.assertEqual(said["data"]["stands_at"], "simulate")

    def test_a_simulation_fact_says_a_passed_run_tested_the_image_or_why_not(self):
        project = a_built_project()
        (project / "sim").mkdir()
        (project / "sim" / "wokwi.toml").write_text('[wokwi]\nversion = 1\nfirmware = "image.bin"\n')
        (project / "sim" / "image.bin").write_bytes(b"an image")
        said, _ = show(project)
        # P979: the untested sentence is the flow's own, keyed on the fact, and the scenario hint has no placeholder
        self.assertEqual(says(said, "simulate"), [
            "No run tested this image yet. To skip the simulation, ask Claude to deploy firmware/ untested.",
            FREE_PATH_SAYS])
        self.assertIsNone(statuses(said)["simulate"])

    def test_a_run_that_failed_on_the_image_keeps_the_library_s_sentence(self):
        # P979: only an image no run named gets the flow's own untested sentence
        project = a_built_project()
        (project / "sim" / "runs").mkdir(parents=True)
        (project / "sim" / "wokwi.toml").write_text('[wokwi]\nversion = 1\nfirmware = "image.bin"\n')
        (project / "sim" / "image.bin").write_bytes(b"an image")
        (project / "sim" / "runs" / "a.log").write_text(
            "# a.log\nverdict: failed (wokwi-cli exit 1)\nimage sha256: %s\nbody\n" % hashlib.sha256(b"an image").hexdigest())
        said, _ = show(project)
        self.assertIn("did not pass on this image", says(said, "simulate")[0])

    def test_an_image_that_is_not_there_says_two_sentences_and_the_page_holds_no_placeholder(self):
        # P979: str(missing) was the library's sentence, with <store>, <project> and a script path
        from spark.flow.page_file import FlowPageStore, write_page
        project = a_built_project()
        (project / "sim").mkdir()
        (project / "sim" / "wokwi.toml").write_text('[wokwi]\nversion = 1\nfirmware = "image.bin"\n')
        said, _ = show(project)
        self.assertEqual(statuses(said)["simulate"], NS)
        self.assertEqual(says(said, "simulate"), [
            "No firmware image yet. The scenario run makes one. To skip the simulation, ask Claude to deploy firmware/ untested.",
            FREE_PATH_SAYS])
        with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}):
            write_page(project, store=FlowPageStore())
        text = (project / "page.html").read_text(encoding="utf-8")
        for placeholder in ("${", "&lt;store&gt;", "&lt;project&gt;", "&lt;name&gt;", "SPARK_HOME"):
            self.assertNotIn(placeholder, text)

    def test_a_firmware_line_spark_cannot_read_gives_the_simulate_phase_problems(self):
        project = a_built_project()
        (project / "sim").mkdir()
        (project / "sim" / "wokwi.toml").write_text("[wokwi]\nversion = 1\nfirmware = 42\n")
        said, _ = show(project)
        self.assertEqual(statuses(said)["simulate"], "problems")

    def test_a_run_log_spark_cannot_read_gives_the_simulate_phase_could_not_run_with_its_sentence(self):
        # P853: the reader raised a SparkError with no fix, a TypeError that crashed the whole flow
        project = a_built_project()
        (project / "sim" / "runs").mkdir(parents=True)
        (project / "sim" / "wokwi.toml").write_text('[wokwi]\nversion = 1\nfirmware = "image.bin"\n')
        (project / "sim" / "image.bin").write_bytes(b"an image")
        log = project / "sim" / "runs" / "a.log"
        log.write_text("")
        log.chmod(0)
        self.addCleanup(log.chmod, 0o600)
        phase = SimulateReader().answer(project)
        self.assertEqual((phase.status, phase.says), ("could-not-run", ["cannot read %s: [Errno 13] Permission denied: '%s'" % (log, log)]))


@unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root opens any folder")
class TheUnreadableFolderTest(FlowTest):
    """P1802: a `.spark` that the system will not open is the refusal `permission_denied` from the CLI and from the catalogue runner, with no
    traceback in the envelope (the python 3.10 `Path.is_file()` raises EACCES; a newer one that hides it would need this test looked at again)."""

    def setUp(self):
        super().setUp()
        self.project = Path(tempfile.mkdtemp()) / "plant-alarm"
        (self.project / ".spark").mkdir(parents=True)
        (self.project / ".spark").chmod(0)
        self.addCleanup((self.project / ".spark").chmod, 0o755)

    def test_the_cli_and_the_runner_answer_permission_denied_naming_the_folder(self):
        from spark import operation_catalogue
        from platform_base.core.catalogue_runner import CatalogueRunner, RunPolicy
        from platform_base.core.events import Reporter
        said, code = show(self.project)
        runner = CatalogueRunner(operation_catalogue.CATALOGUE, operation_catalogue.outside_builder_for, Reporter(), RunPolicy(), "spark-test")
        for envelope in (said, runner.run("show-flow", {"project": str(self.project)}).envelope):
            findings = envelope["unchecked"]
            self.assertEqual([(f["code"], f["sentence"]) for f in findings], [("permission_denied", "the app has no permission to open .spark")])
            self.assertNotIn("Traceback", json.dumps(envelope))
        self.assertEqual(code, 2)


class TheCommandTest(FlowTest):
    def test_help_exits_0(self):
        with contextlib.redirect_stdout(io.StringIO()) as out, self.assertRaises(SystemExit) as stopped:
            flow.main(["--help"])
        self.assertEqual(stopped.exception.code, 0)
        self.assertIn("Exit codes:", out.getvalue())

    def test_each_verb_s_help_says_its_own_operation_s_sentence(self):
        # P937 (the PO, 2026-11-20): one sentence per Operation, the summary of the verb's
        from spark.flow.write_flow_page import WriteFlowPage
        for argv, own, other in ((["--help"], ShowFlow, WriteFlowPage), (["show", "--help"], ShowFlow, WriteFlowPage),
                                 (["page", "--help"], WriteFlowPage, ShowFlow)):
            with contextlib.redirect_stdout(io.StringIO()) as out, self.assertRaises(SystemExit):
                flow.main(argv)
            self.assertTrue(" ".join(out.getvalue().split()).startswith(own.summary), argv)
            self.assertNotIn(other.summary, out.getvalue(), argv)

    def test_each_verb_s_help_holds_its_own_operation_s_details_and_the_cli_s_own_text(self):
        # P1135 (Q10): help written once: what a verb does is its Operation's `details`; EPILOG keeps the frontend's sentences
        from spark.flow.write_flow_page import WriteFlowPage
        for argv, own, other in ((["show", "--help"], ShowFlow, WriteFlowPage), (["page", "--help"], WriteFlowPage, ShowFlow)):
            with contextlib.redirect_stdout(io.StringIO()) as out, self.assertRaises(SystemExit):
                flow.main(argv)
            said = " ".join(out.getvalue().split())  # the page wraps to the terminal
            self.assertIn(" ".join(own.details.split()), said, argv)
            self.assertNotIn(" ".join(other.details.split()), said, argv)
            for line in ("Each verb's own --help says what it does", "--artifact ID", "Exit codes:"):
                self.assertIn(line, said, argv)
        details = " ".join(ShowFlow.details.split())
        self.assertIn("have (what you have of a pick's part", details)
        self.assertIn("needs (each need of the parts phase", details)
        self.assertNotIn("--json", ShowFlow.details + WriteFlowPage.details)

    def test_a_word_that_is_no_verb_is_refused_with_2(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as stopped:
            flow.main(["nonsense"])
        self.assertEqual(stopped.exception.code, 2)

    def test_no_verb_shows(self):
        project = Path(tempfile.mkdtemp()) / "plant-alarm"
        project.mkdir()
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = flow.main(["--project", str(project)])
        self.assertEqual(code, 0)
        self.assertIn("needs: not started", out.getvalue())
        self.assertIn("NOW (idea)", out.getvalue())  # P1030: the guide's lines, in place of the stands-at line

    def test_the_lines_leave_ok_to_the_mark_and_show_five_offer_keys_and_how_many_more(self):
        ids = ["soil", "wet", "damp", "dry", "moist", "boggy"]
        project = with_needs(a_built_project(), [dict({"id": need, "does": "sense", "what": "soil-moisture"},
                                                      **({"pick": [{"part": "x-many"}]} if need == "soil" else {})) for need in ids])
        with contextlib.redirect_stdout(io.StringIO()) as out:
            flow.main(["show", "--project", str(project)])
        lines = out.getvalue().splitlines()
        self.assertIn("  ✓ needs: 6 need(s): soil, wet, damp, dry, moist, boggy (claude)", lines)
        # P1135: a pick's key stands on its need's line, so the six drops are the phase's offers that are no pick
        self.assertIn("      offers: needs-drop:soil, needs-drop:wet, needs-drop:damp, needs-drop:dry, needs-drop:moist, +1 more", lines)

    def test_the_data_keys_are_a_real_answer_s_keys(self):
        project = Path(tempfile.mkdtemp()) / "plant-alarm"
        project.mkdir()
        self.assertEqual(sorted(show(project)[0]["data"]), sorted(ShowFlow.data_keys))

    def test_the_answer_names_no_home_path(self):
        # P979: the no-sim sentence no longer holds the project's path, so an unreadable log (its sentence names the path) keeps this test on a masked one
        project = a_built_project()
        (project / "sim" / "runs").mkdir(parents=True)
        (project / "sim" / "wokwi.toml").write_text('[wokwi]\nversion = 1\nfirmware = "image.bin"\n')
        (project / "sim" / "image.bin").write_bytes(b"an image")
        log = project / "sim" / "runs" / "a.log"
        log.write_text("")
        log.chmod(0)
        self.addCleanup(log.chmod, 0o600)
        said, _ = show(project)
        self.assertNotIn(str(Path.home()), json.dumps(said))
        self.assertNotIn(str(project), json.dumps(said))
        self.assertIn("cannot read sim/runs/a.log: [Errno 13]", json.dumps(said))  # the project's path is cut off the front (P979: `<project>` no longer appears)


class TheDesignChecksLineTest(FlowTest):
    """P1255: the build phase says the Design checks' line, read from the check-design record, and show, its --json and
    the page's Board files step hold the same string. The build's mark stays the build's (O2)."""

    AT, NOT_RUN = "2026-11-27T21:10:00+01:00", "Design checks: not run yet. Ask Claude to run them, for free."

    def kept(self, project, status="problems", lines=("rules-vs-netlist found 1 problem(s)", "2 check(s) found nothing")):
        CheckRecordStore(project, "check-design").save(["requirements.json"], self.AT, {"status": status, "data": {}, "lines": list(lines)})
        return project

    def test_a_build_with_no_record_says_not_run_yet(self):
        said, _ = show(a_built_project())
        self.assertEqual(says(said, "build")[-1], self.NOT_RUN)

    def test_an_ok_build_with_a_record_of_problems_keeps_its_tick_and_says_them(self):
        said, _ = show(self.kept(a_built_project()))
        self.assertEqual((statuses(said)["build"], marks(said)["build"]), ("ok", "✓"))
        self.assertEqual(says(said, "build")[-1], "Design checks, %s, problems: rules-vs-netlist found 1 problem(s); 2 check(s) found "
                                                  "nothing. Ask Claude to go through them with you." % zone_time.day_and_time(self.AT))

    def test_show_its_json_and_the_page_hold_the_same_line(self):
        project = self.kept(a_built_project())
        said, _ = show(project)
        line = says(said, "build")[-1]
        self.assertTrue(line.startswith("Design checks, "), line)
        self.assertTrue([row for row in lines_of(project) if row.startswith("  ✓ build: ") and row.endswith(line + " (claude)")], lines_of(project))
        write_page(project)
        self.assertIn("<p>%s</p>" % html.escape(line), (project / "page.html").read_text())

    def test_the_line_is_the_build_row_s_last_clause_so_no_clause_follows_its_full_stop(self):
        """P1255 fix D (the Chrome check): show joins a clause after a full stop with a space, so a lower-case clause after
        the line read "... with you. every part is skipped ...". The line comes last of the build's notes."""
        project = a_built_project(stages={"board": "ok", "build": "ok", "simulation": "skipped"})
        row = next(row for row in lines_of(project) if " build: " in row)
        self.assertTrue(row.endswith(self.NOT_RUN + " (claude)"), row)

    def test_a_stale_build_and_a_build_wokwi_has_no_model_of_say_the_line_once(self):
        """P1255 fix C: every branch says the line, and once: the stale one and the no-model one too."""
        stale = a_built_project()
        (stale / "requirements.json").write_text(json.dumps({"board": "xiao-esp32-c6", "parts": []}))
        for name, project, status in (("stale", stale, "stale"), ("no model", a_project_built_with_no_simulation_now(), None)):
            with self.subTest(build=name):
                said, _ = show(project)
                self.assertEqual(statuses(said)["build"], status)
                self.assertEqual(says(said, "build").count(self.NOT_RUN), 1, says(said, "build"))

    def test_a_board_only_build_says_the_line_only_with_a_record(self):
        self.assertEqual(says(show(a_board_only_project())[0], "build"), ["board only: nothing to wire, no board was built"])
        said, _ = show(self.kept(a_board_only_project(), "ok", ["2 check(s) found nothing"]))
        self.assertEqual(says(said, "build"), ["board only: nothing to wire, no board was built",
                                               "Design checks, %s: 2 check(s) found nothing." % zone_time.day_and_time(self.AT)])

    def test_a_project_not_built_says_the_line_only_with_a_record(self):
        project = a_built_project()
        (project / BUILD_RECORD_FILE).unlink()
        self.assertNotIn(self.NOT_RUN, says(show(project)[0], "build"))
        self.assertTrue(says(show(self.kept(project))[0], "build")[-1].startswith("Design checks, "))

    def test_the_page_holds_the_line_after_check_all(self):
        project = a_built_project()
        write_page(project)
        self.assertIn(html.escape(self.NOT_RUN), (project / "page.html").read_text())
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            check_all.main(["--project", str(project)], outside=FakeOutsideWorld())
        self.assertIn("<p>Design checks, ", (project / "page.html").read_text())


#: P1341: NOW's text of the design checks while no check-design record is current.
DESIGN_NOW = ("The design checks have not run yet. They compare the circuit with the facts of the board, its parts and the "
              "project's rules. Ask Claude to run the design checks.")
DESIGN_NOW_PAGE = ("The design checks have not run yet. They compare the circuit with the facts of the board, its parts and the "
                   "project's rules. In Claude Code, Claude runs the design checks.")  # P1733: the page's words, the sibling
DESIGN_NOW_PRESS = DESIGN_NOW_PAGE.replace("In Claude Code, Claude runs the design checks.", "Press Check the design below. It is free.")  # P1790: the simulate's NOW names the button


def design_checks(project):
    """The guide's `now`: (its phase, its `design_checks`) in `flow.py show --json`."""
    now = show(project)[0]["data"]["guide"]["now"]
    return now["phase"], now["design_checks"]


class TheNowSaysTheDesignChecksTest(FlowTest):
    """P1341: after an ok build, NOW stays on the firmware (or the simulate or the deploy) and, while no check-design record
    is current, the guide's `now.design_checks` says that the design checks have not run. A current record of ok keeps it null (the
    build row says the status); one of problems (P1795) or of could-not-run (P1827) says its count and where."""

    AT, kept = TheDesignChecksLineTest.AT, TheDesignChecksLineTest.kept

    def test_an_ok_build_with_no_record_names_the_design_checks_on_the_firmware_now(self):
        self.assertEqual(design_checks(a_built_project()), ("firmware", DESIGN_NOW))

    def test_after_check_all_the_key_is_null(self):
        project = a_built_project()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            check_all.main(["--project", str(project)], outside=FakeOutsideWorld())
        self.assertEqual(design_checks(project), ("firmware", None))

    def test_a_current_record_of_problems_says_its_problem_and_the_build_row_still_says_it(self):  # P1795: it gave null
        project = self.kept(a_built_project())
        self.assertEqual(design_checks(project), ("firmware", "The design checks found problems. In Claude Code, Claude fixes them and runs the checks again."))
        self.assertTrue(says(show(project)[0], "build")[-1].startswith("Design checks, "))

    def test_a_build_that_skipped_the_simulation_and_a_board_wokwi_has_no_model_of_get_the_text(self):
        for name, project in (("every part skipped", a_built_project(stages={"board": "ok", "build": "ok", "simulation": "skipped"})),
                              ("no model", a_project_built_with_no_simulation_now())):
            with self.subTest(build=name):
                self.assertEqual(design_checks(project), ("firmware", DESIGN_NOW))

    def test_a_board_only_build_gets_null(self):
        self.assertEqual(design_checks(a_board_only_project()), ("firmware", None))
        self.assertEqual(design_checks(a_firmware(a_board_only_project())), ("simulate", None))

    def test_a_simulate_now_and_a_deploy_now_get_the_text(self):
        for name, project, phase in (("simulate", a_simulate_now(a_built_project()), "simulate"),
                                     ("deploy", a_run(an_image(a_firmware(a_built_project())), "passed"), "deploy")):
            with self.subTest(now=name):
                self.assertEqual(design_checks(project), (phase, DESIGN_NOW))

    def test_a_build_now_and_a_breadboard_now_of_a_built_board_get_null(self):
        stale, no_sheet = a_built_project(), a_built_project()
        (stale / "requirements.json").write_text(json.dumps({"board": "xiao-esp32-c6", "parts": []}))
        (no_sheet / "breadboard.md").unlink()
        for project, phase in ((stale, "build"), (no_sheet, "breadboard")):
            with self.subTest(now=phase):
                self.assertEqual(design_checks(project), (phase, None))

    def test_says_stays_the_sentence_of_the_phase(self):
        project = a_built_project()
        before = show(project)[0]["data"]["guide"]["now"]["says"]
        self.assertEqual(show(self.kept(project, "ok"))[0]["data"]["guide"]["now"]["says"], before)
        self.assertNotIn("design checks", before)

    def test_on_a_firmware_now_with_no_tag_the_now_line_ends_with_the_text_and_no_line_repeats_it(self):
        project = a_built_project()
        self.assertTrue(now_line(project).startswith("  NOW (firmware): Two jobs, in any order: "), now_line(project))
        self.assertTrue(now_line(project).endswith(" the free checks can import them. " + DESIGN_NOW), now_line(project))
        self.assertEqual([line for line in lines_of(project) if DESIGN_NOW in line], [now_line(project)])

    def test_on_a_tagged_now_the_tag_stays_last_and_the_text_is_its_own_line_under_now(self):
        project = a_run(an_image(a_firmware(a_built_project())), "passed")
        lines = lines_of(project)
        self.assertTrue(now_line(project).endswith(" [next: look, needs you]"), now_line(project))
        self.assertNotIn(DESIGN_NOW, now_line(project))
        own = lines.index("  " + DESIGN_NOW)
        self.assertLess(lines.index(now_line(project)), own)
        self.assertEqual([line for line in lines[:own] if line.startswith(("  DONE", "  LATER", "  TESTED"))], [], lines)

    def test_the_page_draws_the_text_last_in_the_now_box_after_the_ask_block(self):
        project = a_built_project()
        write_page(project)
        text = (project / "page.html").read_text()
        self.assertIn('</code></div>\n<p class="design-checks">%s</p>\n</div>' % html.escape(DESIGN_NOW), text)
        self.assertEqual(text.count(html.escape(DESIGN_NOW)), 1)
        self.assertIn("Two jobs, in any order: wire the breadboard (9 steps, power off), and get the firmware from Claude.", text)

    def test_a_current_record_draws_no_line_on_the_page(self):
        project = self.kept(a_built_project(), "ok", ["2 check(s) found nothing"])
        write_page(project)
        self.assertNotIn('class="design-checks"', (project / "page.html").read_text())


class TheBuildRecordStoreTest(unittest.TestCase):
    def test_a_write_holds_the_schema_the_record_and_the_time_in_the_machine_s_zone(self):
        writer, project = FakeTextFileWriter(), Path(tempfile.mkdtemp())
        path = BuildRecordStore(project, writer, FakeClock()).write({"status": "ok"})
        self.assertEqual(path, project / BUILD_RECORD_FILE)
        self.assertEqual(json.loads(writer.written[path]), {"schema": 1, "status": "ok", "at": zone_time.stamp(FakeClock().now())})

    def test_a_project_with_no_record_reads_none_and_a_broken_one_is_refused(self):
        project = Path(tempfile.mkdtemp())
        self.assertIsNone(BuildRecordStore(project).read())
        (project / ".spark").mkdir()
        for text in ("{not json", "[]", '{"stages": 5}', '{"stages": [5]}', '{"stages": 0}',
                     '{"missing_facts": 5}', '{"requirements": 5}',
                     '{"requirements": ["r.json"]}', '{"missing_facts": {"a": 1}}', "[" * 200000):
            (project / BUILD_RECORD_FILE).write_text(text)
            with self.assertRaises(store.StoreError) as refused:
                BuildRecordStore(project).read()
            self.assertEqual(refused.exception.code, "record_file_broken")

    def test_a_record_with_a_shape_the_readers_can_use_is_read(self):
        # Pins: the shapes that were readable before P886 stay readable.
        project = Path(tempfile.mkdtemp())
        (project / ".spark").mkdir()
        for text in ('{"status": "ok"}', '{"stages": null}', '{"stages": [{}]}', '{"stages": []}',
                     '{"missing_facts": ["x"], "requirements": "r.json"}'):
            (project / BUILD_RECORD_FILE).write_text(text)
            self.assertEqual(BuildRecordStore(project).read(), json.loads(text), text)

    def test_an_unreadable_record_holds_no_sha256(self):
        project = Path(tempfile.mkdtemp())
        (project / ".spark").mkdir()
        record = {"stages": 5, "written_sha256": {"board.tsx": "ab" * 32}}
        (project / BUILD_RECORD_FILE).write_text(json.dumps(record))
        self.assertEqual(BuildRecordStore(project).written_sha256(), {})
        (project / BUILD_RECORD_FILE).write_text(json.dumps(dict(record, stages=[])))
        self.assertEqual(BuildRecordStore(project).written_sha256(), {"board.tsx": "ab" * 32})
    def test_a_record_nested_too_deep_holds_no_sha256(self):
        project = Path(tempfile.mkdtemp())
        (project / ".spark").mkdir()
        (project / BUILD_RECORD_FILE).write_text("[" * 200000)
        self.assertEqual(BuildRecordStore(project).written_sha256(), {})

def a_project_built_with_no_simulation(code="board_not_in_wokwi", status="could-not-run"):
    """A built project whose board and build ended ok and whose simulation stage ended in `status` with `code`, as the
    p934 walk's FireBeetle 2 ESP32-C6 build records it (P977)."""
    project = a_built_project(status)
    record = BuildRecordStore(project).read()
    record["stages"] = [{"name": "board", "status": "ok"}, {"name": "build", "status": "ok"},
                        {"name": "simulation", "status": status, "code": code}]
    BuildRecordStore(project, clock=FakeClock()).write({key: value for key, value in record.items() if key not in ("schema", "at")})
    return project


def a_project_built_with_no_simulation_now(code="board_not_in_wokwi"):
    """The same build as a_project_built_with_no_simulation's, recorded as the build ends it since P1207 (D11): the
    simulation stage skipped with `code`, and the record ok."""
    project = a_built_project()
    record = BuildRecordStore(project).read()
    record["stages"] = [{"name": "board", "status": "ok"}, {"name": "build", "status": "ok"},
                        {"name": "simulation", "status": "skipped", "code": code}]
    BuildRecordStore(project, clock=FakeClock()).write({key: value for key, value in record.items() if key not in ("schema", "at")})
    return project


def a_firmware(project):
    (project / "firmware").mkdir()
    (project / "firmware" / "main.py").write_text("print(1)\n")
    return project


# P980: a project with no needs behind its requirements.json lists no needs or parts as done: the five tests below that
# build a hand-written project say `requirements (no needs or picks behind it)` in `done`, on purpose.
# P977 review: the sentences the review asked for, and `now.by` a list (two jobs name the person and Claude)
NO_MODEL = "No simulation: Wokwi has no model of this board. You test it on the real board."
#: P1209: the guide's `check` of a project with no check record, and the line of firmware with no record.
NO_CHECK = {"name": "check-firmware", "state": "none-recorded", "why": None, "at": None, "current": None, "status": None,
            "data": None, "lines": None, "inputs": None}
NOT_RUN_YET = "Free checks: not run yet. Ask Claude to run them, for free."


def a_run(project, verdict, image=b"an image"):
    """A run log in sim/runs/ that names `verdict` and the sha256 of `image`, as run_scenario.py writes its header."""
    (project / "sim" / "runs").mkdir(parents=True, exist_ok=True)
    (project / "sim" / "runs" / "one.log").write_text("verdict: %s\nimage sha256: %s\n\nwhat the board printed\n"
                                                       % (verdict, hashlib.sha256(image).hexdigest()))
    return project


def an_image(project, image=b"an image"):
    """sim/wokwi.toml naming sim/image.bin, which holds `image`, an hour after firmware/ was written."""
    (project / "sim").mkdir(exist_ok=True)
    (project / "sim" / "wokwi.toml").write_text('[wokwi]\nversion = 1\nfirmware = "image.bin"\n')
    (project / "sim" / "image.bin").write_bytes(image)
    for path in (project / "firmware").rglob("*"):
        os.utime(path, (1_700_000_000, 1_700_000_000))
    os.utime(project / "sim" / "image.bin", (1_700_003_600, 1_700_003_600))
    return project


STATION_NAMES = {"idea": "Idea", "needs": "Needs", "parts": "Parts", "requirements": "Parts list", "build": "Board files",
                 "breadboard": "Wiring", "firmware": "Firmware", "simulate": "Simulation", "deploy": "On the board"}
NOT_CHECKED = ("·", "not checked by spark")
NOT_STARTED = ("○", "not started")


def stations(*rows):
    """The guide's `stations` (P1119) from (phase, place, note) rows."""
    return [{"phase": phase, "place": place, "note": note} for phase, place, note in rows]


WIRING_STEP_WHY = "draw the board with its parts and wires: show-layout reads the layout record"
BUILD_FIRST = "Build the board first: show-layout draws a fresh build."
BUILD_FIRST_ON_PAGE = "Build the board first."  # P1758: the page's caption names no script
NO_NEEDS_PARTS = "No need is written yet, so there is no part to pick."  # P1854: why the Parts station has no press


def wiring_step():
    """The step dict the Wiring station holds after a fresh, good build (P1770), as `flow.py show` prints it."""
    step = {"op": "show-layout", "argv": ["--project", "<project>"], "why": WIRING_STEP_WHY, "effects": ["reads"], "needs_yes": False}
    return dict(step, env={"SPARK_HOME": "<store>"}) if os.environ.get("SPARK_HOME") else step  # the shown answer masks both paths


NEEDS_STEP_SHOWN_WHY = "Show each need with the parts that fit it and the part picked. It only reads."


def needs_step_shown():
    """The step dict the Parts station holds on every project (P1823), as `flow.py show` prints it."""
    step = {"op": "needs", "argv": ["--needs", "<project>"], "why": NEEDS_STEP_SHOWN_WHY, "effects": ["reads"], "needs_yes": False}
    return dict(step, env={"SPARK_HOME": "<store>"}) if os.environ.get("SPARK_HOME") else step


FREE_CHECKS_SHOWN_WHY = "The free checks of the firmware first: the imports, the own tests and the pin names. They cost nothing and touch no board."


def free_checks_step_shown():
    """The step dict the Firmware station holds when the project has a firmware/ folder (P1831), as `flow.py show` prints it."""
    return {"op": "check-firmware", "argv": ["--project", "<project>"], "why": FREE_CHECKS_SHOWN_WHY, "effects": ["reads", "runs", "writes"], "needs_yes": False, "needs_person": False}


def stations_said(*rows, said, note_says, step=None, firmware_step=None, has_needs=True):
    """The `stations` of the shown guide with the words of P1732: `name`, `shown_mark` and `word` (`said` maps a phase to its
    (mark, word), else not checked) and `note_says` (a phase to its note's words, else None). `step` is the Wiring station's step
    (P1770), the Needs and the Parts stations' is the needs step (P1823, P1257; the Parts station's none with no need, `has_needs`, P1854), and the Firmware station's is `firmware_step` (P1831), and every other station's step is None. A test with no step says its Wiring note in `note_says`."""
    rows = stations(*rows)
    not_done = {each["phase"]: NOT_STARTED for each in rows if each["note"] == "not-done"}  # P1965
    said = dict(said, **not_done)
    note_says = dict(note_says, **{phase: word for phase, (_mark, word) in not_done.items()})
    if not has_needs:
        note_says.setdefault("parts", NO_NEEDS_PARTS)
    return [dict(each, name=STATION_NAMES[each["phase"]], shown_mark=said.get(each["phase"], NOT_CHECKED)[0],
                 word=said.get(each["phase"], NOT_CHECKED)[1], note_says=note_says.get(each["phase"]),
                 step=step if each["phase"] == "breadboard" else (needs_step_shown() if each["phase"] in (("needs", "parts") if has_needs else ("needs",)) else firmware_step if each["phase"] == "firmware" else None),
                 said="" if each["phase"] in not_done else ": %s, %s" % (each["place"], said.get(each["phase"], NOT_CHECKED)[1]),
                 **({"note_says_on_page": BUILD_FIRST_ON_PAGE} if note_says.get(each["phase"]) == BUILD_FIRST else {})) for each in rows]  # P1758: the page's caption beside the chat's


UNBUILT = [{"key": "pcb", "name": "PCB", "said": "not built"}, {"key": "case", "name": "Case", "said": "not built"}]
ADD_PERFBOARD_ON_PAGE = "No perfboard yet."
ADD_WHY = "keep this surface in .spark/layout-edits.json"


def add_perfboard_step():
    """The step dict the Perfboard station holds after a fresh build with none held (P1791), as `flow.py show` prints it."""
    step = {"op": "add-surface", "argv": ["--project", "<project>"], "why": ADD_WHY, "effects": ["reads", "writes"], "needs_yes": False}
    return dict(step, env={"SPARK_HOME": "<store>"}) if os.environ.get("SPARK_HOME") else step


#: The Perfboard station of a project with no fresh build and none held: no step, and the page says to build first (P1791).
NO_PERFBOARD = {"key": "perfboard", "name": "Perfboard", "place": "later", "said": ": none yet", "step": None,
                "note_says": "No perfboard yet: layout.py add --project PROJECT --record ID adds one (ID: a perfboard's part record, such as "
                             "dfrobot-fit0193), then layout.py show --surface perfboard draws it.",
                "note_says_on_page": BUILD_FIRST_ON_PAGE}
#: The same after a fresh build: the step adds one, and the page says to press it (P1791).
NO_PERFBOARD_FRESH = dict(NO_PERFBOARD, step=add_perfboard_step(), command=None, note_says_on_page=ADD_PERFBOARD_ON_PAGE)  # a masked path has no line to type


class TheGuideTest(FlowTest):
    """P977: `data.guide` says what to do now, what is done, what comes later and what the person set aside."""

    def test_a_board_wokwi_has_no_model_of_passes_the_build_and_the_firmware_and_the_wiring_are_now(self):
        project = a_project_built_with_no_simulation()
        said, code = show(project)
        self.assertEqual((code, statuses(said)["build"], said["data"]["stands_at"]), (2, "could-not-run", "firmware"))  # P1030: the guide's now
        # P977 PR 2: now holds `steps`, the wiring's step count while the wiring is part of now, else None.
        self.assertEqual(said["data"]["guide"], {
            "now": {"phase": "firmware", "by": ["you", "claude"], "offer": None, "chat_offer": "write-firmware", "needs": [], "steps": 9,
                    "changes": None, "with_wiring": True, "command": None, "no_command": None, "button_says": None, "heading": "NOW (firmware), by you and claude", "heading_on_page": "NOW (firmware)", "says_on_page": "Two jobs, in any order: wire the breadboard (9 steps, power off), and get the firmware from Claude, in Claude Code. Spark cannot see your wiring. Keep main.py thin, with the code in modules it calls, so the free checks can import them.", "design_checks": DESIGN_NOW, "design_checks_on_page": DESIGN_NOW_PAGE,
                    "says": "Two jobs, in any order: wire the breadboard (9 steps, power off), and ask Claude to write the "
                            "firmware. Spark cannot see your wiring. Keep main.py thin, with the code in modules it calls, so "
                            "the free checks can import them."},
            "done": ["requirements (no needs or picks behind it)", "build (no simulation)"],
            "later": ["simulate (no Wokwi model of this board)", "deploy"], "set_aside": [], "no_simulation": NO_MODEL,
            "simulation": {"line": NO_MODEL, "grey": True, "check": NO_CHECK},  # P1209: no firmware and no check record
            "no_open_phase": None, "wired": {"sheet_at": sheet_at(project), "deploy_at": None},  # P1044: the fixture keeps a sheet
            "gate_a": None,  # P1220: no board log yet
            # P1119: the two jobs: the breadboard is now beside the firmware, so it is in no list
            "unbuilt": UNBUILT, "perfboard": NO_PERFBOARD_FRESH, "stations": stations_said(("idea", "later", "not-done"), ("needs", "later", "not-done"), ("parts", "later", "not-done"),
                                 ("requirements", "done", "no-picks"), ("build", "done", "no-model"), ("breadboard", "now", None),
                                 ("firmware", "now", None), ("simulate", "later", "no-model"), ("deploy", "later", None),
                                 has_needs=False, said={"build": ("?", "could not run"), "firmware": NOT_STARTED, "simulate": NOT_STARTED, "deploy": NOT_STARTED},
                                 note_says={"requirements": "no needs or picks behind it", "build": "no simulation",
                                            "simulate": "no Wokwi model of this board"},
                                 step=wiring_step())})

    def test_a_new_record_of_a_board_wokwi_has_no_model_of_gives_the_same_guide_and_exits_0(self):
        """P1207 (D11): the build now ends the simulation stage skipped with board_not_in_wokwi and the record ok. The guide
        is the old record's, `flow.py show` exits 0, and the build phase says why there is no simulation."""
        old, new = a_project_built_with_no_simulation(), a_project_built_with_no_simulation_now()
        (said, code), old_guide = show(new), show(old)[0]["data"]["guide"]
        guide = said["data"]["guide"]
        self.assertEqual(guide.pop("wired"), {"sheet_at": sheet_at(new), "deploy_at": None})  # each fixture keeps its own sheet
        old_guide.pop("wired")
        # P1732: a station says its status (`shown_mark`, `word`, `said`). The two records differ in the build's status, so the build station
        # differs in just these three, and every other word and key of the two guides is the same.
        words = ("shown_mark", "word", "said")
        differing = [(new_one["phase"], [new_one[key] for key in words], old_one["phase"], [old_one[key] for key in words])
                     for new_one, old_one in zip(guide["stations"], old_guide["stations"]) if any(new_one[key] != old_one[key] for key in words)]
        self.assertEqual(differing, [("build", ["·", "not checked by spark", ": done, not checked by spark"],
                                      "build", ["?", "could not run", ": done, could not run"])])
        for each in guide["stations"] + old_guide["stations"]:
            for key in words:
                each.pop(key)
        self.assertEqual(guide, old_guide)
        self.assertEqual((code, statuses(said)["build"], said["data"]["stands_at"]), (0, None, "firmware"))
        self.assertEqual(says(said, "build")[-2], "No simulation: Wokwi has no model of this board. You test it on the real board.")

    def test_a_new_board_only_record_of_a_board_wokwi_has_no_model_of_is_done_once_with_the_board_only_sentence(self):
        project = a_built_project(OK, {"board": "ok", "parts": "skipped", "schematic": "skipped", "footprint": "skipped",
                                       "build": "skipped", "simulation": "skipped"})
        (project / "breadboard.md").unlink()
        record = BuildRecordStore(project).read()
        record["stages"][-1]["code"] = "board_not_in_wokwi"
        BuildRecordStore(project, clock=FakeClock()).write({key: value for key, value in record.items() if key not in ("schema", "at")})
        said, code = show(project)
        guide = said["data"]["guide"]
        self.assertEqual((code, guide["now"]["phase"], guide["no_simulation"]), (0, "firmware", NO_MODEL))
        self.assertEqual(guide["done"], ["requirements (no needs or picks behind it)", "build (no simulation)"])
        self.assertEqual(says(said, "build"), ["board only: nothing to wire, no board was built"])

    def test_the_project_stands_where_the_guide_says_now(self):
        """P1030: one rule says where a project stands, the guide's now phase, in data.stands_at too."""
        empty = Path(tempfile.mkdtemp()) / "plant-alarm"
        empty.mkdir()
        for project in (empty, with_needs(Path(tempfile.mkdtemp()) / "soil", SOIL), a_built_project(), a_project_built_with_no_simulation(),
                        a_firmware(a_project_built_with_no_simulation())):
            with self.subTest(project=project.name):
                said = show(project)[0]
                self.assertEqual(said["data"]["stands_at"], said["data"]["guide"]["now"]["phase"])

    def test_a_sheet_whose_steps_cannot_be_counted_leaves_the_firmware_one_job_and_the_breadboard_done(self):
        project = a_project_built_with_no_simulation()
        phases, _ = read_flow(project)
        guide = guide_of(project, phases, steps=lambda _project: None)
        self.assertEqual((guide["now"]["phase"], guide["now"]["by"], guide["now"]["says"]),
                         ("firmware", ["claude"], "Ask Claude in the chat to write the firmware for this board. Keep main.py thin, "
                          "with the code in modules it calls, so the free checks can import them."))
        self.assertIn("breadboard (spark cannot see it)", guide["done"])

    def test_with_the_firmware_written_the_deploy_is_now_and_the_simulate_stays_later(self):
        project = a_firmware(a_project_built_with_no_simulation())
        said, _ = show(project)
        self.assertEqual(said["data"]["guide"], {
            "now": {"phase": "deploy", "by": ["your terminal"], "offer": None, "chat_offer": "look-at-board", "needs": [], "steps": None,
                    "changes": None, "with_wiring": True, "command": None, "no_command": NO_LINE_TO_TYPE_SAYS, "button_says": None, "heading": "NOW (deploy), by your terminal", "heading_on_page": "NOW (deploy)", "says_on_page": "When the breadboard is wired, plug the board into USB. Look at the board first, then run the deploy line in your own terminal.", "design_checks": DESIGN_NOW, "design_checks_on_page": DESIGN_NOW_PAGE,
                    "says": "When the breadboard is wired, plug the board into USB. Ask Claude to look at it first, then "
                            "run the deploy in your terminal."},
            "done": ["requirements (no needs or picks behind it)", "build (no simulation)", "breadboard (spark cannot see it)", "firmware"],
            "later": ["simulate (no Wokwi model of this board)"], "set_aside": [], "no_simulation": NO_MODEL, "no_open_phase": None,
            "simulation": {"line": NOT_RUN_YET + " " + NO_MODEL, "grey": False, "check": NO_CHECK},  # P1209: firmware, no record
            "wired": {"sheet_at": sheet_at(project), "deploy_at": None},  # P1044: the fixture keeps a sheet
            "gate_a": {"shut_by": [], "fact": "no-model", "says": "No simulator run: none covers this board."},  # P1220: the deploy is now
            # P1119: a simulate with no model is later, though it stands before the deploy now
            "unbuilt": UNBUILT, "perfboard": NO_PERFBOARD_FRESH, "stations": stations_said(("idea", "later", "not-done"), ("needs", "later", "not-done"), ("parts", "later", "not-done"),
                                 ("requirements", "done", "no-picks"), ("build", "done", "no-model"), ("breadboard", "done", "unseen"),
                                 ("firmware", "done", None), ("simulate", "later", "no-model"), ("deploy", "now", None),
                                 has_needs=False, said={"build": ("?", "could not run"), "simulate": NOT_STARTED, "deploy": NOT_STARTED},
                                 note_says={"requirements": "no needs or picks behind it", "build": "no simulation",
                                            "breadboard": "spark cannot see it", "simulate": "no Wokwi model of this board"},
                                 step=wiring_step(), firmware_step=free_checks_step_shown())})

    def test_any_other_cause_of_a_simulation_that_could_not_run_stops_at_the_build(self):
        for code in ("simulation_fact_missing", "converter_lacks_part", None):
            with self.subTest(code=code):
                guide = show(a_project_built_with_no_simulation(code))[0]["data"]["guide"]
                self.assertEqual((guide["now"]["phase"], guide["now"]["says"], guide["now"]["offer"], guide["no_simulation"]),
                                 ("build", "The build phase could not run. Ask Claude to read you why.", "build", None))
                self.assertEqual(guide["done"], ["requirements (no needs or picks behind it)"])

    def test_a_board_only_build_of_a_board_wokwi_has_no_model_of_is_passed_and_the_firmware_is_one_job(self):
        project = a_board_only_project("could-not-run")
        record = BuildRecordStore(project).read()
        record["stages"][-1]["code"] = "board_not_in_wokwi"
        BuildRecordStore(project, clock=FakeClock()).write({key: value for key, value in record.items() if key not in ("schema", "at")})
        guide = show(project)[0]["data"]["guide"]
        self.assertEqual((guide["now"]["phase"], guide["now"]["says"]),
                         ("firmware", "Ask Claude in the chat to write the firmware for this board. Keep main.py thin, with the "
                          "code in modules it calls, so the free checks can import them."))
        self.assertEqual(guide["done"], ["requirements (no needs or picks behind it)", "build (no simulation)"])

    def test_a_build_of_a_board_wokwi_has_no_model_of_is_stale_when_the_parts_list_changed(self):
        project = a_project_built_with_no_simulation()
        (project / "requirements.json").write_text(json.dumps({"board": "xiao-esp32-c6-fresh", "parts": ["led-red-5mm"]}))
        guide = show(project)[0]["data"]["guide"]
        self.assertEqual((guide["now"]["phase"], guide["now"]["says"], guide["no_simulation"]),
                         ("build", "The parts list changed since the last build. Ask Claude to build again.", None))

    def test_a_simulation_with_problems_is_not_passed(self):
        guide = show(a_project_built_with_no_simulation("diagram_unwired", "problems"))[0]["data"]["guide"]
        self.assertEqual((guide["now"]["phase"], guide["now"]["says"]),
                         ("build", "The build phase has problems. Ask Claude to go through them with you."))

    def test_a_build_of_a_design_with_a_pin_conflict_is_the_build_phase_with_problems_not_could_not_run(self):
        # P671: the real build (check_spine.py --keep) of two signals on one pin; its record is problems, and the phase reads it
        import check_spine
        project = a_built_project()
        (project / "requirements.json").write_text(json.dumps({
            "board": "xiao-esp32-c6-fresh", "parts": ["tactile-button", "led-red-5mm"],
            "signals": [{"name": "BUTTON", "pin": "D1"}, {"name": "LED", "pin": "D1"}]}))
        with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}):
            lines, code = run_main(check_spine.main, [str(project / "requirements.json"), "--keep", str(project), "--json"])
        self.assertEqual((code, json.loads(lines[0])["status"]), (1, "problems"))
        said = show(project)[0]
        self.assertEqual((statuses(said)["build"], said["data"]["guide"]["now"]["says"]),
                         ("problems", "The build phase has problems. Ask Claude to go through them with you."))
        self.assertIn("schematic: problems", says(said, "build"))

    def test_a_passed_build_with_a_simulate_that_has_problems_makes_the_simulate_now(self):
        project = a_firmware(a_project_built_with_no_simulation())
        (project / "sim").mkdir()
        (project / "sim" / "wokwi.toml").write_text('[wokwi]\nversion = 1\nfirmware = 42\n')
        guide = show(project)[0]["data"]["guide"]
        self.assertEqual((guide["now"]["phase"], guide["now"]["says"]),
                         ("simulate", "The simulate phase has problems. Ask Claude to go through them with you."))
        self.assertEqual((guide["later"], guide["no_simulation"]), (["deploy"], NO_MODEL))

    def test_an_image_no_run_tested_makes_the_simulate_now(self):
        project = a_firmware(a_built_project())
        (project / "sim" / "scenarios").mkdir(parents=True)
        (project / "sim" / "scenarios" / "a.scenario.yaml").write_text("name: a\n")  # P1034: with none, Claude writes one first
        (project / "sim" / "wokwi.toml").write_text('[wokwi]\nversion = 1\nfirmware = "image.bin"\n')
        (project / "sim" / "image.bin").write_bytes(b"an image")
        guide = show(project)[0]["data"]["guide"]
        self.assertEqual((guide["now"]["phase"], guide["now"]["by"], guide["now"]["says"]),
                         ("simulate", ["claude", "your terminal"], FREE_PATH_SAYS))
        self.assertEqual(guide["done"], ["requirements (no needs or picks behind it)", "build", "breadboard (spark cannot see it)", "firmware"])

    def test_an_old_image_on_a_board_wokwi_has_no_model_of_is_counted_as_done(self):
        guide = show(an_image(a_firmware(a_project_built_with_no_simulation())))[0]["data"]["guide"]
        self.assertEqual((guide["now"]["phase"], guide["later"], guide["no_simulation"]),
                         ("deploy", ["simulate (no Wokwi model of this board)"], NO_MODEL))
        self.assertNotIn("simulate", guide["done"])

    def test_a_run_that_failed_on_the_image_has_its_own_sentence(self):
        guide = show(a_run(an_image(a_firmware(a_built_project())), "failed"))[0]["data"]["guide"]
        self.assertEqual((guide["now"]["phase"], guide["now"]["by"], guide["now"]["says"]),
                         ("simulate", ["claude"], "A run failed on this image (one.log). Ask Claude to go through its log with you."))

    def test_a_failed_run_beside_a_later_passed_run_is_named_and_keeps_the_simulate_open(self):
        project = a_run(an_image(a_firmware(a_built_project())), "failed")
        (project / "sim" / "runs" / "two.log").write_text("verdict: passed\nimage sha256: %s\n\n" % hashlib.sha256(b"an image").hexdigest())
        guide = show(project)[0]["data"]["guide"]
        self.assertEqual((guide["now"]["phase"], guide["now"]["says"]),
                         ("simulate", "A run failed on this image (one.log). Ask Claude to go through its log with you."))

    def test_firmware_changed_after_a_passed_run_leaves_the_simulate_open(self):
        project = a_run(an_image(a_firmware(a_built_project())), "passed")
        self.assertEqual(show(project)[0]["data"]["guide"]["now"]["phase"], "deploy")  # the run tested this image
        os.utime(project / "firmware" / "main.py", (1_700_007_200, 1_700_007_200))
        guide = show(project)[0]["data"]["guide"]
        self.assertEqual((guide["now"]["phase"], guide["now"]["by"], guide["now"]["says"]),
                         ("simulate", ["claude"], "Your firmware changed after the image. Ask Claude to make the image again, then run the scenario."))
        self.assertNotIn("simulate", guide["done"])

    def shown_layout(self, project, *argv):
        """`layout.py show --project <project>`: the exit code."""
        import layout
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return layout.main(["show", "--project", str(project), "--json", *argv])

    def test_after_a_fresh_build_the_wiring_station_holds_the_step_of_show_layout_on_the_breadboard(self):
        """P1770: the step is show-layout with no --surface, and show-layout runs on that project."""
        project = a_built_project()
        said, _ = show(project)
        stations = {each["phase"]: each for each in said["data"]["guide"]["stations"]}
        step = stations["breadboard"]["step"]
        self.assertEqual((step["op"], step["argv"][0], "--surface" in step["argv"], stations["breadboard"]["note_says"]), ("show-layout", "--project", False, None))
        self.assertEqual({phase: each["step"] for phase, each in stations.items() if phase not in ("breadboard", "needs", "parts")}, {phase: None for phase in PHASES if phase not in ("breadboard", "needs", "parts")})
        self.assertEqual(self.shown_layout(project), 0)

    def test_the_parts_station_holds_the_step_of_needs_once_there_is_a_need_P1823_P1854(self):
        """P1823: a project with a need gives the Parts station the needs step, and `parts.py --needs` runs on it. P1854: with no need the Parts
        station has none and says why (P1823), and the Needs station keeps its own (P1257)."""
        import parts
        empty = Path(tempfile.mkdtemp()) / "empty"
        empty.mkdir()
        needed = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [{"id": "soil", "does": "sense", "what": "soil-moisture"}])
        for project, has_needs in ((needed, True), (empty, False)):
            said, _ = show(project)
            stations = {each["phase"]: each for each in said["data"]["guide"]["stations"]}
            step = stations["needs"]["step"]
            self.assertEqual(stations["parts"]["step"], step if has_needs else None)  # P1257: the Needs station opens the same screen
            self.assertEqual(stations["parts"]["note_says"] == NO_NEEDS_PARTS, not has_needs)
            self.assertEqual((step["op"], step["argv"], step["effects"], step["needs_yes"], step["why"]),
                             ("needs", ["--needs", "<project>"], ["reads"], False, NEEDS_STEP_SHOWN_WHY))
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(parts.main(["--needs", str(project), "--json"]), 0)

    def test_the_firmware_station_holds_the_free_check_when_the_project_has_a_firmware_folder_only_P1831(self):
        """P1831: the step is check-firmware on the project, there once firmware/ is, whatever the build; never before."""
        built = a_built_project()
        self.assertIsNone(self.firmware_station(built)["step"])
        (built / "firmware").mkdir()
        step = self.firmware_station(built)["step"]
        self.assertEqual((step["op"], step["argv"], step["effects"], step["needs_yes"], step["why"]),
                         ("check-firmware", ["--project", "<project>"], ["reads", "runs", "writes"], False, FREE_CHECKS_SHOWN_WHY))
        empty = Path(tempfile.mkdtemp()) / "empty"
        (empty / "firmware").mkdir(parents=True)
        self.assertEqual(self.firmware_station(empty)["step"]["op"], "check-firmware")

    @staticmethod
    def firmware_station(project):
        return {each["phase"]: each for each in show(project)[0]["data"]["guide"]["stations"]}["firmware"]

    def test_without_a_fresh_build_the_wiring_station_has_no_step_and_says_to_build_first(self):
        """P1770 (answer B): a stale and a missing build give no step, and show-layout refuses on each."""
        stale = a_built_project()
        (stale / "requirements.json").write_text(json.dumps({"board": "xiao-esp32-c6", "parts": []}))
        for name, project in (("stale", stale), ("none", Path(tempfile.mkdtemp()) / "plant-alarm")):
            with self.subTest(build=name):
                project.mkdir(parents=True, exist_ok=True)
                station = [each for each in show(project)[0]["data"]["guide"]["stations"] if each["phase"] == "breadboard"][0]
                self.assertEqual((station["step"], station["note_says"]), (None, BUILD_FIRST))
                self.assertNotEqual(self.shown_layout(project), 0)

    @staticmethod
    def with_layout_record(project, text):
        (project / ".spark").mkdir(exist_ok=True)
        (project / ".spark" / "layout-edits.json").write_text(text)
        return project

    PERFBOARD_RECORD = json.dumps({"schema": 1, "surfaces": {"perfboard": {"kind": "perfboard", "record": "dfrobot-fit0193", "parts": []}}})

    def perfboard_of(self, project):
        return show(project)[0]["data"]["guide"]["perfboard"]

    def test_the_perfboard_station_s_key_is_the_perfboard_kind_s_name(self):
        """guide.py may not import the perfboard area, so its words hold the kind's name as text."""
        from spark.perfboard.perfboard_kind import PerfboardSurfaceKind
        self.assertEqual(self.perfboard_of(a_built_project())["key"], PerfboardSurfaceKind.name)

    def test_a_perfboard_in_the_layout_record_and_a_fresh_build_give_the_station_the_step_on_that_surface(self):
        station = self.perfboard_of(self.with_layout_record(a_built_project(), self.PERFBOARD_RECORD))
        self.assertEqual((station["said"], station["note_says"], station["step"]["op"], station["step"]["argv"][2:]),
                         (": in the layout record", None, "show-layout", ["--surface", "perfboard"]))

    def test_a_perfboard_with_no_fresh_build_says_to_build_first_and_has_no_step(self):
        project = self.with_layout_record(a_built_project(), self.PERFBOARD_RECORD)
        (project / "requirements.json").write_text(json.dumps({"board": "xiao-esp32-c6", "parts": []}))
        station = self.perfboard_of(project)
        self.assertEqual((station["said"], station["note_says"], station["step"]), (": in the layout record", BUILD_FIRST, None))

    def test_a_record_that_holds_a_breadboard_edit_only_says_to_add_a_perfboard(self):
        record = json.dumps({"schema": 1, "surfaces": {"breadboard": {"kind": "breadboard", "parts": []}}})
        held = self.perfboard_of(self.with_layout_record(a_built_project(), record))
        self.assertEqual({key: value for key, value in held.items() if key not in ("step", "command")},
                         {key: value for key, value in NO_PERFBOARD_FRESH.items() if key not in ("step", "command")})  # its argv holds the test's own path

    def test_after_a_fresh_build_with_none_held_the_step_adds_one_and_with_no_fresh_build_there_is_no_step_P1791(self):
        station = self.perfboard_of(a_built_project())
        self.assertEqual((station["step"]["op"], station["step"]["argv"][0], station["step"]["why"], station["step"]["effects"]),
                         ("add-surface", "--project", ADD_WHY, ["reads", "writes"]))
        self.assertEqual((station["note_says_on_page"], station["note_says"].startswith("No perfboard yet: layout.py add")),
                         (ADD_PERFBOARD_ON_PAGE, True))
        stale = a_built_project()
        (stale / "requirements.json").write_text(json.dumps({"board": "xiao-esp32-c6", "parts": []}))
        station = self.perfboard_of(stale)
        self.assertEqual((station["step"], station["note_says_on_page"], station["note_says"].startswith("No perfboard yet: layout.py add")),
                         (None, BUILD_FIRST_ON_PAGE, True))

    def test_a_record_spark_cannot_read_never_says_to_add_one_and_the_click_shows_its_refusal(self):
        project = self.with_layout_record(a_built_project(), "{not json")
        station = self.perfboard_of(project)
        self.assertEqual((station["note_says"], station["step"]["argv"][2:]), (None, ["--surface", "perfboard"]))
        self.assertNotEqual(self.shown_layout(project, "--surface", "perfboard"), 0)
        (project / "requirements.json").write_text(json.dumps({"board": "xiao-esp32-c6", "parts": []}))
        station = self.perfboard_of(project)
        self.assertEqual((station["note_says"], station["step"]), (BUILD_FIRST, None))

    def test_a_done_wiring_station_with_no_fresh_build_keeps_its_own_note(self):
        """P1770 (review R2): the build-first note takes the place of no note only."""
        done = with_steps([{"phase": "breadboard", "place": "done", "note": "unseen", "note_says": "spark cannot see it"}], None)
        self.assertEqual((done[0]["step"], done[0]["note_says"]), (None, "spark cannot see it"))
        bare = with_steps([{"phase": "breadboard", "place": "later", "note": None, "note_says": None}], None)
        self.assertEqual(bare[0]["note_says"], BUILD_FIRST)

    def test_flow_show_names_the_perfboard_station_and_the_command_of_its_step(self):
        """P1770 (review R5): the terminal reaches what the page shows: a line for the Perfboard station."""
        def line(project):
            with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
                flow.main(["show", "--project", str(project)])
            return [each for each in out.getvalue().splitlines() if "PERFBOARD" in each]
        none = line(a_built_project())
        self.assertEqual(len(none), 1)
        self.assertIn("No perfboard yet", none[0])
        held = line(self.with_layout_record(a_built_project(), self.PERFBOARD_RECORD))
        self.assertEqual(len(held), 1)
        self.assertIn("show-layout", held[0])
        self.assertIn("--surface perfboard", held[0])

    def test_the_perfboard_station_s_step_gives_the_line_to_type_when_it_has_no_env(self):
        from spark.flow.flow_reading import with_perfboard_command
        scripts = self.user_home / "scripts"
        scripts.mkdir()
        (scripts / "layout.py").write_text("")
        project = self.user_home / "p"
        step = {"op": "show-layout", "argv": ["--project", str(project), "--surface", "perfboard"], "why": "w", "effects": ["reads"], "needs_yes": False}
        said = with_perfboard_command({"perfboard": {"step": step}}, project, TABLE._replace(folder=scripts))["perfboard"]["command"]
        self.assertTrue(said.endswith('/scripts/layout.py --project "$HOME"/p --surface perfboard'), said)
        self.assertEqual(with_perfboard_command({"perfboard": {"step": None}}, project), {"perfboard": {"step": None}})

    def test_the_step_of_show_layout_is_pinned_against_its_operation(self):
        from platform_base.core.cli import values_of
        from spark.records.next_steps import layout_step
        from spark.layout.show_layout import ShowLayout
        project = Path(tempfile.mkdtemp()) / "xiao"
        for surface in (None, "perfboard"):
            step = layout_step(project, surface)
            self.assertEqual((step.op, step.effects, step.needs_yes), (ShowLayout.name, tuple(ShowLayout.effects), False))
            self.assertEqual(values_of(ShowLayout(), step.argv)[0]["surface"], surface or "breadboard")

    def test_the_step_of_needs_is_pinned_against_its_operation(self):
        from platform_base.core.cli import values_of
        from spark.design.list_needs import ListNeeds
        from spark.flow.offer_steps import needs_step
        project = Path(tempfile.mkdtemp()) / "xiao"
        step = needs_step(project)
        self.assertEqual((step.op, step.effects, step.needs_yes), (ListNeeds.name, tuple(ListNeeds.effects), False))
        self.assertEqual(str(values_of(ListNeeds(), step.argv)[0]["project"]), str(project))

    def test_a_fresh_project_starts_at_the_idea(self):
        project = Path(tempfile.mkdtemp()) / "plant-alarm"
        project.mkdir()
        self.assertEqual(show(project)[0]["data"]["guide"], {
            "now": {"phase": "idea", "by": ["you"], "offer": None, "chat_offer": None, "needs": [], "steps": None, "changes": None, "with_wiring": False, "command": None, "no_command": None, "button_says": None, "heading": "NOW (idea), by you", "heading_on_page": "NOW (idea)", "says_on_page": "Tell your goal to Claude, in Claude Code, in your own words.", "design_checks": None,
                    "says": "Tell Claude your goal in the chat, in your own words."},
            "done": [], "later": ["needs", "parts", "requirements", "build", "breadboard", "firmware", "simulate", "deploy"],
            "set_aside": [], "no_simulation": None, "no_open_phase": None, "wired": None,  # P1044: no sheet and no board log
            "simulation": {"line": None, "grey": False, "check": NO_CHECK},  # P1209: nothing to say
            "gate_a": None,  # P1220
            "unbuilt": UNBUILT, "perfboard": NO_PERFBOARD, "stations": stations_said(("idea", "now", None), *[(phase, "later", None) for phase in PHASES[1:]],
                                 has_needs=False, said={phase: NOT_STARTED for phase in PHASES[1:]}, note_says={"breadboard": BUILD_FIRST})})  # P1119

    def test_needs_set_aside_do_not_count_and_a_picked_one_counts_as_picked(self):
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [
            {"id": "soil", "does": "sense", "what": "soil-moisture"},
            {"id": "wet", "does": "sense", "what": "soil-moisture", "aside": True},
            {"id": "dry", "does": "sense", "what": "soil-moisture", "aside": True, "pick": [{"part": "x-many"}]}])
        said, _ = show(project)
        # P976: the refused pick (x-held) of each need with offers is counted in its own line. P991: a pick is named. P1135:
        # each need's pick and lines are its own, and a need set aside with no pick is none of them.
        self.assertEqual((statuses(said)["parts"], says(said, "parts")), ("partial", ["1 of 2 needs picked", "set aside: wet, dry"]))
        self.assertEqual(needs_of(said), {"soil": ([], ["Not shown for soil, refused: %s.%s" % (HELD, LIST)]),  # P991 review: named
                                          "dry": (["A soil probe"], ["Not shown for dry, refused: %s.%s" % (HELD, LIST)])})
        self.assertFalse([key for key in offers(said, "parts") if key.startswith("pick:wet:")])
        self.assertTrue([key for key in offers(said, "parts") if key.startswith("pick:dry:")])
        guide = said["data"]["guide"]
        self.assertEqual((guide["now"]["phase"], guide["now"]["by"], guide["now"]["needs"], guide["now"]["says"], guide["set_aside"]),
                         ("parts", ["you"], ["soil"], "1 need has no part yet: soil. Pick a part for each, or ask Claude to set one aside.",
                          ["wet", "dry"]))
        self.assertEqual(guide["done"], ["needs"])

    def test_several_needs_with_no_pick_are_a_counted_plural(self):
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [
            {"id": "soil", "does": "sense", "what": "soil-moisture"}, {"id": "pump", "does": "move", "what": "water"},
            {"id": "led", "does": "indicate", "what": "light"}])
        self.assertEqual(show(project)[0]["data"]["guide"]["now"]["says"],
                         "3 needs have no part yet: soil, pump, led. Pick a part for each, or ask Claude to set one aside.")

    def test_every_need_picked_or_set_aside_makes_the_parts_ok_and_the_parts_list_now(self):
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [
            {"id": "board", "does": "compute", "what": "microcontroller", "pick": [{"board": "xiao-esp32-c6"}]},
            {"id": "wet", "does": "sense", "what": "soil-moisture", "aside": True}])  # P993: a pick the parts list takes
        said, _ = show(project)
        self.assertEqual(statuses(said)["parts"], "ok")
        self.assertEqual((said["data"]["guide"]["now"]["phase"], said["data"]["guide"]["now"]["offer"], said["data"]["guide"]["now"]["says"]),
                         ("requirements", "requirements", "Ask Claude in the chat to write the parts list from your picks."))

    def test_a_hand_written_project_lists_no_needs_or_parts_as_done(self):
        project = a_built_project()
        phases, _ = read_flow(project)
        guide = guide_of(project, phases, steps=lambda _project: None)
        self.assertEqual((guide["now"]["phase"], guide["done"]),
                         ("firmware", ["requirements (no needs or picks behind it)", "build", "breadboard (spark cannot see it)"]))

    def test_a_project_whose_last_need_was_dropped_lists_no_needs_or_parts_as_done(self):
        project = with_needs(a_built_project(), [])
        phases, _ = read_flow(project)
        guide = guide_of(project, phases, steps=lambda _project: None)
        self.assertEqual((guide["now"]["phase"], guide["done"]),
                         ("firmware", ["requirements (no needs or picks behind it)", "build", "breadboard (spark cannot see it)"]))

    def test_every_need_set_aside_with_a_requirements_file_that_cannot_be_read_keeps_the_requirements_now(self):
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [
            {"id": "soil", "does": "sense", "what": "soil-moisture", "aside": True}])
        (project / "requirements.json").write_text("{not json")
        said, _ = show(project)
        self.assertEqual((statuses(said)["requirements"], said["data"]["guide"]["now"]["phase"]), ("could-not-run", "requirements"))

    def test_every_need_set_aside_makes_the_parts_now_and_not_the_parts_list(self):
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [
            {"id": "soil", "does": "sense", "what": "soil-moisture", "aside": True},
            {"id": "wet", "does": "sense", "what": "soil-moisture", "aside": True}])
        guide = show(project)[0]["data"]["guide"]
        self.assertEqual(guide["now"], {
            "phase": "parts", "by": ["you"], "offer": None, "chat_offer": None, "needs": [], "steps": None, "changes": None, "with_wiring": False, "command": None, "no_command": None, "button_says": None, "heading": "NOW (parts), by you", "heading_on_page": "NOW (parts)", "says_on_page": "Every need is set aside, so no pick can make the parts list. In Claude Code, tell Claude which need to bring back, then pick a part here.", "design_checks": None,
            "says": "Every need is set aside, so no pick can make the parts list. Tell Claude which need to bring back, "
                    "then pick a part."})
        self.assertEqual((guide["done"], guide["later"], guide["set_aside"]), (
            ["needs"], ["requirements", "build", "breadboard", "firmware", "simulate", "deploy"], ["soil", "wet"]))

    def test_the_build_record_keeps_the_code_of_a_stage_that_did_not_end_ok_and_no_detail(self):
        from spark.build import kept_files
        from spark.build.stages import Stage
        project = a_built_project()
        kept_files.keep_build_record(project, project / "requirements.json",
                                     [Stage("board", "ok"), Stage("simulation", "could-not-run", "/a/detail", "board_not_in_wokwi")], [])
        self.assertEqual(BuildRecordStore(project).read()["stages"], [
            {"name": "board", "status": "ok"}, {"name": "simulation", "status": "could-not-run", "code": "board_not_in_wokwi"}])


def phases_of(*rows):
    """Phases from (phase, status) rows, with no offers."""
    return [Phase(phase, status, None, "you", [], []) for phase, status in rows]


#: Nine phases whose every status is ok, which a guide with no now gives (P1119).
ALL_OK = phases_of(*[(phase, OK) for phase in PHASES])


class TheStationsTest(unittest.TestCase):
    """P1119: `stations` places each phase the guide is given beside the now, with at most one note, and DONE and LATER are
    built from it: a phase with a note of `LEFT_OUT_NOTES` is in no list."""

    def lists(self, rows):
        return names_at(rows, "done"), names_at(rows, "later")

    def test_with_no_now_every_phase_is_done_but_a_simulate_with_no_model(self):
        rows = stations_of(ALL_OK, len(ALL_OK), {"simulate"}, None)
        self.assertEqual([(row["place"], row["note"]) for row in rows],
                         [("done", None)] * 5 + [("done", "no-sheet"), ("done", None), ("later", "no-model"), ("done", None)])
        self.assertEqual(self.lists(rows), (["idea", "needs", "parts", "requirements", "build", "firmware", "deploy"],
                                            ["simulate (no Wokwi model of this board)"]))

    def test_a_simulate_with_no_model_before_a_deploy_now_is_later(self):
        rows = stations_of(ALL_OK, PHASES.index("deploy"), {"build", "simulate"}, "done")
        self.assertEqual(rows[4:], stations(("build", "done", "no-model"), ("breadboard", "done", "unseen"), ("firmware", "done", None),
                                            ("simulate", "later", "no-model"), ("deploy", "now", None)))
        self.assertEqual(self.lists(rows), (["idea", "needs", "parts", "requirements", "build (no simulation)",
                                             "breadboard (spark cannot see it)", "firmware"],
                                            ["simulate (no Wokwi model of this board)"]))

    def test_the_two_jobs_make_the_breadboard_now_beside_the_firmware_with_no_note(self):
        rows = stations_of(ALL_OK, PHASES.index("firmware"), set(), "now")
        self.assertEqual(rows[5:7], stations(("breadboard", "now", None), ("firmware", "now", None)))
        done, later = self.lists(rows)
        self.assertEqual(done, ["idea", "needs", "parts", "requirements", "build"])
        self.assertNotIn("breadboard", " ".join(done + later))

    def test_a_breadboard_before_now_with_no_current_sheet_is_in_no_list(self):
        rows = stations_of(ALL_OK, PHASES.index("firmware"), set(), None)
        self.assertEqual(rows[5], {"phase": "breadboard", "place": "done", "note": "no-sheet"})
        self.assertNotIn("breadboard", self.lists(rows)[0])

    def test_no_picks_is_given_only_before_now(self):
        before = stations_of(ALL_OK, PHASES.index("build"), set(), None, no_picks=True)
        self.assertEqual(before[1:4], stations(("needs", "later", "not-done"), ("parts", "later", "not-done"),
                                               ("requirements", "done", "no-picks")))
        self.assertEqual(self.lists(before)[0], ["idea", "requirements (no needs or picks behind it)"])
        after = stations_of(phases_of(*[(phase, None) for phase in PHASES]), 0, set(), None, no_picks=True)
        self.assertEqual({row["note"] for row in after}, {None})
        self.assertEqual(self.lists(after)[1], PHASES[1:])

    def test_an_idea_with_no_goal_before_now_is_not_done_and_says_not_started(self):
        phases = phases_of(*[(phase, None if phase == "idea" else OK) for phase in PHASES])
        phases[0] = phases[0]._replace(says=["the brief holds no goal"])
        row = stations_of(phases, PHASES.index("firmware"), set(), None)[0]
        self.assertEqual(row, {"phase": "idea", "place": "later", "note": "not-done"})
        shown = with_words([row], {phase.phase: phase for phase in phases})[0]
        self.assertEqual((shown["word"], shown["shown_mark"], shown["note_says"], shown["said"]), ("not started", "\u25cb", "not started", ""))

    def test_a_brief_that_cannot_be_read_is_not_said_as_not_started(self):
        phases = phases_of(*[(phase, None if phase == "idea" else OK) for phase in PHASES])
        phases[0] = phases[0]._replace(says=["the brief cannot be read: broken"])
        self.assertEqual(stations_of(phases, PHASES.index("firmware"), set(), None)[0], {"phase": "idea", "place": "done", "note": None})

    def test_a_later_phase_that_is_ok_may_change_and_one_not_ok_has_no_note(self):
        rows = stations_of(phases_of(("one", "not-started"), ("two", OK), ("three", "not-started")), 0, set(), None)
        self.assertEqual(rows, stations(("one", "now", None), ("two", "later", "may-change"), ("three", "later", None)))
        self.assertEqual(self.lists(rows), ([], ["two (done, may change)", "three"]))

    def test_a_later_ok_phase_after_a_stale_phase_is_after_stale_and_one_before_it_may_change(self):
        phases = phases_of(("one", "not-started"), ("two", OK), ("three", "stale"), ("four", OK))
        rows = with_after_stale(stations_of(phases, 0, set(), None), phases)
        self.assertEqual(rows, stations(("one", "now", None), ("two", "later", "may-change"), ("three", "later", None), ("four", "later", "after-stale")))
        self.assertEqual(self.lists(rows), ([], ["two (done, may change)", "three", "four (a step before it is out of date)"]))
        problems = phases_of(("one", "problems"), ("two", OK))  # only stale counts (P1741)
        self.assertEqual([row["note"] for row in with_after_stale(stations_of(problems, 0, set(), None), problems)], [None, "may-change"])

    def test_the_firmware_before_now_is_written_when_the_start_was_not_seen_and_no_other_phase_is(self):
        rows = with_start_not_seen(stations_of(ALL_OK, PHASES.index("deploy"), set(), None), True)
        self.assertEqual([row["phase"] for row in rows if row["note"] == "start-not-seen"], ["firmware"])
        self.assertIn("firmware (written)", self.lists(rows)[0])
        for at in ("firmware", "breadboard"):  # the firmware now, or before it, is not written yet
            with self.subTest(at=at):
                rows = with_start_not_seen(stations_of(ALL_OK, PHASES.index(at), set(), None), True)
                self.assertNotIn("start-not-seen", [row["note"] for row in rows])
        self.assertNotIn("start-not-seen", [row["note"] for row in stations_of(ALL_OK, PHASES.index("deploy"), set(), None)])

    def test_the_stations_follow_the_phases_the_guide_is_given_in_their_order(self):
        rows = stations_of(phases_of(("b", OK), ("a", None)), 2, set(), None)
        self.assertEqual(rows, stations(("b", "done", None), ("a", "done", None)))


class TheStationWordsTest(unittest.TestCase):
    """P1732: each station says its own name, mark, status word and note, so no screen computes them."""

    def test_a_station_says_its_name_its_mark_its_word_and_its_note(self):
        phases = [Phase("idea", OK, "✓", "you", [], []), Phase("build", "stale", "↻", "claude", [], []), Phase("firmware", "problems", "✗", "claude", [], [])]
        said = with_words(stations_of(phases, 1, set(), None), {phase.phase: phase for phase in phases})
        self.assertEqual([(row["name"], row["shown_mark"], row["word"], row["note_says"], row["said"]) for row in said],
                         [("Idea", "✓", "ok", None, ": done, ok"), ("Board files", "↻", "out of date", None, ": now, out of date"),
                          ("Firmware", "✗", "problems", None, ": later, problems")])

    def test_a_station_after_a_stale_one_shows_the_stale_mark_and_its_note_never_the_tick(self):
        phases = [Phase("build", "stale", "↻", "claude", [], []), Phase("deploy", OK, "✓", "you", [], [])]
        said = with_words(with_after_stale(stations_of(phases, 0, set(), None), phases), {phase.phase: phase for phase in phases})
        self.assertEqual((said[1]["name"], said[1]["shown_mark"], said[1]["word"], said[1]["note_says"], said[1]["said"]),
                         ("On the board", "↻", "out of date", "a step before it is out of date", ": later, out of date"))

    def test_the_tick_guard_holds_on_a_station_and_a_phase_the_guide_lacks_says_nothing(self):
        liar = Phase("idea", "problems", "✓", "you", [], [])  # a tick for a status that is not ok
        said = with_words(stations_of([liar, Phase("needs", OK, "✓", "you", [], [])], 2, set(), None), {"idea": liar})
        self.assertEqual((said[0]["shown_mark"], said[1]["shown_mark"], said[1]["word"]), ("?", "", "not checked by spark"))

    def test_a_now_sentence_with_a_button_has_its_button_sentence_and_the_others_have_none(self):
        for says, button in (("Ask Claude in the chat to build the board. It takes seconds and costs nothing.", "Build the board. It takes seconds and costs nothing. Use the button."),
                             ("Tell Claude your goal in the chat, in your own words.", None)):
            with self.subTest(says=says):
                guide = with_command({"now": {"phase": "build", "by": ["claude"], "says": says}}, [], Path(tempfile.mkdtemp()))
                self.assertEqual(guide["now"]["button_says"], button)

    def test_the_now_heading_names_its_phase_and_joins_those_who_act(self):
        guide = with_command({"now": {"phase": "build", "by": ["you", "claude"], "says": "x"}}, [], Path(tempfile.mkdtemp()))
        self.assertEqual(guide["now"]["heading"], "NOW (build), by you and claude")


class ThePageWordsTest(unittest.TestCase):
    """P1733: every NOW sentence of the guide has a sentence in the page's own words, which names no chat, no slash command and no script."""

    @staticmethod
    def every_now_sentence():
        """Each NOW sentence, as a template or as it is written, from every table and constant that the guide chooses one from."""
        deploy = [flow_codes.DEPLOY_NO_START_NOW, flow_codes.DEPLOY_LOST_NOW, flow_codes.DEPLOY_AWAY_NOW, flow_codes.DEPLOY_UNKNOWN_NOW,
                  flow_codes.DEPLOY_PROBLEMS_NOW, flow_codes.DEPLOY_NOT_FINISHED_NOW]
        others = [flow_codes.TWO_JOBS_NOW, flow_codes.SIM_FILES_NOW, flow_codes.SCENARIO_FIRST_NOW, flow_codes.PROBLEMS_NOW,
                  flow_codes.COULD_NOT_RUN_NOW, checks_reading.PIN_NAMES_NOW, wired_board.REWIRE_NOW]
        tables = list(flow_codes.NOW_SENTENCES.values()) + [said for _, said in flow_codes.IMAGE_NOW.values()]
        tables += [said for _, said in flow_codes.STALE_DEPLOY_NOW.values()] + [pair[1] for pair in flow_codes.STALE_REQUIREMENTS.values()]
        return set(deploy + others + tables)

    def test_each_sentence_of_the_guide_has_page_words_that_name_no_chat_and_no_terminal_command(self):
        for said in sorted(self.every_now_sentence()):
            with self.subTest(says=said[:50]):
                self.assertIn(said, page_words.NOW_ON_PAGE)
                for word in ("/spark:", "in the chat", "flow.py", "Ask Claude"):
                    self.assertNotIn(word, page_words.NOW_ON_PAGE[said])
                self.assertEqual(said.count("%s") + said.count("%d"), page_words.NOW_ON_PAGE[said].count("%s") + page_words.NOW_ON_PAGE[said].count("%d"))

    def test_a_sentence_whose_step_is_a_button_on_the_page_points_to_the_button_and_says_no_claude_does_it(self):
        # P1738: the simulate's free steps, the older image, the build, the pin names and the rewire are buttons below the sentence
        for said in (flow_codes.SIMULATE_NOW, flow_codes.SCENARIO_FIRST_NOW, "Your firmware changed after the image. Ask Claude to make the image again, then run the scenario.", flow_codes.SIM_FILES_NOW,
                     flow_codes.BUILD_NOW, checks_reading.PIN_NAMES_NOW, wired_board.REWIRE_NOW, flow_codes.SHEET_STALE_NOW):
            with self.subTest(says=said[:40]):
                self.assertRegex(page_words.NOW_ON_PAGE[said], "button")
                self.assertNotIn("Claude", page_words.NOW_ON_PAGE[said])

    def test_each_chat_template_matches_its_own_row_alone(self):
        for template in page_words.NOW_ON_PAGE:
            with self.subTest(template=template[:50]):
                filled = template.replace("%s", "x").replace("%d", "3")
                self.assertEqual(len([pattern for pattern, _ in page_words._PATTERNS if pattern.match(filled)]), 1)

    def test_the_design_checks_line_and_the_closing_line_carry_their_page_words_as_siblings(self):
        self.assertIn("In Claude Code, Claude runs the design checks.", DESIGN_NOW_PAGE)

    def test_a_filled_in_sentence_gets_its_page_words_filled_in_the_same_way(self):
        self.assertEqual(page_words.page_says("The build phase has problems. Ask Claude to go through them with you."),
                         "The build phase has problems. In Claude Code, Claude goes through them with you.")
        self.assertEqual(page_words.page_says(flow_codes.TWO_JOBS_NOW % 9).split(" (")[1][:9], "9 steps, ")
        self.assertEqual(page_words.page_says("A run failed on this image (sim/runs/a.log). Ask Claude to go through its log with you."),
                         "A run failed on this image (sim/runs/a.log). In Claude Code, Claude goes through its log with you.")

    def test_a_sentence_with_no_page_words_gets_none_and_so_no_key(self):
        self.assertIsNone(page_words.page_says("A sentence that no table holds."))
        guide = with_command({"now": {"phase": "simulate", "by": ["terminal"], "says": "A sentence that no table holds."}}, [], Path(tempfile.mkdtemp()))
        self.assertNotIn("says_on_page", guide["now"])
        self.assertEqual(guide["now"]["heading_on_page"], "NOW (simulate)")

    def test_a_build_button_sentence_reads_the_same_on_the_page_and_the_published_page(self):
        guide = with_command({"now": {"phase": "build", "by": ["claude"], "says": flow_codes.BUILD_NOW}}, [], Path(tempfile.mkdtemp()))
        self.assertEqual((guide["now"]["says_on_page"], guide["now"]["heading_on_page"]), (guide["now"]["button_says"], "NOW (build)"))

    def test_no_page_word_names_an_op_or_a_script_P1758(self):
        """P1758: the closing line, the build-first caption and the perfboard's note on the page name no op, no script, no flag and no slash command."""
        for said in [*page_words.NEXT_FREE_STEP_ON_PAGE.values(), *page_words.LOOK_AFTER_ON_PAGE.values(), page_words.NO_OPEN_PHASE_ON_PAGE, page_words.BUILD_FIRST_ON_PAGE, page_words.NO_PERFBOARD_SAYS_ON_PAGE]:
            with self.subTest(says=said[:40]):
                for word in ("show-layout", ".py", "--", "/spark:"):
                    self.assertNotIn(word, said)

    def test_the_needs_note_with_no_goal_starts_with_the_homes_words_P1758(self):
        from spark.design import list_needs
        idea = page_words.page_says(flow_codes.IDEA_NOW)  # the home's words for no goal
        self.assertTrue(list_needs.NO_NEEDS_ON_PAGE.startswith("No needs yet. " + idea))

    def test_a_line_that_asks_nothing_names_no_claude_P1758(self):
        self.assertNotIn("Claude", page_words.NO_OPEN_PHASE_ON_PAGE)
        self.assertEqual(page_words.NO_OPEN_PHASE_ON_PAGE, "Nothing is waiting on you. The board started the firmware you last put on the board.")

    def test_the_wiring_and_perfboard_stations_of_an_unbuilt_project_say_build_the_board_first_on_the_page_P1758(self):
        bare = with_steps([{"phase": "breadboard", "place": "later", "note": None, "note_says": None}], None)
        self.assertEqual((bare[0]["note_says_on_page"], bare[0]["note_says"]), ("Build the board first.", BUILD_FIRST))
        project = Path(tempfile.mkdtemp()) / "plant-alarm"
        project.mkdir()
        guide = show(project)[0]["data"]["guide"]
        wiring = [each for each in guide["stations"] if each["phase"] == "breadboard"][0]
        self.assertEqual([wiring["note_says_on_page"], guide["perfboard"]["note_says_on_page"]], ["Build the board first."] * 2)

    FREE_STEP_NOWS = (flow_codes.SIMULATE_NOW, flow_codes.SCENARIO_FIRST_NOW)

    @staticmethod
    def now_of(says, *ops):
        steps = [NextStep(op, ["--project", "p"], "why", ("reads",), False) for op in ops]
        return with_command({"now": {"phase": "simulate", "by": ["terminal"], "says": says}}, steps, Path(tempfile.mkdtemp()))["now"]

    def test_the_free_path_names_the_next_step_after_each_passed_one_P1758(self):
        words = {"check-firmware": "Next, check the firmware with the button below: its imports, its own tests and its pin names. It is free and touches no board.",
                 "flash-image": "The free checks of the firmware passed. Next, make the image (the file you flash) with the button below. It is free and touches no board."}
        for says in self.FREE_STEP_NOWS:
            for op, said in words.items():
                with self.subTest(says=says[:30], op=op):
                    now = self.now_of(says, op)
                    self.assertEqual(now["says_on_page"], said)
                    self.assertEqual(now["says"], says)  # the chat's sentence does not change

    def test_a_current_firmware_check_with_problems_keeps_the_free_path_words_P1758_R1(self):
        """R1: the own tests failed, so "Next, check the firmware" would send a person to a check that already ran: the page keeps the whole path."""
        from spark.firmware.firmware_check import INPUTS
        from spark.firmware.project_secrets import is_secret_path
        project = Path(tempfile.mkdtemp()) / "clock"
        project.mkdir()
        CheckRecordStore(project, "check-firmware", leave_out=is_secret_path).save(
            INPUTS, "2026-11-27T02:10:00+01:00", {"status": "problems", "data": {}, "lines": ["tests: 1 of 2 passed"]})
        steps = [NextStep("check-firmware", ["--project", "p"], "why", ("reads",), False)]
        guide = with_command({"now": {"phase": "simulate", "by": ["terminal"], "says": flow_codes.SIMULATE_NOW}}, steps, project)
        self.assertEqual(guide["now"]["says_on_page"], page_words.NOW_ON_PAGE[flow_codes.SIMULATE_NOW])

    def test_a_design_first_simulate_a_look_and_no_step_keep_the_free_path_words_P1758(self):
        for ops in (("check-design", "check-firmware"), ("deploy",), ()):
            with self.subTest(ops=ops):
                self.assertEqual(self.now_of(flow_codes.SIMULATE_NOW, *ops)["says_on_page"], page_words.NOW_ON_PAGE[flow_codes.SIMULATE_NOW])

    def test_only_the_simulate_s_two_sentences_take_the_next_step_words_P1758(self):
        now = self.now_of(checks_reading.PIN_NAMES_NOW, "check-firmware")
        self.assertEqual(now["says_on_page"], page_words.NOW_ON_PAGE[checks_reading.PIN_NAMES_NOW])
        now = self.now_of("Your firmware changed after the image. Ask Claude to make the image again, then run the scenario.", "flash-image")
        self.assertEqual(now["says_on_page"], "Your firmware changed after the image. Use the button below, one step at a time, until the image is made again.")

    AT_LOOK = "2026-12-10T14:02:00+01:00"

    def looked(self, status, codes, image=b"an image"):
        """A project whose last look is recorded with `status` and `codes`, over its image and requirements.json."""
        project = Path(tempfile.mkdtemp()) / "clock"
        (project / "sim").mkdir(parents=True)
        (project / "requirements.json").write_text("{}")
        (project / "sim" / "flash-with-firmware.bin").write_bytes(image)
        CheckRecordStore(project, "look").save(["sim/flash-with-firmware.bin", "requirements.json"], self.AT_LOOK,
                                               {"status": status, "data": {"codes": codes}, "lines": ["x"]})
        return project

    def says_after(self, project, says=flow_codes.SIMULATE_NOW):
        steps = [NextStep("look", ["--project", "p"], "why", ("reads",), False)]
        return with_command({"now": {"phase": "simulate", "by": ["terminal"], "says": says}}, steps, project)["now"]["says_on_page"]

    def test_the_free_path_names_the_look_and_what_the_last_look_found_P1758_B5(self):
        when = "10 Dec 2026, 14:02"
        words = page_words.LOOK_AFTER_ON_PAGE
        no_record = with_command({"now": {"phase": "simulate", "by": ["terminal"], "says": flow_codes.SIMULATE_NOW}},
                                 [NextStep("look", ["--project", "p"], "why", ("reads",), False)], Path(tempfile.mkdtemp()))["now"]["says_on_page"]
        self.assertEqual(no_record, page_words.NEXT_FREE_STEP_ON_PAGE["look"])
        for status, codes, row in (("could-not-run", ["no_port"], "no_board"), ("could-not-run", ["no_port", "asleep"], "asleep"), ("could-not-run", ["port_not_listed"], "not_passed"),
                                   ("problems", ["other_chip"], "not_passed"), ("ok", [], "passed")):
            with self.subTest(status=status, codes=codes):
                self.assertEqual(self.says_after(self.looked(status, codes)), words[row] % when)

    def test_the_deploy_now_with_a_look_step_says_the_last_look_only_when_it_is_current_P1758_R1(self):
        steps = [NextStep("look", ["--project", "p"], "why", ("reads",), False)]
        deploy_says = "When the breadboard is wired, plug the board into USB. Ask Claude to look at it first, then run the deploy in your terminal."
        now = lambda project: with_command({"now": {"phase": "deploy", "by": ["terminal"], "says": deploy_says}}, steps, project)["now"]["says_on_page"]  # noqa: E731
        project = self.looked("could-not-run", ["no_port"])
        self.assertEqual(now(project), page_words.LOOK_AFTER_ON_PAGE["no_board"] % "10 Dec 2026, 14:02")
        (project / "sim" / "flash-with-firmware.bin").write_bytes(b"another image")
        self.assertEqual(now(project), now(Path(tempfile.mkdtemp())))  # the deploy's own words, as with no record
        self.assertNotIn("The last look", now(project))

    def test_a_look_of_an_older_image_is_no_fact_on_the_page_P1758_B5(self):
        project = self.looked("could-not-run", ["no_port"])
        (project / "sim" / "flash-with-firmware.bin").write_bytes(b"another image")
        self.assertEqual(self.says_after(project), page_words.NEXT_FREE_STEP_ON_PAGE["look"])
        self.assertNotIn("found no board", self.says_after(project))

    def test_a_sentence_that_asks_for_a_press_names_no_claude_P1758(self):
        """The rule of the page's "In Claude Code", sentence by sentence: a press and Claude never share a sentence."""
        every = [*page_words.NOW_ON_PAGE.values(), *page_words.NEXT_FREE_STEP_ON_PAGE.values(), *page_words.LOOK_AFTER_ON_PAGE.values(), page_words.NO_OPEN_PHASE_ON_PAGE, DESIGN_NOW_PAGE]
        for said in every:
            for sentence in re.split(r"(?<=[.:]) ", said):
                with self.subTest(sentence=sentence[:50]):
                    self.assertFalse(re.search(r"button|\bPress\b", sentence) and "Claude" in sentence)


class TheSharedLineStyleTest(unittest.TestCase):
    """P1732: the station line and the NOW box look the same in the published page and in the screens' viewer: one file for the line's
    rules, and the viewer's NOW rules say what the page's say."""

    def test_the_page_and_the_viewer_read_the_one_stations_file_and_the_viewer_has_the_pages_now_rules(self):
        viewer = (ROOT / "screens" / "shells" / "viewer.css").read_text(encoding="utf-8")
        squeezed = re.sub(r"\s+", "", viewer)
        stations = (ROOT / "scripts" / "spark" / "flow" / "stations.css").read_text(encoding="utf-8")
        self.assertIn(stations.splitlines()[0], flow_page.FlowHtmlPage.STYLE)
        self.assertIn(".stations>li::before", flow_page.FlowHtmlPage.STYLE)
        for rule in re.findall(r"\.now\{[^}]*\}|\.now>p:first-child::before\{[^}]*\}", flow_page.FlowHtmlPage.STYLE):
            self.assertIn(re.sub(r"\s+", "", rule), squeezed)
        self.assertIn(stations, (ROOT / "screens" / "app" / "viewer.html").read_text(encoding="utf-8"))  # the bundle holds the file's text


def offer_of(envelope, key):
    """The offer dict whose key is `key`, from any phase."""
    return next(offer for phase in envelope["data"]["phases"] for offer in phase["offers"] if offer["key"] == key)


SOIL = [{"id": "soil", "does": "sense", "what": "soil-moisture"}]
#: A board need with a board of spark's library picked: with it the parts list's own rule refuses nothing (P993).
BOARD = [{"id": "board", "does": "compute", "what": "microcontroller", "pick": [{"board": "xiao-esp32-c6"}]}]
#: The three files a click changes, named here and not read from the module, so a file dropped there fails.
THREE_FILES = (Path(".spark") / "needs.json", Path("requirements.json"), Path(".spark") / "build.json")


class MakesStaleTest(FlowTest):
    """P829: an offer names only the phases it may make out of date that hold something now."""

    def test_with_no_requirements_json_a_pick_names_nothing(self):
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", SOIL + BOARD)  # P993: the parts list is offered
        said, _ = show(project)
        self.assertEqual(offer_of(said, "pick:soil:x-many")["makes_stale"], [])
        self.assertEqual(offer_of(said, "requirements")["makes_stale"], [])

    def test_with_requirements_json_a_pick_names_the_requirements(self):
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", SOIL)
        (project / "requirements.json").write_text(json.dumps({"board": "xiao-esp32-c6", "parts": []}))
        said, _ = show(project)
        self.assertEqual(offer_of(said, "pick:soil:x-many")["makes_stale"], ["requirements"])
        self.assertEqual(offer_of(said, "build")["makes_stale"], [])

    def test_with_a_build_a_requirements_write_names_the_build_and_the_breadboard(self):
        said, _ = show(with_needs(a_built_project(), SOIL + BOARD))  # P993: the parts list is offered
        self.assertEqual(offer_of(said, "requirements")["makes_stale"], ["build", "breadboard"])
        self.assertEqual(offer_of(said, "build")["makes_stale"], [])

    def test_a_refused_pick_and_a_drop_name_nothing(self):
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", SOIL)
        (project / "requirements.json").write_text(json.dumps({"board": "xiao-esp32-c6", "parts": []}))
        said, _ = show(project)
        # P976: a refused pick is no longer an offer, so it names nothing; the says line counts it
        self.assertNotIn("pick:soil:x-held", offers(said, "parts"))
        self.assertEqual(offer_of(said, "needs-drop:soil")["makes_stale"], [])


class TheOfferKindsTest(FlowTest):
    """P1115's done-when: every offer the readers give is of a kind of the one table, here a literal set."""

    def test_every_offer_of_the_fixture_projects_is_of_a_known_kind(self):
        idea = Path(tempfile.mkdtemp()) / "plant-alarm"
        idea.mkdir()
        picked = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [
            {"id": "soil", "does": "sense", "what": "soil-moisture", "pick": [{"part": "x-many"}]},
            {"id": "wet", "does": "sense", "what": "soil-moisture"}])
        listed = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [
            {"id": "board", "does": "compute", "what": "microcontroller", "pick": [{"board": "xiao-esp32-c6"}]}])
        (listed / "requirements.json").write_text(json.dumps({"board": "firebeetle2-esp32s3", "parts": []}))
        kinds = {offer["key"].split(":", 1)[0] for project in (idea, picked, listed, a_built_project(), a_built_project("could-not-run"))
                 for phase in show(project)[0]["data"]["phases"] for offer in phase["offers"]}
        self.assertEqual(kinds, {"pick", "needs-drop", "requirements", "build"})


class TheBuildOfferTest(FlowTest):
    """P829: the build offer names what the build writes, from the real run on a copy of button-light."""

    def test_a_build_names_its_files_and_that_it_runs_no_simulation(self):
        said, _ = show(a_built_project())
        build = offer_of(said, "build")
        self.assertEqual(build["label"], "Build the board")
        # P1044: the fixture keeps a sheet, so the wired sentence comes first
        self.assertTrue(build["effect"].startswith(WIRED_BUILD_MESSAGE + " Saves its files in this project: the board file"))
        self.assertIn("the Wokwi drawing breadboard.json when Wokwi has a part for each part drawn", build["effect"])
        self.assertIn("If the board tool is not installed, the board is not built, the old wiring sheet and drawings stay as an "
                      "earlier build's, and this page is deleted.", build["effect"])
        self.assertIn("If spark refuses the parts list, the old wiring sheet, drawings and pin map stay as an earlier build's, and "
                      "this page is deleted.", build["effect"])
        self.assertTrue(build["effect"].endswith("Runs no simulation and costs nothing."))
        self.assertNotIn("history", build["effect"])

    def test_a_build_says_it_names_the_rails_only_for_a_rules_file_that_names_none(self):
        # P1872: a page never says a write that the run does not do
        said_for = {}
        for name, rules in (("none", {"physics": {"rails": {}}}), ("one", {"physics": {"rails": {"V33": {}}}}), ("no file", None)):
            project = a_built_project()
            (project / ".spark").mkdir(exist_ok=True)
            (project / ".spark" / "rules.json").unlink(missing_ok=True)
            if rules is not None:
                (project / ".spark" / "rules.json").write_text(json.dumps(rules))
            said_for[name] = RAILS_MESSAGE in offer_of(show(project)[0], "build")["effect"]
        self.assertEqual(said_for, {"none": True, "one": False, "no file": False})

    def test_a_listed_project_notes_the_build_in_the_history(self):
        project = a_built_project()
        store.add_project(project)
        self.assertIn("Notes the build in your history.", offer_of(show(project)[0], "build")["effect"])

    def test_a_board_only_parts_list_says_dist_is_deleted_and_names_no_board_file(self):
        project = a_built_project()
        (project / "requirements.json").write_text(json.dumps({"board": "xiao-esp32-c6", "board_only": True, "parts": []}))
        effect = offer_of(show(project)[0], "build")["effect"]
        self.assertIn("This board needs no wiring, so the old dist folder is deleted.", effect)
        self.assertTrue(effect.startswith("This board needs no parts, so nothing is built or wired."))
        self.assertNotIn("board file", effect)

    def test_a_board_only_parts_list_says_what_a_refused_file_leaves(self):
        # P1109's council, decision 4: a board-only build removes the old sheet and dist/, a refused file removes neither
        project = a_built_project()
        (project / "requirements.json").write_text(json.dumps({"board": "xiao-esp32-c6", "board_only": True, "parts": []}))
        effect = offer_of(show(project)[0], "build")["effect"]
        self.assertIn("If spark refuses the parts list, the old dist folder, wiring sheet, drawings and pin map stay as an "
                      "earlier build's, and this page is deleted.", effect)
        self.assertNotIn("the old wiring sheet, drawings and pin map stay", effect)


class TheReviewRoundTest(FlowTest):
    """P829's review: a broken list of projects keeps the build offer, and each pick sentence holds only when it is true."""

    def a_part(self, part, entry=None):
        """Put the soil probe `part` in the scratch catalog, and `entry` (a drawer entry's fields) in the drawer."""
        (self.home / "catalog" / (part + ".json")).write_text(json.dumps({"schema": 1, "id": part, "name": "A soil probe", "kind": "sensor",
                                                                         "function": [{"does": "sense", "what": "soil-moisture"}]}))
        if entry is not None:
            (self.home / "drawer" / (part + ".json")).write_text(json.dumps(dict({"schema": 1, "label": part, "is": {"part": part}}, **entry)))

    def test_a_broken_list_of_projects_keeps_the_build_offer_without_the_history(self):
        project = Path(tempfile.mkdtemp()) / "plant-alarm"
        project.mkdir()
        (project / "requirements.json").write_text(json.dumps({"board": "xiao-esp32-c6", "parts": []}))
        (self.home / "projects.json").write_text("{broken")
        said, _ = show(project)
        self.assertEqual(table(said)["build"], (NS, ["build"]))
        self.assertNotIn("history", offer_of(said, "build")["effect"])

    def test_a_part_you_own_none_of_goes_on_the_list_to_get(self):
        self.a_part("x-none")
        said, _ = show(with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", SOIL))
        effect = offer_of(said, "pick:soil:x-none")["effect"]
        self.assertIn("You have none yet, so it goes on the list to get. Say when you have it.", effect)
        self.assertNotIn("Uses 1", effect)

    def test_a_pick_on_a_listed_project_does_not_list_it_again(self):
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", SOIL)
        self.assertIn("Adds this project to your list of projects.", offer_of(show(project)[0], "pick:soil:x-many")["effect"])
        store.add_project(project)
        self.assertNotIn("Adds this project", offer_of(show(project)[0], "pick:soil:x-many")["effect"])

    def test_a_pick_the_project_s_other_picks_leave_no_piece_for_is_refused(self):
        self.a_part("x-one", {"count": 1})
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [
            {"id": "soil", "does": "sense", "what": "soil-moisture", "pick": [{"part": "x-one"}]},
            {"id": "wet", "does": "sense", "what": "soil-moisture"}])
        said, _ = show(project)
        # P976: the refused pick is no offer; the says line counts it (x-held is refused too)
        self.assertNotIn("pick:wet:x-one", offers(said, "parts"))
        # P991 review: each refused pick is named; x-one is held by this project's own pick only, so no other holder
        self.assertIn("Not shown for wet, refused: %s; “A soil probe” (too few free).%s" % (HELD, LIST), need_says(said, "wet"))
        self.assertNotIn("pick:soil:x-one", offers(said, "parts"))  # P976: the current pick is no offer

    def test_a_pick_is_refused_when_another_need_s_pick_cannot_get_its_part(self):
        self.a_part("x-one", {"count": 1, "used_in": {"other": 1}})
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [
            {"id": "soil", "does": "sense", "what": "soil-moisture", "pick": [{"part": "x-one"}]},
            {"id": "wet", "does": "sense", "what": "soil-moisture"}])
        said, _ = show(project)
        # P976: the refusal is said once, in the need's says line, and the need gets no offers
        self.assertEqual([line for line in need_says(said, "wet") if "cannot get" in line],
                         ["Spark can save no new pick for wet: the pick for soil cannot get “A soil probe” (1 owned, held by other — "
                          "1 picked here)."])  # P993
        self.assertEqual([key for key in offers(said, "parts") if key.startswith("pick:wet:")], [])
        self.assertNotIn("refuses", offer_of(said, "pick:soil:x-many")["effect"])

    def test_the_refusal_names_a_part_by_its_record_s_name_else_its_drawer_label_else_its_key(self):
        # P829 row 26 (the PO, 2026-11-21): the person reads the part's name, never the key spark files it under
        self.a_part("x-one", {"count": 1})
        (self.home / "drawer" / "y-old.json").write_text(json.dumps({"schema": 1, "label": "Old probe from the shed", "count": 1}))
        plan = needs.PickPlan(with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", SOIL))
        self.assertEqual([plan.name_of(key) for key in ("x-one", "y-old", "z-none")], ["A soil probe", "Old probe from the shed", "z-none"])

    def test_a_part_held_by_another_project_and_by_this_one_is_counted_as_refused(self):
        self.a_part("x-two", {"count": 2, "used_in": {"other": 1, "plant-alarm": 1}})
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [
            {"id": "soil", "does": "sense", "what": "soil-moisture", "pick": [{"part": "x-two"}]},
            {"id": "wet", "does": "sense", "what": "soil-moisture"}])
        said, _ = show(project)
        # P976: the refused pick is no offer; the says line counts it (x-held is refused too)
        self.assertNotIn("pick:wet:x-two", offers(said, "parts"))
        # P991 review: each refused pick is named with who else holds it
        self.assertIn("Not shown for wet, refused: %s; “A soil probe” (none free, held by other, 1 held by this project).%s" % (HELD, LIST), need_says(said, "wet"))  # P1869 PR 3: the line says this project's piece too

    def test_a_refused_part_that_only_this_project_holds_says_so(self):
        # P1869 refuter: soil's own pick holds the one piece, so wet's pick finds no room and no other project holds it
        self.a_part("x-one", {"count": 1, "used_in": {"plant-alarm": 1}})
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [
            {"id": "soil", "does": "sense", "what": "soil-moisture", "pick": [{"part": "x-one"}]},
            {"id": "wet", "does": "sense", "what": "soil-moisture"}])
        said, _ = show(project)
        self.assertIn("“A soil probe” (none free, 1 held by this project).", " ".join(need_says(said, "wet")))

    def test_a_first_pick_frees_a_hold_given_by_hand_and_names_no_old_pick(self):
        (self.home / "drawer" / "many.json").write_text(json.dumps({"schema": 1, "label": "a bag of probes", "count": "many",
                                                                    "is": {"part": "x-many"}, "used_in": {"plant-alarm": 2}}))
        said, _ = show(with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", SOIL))
        effect = offer_of(said, "pick:soil:x-unknown")["effect"]
        self.assertIn("Frees a part this project held without a pick.", effect)
        self.assertNotIn("old pick", effect)

    def test_a_re_pick_frees_what_the_old_pick_held(self):
        (self.home / "drawer" / "many.json").write_text(json.dumps({"schema": 1, "label": "a bag of probes", "count": "many",
                                                                    "is": {"part": "x-many"}, "used_in": {"plant-alarm": 1}}))
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [
            {"id": "soil", "does": "sense", "what": "soil-moisture", "pick": [{"part": "x-many"}]}])
        said, _ = show(project)
        self.assertIn("Frees what the old pick held.", offer_of(said, "pick:soil:x-unknown")["effect"])
        self.assertNotIn("without a pick", offer_of(said, "pick:soil:x-unknown")["effect"])
        self.assertNotIn("pick:soil:x-many", offers(said, "parts"))  # P976: the current pick is no offer


class OffersPerNeedTest(FlowTest):
    """P976 (the PO, 2026-11-21: "so many unrelated things"): at most three plausible picks per need, in the matcher's
    order, never the current pick or a refused one; the rest is one says line per need. The store's three soil probes are
    owned, so they rank first, and none holds the need's word."""

    def probe(self, part, what="zorbleflux", tags=(), entry=None, does="sense"):
        """Put the probe `part` in the scratch catalog, doing (`does`) `what` with `tags`, and `entry` (a drawer entry's fields)
        in the drawer."""
        record = {"schema": 1, "id": part, "name": "Probe " + part, "kind": "sensor", "function": [{"does": does, "what": what}]}
        (self.home / "catalog" / (part + ".json")).write_text(json.dumps(dict(record, tags=list(tags)) if tags else record))
        if entry is not None:
            (self.home / "drawer" / (part + ".json")).write_text(json.dumps(dict({"schema": 1, "label": part, "is": {"part": part}}, **entry)))

    def setUp(self):
        super().setUp()
        self.probe("a-refused", entry={"count": 1, "used_in": {"other": 1}})  # owned, so it ranks first, and none is free
        self.probe("b-pick", entry={"count": "many"})  # owned, so it ranks second: the need's pick
        for part in ("c-1", "c-2", "c-3"):
            self.probe(part)
        self.project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm",
                                  [{"id": "probe", "does": "sense", "what": "zorbleflux", "pick": [{"part": "b-pick"}]}])

    def gone(self, part):
        """Take `part` out of the scratch catalog and drawer."""
        for folder in ("catalog", "drawer"):
            (self.home / folder / (part + ".json")).unlink(missing_ok=True)

    def test_three_plausible_picks_are_offered_and_the_refused_one_is_counted(self):
        said, _ = show(self.project)
        self.assertEqual(offers(said, "parts"), ["pick:probe:c-1", "pick:probe:c-2", "pick:probe:c-3"])
        # P991: the pick is named. P1135: it and the need's lines are the need's own
        self.assertEqual(says(said, "parts"), ["1 of 1 needs picked"])
        self.assertEqual(needs_of(said), {"probe": (["Probe b-pick"], [  # P991 review: named
            "Not shown for probe, refused: “Probe a-refused” (none free, held by other).%s" % LIST])})

    def test_a_fourth_plausible_pick_is_counted_and_not_offered(self):
        self.probe("c-4")
        said, _ = show(self.project)
        self.assertEqual(offers(said, "parts"), ["pick:probe:c-1", "pick:probe:c-2", "pick:probe:c-3"])
        # P991: the full list, with the pick named. P1135: it and the need's lines are the need's own
        self.assertEqual(says(said, "parts"), ["1 of 1 needs picked"])
        self.assertEqual(needs_of(said), {"probe": (["Probe b-pick"], [
            "Not shown for probe: 1 more pick; refused: “Probe a-refused” (none free, held by other).%s" % LIST])})  # P991 review

    def test_with_none_refused_the_line_says_only_how_many_more(self):
        self.gone("a-refused")
        self.probe("c-4")
        self.probe("c-5")
        said, _ = show(self.project)
        # P991: the full list, with the pick named. P1135: it and the need's lines are the need's own
        self.assertEqual(says(said, "parts"), ["1 of 1 needs picked"])
        self.assertEqual(needs_of(said), {"probe": (["Probe b-pick"], [
            "Not shown for probe: 2 more picks. Claude can list them with parts.py --match."])})

    def test_a_part_with_the_need_s_word_only_in_its_tags_is_offered_by_the_default_matcher(self):
        # word-overlap is the default (the PO's yes, 2026-11-21): same-words would not offer c-0
        self.gone("c-2")
        self.gone("c-3")
        self.probe("c-0", what="other-things", tags=["zorbleflux"])
        said, _ = show(self.project)
        self.assertEqual(offers(said, "parts"), ["pick:probe:c-1", "pick:probe:c-0"])

    def test_a_need_with_candidates_and_no_plausible_pick_says_so(self):
        # the review of PR #1416: a need with no offer is never silent
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [{"id": "odd", "does": "sense", "what": "quuxwobble"}])
        said, _ = show(project)
        self.assertEqual((offers(said, "parts"), says(said, "parts")), ([], ["0 of 1 needs picked"]))
        self.assertEqual(needs_of(said), {"odd": ([], ["No pick fits odd by its words. Ask Claude to run parts.py --match."])})

    def test_a_need_with_no_candidate_at_all_has_no_line(self):
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [{"id": "odd", "does": "keep-time", "what": "quuxwobble"}])
        said, _ = show(project)
        self.assertEqual((offers(said, "parts"), says(said, "parts")), ([], ["0 of 1 needs picked"]))

    def test_a_board_is_plausible_for_a_compute_need_whatever_its_words(self):
        # the review of PR #1416: "control", "brain" or "mcu" names no board's words, and a board is what a compute need wants
        self.probe("c-cpu", what="coprocessor", does="compute")  # a part, not a board, with none of the need's words
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [{"id": "brain", "does": "compute", "what": "control"}])
        said, _ = show(project)
        self.assertIn("pick:brain:xiao-esp32-c6", offers(said, "parts"))
        self.assertNotIn("pick:brain:c-cpu", offers(said, "parts"))

    def test_a_current_pick_stored_as_its_drawer_entry_is_not_offered_again(self):
        # the review of PR #1416: the drawer entry "many" is the record x-many, so a pick of either is the same pick
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm",
                             [{"id": "soil", "does": "sense", "what": "soil-moisture", "pick": [{"entry": "many"}]}])
        said, _ = show(project)
        self.assertNotIn("pick:soil:x-many", offers(said, "parts"))
        self.assertIn("pick:soil:x-unknown", offers(said, "parts"))


class RecordFirstOffersTest(FlowTest):
    """P991 (the PO at the p934-display page, 2026-11-22: "the beetle 2 c6 that we created is not even there"): what the
    person owns with a record is offered first, each need's pick is named, and an offer says when spark cannot build from
    its pick."""

    #: The note a pick says when spark cannot build from it (P1180: a note of its own, no longer a sentence of its effect).
    CANNOT = "Spark cannot build from it: no board file."

    def entry(self, key, fields):
        (self.home / "drawer" / (key + ".json")).write_text(json.dumps(dict({"schema": 1, "label": key, "count": 1}, **fields)))

    def a_drawer_board(self):
        """A board the person owns with no board file, plausible by its words, as the walk's DFR0575 was."""
        self.entry("beetle", {"label": "Beetle ESP32 Microcontroller", "function": [{"does": "compute", "what": "microcontroller"}]})

    def board_offers(self, other_needs):
        """The board need's pick offers, in a project with `other_needs` beside the board need."""
        self.a_drawer_board()
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm",
                             [{"id": "board", "does": "compute", "what": "microcontroller"}] + other_needs)
        return [offer for offer in next(phase for phase in show(project)[0]["data"]["phases"]
                                        if phase["phase"] == "parts")["offers"] if offer["key"].startswith("pick:board:")]

    def board_effects(self, other_needs):
        """{key: effect} of the board need's pick offers, in a project with `other_needs` beside the board need."""
        return {offer["key"]: offer["effect"] for offer in self.board_offers(other_needs)}

    def board_notes(self, other_needs):
        """{key: notes} of the board need's pick offers (P1180), as `board_effects` reads them."""
        return {offer["key"]: offer["notes"] for offer in self.board_offers(other_needs)}

    def test_an_owned_record_is_offered_before_owned_entries_with_no_record(self):
        for key in ("e-1", "e-2", "e-3"):
            self.entry(key, {"function": [{"does": "sense", "what": "zorbleflux"}]})
        (self.home / "catalog" / "r-tag.json").write_text(json.dumps({"schema": 1, "id": "r-tag", "name": "Probe r-tag", "kind": "sensor",
                                                                      "tags": ["zorbleflux"], "function": [{"does": "sense", "what": "other-things"}]}))
        self.entry("r-tag", {"is": {"part": "r-tag"}})
        said, _ = show(with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [{"id": "probe", "does": "sense", "what": "zorbleflux"}]))
        self.assertEqual(offers(said, "parts"), ["pick:probe:r-tag", "pick:probe:e-1", "pick:probe:e-2"])

    def test_a_drawer_board_with_no_board_file_says_its_pick_cannot_be_built_from(self):
        effects, notes = self.board_effects([]), self.board_notes([])
        # P991 review: in plain words; P1180: as the pick's note, so its effect keeps no copy
        self.assertIn(self.CANNOT, notes["pick:board:beetle"])
        self.assertNotIn(self.CANNOT, effects["pick:board:beetle"])
        self.assertTrue(effects["pick:board:beetle"].endswith(". May note the choice in your history."))
        self.assertEqual([key for key, said in notes.items() if said], ["pick:board:beetle"],
                         "a board spark has a file for says nothing of one")

    def test_a_drawer_board_says_nothing_when_another_need_picks_the_board(self):
        # the walk's state: the button need picks the C6, so the parts list places the C6 as the board (one board pick)
        notes = self.board_notes([{"id": "button", "does": "input", "what": "button", "pick": [{"board": "xiao-esp32-c6"}]}])
        self.assertIn("pick:board:beetle", notes)
        self.assertEqual(notes["pick:board:beetle"], [])

    def test_a_drawer_board_says_nothing_when_two_boards_are_picked_elsewhere(self):
        # the refusal is then "pick one board", whose subject is no drawer entry
        notes = self.board_notes([{"id": "button", "does": "input", "what": "button", "pick": [{"board": "xiao-esp32-c6"}]},
                                  {"id": "led", "does": "indicate", "what": "light", "pick": [{"board": "firebeetle2-esp32s3"}]}])
        self.assertIn("pick:board:beetle", notes)
        self.assertEqual(notes["pick:board:beetle"], [])

    def test_an_entry_with_no_record_for_a_need_that_does_not_compute_says_nothing_of_a_board_file(self):
        self.entry("e-1", {"function": [{"does": "sense", "what": "zorbleflux"}]})
        said, _ = show(with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [{"id": "probe", "does": "sense", "what": "zorbleflux"}]))
        self.assertEqual(offer_of(said, "pick:probe:e-1")["notes"], [])

    def test_a_drawer_board_offered_for_a_need_that_does_not_compute_says_nothing_of_a_board_file(self):
        # the review of PR #1448: the board need picks the drawer board; the button offer of it is no board pick
        self.entry("beetle", {"label": "Beetle ESP32 Microcontroller", "count": 2, "function": [
            {"does": "compute", "what": "microcontroller"}, {"does": "input", "what": "button"}]})
        said, _ = show(with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [
            {"id": "board", "does": "compute", "what": "microcontroller", "pick": [{"entry": "beetle"}]},
            {"id": "button", "does": "input", "what": "button"}]))
        self.assertEqual(offer_of(said, "pick:button:beetle")["notes"], [])

    def test_a_refused_owned_record_is_named_with_who_holds_it(self):
        # the review of PR #1448 (the PO: "even if taken"): the owned C6 held by two other projects is named, not only counted
        self.entry("c6", {"label": "my C6", "count": 2, "is": {"board": "xiao-esp32-c6"}, "used_in": {"p-a": 1, "p-b": 1}})
        said, _ = show(with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [{"id": "board", "does": "compute", "what": "microcontroller"}]))
        line = next(line for line in need_says(said, "board") if line.startswith("Not shown for board"))
        self.assertIn("refused: “Seeed XIAO ESP32-C6” (none free, held by p-a, p-b).", line)

    def test_the_parts_phase_names_each_need_s_pick_by_its_name(self):
        # the drawer entry "many" carries `is` x-many, so its pick is named as the record; "spare" has no record: its label
        self.entry("spare", {"label": "Spare probe from the shed", "function": [{"does": "sense", "what": "soil-moisture"}]})
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [
            {"id": "soil", "does": "sense", "what": "soil-moisture", "pick": [{"part": "x-many"}]},
            {"id": "wet", "does": "sense", "what": "soil-moisture", "pick": [{"entry": "many"}]},
            {"id": "dry", "does": "sense", "what": "soil-moisture"},
            {"id": "two", "does": "sense", "what": "soil-moisture", "pick": [{"part": "x-many"}, {"entry": "spare"}]}])
        said = show(project)[0]
        self.assertEqual(says(said, "parts")[0], "3 of 4 needs picked")
        # P1135: each need's `picked`, by the names a person reads; show's need line puts the pick first (TheNeedLinesTest)
        self.assertEqual({need: picked for need, (picked, _lines) in needs_of(said).items()},
                         {"soil": ["A soil probe"], "wet": ["A soil probe"], "dry": [], "two": ["A soil probe", "Spare probe from the shed"]})


class ThePickNotesTest(FlowTest):
    """P1180 (the PO: "its still way too much text"): a pick's notes, each from one fact of its row of `needs.match`, in one
    order: spark cannot build from it, its record needs more facts, it is broken, spark cannot simulate it (only when the
    parts list takes it), and the person was not sure they have it. Each is a plain sentence, never in the effect."""

    OWED, BROKEN = "Spark needs more facts about it: ask Claude.", "Its record is broken: ask Claude."
    NO_STANCE, UNSURE = "Spark cannot simulate this part yet.", "You may not have it: check your drawer."

    def test_a_refused_pick_names_the_other_holders_then_this_project_s_own_pieces(self):
        from spark.flow.pick_notes import held_words  # P1869
        self.assertEqual([held_words({"held_by": by, "held_here": here}) for by, here in (([], 0), (["a", "b"], 0), ([], 2), (["a"], 1))],
                         ["", ", held by a, b", ", 2 held by this project", ", held by a, 1 held by this project"])

    def notes(self, without=(), entry=None, **changed):
        """The notes of the pick of x-led for a light need: spark's red LED in the catalog without the keys `without` and
        with `changed`, owned once by a drawer entry with the fields `entry`, so it is offered first."""
        led = json.loads((ROOT / "parts" / "led-red-5mm.json").read_text())
        record = dict({key: value for key, value in led.items() if key not in without}, id="x-led", **changed)
        (self.home / "catalog" / "x-led.json").write_text(json.dumps(record))
        (self.home / "drawer" / "led.json").write_text(json.dumps(dict({"schema": 1, "label": "a red LED", "count": 1,
                                                                        "is": {"part": "x-led"}}, **(entry or {}))))
        said, _ = show(with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [{"id": "light", "does": "indicate", "what": "light"}]))
        return offer_of(said, "pick:light:x-led")["notes"]

    def test_a_record_that_owes_nothing_has_no_note(self):
        self.assertEqual(self.notes(), [])

    def test_a_record_that_owes_only_its_outline_has_no_note(self):
        self.assertEqual(self.notes(without=("body_mm",)), [])

    def test_a_record_that_owes_a_stop_fact_needs_more_facts(self):
        self.assertEqual(self.notes(without=("pin_order_proof",)), [self.OWED])

    def test_a_broken_record_says_so(self):
        self.assertEqual(self.notes(footprint=5), [self.BROKEN])

    def test_a_record_that_owes_only_its_simulation_cannot_be_simulated(self):
        self.assertEqual(self.notes(without=("simulation",)), [self.NO_STANCE])

    def test_a_record_that_owes_a_stop_fact_and_its_simulation_only_needs_more_facts(self):
        # the parts list refuses it, so what it cannot simulate does not matter yet
        self.assertEqual(self.notes(without=("pin_order_proof", "simulation")), [self.OWED])

    def test_a_broken_record_that_owes_its_simulation_is_only_broken(self):
        self.assertEqual(self.notes(without=("simulation",), footprint=5), [self.BROKEN])

    def test_an_unsure_entry_says_to_check_the_drawer(self):
        self.assertEqual(self.notes(entry={"unsure": True}), [self.UNSURE])

    def test_the_notes_stand_in_one_order(self):
        self.assertEqual(self.notes(without=("pin_order_proof",), entry={"unsure": True}, footprint=5),
                         [self.OWED, self.BROKEN, self.UNSURE])

    def test_every_offer_in_data_has_notes_and_one_that_is_no_pick_none(self):
        said, _ = show(with_needs(a_built_project(), SOIL))
        notes = {offer["key"]: offer["notes"] for phase in said["data"]["phases"] for offer in phase["offers"]}
        self.assertIn("build", notes)
        self.assertEqual({key: said for key, said in notes.items() if not key.startswith("pick:")},
                         {key: [] for key in notes if not key.startswith("pick:")})
        # the store's soil probes owe the facts a circuit needs
        self.assertEqual(notes["pick:soil:x-many"], [self.OWED])


class TheBoardsOwnPartTest(FlowTest):
    """P1136 (the PO at the p829 walk: "i'm not sure if I'm picking the right button and light, because I want the onboard
    ones on the ttgo"): a pick of a board for a need that does not compute names the board's own part (`own_part`, the first
    of its `what` words that shares a word with the need), and when a compute need picks that board and the match is
    plausible, its first note says so. The scratch store's T-Display also says "user button" and "joystick" itself, so a
    button need reads three words, "joystick" first, and names "onboard button", the first that fits (the review)."""

    BOARD, NAME = "lilygo-t-display", "LILYGO TTGO T-Display (ESP32, V1.1)"
    ONBOARD, UNSURE = "The board you picked has one.", "You may not have it: check your drawer."
    BRAIN = {"id": "board", "does": "compute", "what": "microcontroller"}
    BUTTON = {"id": "button", "does": "input", "what": "button"}
    LIGHT = {"id": "light", "does": "indicate", "what": "light"}

    def setUp(self):
        super().setUp()
        board = json.loads((ROOT / "tests" / "data" / "boards" / "lilygo-t-display.json").read_text())
        # a function of its own drops the board's default one, so it names the compute one too
        board["function"] = [{"does": "compute", "what": "microcontroller"}, {"does": "input", "what": "user button"},
                             {"does": "input", "what": "joystick"}]
        (self.home / "shelf" / "boards").mkdir(parents=True)
        (self.home / "shelf" / "boards" / (self.BOARD + ".json")).write_text(json.dumps(board))

    def project(self, *listed):
        return with_needs(Path(tempfile.mkdtemp()) / "button-light", list(listed))

    def picks(self, need, board=None):
        """`need` with a pick of `board` (None: the store's T-Display)."""
        return dict(need, pick=[{"board": board or self.BOARD}])

    def row(self, project, need):
        """(the matched `need` of `project`, the T-Display's row of `needs.match` for it)."""
        matched = next(each for each in needs.match(project)[0] if each["need"] == need)
        return matched, next(candidate for candidate in matched["candidates"] if candidate["id"] == self.BOARD)

    def test_a_board_s_pick_for_a_button_names_its_onboard_button(self):
        said, _ = show(self.project(self.picks(self.BRAIN), self.BUTTON))
        offer = offer_of(said, "pick:button:" + self.BOARD)
        self.assertEqual((offer["own_part"], offer["part"], offer["label"]),
                         ("onboard button", self.NAME, "Pick “%s, its onboard button” for button" % self.NAME))

    def test_the_own_part_is_the_board_s_word_that_fits_the_need_else_its_first(self):
        board = {"kind": "board", "what": ["joystick", "user button"]}
        self.assertEqual([own_part_of(dict(self.BUTTON, what=what), board) for what in ("push button", "buzzer")],
                         ["user button", "joystick"])

    def test_with_the_board_picked_by_the_compute_need_its_first_note_says_so(self):
        project = self.project(self.picks(self.BRAIN), self.BUTTON)
        said, _ = show(project)
        self.assertEqual(offer_of(said, "pick:button:" + self.BOARD)["notes"], [self.ONBOARD])
        need, row = self.row(project, "button")
        self.assertEqual(pick_notes(project, needs.PickPlan(project), need, dict(row, unsure=True)), (self.ONBOARD, self.UNSURE))

    def test_a_board_picked_only_by_a_need_that_does_not_compute_says_no_note(self):
        # the refuter's case: the board serves another button, and no compute need picked it
        said, _ = show(self.project(self.BRAIN, self.BUTTON, self.picks(dict(self.BUTTON, id="press"))))
        offer = offer_of(said, "pick:button:" + self.BOARD)
        self.assertEqual((offer["own_part"], offer["notes"]), ("onboard button", []))

    def test_with_no_board_or_another_board_picked_there_is_no_note(self):
        for brain in (self.BRAIN, self.picks(self.BRAIN, "xiao-esp32-c6")):
            with self.subTest(brain=brain):
                said, _ = show(self.project(brain, self.BUTTON))
                offer = offer_of(said, "pick:button:" + self.BOARD)
                self.assertEqual((offer["own_part"], offer["notes"]), ("onboard button", []))

    def test_an_implausible_own_part_is_named_and_says_no_note(self):
        # the walk's light: the T-Display's display holds none of the word "light", and its score is 0, so no offer
        project = self.project(self.picks(self.BRAIN), self.LIGHT)
        need, row = self.row(project, "light")
        self.assertEqual((own_part_of(need, row), row["what_matches"], row["score"]), ("onboard display screen", False, 0.0))
        self.assertEqual(pick_notes(project, needs.PickPlan(project), need, row), ())
        self.assertNotIn("pick:light:" + self.BOARD, offers(show(project)[0], "parts"))

    def test_the_board_for_the_compute_need_and_a_part_for_the_button_name_no_own_part(self):
        said, _ = show(self.project(self.BRAIN, self.BUTTON))
        board, button = offer_of(said, "pick:board:" + self.BOARD), offer_of(said, "pick:button:tactile-button")
        self.assertEqual((board["own_part"], board["label"]), (None, "Pick “%s” for board" % self.NAME))
        self.assertEqual((button["own_part"], button["label"]), (None, "Pick “6x6 mm tactile push button” for button"))

    def test_every_offer_in_data_has_own_part_and_one_that_is_no_pick_none(self):
        said, _ = show(with_needs(a_built_project(), SOIL))
        own = {offer["key"]: offer["own_part"] for phase in said["data"]["phases"] for offer in phase["offers"]}
        self.assertIn("build", own)
        self.assertEqual(own, {key: None for key in own})


#: The three sentences every pick of an unlisted project on a board that can be wired says, as a person reads them (P1135).
WIRED_PICK = ("If you wired the board, this pick needs a new build, and a new build can move pins: compare the new sheet with "
              "your wiring before power, and rewire what differs.")
LISTS_IT, MAY_NOTE = "Adds this project to your list of projects.", "May note the choice in your history."
SHARED = [WIRED_PICK, LISTS_IT, MAY_NOTE]


def sentences(text):
    """The sentences of an effect, which spark joins with one space after each full stop."""
    return [said + "." for said in text[:-1].split(". ")]


class ThePartsNeedsTest(FlowTest):
    """P1135 (the PO: "its still way too much text"): the parts reader gives each need that counts its picks by name and its
    own lines (`needs`), each pick offer what the person has of its part (`have`, in the sheet's words), and a pick's effect
    in the Send box's lines, the sentences every pick of the project says apart and last."""

    def a_part(self, part, entry=None):
        """Put the soil probe `part` in the scratch catalog, and `entry` (a drawer entry's fields) in the drawer."""
        (self.home / "catalog" / (part + ".json")).write_text(json.dumps({"schema": 1, "id": part, "name": "Probe " + part, "kind": "sensor",
                                                                         "function": [{"does": "sense", "what": "soil-moisture"}]}))
        if entry is not None:
            (self.home / "drawer" / (part + ".json")).write_text(json.dumps(dict({"schema": 1, "label": part, "is": {"part": part}}, **entry)))

    def test_the_needs_follow_the_needs_file_and_a_picked_need_names_its_record(self):
        said, _ = show(with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [
            {"id": "wet", "does": "sense", "what": "soil-moisture"},
            {"id": "soil", "does": "sense", "what": "soil-moisture", "pick": [{"entry": "many"}]}]))
        self.assertEqual(list(needs_of(said)), ["wet", "soil"])
        self.assertEqual(needs_of(said)["soil"][0], ["A soil probe"])  # the drawer entry "many" is the record x-many
        self.assertEqual(says(said, "parts"), ["1 of 2 needs picked"])

    def test_every_other_phase_and_a_parts_phase_with_problems_or_that_could_not_run_have_no_needs(self):
        said, _ = show(with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", SOIL))
        self.assertEqual({phase["phase"]: phase["needs"] for phase in said["data"]["phases"] if phase["phase"] != "parts"},
                         {phase: None for phase in PHASES if phase != "parts"})
        problems, _ = show(with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [{"id": "soil", "does": "sense"}]))
        broken = Path(tempfile.mkdtemp()) / "plant-alarm"
        (broken / ".spark").mkdir(parents=True)
        (broken / ".spark" / "needs.json").write_text("{broken")
        could_not, _ = show(broken)
        for envelope, status in ((problems, "problems"), (could_not, "could-not-run")):
            parts = next(phase for phase in envelope["data"]["phases"] if phase["phase"] == "parts")
            self.assertEqual((parts["status"], parts["needs"]), (status, None))

    def test_a_hand_written_project_s_parts_phase_has_no_need(self):
        parts = next(phase for phase in show(a_built_project())[0]["data"]["phases"] if phase["phase"] == "parts")
        self.assertEqual(parts["needs"], [])

    def test_have_reads_the_drawer_in_the_sheet_s_words(self):
        # P1135 fix 5: an unknown count and a count of many read as the sheet reads them, in your drawer (sheet.py `_have`)
        self.assertEqual([have_of({"owned": owned}) for owned in (1, "many", "unknown", 0)],
                         ["in your drawer", "in your drawer", "in your drawer", "to get"])
        self.assertEqual(have_of({"owned": 1, "held_here": 1}), "yours")

    TO_GET = "You have none yet, so it goes on the list to get. Say when you have it."

    def pick_lines(self, pick):
        """The lines of the one need `soil` that picks `pick`, but the refused picks' line, and the parts phase's status (P1869)."""
        said, _ = show(with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [
            {"id": "soil", "does": "sense", "what": "soil-moisture", "pick": [pick]}]))
        return [line for line in need_says(said, "soil") if not line.startswith("Not shown")], statuses(said)["parts"]

    def test_a_pick_you_own_none_of_says_to_get_under_its_need_and_the_phase_stays_ok(self):
        self.a_part("x-none", {"count": 0})
        self.assertEqual(self.pick_lines({"part": "x-none"}), ([self.TO_GET], "ok"))

    def test_a_pick_you_own_says_nothing_of_getting_it(self):
        for part in ("x-many", "x-held"):  # many is owned, and so are 3 held by another project
            lines, status = self.pick_lines({"part": part})
            self.assertNotIn(self.TO_GET, lines)
            self.assertEqual(status, "ok")

    def test_a_pick_of_a_drawer_entry_with_no_record_at_0_says_to_get_though_the_needs_screen_offers_none(self):
        # PR 2's review: offers.py gives no candidate for it, so the needs screen has no `to_get`; the home reads the drawer
        (self.home / "drawer" / "gone.json").write_text(json.dumps({"schema": 1, "label": "a spent probe", "count": 0,
                                                                   "function": [{"does": "sense", "what": "soil-moisture"}]}))
        self.assertEqual(self.pick_lines({"entry": "gone"}), ([self.TO_GET], "ok"))

    def test_a_held_part_at_0_is_to_get_in_the_pick_offer_as_on_the_sheet(self):
        # P1869 refuter fix 1: held here, owned none: the sheet says to get, so the offer's `have` does too
        self.assertEqual(have_of({"owned": 0, "held_here": 1}), "to get")
        self.assertEqual(have_of({"owned": "many", "held_here": 1}), "yours")

    def test_each_pick_offer_says_what_you_have_of_its_part_and_any_other_offer_nothing(self):
        self.a_part("x-none")
        said, _ = show(with_needs(a_built_project(), SOIL))
        have = {offer["key"]: offer["have"] for phase in said["data"]["phases"] for offer in phase["offers"]}
        self.assertEqual((have["pick:soil:x-none"], have["pick:soil:x-many"], have["pick:soil:x-unknown"]),
                         ("to get", "in your drawer", "in your drawer"))
        self.assertIsNone(have["build"])
        (self.home / "drawer" / "many.json").write_text(json.dumps({"schema": 1, "label": "a bag of probes", "count": "many",
                                                                    "is": {"part": "x-many"}, "used_in": {"plant-alarm": 1}}))
        said, _ = show(with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", SOIL))
        self.assertEqual(offer_of(said, "pick:soil:x-many")["have"], "yours")

    def test_a_wired_pick_of_an_unlisted_project_says_each_sentence_once_the_wired_one_first(self):
        self.a_part("x-none")
        said, _ = show(with_needs(a_built_project(), SOIL))
        effect = offer_of(said, "pick:soil:x-none")["effect"]
        self.assertTrue(effect.startswith(WIRED_PICK))  # wired_offer puts it first (fix 1)
        lines = effect_lines(effect)
        said_once = [sentence for line in lines for sentence in sentences(line)]
        self.assertEqual(sorted(said_once), sorted(sentences(effect)))
        self.assertEqual(len(said_once), len(set(said_once)))
        # P1044: a pick's confirm opens with the wired sentence; the pick's own follow, then the other shared ones
        self.assertEqual([lines[0]] + lines[2:], SHARED)
        self.assertIn("You have none yet, so it goes on the list to get. Say when you have it.", lines[1])
        self.assertEqual(effect_lines("Saves it. May note the choice in your history."), ["Saves it.", MAY_NOTE])

    def parts_station(self, project):
        return {each["phase"]: each for each in show(project)[0]["data"]["guide"]["stations"]}["parts"]

    def test_the_parts_station_names_each_part_to_get_after_its_own_note(self):
        # P1900: the home (--web, the App) and page.html draw the Parts station's note_says, so "every screen" names the part
        self.a_part("x-none", {"count": 0})
        bare = self.parts_station(with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [{"id": "soil", "does": "sense", "what": "soil-moisture"}]))
        station = self.parts_station(with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [
            {"id": "soil", "does": "sense", "what": "soil-moisture", "pick": [{"part": "x-none"}]}]))
        self.assertEqual(station["note_says"], " ".join(filter(None, (bare["note_says"], "To get: Probe x-none. On the needs screen, open the need and press “I have this part now” when you have it."))))
        owned = self.parts_station(with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [
            {"id": "soil", "does": "sense", "what": "soil-moisture", "pick": [{"part": "x-many"}]}]))
        self.assertNotIn("To get", owned["note_says"] or "")

    def test_a_broken_needs_file_gives_the_parts_station_no_to_get_line_and_the_rest_answer(self):
        project = Path(tempfile.mkdtemp()) / "plant-alarm"
        (project / ".spark").mkdir(parents=True)
        (project / ".spark" / "needs.json").write_text("{not json")
        said, code = show(project)
        stations = {each["phase"]: each for each in said["data"]["guide"]["stations"]}
        self.assertEqual(code, 2)
        self.assertNotIn("To get", stations["parts"]["note_says"] or "")

    def test_the_picked_sentence_names_each_pick_in_quotes(self):
        self.assertEqual(picked_sentence(["A", "B"]), "picked “A”, “B”.")


class TheNeedLinesTest(FlowTest):
    """P1135 (council P1251: "show's parts line shrinks from the same data"): `flow.py show` says the parts phase's count
    on its line, then one line per need that has something to say: its pick first, its lines, then its pick keys, each
    with what you have of its part. The parts phase prints no offers line of picks."""

    PARTS_LINE = "  ◐ parts: partly done, 1 of 2 needs picked (you)"

    def lines(self):
        return lines_of(with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [
            {"id": "soil", "does": "sense", "what": "soil-moisture", "pick": [{"part": "x-many"}]},
            {"id": "odd", "does": "keep-time", "what": "quuxwobble", "aside": True, "pick": [{"part": "x-many"}]},
            {"id": "wet", "does": "sense", "what": "soil-moisture"}]))

    def test_the_parts_line_ends_at_the_count_and_each_need_s_line_follows_it(self):
        lines = self.lines()
        at = lines.index(self.PARTS_LINE.replace("1 of 2", "2 of 3").replace(" (you)", ", set aside: odd (you)"))
        # P1180 (Q5): a pick's notes stand on their own line under its need's line; the store's probes owe facts
        owed = "Spark needs more facts about it: ask Claude."
        self.assertEqual(lines[at + 1:at + 7], [
            "      soil: ✓ picked “A soil probe”. Not shown for soil, refused: %s.%s offers: pick:soil:x-unknown (in your drawer)"
            % (HELD, LIST),
            "        pick:soil:x-unknown: " + owed,
            "      odd: ✓ picked “A soil probe”.",
            "      wet: Not shown for wet, refused: %s.%s offers: pick:wet:x-many (in your drawer), pick:wet:x-unknown (in your drawer)"
            % (HELD, LIST),
            "        pick:wet:x-many: " + owed,
            "        pick:wet:x-unknown: " + owed])
        self.assertTrue(lines[at + 7].startswith("  "), lines[at + 7])
        self.assertFalse([line for line in lines if line.startswith("      offers: pick:")])

    def test_a_need_with_nothing_to_say_has_no_line(self):
        lines = lines_of(with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [
            {"id": "odd", "does": "keep-time", "what": "quuxwobble"}, {"id": "wet", "does": "sense", "what": "soil-moisture"}]))
        self.assertFalse([line for line in lines if line.startswith("      odd:")])
        self.assertTrue([line for line in lines if line.startswith("      wet: ")])

    def test_now_is_one_line_of_two_sentences_at_the_parts_moment(self):
        now = [line for line in self.lines() if line.startswith("  NOW")]
        self.assertEqual(len(now), 1)
        self.assertTrue(now[0].startswith("  NOW (parts): 1 need has no part yet: wet. Pick a part for each, or ask Claude to set "
                                          "one aside."), now[0])

    def test_a_pick_with_notes_says_them_on_a_line_under_its_need_s_line_and_one_with_none_has_none(self):
        # P1180: the line holds the offer's notes as they are, its key first
        notes = ("Spark needs more facts about it: ask Claude.", "You may not have it: check your drawer.")
        offers = [Offer("pick:soil:x-a", "Pick “A” for soil", "Saves “A”.", (), None, "A", "to get", notes),
                  Offer("pick:soil:x-b", "Pick “B” for soil", "Saves “B”.", (), None, "B", "in your drawer")]
        phase = Phase("parts", None, "○", "you", [], offers, [PartsNeed("soil", [], [])])
        self.assertEqual(need_lines(phase), [
            "      soil: offers: pick:soil:x-a (to get), pick:soil:x-b (in your drawer)",
            "        pick:soil:x-a: Spark needs more facts about it: ask Claude. You may not have it: check your drawer."])


class FingerprintTest(FlowTest):
    """P829: the fingerprint is the sha256 of the offers and the three files a click changes, and of nothing else."""

    def test_show_prints_the_fingerprint_of_the_flow(self):
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", SOIL)
        said, _ = show(project)
        self.assertEqual(said["data"]["fingerprint"], fingerprint_of(project, read_flow(project)[0]))
        self.assertRegex(said["data"]["fingerprint"], "^[0-9a-f]{64}$")

    def test_it_changes_when_any_one_of_the_three_files_changes(self):
        for name in THREE_FILES:
            with self.subTest(name=str(name)):
                project = Path(tempfile.mkdtemp())
                for each in THREE_FILES:
                    (project / each).parent.mkdir(parents=True, exist_ok=True)
                    (project / each).write_text("{}")
                before = fingerprint_of(project, [])
                (project / name).write_text('{"a": 1}')
                self.assertNotEqual(fingerprint_of(project, []), before)

    def test_a_missing_file_that_becomes_empty_changes_it(self):
        for name in THREE_FILES:
            with self.subTest(name=str(name)):
                project = Path(tempfile.mkdtemp())
                before = fingerprint_of(project, [])
                (project / name).parent.mkdir(parents=True, exist_ok=True)
                (project / name).write_text("")
                self.assertNotEqual(fingerprint_of(project, []), before)

    def test_it_changes_when_the_drawer_count_in_an_offer_changes(self):
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", SOIL)
        before = show(project)[0]["data"]["fingerprint"]
        (self.home / "drawer" / "many.json").write_text(json.dumps({"schema": 1, "label": "a bag of probes", "count": 3, "is": {"part": "x-many"}}))
        after = show(project)[0]
        self.assertIn("Uses 1 of your 3 “A soil probe” for the soil.", offer_of(after, "pick:soil:x-many")["effect"])
        self.assertNotEqual(after["data"]["fingerprint"], before)

    def test_no_other_file_changes_it(self):
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", SOIL)
        before = show(project)[0]["data"]["fingerprint"]
        (project / "firmware").mkdir()
        (project / "firmware" / "main.py").write_text("print('ready')\n")
        (project / "README.md").write_text("notes\n")
        (project / ".spark" / "page-request.json").write_text("{}")
        self.assertEqual(show(project)[0]["data"]["fingerprint"], before)


class TheBlockersTest(FlowTest):
    """P993: the parts list is offered only when its own rule refuses nothing, and its refusal is said before the click."""

    def test_no_pick_offers_no_parts_list(self):
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", SOIL + [{"id": "board", "does": "compute", "what": "microcontroller"}])
        said, code = show(project)
        self.assertEqual((code, table(said)["requirements"]), (0, (NS, [])))
        self.assertEqual(says(said, "requirements"), ["no requirements.json yet", "board: pick one board — none is picked"])

    def test_a_pick_that_owes_only_its_simulation_stance_offers_the_parts_list_with_a_warning(self):
        # P996 (the PO, 2026-11-22): "The simulation step should not stop us if we want and can deploy directly."
        led = json.loads((ROOT / "parts" / "led-red-5mm.json").read_text())
        (self.home / "catalog" / "x-sim.json").write_text(json.dumps(dict({k: v for k, v in led.items() if k != "simulation"}, id="x-sim")))
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", BOARD + [
            {"id": "light", "does": "indicate", "what": "light", "pick": [{"part": "x-sim"}]}])
        said, code = show(project)
        self.assertEqual((code, table(said)["requirements"]), (0, (NS, ["requirements"])))
        self.assertEqual(says(said, "requirements"), [
            "no requirements.json yet",
            "Spark cannot simulate “Kingbright L-7113ID 5 mm red LED” for light yet. The parts list and the build go on, "
            "and a deploy asks your yes for firmware that no simulation tested."])

    def test_a_pick_with_a_broken_footprint_and_no_simulation_says_the_footprint(self):
        # P996 review (refuter): the owed simulation blocks nothing, so the page says the fault that does
        led = json.loads((ROOT / "parts" / "led-red-5mm.json").read_text())
        record = dict({k: v for k, v in led.items() if k != "simulation"}, id="x-sim", footprint=5)
        (self.home / "catalog" / "x-sim.json").write_text(json.dumps(record))
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", BOARD + [
            {"id": "light", "does": "indicate", "what": "light", "pick": [{"part": "x-sim"}]}])
        said, _ = show(project)
        self.assertEqual(table(said)["requirements"], ("problems", []))
        self.assertEqual(says(said, "requirements")[1][:44], "x-sim: footprint is 5, but a footprint is th")

    def test_a_pick_that_owes_a_fact_says_which_and_offers_no_parts_list(self):
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", BOARD + [
            {"id": "soil", "does": "sense", "what": "soil-moisture", "pick": [{"part": "x-many"}]}])
        said, code = show(project)
        self.assertEqual((code, table(said)["requirements"]), (1, ("problems", [])))
        self.assertEqual(says(said, "requirements"), [
            "no requirements.json yet",
            "“A soil probe” for soil still lacks what spark needs: needs, footprint, pin_order, pin_order_proof. "
            "Ask Claude how to fill it in."])
        now = said["data"]["guide"]["now"]
        self.assertEqual((now["phase"], now["offer"], now["says"]),
                         ("requirements", None, "The requirements phase has problems. Ask Claude to go through them with you."))

    def test_a_pick_stored_as_its_drawer_entry_is_named_with_its_need(self):
        # P993 review (refuter): the pick names the entry, the owed problem names its record
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", BOARD + [
            {"id": "soil", "does": "sense", "what": "soil-moisture", "pick": [{"entry": "many"}]}])
        self.assertEqual(says(show(project)[0], "requirements")[1],
                         "“A soil probe” for soil still lacks what spark needs: needs, footprint, pin_order, pin_order_proof. "
                         "Ask Claude how to fill it in.")

    def test_every_need_set_aside_offers_no_parts_list_and_is_not_started(self):
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [
            {"id": "soil", "does": "sense", "what": "soil-moisture", "aside": True},
            {"id": "wet", "does": "sense", "what": "soil-moisture", "aside": True}])
        said, code = show(project)
        self.assertEqual((code, table(said)["requirements"], said["data"]["guide"]["now"]["phase"]), (0, (NS, []), "parts"))

    def test_a_requirements_file_the_picks_cannot_give_has_no_offer(self):
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [
            {"id": "soil", "does": "sense", "what": "soil-moisture", "pick": [{"part": "x-many"}]}])
        (project / "requirements.json").write_text(json.dumps({"board": "xiao-esp32-c6", "parts": []}))
        said, _ = show(project)
        self.assertEqual(table(said)["requirements"], ("problems", []))
        self.assertEqual(says(said, "requirements"), [
            "board: pick one board — none is picked",
            "“A soil probe” for soil still lacks what spark needs: needs, footprint, pin_order, pin_order_proof. "
            "Ask Claude how to fill it in."])


class TheRunOnButtonLightTest(unittest.TestCase):
    """P829: on a copy of button-light with a scratch store, a real pick and a real parts list turn out of date only the
    phases their offers named."""

    def setUp(self):
        home = Path(tempfile.mkdtemp())
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": str(home)})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.project = Path(tempfile.mkdtemp()) / "bl"
        shutil.copytree(ROOT / "tests" / "data" / "breadboard" / "button-light", self.project)
        with_needs(self.project, [{"id": "brain", "does": "compute", "what": "control"},
                                  {"id": "button", "does": "input", "what": "button"},
                                  {"id": "light", "does": "indicate", "what": "light"}])

    def turned_stale(self, operation, values, key):
        """(the phases that turned stale when `operation` ran with `values`, the makes_stale of the offer `key` before)."""
        before = show(self.project)[0]
        result = run_operation(operation, values, FakeOutsideWorld(clock=FakeClock()))
        self.assertEqual(result.status(), OK, result.lines)
        after = show(self.project)[0]
        turned = {phase for phase, status in statuses(after).items() if status == STALE and statuses(before)[phase] != STALE}
        return turned, set(offer_of(before, key)["makes_stale"])

    def test_a_pick_and_a_parts_list_make_stale_only_what_their_offers_name(self):
        picks = [str(self.project), "brain=xiao-esp32-c6", "button=tactile-button", "light=led-red-5mm"]  # another board than the file names
        turned, named = self.turned_stale(PickParts(), {"project_and_picks": picks, "passed_over": NO_PASSED_OVER, "dry_run": False},
                                          "pick:brain:xiao-esp32-c6")
        self.assertEqual(turned, {"requirements"})
        self.assertLessEqual(turned, named)
        (self.project / "breadboard.md").write_text("# the sheet\n")
        (self.project / "dist" / "board" / "built-from.json").write_text(json.dumps({"requirements": json.loads((self.project / "requirements.json").read_text())}))
        BuildRecordStore(self.project, clock=FakeClock()).write({"status": OK, "stages": [{"name": "build", "status": OK}], "missing_facts": [],
                                                                "requirements": "requirements.json",
                                                                "requirements_sha256": sha256_of(self.project / "requirements.json")})
        turned, named = self.turned_stale(WriteRequirements(), {"project": str(self.project), "dry_run": False, "replies": None}, "requirements")
        self.assertEqual(turned, {"build", "breadboard"})
        self.assertLessEqual(turned, named)


class TheHandEditTest(unittest.TestCase):
    """P1140: after a hand edit of requirements.json, the phase and the guide's now say the file changed by hand, not that the
    picks changed. A file as spark wrote it says the picks changed; a file with no record, or one that cannot be read, names no cause."""

    PICKS = "requirements.json differs from what the picks give"
    EDITED = "requirements.json was changed by hand after spark last wrote it, and differs from what the picks give"
    PICKS_NOW = "Your picks changed. Ask Claude to write the parts list again."
    EDITED_NOW = ("The parts list was changed by hand. Writing it again keeps its parts and puts back what your picks give. "
                  "Ask Claude to write it again, or to change your picks first.")
    DIFFERS_NOW = "The parts list differs from what your picks give. Ask Claude to write it from your picks."

    def setUp(self):
        home = Path(tempfile.mkdtemp())
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": str(home)})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.project = Path(tempfile.mkdtemp()) / "bl"
        shutil.copytree(ROOT / "tests" / "data" / "breadboard" / "button-light", self.project)
        with_needs(self.project, [{"id": "brain", "does": "compute", "what": "control"},
                                  {"id": "button", "does": "input", "what": "button"},
                                  {"id": "light", "does": "indicate", "what": "light"}])
        self.pick("brain=xiao-esp32-c6", "button=tactile-button", "light=led-red-5mm")
        self.write()
        self.assertEqual(statuses(show(self.project)[0])["requirements"], "ok")

    def pick(self, *picks):
        result = run_operation(PickParts(), {"project_and_picks": [str(self.project), *picks], "passed_over": NO_PASSED_OVER, "dry_run": False},
                               FakeOutsideWorld(clock=FakeClock()))
        self.assertEqual(result.status(), OK, result.lines)

    def write(self):
        result = run_operation(WriteRequirements(), {"project": str(self.project), "dry_run": False, "replies": None}, FakeOutsideWorld(clock=FakeClock()))
        self.assertEqual(result.status(), OK, result.lines)

    def edit(self, **changes):
        file = self.project / "requirements.json"
        file.write_text(json.dumps(dict(json.loads(file.read_text()), **changes), indent=2))

    def said(self):
        envelope = show(self.project)[0]
        return says(envelope, "requirements")[0], statuses(envelope)["requirements"], envelope["data"]["guide"]["now"]

    def test_a_part_taken_out_by_hand_says_the_file_was_changed_by_hand(self):
        self.edit(parts=["tactile-button"])
        said = show(self.project)[0]
        self.assertEqual((table(said)["requirements"], marks(said)["requirements"], says(said, "requirements")[0]), (("stale", ["requirements"]), "↻", self.EDITED))

    def test_a_board_changed_by_hand_says_so_too(self):
        self.edit(board="firebeetle2-esp32s3")
        self.assertEqual(self.said()[:2], (self.EDITED, "stale"))

    def test_a_new_pick_after_the_parts_list_keeps_the_picks_line(self):
        self.pick("brain=firebeetle2-esp32s3")
        self.assertEqual(self.said()[:2], (self.PICKS, "stale"))

    def test_with_no_record_the_line_names_no_cause(self):
        self.edit(parts=["tactile-button"])
        (self.project / ".spark" / "requirements-origin.json").unlink()
        self.assertEqual(self.said()[:2], (self.PICKS, "stale"))

    def test_the_walk_s_hand_edit_says_so_in_now_and_never_that_the_picks_changed(self):
        self.edit(parts=["tactile-button"])
        envelope = show(self.project)[0]
        now = envelope["data"]["guide"]["now"]
        self.assertEqual((now["phase"], now["by"], now["says"], now["offer"]), ("requirements", ["claude"], self.EDITED_NOW, "requirements"))
        with contextlib.redirect_stdout(io.StringIO()) as out:
            flow.main(["show", "--project", str(self.project)])
        self.assertIn("The parts list was changed by hand", out.getvalue())
        self.assertNotIn("Your picks changed", out.getvalue())

    def test_writing_again_after_the_hand_edit_puts_back_the_pick_and_is_ok(self):
        self.edit(parts=["tactile-button"])
        self.write()
        self.assertEqual(self.said()[1], "ok")
        self.assertEqual(json.loads((self.project / "requirements.json").read_text())["parts"], ["tactile-button", "led-red-5mm"])
        self.assertIs(EntryOriginStore(self.project).is_as_written(json.loads((self.project / "requirements.json").read_text())), True)

    def test_a_new_pick_says_the_picks_changed(self):
        self.pick("brain=firebeetle2-esp32s3")
        said = self.said()
        self.assertEqual((said[1], said[2]["says"]), ("stale", self.PICKS_NOW))

    def test_no_record_or_one_that_cannot_be_read_says_no_cause(self):
        self.edit(parts=["tactile-button"])
        record = self.project / ".spark" / "requirements-origin.json"
        before = show(self.project)[1]
        record.unlink()
        for text in (None, "{not json"):
            with self.subTest(record=text):
                if text:
                    record.write_text(text)
                envelope, code = show(self.project)
                self.assertEqual((envelope["data"]["guide"]["now"]["says"], code), (self.DIFFERS_NOW, before))


class TheOfferStepTest(FlowTest):
    """P1030: each offer carries the core's NextStep that runs it: its op, an argv with the whole project path, and the
    store's env. A pick is the person's choice, so its step needs the person."""

    def steps_of(self, project):
        return {offer.key: offer.step for phase in read_flow(project)[0] for offer in phase.offers}

    def test_each_offer_of_a_real_project_carries_its_step(self):
        project = with_needs(a_built_project(), SOIL)
        steps, whole, env = self.steps_of(project), str(project.absolute()), {"SPARK_HOME": str(self.home.resolve())}
        self.assertEqual(steps["pick:soil:x-many"], NextStep("pick", ["--pick", whole, "soil=x-many"],
                                                             "The person's choice: “A soil probe” for the soil need", ("reads", "writes"),
                                                             False, True, env))
        self.assertEqual(steps["build"], NextStep("build-board", [str(project.absolute() / "requirements.json"), "--keep", whole],
                                                  "Build the board", ("reads", "runs", "writes"), False, None, env))
        self.assertEqual(steps["needs-drop:soil"], NextStep("needs-drop", ["--needs-drop", whole, "soil"], "Drop the soil need",
                                                            ("reads", "writes"), False, None, env))

    def test_a_relative_project_s_step_names_it_whole_so_no_name_reads_as_a_flag(self):
        project = with_needs(a_built_project(), SOIL)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(project.parent)
        steps = self.steps_of(project.name)
        self.assertEqual(steps["build"].argv[2], str(Path.cwd() / project.name))  # the folder as the process sees it, whole

    def test_each_step_parses_with_its_own_operation_to_the_values_the_page_ran_before(self):
        from platform_base.core.cli import values_of
        from spark.flow.run_request import STEP_OPERATIONS
        import parts
        project = with_needs(a_built_project(), SOIL)
        whole, steps = project.absolute(), self.steps_of(project)
        operations = dict(STEP_OPERATIONS, **{"needs-drop": parts.DropNeedFlag})
        self.assertEqual({key: values_of(operations[step.op](), step.argv) for key, step in steps.items() if key in
                          ("pick:soil:x-many", "build", "needs-drop:soil")},
                         {"pick:soil:x-many": ({"project_and_picks": [str(whole), "soil=x-many"], "passed_over": NO_PASSED_OVER, "owned": None, "dry_run": False, "seen": None}, False),
                          "build": ({"requirements": str(whole / "requirements.json"), "keep": whole, "sim_dir": None, "firmware": None}, False),
                          "needs-drop:soil": ({"project_and_need": [str(whole), "soil"], "dry_run": False}, False)})
        self.assertIs(values_of(PickParts(), steps["pick:soil:x-many"].argv)[0]["passed_over"], NO_PASSED_OVER)
        self.assertEqual({step.op: step.effects for step in steps.values()},
                         {op: tuple(operation.effects) for op, operation in operations.items() if op in ("pick", "build-board", "needs-drop")})

    def test_the_joined_step_of_three_picks_is_the_pick_of_their_pairs_with_pick_parts_s_op_and_effects(self):
        """P1067: the page's Send of several picks runs one step, built through `picks_step` from the offers' own steps."""
        from platform_base.core.cli import values_of
        from spark.flow import offer_steps
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", SOIL)
        steps = [offer_steps.pick_step(project, need, pick_id, name) for need, pick_id, name in
                 (("soil", "x-many", "A soil probe"), ("light", "led-red-5mm", "Red LED"), ("board", "xiao-esp32-c6", "XIAO"))]
        joined = offer_steps.joined_picks(steps)
        self.assertEqual(joined, offer_steps.picks_step(project, ["soil=x-many", "light=led-red-5mm", "board=xiao-esp32-c6"],
                                                        "; ".join(step.why for step in steps)))
        self.assertEqual((joined.op, joined.effects), (PickParts.name, tuple(PickParts.effects)))
        self.assertEqual(values_of(PickParts(), joined.argv)[0]["project_and_picks"],
                         [str(project.absolute()), "soil=x-many", "light=led-red-5mm", "board=xiao-esp32-c6"])

    def test_the_parts_list_step_parses_with_its_own_operation(self):
        from platform_base.core.cli import values_of
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", BOARD)
        step = self.steps_of(project)["requirements"]
        self.assertEqual((step.op, step.effects, values_of(WriteRequirements(), step.argv)),
                         ("requirements", tuple(WriteRequirements.effects), ({"project": str(project.absolute()), "dry_run": False, "seen": None, "replies": None, "reply": None}, False)))

    def test_a_parts_phase_with_one_pick_offer_names_it_as_the_now_offer_and_with_two_none(self):
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", SOIL)
        self.assertEqual((show(project)[0]["data"]["guide"]["now"]["phase"], show(project)[0]["data"]["guide"]["now"]["offer"]), ("parts", None))
        for kind, name in (("catalog", "x-unknown"), ("drawer", "unknown")):
            (self.home / kind / (name + ".json")).unlink()
        said = show(project)[0]
        self.assertEqual((offers(said, "parts"), said["data"]["guide"]["now"]["offer"]), (["pick:soil:x-many"], "pick:soil:x-many"))

    def test_a_breadboard_now_names_no_offer_and_its_page_line_carries_no_key(self):
        from spark.flow.page_file import FlowPageStore, write_page
        project = a_built_project()
        (project / "breadboard.md").unlink()
        said = show(project)[0]
        self.assertEqual((said["data"]["guide"]["now"]["phase"], said["data"]["guide"]["now"]["offer"], offers(said, "build")),
                         ("breadboard", None, ["build"]))
        write_page(project, store=FlowPageStore())
        page = (project / "page.html").read_text(encoding="utf-8")  # P1062: the NOW box, its NEXT line with no key
        self.assertIn("<p><strong>NOW (breadboard), by ", page)
        self.assertIn('<p class="next"><strong>NEXT</strong> ', page)

    def a_hand_written_project(self):
        project = Path(tempfile.mkdtemp()) / "bl"
        shutil.copytree(ROOT / "tests" / "data" / "breadboard" / "button-light", project)
        return project

    def test_show_s_next_holds_the_now_offer_s_step_raw_while_data_is_masked(self):
        project = self.a_hand_written_project()
        said, _ = show(project)
        self.assertEqual((said["data"]["stands_at"], said["data"]["guide"]["now"]["offer"]), ("build", "build"))
        self.assertEqual(said["next"], [{"op": "build-board", "argv": [str(project.absolute() / "requirements.json"), "--keep", str(project.absolute())],
                                         "why": "Build the board", "effects": ["reads", "runs", "writes"], "needs_yes": False,
                                         "env": {"SPARK_HOME": str(self.home.resolve())}}])
        self.assertNotIn(str(project), json.dumps(said["data"]))

    def test_show_s_next_is_empty_at_the_idea_which_names_no_step(self):
        empty = Path(tempfile.mkdtemp()) / "plant-alarm"
        empty.mkdir()
        said, _ = show(empty)
        self.assertEqual((said["data"]["guide"]["now"]["phase"], said["next"]), ("idea", []))

    def test_show_s_text_starts_with_the_guide_s_lines_and_no_stands_at_line(self):
        lines = lines_of(self.a_hand_written_project())
        self.assertEqual(lines[:3], ["  NOW (build): Ask Claude in the chat to build the board. It takes seconds and costs nothing. [build]",
                                      "  DONE: requirements (no needs or picks behind it)",
                                      "  LATER: breadboard, firmware, simulate, deploy"])
        self.assertFalse([line for line in lines if "stands at" in line])

    def test_show_s_text_says_why_there_is_no_simulation_and_what_is_set_aside(self):
        project = a_project_built_with_no_simulation()
        with_needs(project, [{"id": "soil", "does": "sense", "what": "soil-moisture", "aside": True}])
        lines = lines_of(project)
        at = lines.index("  " + NO_MODEL)  # the page's order, then the first phase line
        self.assertEqual(lines[at:at + 3][:2], ["  " + NO_MODEL, "  SET ASIDE: soil"])
        self.assertIn("idea:", lines[at + 2])

    def test_show_prints_the_same_simulation_line_as_the_page(self):
        """P1209 (D5): show's text line is "  " + data.guide.simulation.line, and the page's guide section holds the same text."""
        from spark.firmware.firmware_check import INPUTS
        from spark.firmware.project_secrets import is_secret_path
        from spark.flow.page_file import FlowPageStore, write_page
        from spark.records.check_record import CheckRecordStore
        project = a_firmware(a_project_built_with_no_simulation())
        CheckRecordStore(project, "check-firmware", leave_out=is_secret_path).save(
            INPUTS, "2026-11-27T02:10:00+01:00", {"status": "ok", "data": {}, "lines": ["imports: 0 of 0 imported", "tests: none (no tests/ folder)"]})
        line = show(project)[0]["data"]["guide"]["simulation"]["line"]
        self.assertTrue(line.startswith("Free checks, ") and line.endswith(NO_MODEL), line)
        self.assertIn("  " + line, lines_of(project))
        self.assertNotIn("  " + NO_MODEL, lines_of(project))  # one line, not two
        write_page(project, store=FlowPageStore())
        section = (project / "page.html").read_text(encoding="utf-8").split('<section id="guide">')[1].split("</section>")[0]
        self.assertIn('<p class="muted">%s</p>' % line, section)

    def test_show_of_a_record_with_a_line_that_is_no_text_exits_0_and_says_not_checked(self):
        """The review (A1, R12): a record's reader never raises, so `"lines": [1]` never crashes show or the page."""
        from spark.firmware.firmware_check import INPUTS
        from spark.records.check_record import CheckRecordStore
        project = a_firmware(a_project_built_with_no_simulation_now())  # a build recorded ok: show exits 0
        records = CheckRecordStore(project, "check-firmware")
        records.save(INPUTS, "2026-11-27T02:10:00+01:00", {"status": "ok", "data": {}, "lines": ["imports: 1 of 1 imported"]})
        records.path.write_text(json.dumps(dict(json.loads(records.path.read_text()), lines=[1])))
        said, code = show(project)
        simulation = said["data"]["guide"]["simulation"]
        self.assertEqual((code, simulation["check"]["state"], simulation["grey"]), (0, "not-checked", False))
        self.assertTrue(simulation["line"].startswith("Free checks: the check record is of another shape"), simulation["line"])
        self.assertIn("  " + simulation["line"], lines_of(project))

    def test_the_offers_in_data_keep_their_six_keys_and_no_step(self):
        said, _ = show(with_needs(a_built_project(), SOIL))
        self.assertEqual({tuple(offer) for phase in said["data"]["phases"] for offer in phase["offers"]},
                         {("key", "label", "effect", "makes_stale", "part", "have", "notes", "own_part")})

    def test_a_pick_offer_in_data_names_its_part_and_every_other_offer_null(self):
        """P1067 (D22: each fact on the page is in show): the page labels a pick's radio by its part."""
        said, _ = show(with_needs(a_built_project(), SOIL))
        parts = {offer["key"]: offer["part"] for phase in said["data"]["phases"] for offer in phase["offers"]}
        self.assertEqual(parts["pick:soil:x-many"], "A soil probe")
        self.assertEqual({key: part for key, part in parts.items() if not key.startswith("pick:")},
                         {key: None for key in parts if not key.startswith("pick:")})
        self.assertIn("build", parts)


def a_simulate_now(project, *scenarios):
    """`project` with firmware/, sim/wokwi.toml and an image no run tested, and the scenario files `scenarios` by name."""
    project = an_image(a_firmware(project))
    for name in scenarios:
        (project / "sim" / "scenarios").mkdir(exist_ok=True)
        (project / "sim" / "scenarios" / name).write_text("name: %s\n" % name)
    return project


def now_line(project):
    """The NOW line of `flow.py show`'s text."""
    return next(line for line in lines_of(project) if line.startswith("  NOW ("))


class TheNextOnlyStepTest(FlowTest):
    """P1034: a now phase with no offer names its step in `next`: the simulate its scenario runs (or the build while
    sim/wokwi.toml is missing), the deploy its look. The firmware names none. Each step is next-only: no page button
    runs it, and the NOW line ends with `[next: <op>]`, with `, needs you` for a step that needs the person."""

    def env(self):
        return {"SPARK_HOME": str(self.home.resolve())}

    def scenario_step(self, project, scenario, why=SCENARIO_WHY):
        return {"op": "run-scenario", "argv": [scenario, "--project", str(project.absolute())], "why": why,
                "effects": ["reads", "runs", "writes"], "needs_yes": False, "needs_person": True, "env": self.env()}

    def test_a_firmware_now_names_no_step_because_main_py_is_not_written_yet(self):
        for project in (a_project_built_with_no_simulation(), a_built_project()):
            with self.subTest(project=project):
                said, _ = show(project)
                self.assertEqual((said["data"]["guide"]["now"]["phase"], said["next"]), ("firmware", []))
                self.assertNotIn("[next:", now_line(project))

    def test_a_simulate_now_names_each_scenario_run_and_needs_the_person(self):
        from platform_base.core.cli import values_of
        from spark.firmware.firmware_scenario import RunScenario
        project = self.a_designed(a_simulate_now(a_built_project(), "b.scenario.yaml", "a.scenario.yaml"))
        said, _ = show(project)
        self.assertEqual(said["data"]["guide"]["now"]["phase"], "simulate")
        self.assertEqual(said["next"][1:], [self.scenario_step(project, "sim/scenarios/%s.scenario.yaml" % name) for name in "ab"])
        self.assertEqual(said["next"][0]["op"], "check-firmware")  # P1738: the free step comes first, the paid runs after it
        parsed = [values_of(RunScenario(), step["argv"])[0] for step in said["next"][1:]]
        self.assertEqual([(values["scenario"], values["project"]) for values in parsed],
                         [("sim/scenarios/%s.scenario.yaml" % name, project.absolute()) for name in "ab"])
        self.assertTrue(now_line(project).endswith(" [next: check-firmware]"), now_line(project))

    def test_with_no_scenario_the_step_names_the_placeholder_and_claude_writes_it_first(self):
        project = self.a_designed(a_simulate_now(a_built_project()))
        said = show(project)[0]
        self.assertEqual(said["next"][1:], [self.scenario_step(project, SCENARIO_PLACEHOLDER, SCENARIO_FIRST_WHY)])
        self.assertEqual(said["next"][0]["op"], "check-firmware")
        self.assertEqual((said["data"]["guide"]["now"]["by"], said["data"]["guide"]["now"]["says"]), (["claude", "your terminal"],
                         "No scenario is written yet. Test the firmware for free first: ask Claude to run the free checks, to make the image and "
                         "to look at the board. Or ask Claude to write a scenario first, then for the scenario command, and run it in your "
                         "terminal. It uses Wokwi CI minutes."))

    def test_with_a_scenario_the_now_sentence_asks_for_the_scenario_command(self):
        said = show(a_simulate_now(a_built_project(), "a.scenario.yaml"))[0]
        self.assertEqual(said["data"]["guide"]["now"]["says"],
                         FREE_PATH_SAYS)

    def test_a_simulate_with_its_toml_and_no_image_names_the_scenario_run_which_makes_the_image(self):
        project = a_firmware(a_built_project())
        (project / "sim").mkdir()
        (project / "sim" / "wokwi.toml").write_text('[wokwi]\nversion = 1\nfirmware = "image.bin"\n')
        said, _ = show(project)
        self.assertEqual((statuses(said)["simulate"], said["data"]["guide"]["now"]["phase"]), ("not-started", "simulate"))
        self.assertEqual([step["op"] for step in said["next"]], ["check-design", "check-firmware", "run-scenario"])
        self.assertEqual(said["next"][2:], [self.scenario_step(project, SCENARIO_PLACEHOLDER, SCENARIO_FIRST_WHY)])

    def test_firmware_changed_after_a_passed_run_names_the_scenario_run_again(self):
        project = a_run(an_image(a_firmware(a_built_project())), "passed")
        os.utime(project / "firmware" / "main.py", (1_700_007_200, 1_700_007_200))
        said, _ = show(project)
        self.assertEqual((said["data"]["guide"]["now"]["phase"], [step["op"] for step in said["next"]]),
                         ("simulate", ["check-design", "check-firmware", "run-scenario"]))

    def a_designed(self, project, status="ok", at="2026-11-27T02:09:00+01:00", data=None):
        """`project` with a current check-design record of `status` and `data` (P1790, P1795)."""
        CheckRecordStore(project, "check-design").save(["requirements.json"], at, {"status": status, "data": data or {}, "lines": ["5 check(s) found nothing"]})
        return project

    def a_checked(self, project):
        """`project` with a current check-firmware record that says ok, and a current check-design record (P1790)."""
        from spark.firmware.firmware_check import INPUTS
        from spark.firmware.project_secrets import is_secret_path
        CheckRecordStore(project, "check-firmware", leave_out=is_secret_path).save(
            INPUTS, "2026-11-27T02:10:00+01:00", {"status": "ok", "data": {}, "lines": ["imports: 1 of 1 imported"]})
        return self.a_designed(project)

    def test_the_free_step_is_the_first_of_the_checks_the_image_and_the_dry_run_that_is_not_done_yet(self):
        # P1738: no current ok record gives the checks, a current one with no image gives the image (made into the name sim/wokwi.toml
        # gives, in sim/), and the image and the record both current give the deploy's dry run with --no-simulation
        from platform_base.core.cli import values_of
        from spark.bench.deploy_image import DeployImage
        from spark.firmware.firmware_check import CheckFirmware
        from spark.firmware.make_flash_image import MakeFlashImage
        unchecked = self.a_designed(a_simulate_now(a_built_project(), "a.scenario.yaml"))
        first = show(unchecked)[0]["next"][0]
        self.assertEqual((first["op"], first["effects"], first["needs_person"], values_of(CheckFirmware(), first["argv"])[0]["project"]),
                         ("check-firmware", ["reads", "runs", "writes"], False, unchecked.absolute()))
        noimage = a_firmware(a_built_project())
        (noimage / "sim").mkdir()
        (noimage / "sim" / "wokwi.toml").write_text('[wokwi]\nversion = 1\nfirmware = "image.bin"\n')
        said, _ = show(self.a_checked(noimage))
        image = said["next"][0]
        self.assertEqual((image["op"], image["effects"], image.get("needs_person"), image["why"], image["env"]),
                         ("flash-image", ["reads", "writes"], None, "Make the flash image of firmware/ as it is now. It costs nothing and touches no board.", self.env()))
        values = values_of(MakeFlashImage(), image["argv"])[0]
        self.assertEqual((values["project"], values["files"], values["output"]),
                         (noimage.resolve(), noimage.resolve() / "firmware", noimage.resolve() / "sim" / "image.bin"))
        self.assertEqual([step["op"] for step in said["next"]], ["flash-image", "run-scenario"])
        done = self.a_checked(a_simulate_now(a_built_project(), "a.scenario.yaml"))
        said, _ = show(done)
        look = said["next"][0]  # a dry run writes no record, so once the checks and the image stand the look comes first, never the same dry run again
        self.assertEqual((look["op"], look["argv"], look["needs_person"]), ("look", ["--project", str(done.absolute()), "--no-simulation"], True))
        dry = said["next"][1]
        self.assertEqual((dry["op"], dry["effects"], dry.get("needs_person"), dry["needs_yes"], dry["why"]),
                         ("deploy", ["reads", "runs"], None, False,
                          "The deploy's dry run with no simulation: it reads, and it runs the compile check of firmware/ here. It checks the plan "
                          "before the board is plugged in, and flashes nothing."))
        values = values_of(DeployImage(), dry["argv"])[0]
        self.assertEqual((values["project"], values["no_simulation"], values["dry_run"], values["token"]), (done.absolute(), True, True, None))
        self.assertEqual([step["op"] for step in said["next"]], ["look", "deploy", "run-scenario"])
        self.assertTrue(now_line(done).endswith(" [next: look, needs you]"), now_line(done))

    def test_the_design_step_is_first_until_a_current_check_design_record_stands_P1790(self):
        from spark.checks.check_design import CheckDesign
        from platform_base.core.cli import values_of
        project = a_simulate_now(a_built_project(), "a.scenario.yaml")
        first = show(project)[0]["next"][0]
        self.assertEqual((first["op"], first["effects"], first["needs_person"], first["needs_yes"], str(values_of(CheckDesign(), first["argv"])[0]["project"])),
                         ("check-design", ["reads", "writes"], False, False, str(project.absolute())))
        self.assertEqual([step["op"] for step in show(self.a_designed(project))[0]["next"]], ["check-firmware", "run-scenario"])
        from spark.flow.page_words import STEP_LABEL
        self.assertEqual(STEP_LABEL["check-design"], "Check the design")

    def test_a_check_design_record_older_than_its_inputs_keeps_the_design_step_P1790(self):
        project = self.a_designed(a_simulate_now(a_built_project(), "a.scenario.yaml"))
        record = project / ".spark" / "check-design.json"
        kept = json.loads(record.read_text())
        record.write_text(json.dumps(dict(kept, inputs_sha256={"requirements.json": "0" * 64})))  # the inputs no longer hash to it: older
        self.assertEqual([step["op"] for step in show(project)[0]["next"]], ["check-design", "check-firmware", "run-scenario"])

    PROBLEM = {"problems": 1, "first_part": "U1", "first_check": "rules-vs-netlist"}
    PROBLEM_PAGE = "The design checks found 1 problem, in U1. Press Check the design to read it, fix it, and run the checks again."
    PROBLEM_CHAT = "The design checks found 1 problem, in U1. In Claude Code, Claude fixes it and runs the checks again."

    def now_of(self, project):
        return show(project)[0]["data"]["guide"]["now"]

    def test_after_a_problem_the_design_step_stays_first_until_the_free_checks_pass_P1795(self):
        project = self.a_designed(a_simulate_now(a_built_project(), "a.scenario.yaml"), "problems", data=self.PROBLEM)
        self.assertEqual([step["op"] for step in show(project)[0]["next"]], ["check-design", "check-firmware", "run-scenario"])
        said = self.now_of(project)
        self.assertEqual((said["design_checks_on_page"], said["design_checks"]), (self.PROBLEM_PAGE, self.PROBLEM_CHAT))
        self.assertNotIn("Press", said["design_checks"])  # the chat holds no page words

    def test_after_a_problem_and_passed_free_checks_the_step_is_the_next_and_the_line_asks_claude_P1795(self):
        project = self.a_designed(self.a_checked(a_simulate_now(a_built_project(), "a.scenario.yaml")), "problems", data=self.PROBLEM)
        self.assertEqual([step["op"] for step in show(project)[0]["next"]], ["look", "deploy", "run-scenario"])
        said = self.now_of(project)
        self.assertEqual((said["design_checks_on_page"], said["design_checks"]), (self.PROBLEM_CHAT, self.PROBLEM_CHAT))

    def test_firmware_changed_after_its_checks_passed_brings_the_design_step_back_first_P1795(self):
        project = self.a_designed(self.a_checked(a_simulate_now(a_built_project(), "a.scenario.yaml")), "problems", data=self.PROBLEM)
        (project / "firmware" / "main.py").write_text("print('changed after the free checks')\n")  # the record hashes its inputs: it reads older
        self.assertEqual(show(project)[0]["next"][0]["op"], "check-design")
        self.assertEqual(self.now_of(project)["design_checks_on_page"], self.PROBLEM_PAGE)

    def test_a_problems_record_on_a_firmware_or_deploy_now_asks_claude_not_the_button_P1795(self):
        firmware = self.a_designed(a_built_project(), "problems", data=self.PROBLEM)
        self.assertEqual(self.now_of(firmware)["phase"], "firmware")
        self.assertEqual(self.now_of(firmware)["design_checks_on_page"], self.PROBLEM_CHAT)
        self.assertNotIn("Press", self.now_of(firmware)["design_checks_on_page"])

    def test_the_line_does_not_say_press_where_the_free_steps_are_not_given_P1795(self):
        nosim = self.a_designed(a_firmware(a_built_project()), "problems", data=self.PROBLEM)  # no sim files: the build is the step
        failed = self.a_designed(a_run(an_image(a_firmware(a_built_project())), "failed"), "problems", data=self.PROBLEM)  # a failed run: no step
        for project in (nosim, failed):
            with self.subTest(project=project):
                said = show(project)[0]
                self.assertNotIn("check-design", [step["op"] for step in said["next"]])
                self.assertEqual(said["data"]["guide"]["now"]["design_checks_on_page"], self.PROBLEM_CHAT)

    BLIND = {"could_not_look": 1, "first_part": "firebeetle2-esp32c6", "first_check": "vendor-truth"}
    BLIND_CHAT = "1 design check could not look, for firebeetle2-esp32c6, so the design is not fully checked yet. In Claude Code, Claude helps you fix it."
    BLIND_PAGE = ("1 design check could not look, for firebeetle2-esp32c6, so the design is not fully checked yet. "
                  "Press Check the design to read why. In Claude Code, Claude helps you fix it.")

    def test_after_a_check_could_not_look_the_design_step_stays_first_and_the_line_names_the_part_P1827(self):
        project = self.a_designed(a_simulate_now(a_built_project(), "a.scenario.yaml"), "could-not-run", data=self.BLIND)
        self.assertEqual([step["op"] for step in show(project)[0]["next"]][:2], ["check-design", "check-firmware"])
        said = self.now_of(project)
        self.assertEqual((said["design_checks_on_page"], said["design_checks"]), (self.BLIND_PAGE, self.BLIND_CHAT))
        self.assertNotIn("Press", said["design_checks"])  # the chat holds no page words

    def test_after_a_check_could_not_look_and_passed_free_checks_the_step_is_the_next_P1827(self):
        project = self.a_designed(self.a_checked(a_simulate_now(a_built_project(), "a.scenario.yaml")), "could-not-run", data=self.BLIND)
        self.assertEqual([step["op"] for step in show(project)[0]["next"]], ["look", "deploy", "run-scenario"])
        said = self.now_of(project)
        self.assertEqual((said["design_checks_on_page"], said["design_checks"]), (self.BLIND_CHAT, self.BLIND_CHAT))

    def test_a_could_not_look_record_on_a_firmware_or_deploy_now_asks_claude_not_the_button_P1827(self):
        firmware = self.a_designed(a_built_project(), "could-not-run", data=self.BLIND)
        self.assertEqual(self.now_of(firmware)["phase"], "firmware")
        self.assertEqual(self.now_of(firmware)["design_checks_on_page"], self.BLIND_CHAT)

    def test_the_could_not_look_line_does_not_say_press_where_the_free_steps_are_not_given_P1827(self):
        nosim = self.a_designed(a_firmware(a_built_project()), "could-not-run", data=self.BLIND)
        failed = self.a_designed(a_run(an_image(a_firmware(a_built_project())), "failed"), "could-not-run", data=self.BLIND)
        for project in (nosim, failed):
            with self.subTest(project=project):
                said = show(project)[0]
                self.assertNotIn("check-design", [step["op"] for step in said["next"]])
                self.assertEqual(said["data"]["guide"]["now"]["design_checks_on_page"], self.BLIND_CHAT)

    OPEN_CHAT = ("1 question that spark asked may still wait on a reply: project.name (in .spark/research-replies.json). "
                 "Ask Claude to run the step that asked it again: its answer says who answers it and where.")
    OPEN_PAGE = "A question that spark asked may still wait on your reply. In Claude Code, Claude runs the step that asked it again and answers it with you."

    def with_replies(self, project, replies):
        """`project` with a replies file: `replies` is the `replies` object, or the text of a file that is no JSON."""
        (project / ".spark").mkdir(exist_ok=True)
        (project / ".spark" / "research-replies.json").write_text(replies if isinstance(replies, str) else json.dumps({"replies": replies}))
        return project

    def test_a_null_in_the_replies_file_names_its_key_in_the_chat_and_none_on_the_page_P1118(self):
        now = self.now_of(self.with_replies(a_built_project(), {"project.name": {"value": None, "note": "", "cites": None}}))
        self.assertEqual((now["open_questions"], now["open_questions_on_page"]), (self.OPEN_CHAT, self.OPEN_PAGE))
        self.assertNotIn("project.name", now["open_questions_on_page"])

    def test_two_nulls_give_the_plural_and_name_both_P1118(self):
        now = self.now_of(self.with_replies(a_built_project(), {"project.name": None, "header.soldered": {"value": None}}))
        self.assertEqual(now["open_questions"], "2 questions that spark asked may still wait on a reply: project.name, header.soldered (in .spark/research-replies.json). "
                                                "Ask Claude to run the steps that asked them again: each answer says who answers it and where.")
        self.assertTrue(now["open_questions_on_page"].startswith("Questions that spark asked may still wait on your reply."), now["open_questions_on_page"])

    def test_a_filled_key_and_no_file_give_no_open_question_P1118(self):
        self.assertNotIn("open_questions", self.now_of(self.with_replies(a_built_project(), {"project.name": "Lamp"})))
        self.assertNotIn("open_questions", self.now_of(a_built_project()))

    def test_a_replies_file_that_cannot_be_read_says_so_and_is_never_silent_P1118(self):
        now = self.now_of(self.with_replies(a_built_project(), "{not json"))
        self.assertEqual(now["open_questions"], "spark's replies file .spark/research-replies.json cannot be read, so a question it asked may wait unseen. Ask Claude to read why.")
        self.assertNotIn(".spark", now["open_questions_on_page"])

    def test_a_used_removal_answer_and_a_null_name_of_a_named_project_are_no_open_question_P1118(self):
        # `clear` sets each `requirements.` key back to null after use; init's null `project.name` stays when the name came through --answers
        used = self.with_replies(a_built_project(), {"requirements.remove_entries.abc": {"value": None}})
        self.assertNotIn("open_questions", self.now_of(used))
        named = self.with_replies(a_built_project(), {"project.name": {"value": None}})
        (named / ".spark" / "project.json").write_text(json.dumps({"name": "Lamp"}))
        self.assertNotIn("open_questions", self.now_of(named))

    def test_the_text_view_prints_the_open_question_as_its_own_line_and_never_joins_the_now_line_P1118(self):
        project = self.with_replies(a_built_project(), {"project.name": {"value": None}})
        lines = lines_of(project)
        self.assertIn("  " + self.OPEN_CHAT, lines)
        self.assertNotIn(self.OPEN_CHAT, now_line(project))
        self.assertNotIn(self.OPEN_CHAT, "\n".join(lines_of(a_built_project())))

    def test_the_page_draws_the_open_question_in_the_now_box_with_the_page_words_and_no_key_P1118(self):
        project = self.with_replies(a_built_project(), {"project.name": {"value": None}})
        write_page(project)
        text = (project / "page.html").read_text()
        self.assertIn('<p class="open-questions">%s</p>' % html.escape(self.OPEN_PAGE), text)
        self.assertNotIn("project.name", text.split('class="open-questions"')[1].split("</p>")[0])
        other = a_built_project()
        write_page(other)
        self.assertNotIn('class="open-questions"', (other / "page.html").read_text())

    def test_init_with_ask_name_leaves_a_question_that_show_names_P1118(self):
        import init_project
        root = Path(tempfile.mkdtemp())
        with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            code = init_project.main(["--project", str(root), "--ask-name", "--json"])
        self.assertEqual(code, 2)
        envelope = show(root)[0]
        self.assertEqual(envelope["data"]["guide"]["now"]["open_questions"], self.OPEN_CHAT)

    def test_the_simulate_now_asks_for_the_button_and_the_other_phases_ask_claude_P1790(self):
        from spark.flow.page_words import DESIGN_PRESS_ON_PAGE
        said = show(a_simulate_now(a_built_project(), "a.scenario.yaml"))[0]["data"]["guide"]["now"]
        self.assertTrue(said["design_checks_on_page"].endswith(DESIGN_PRESS_ON_PAGE), said["design_checks_on_page"])
        self.assertTrue(said["design_checks"].endswith("Ask Claude to run the design checks."), said["design_checks"])

    def test_an_image_older_than_the_firmware_names_the_image_step_after_a_current_check(self):
        project = self.a_checked(a_simulate_now(a_built_project(), "a.scenario.yaml"))
        os.utime(project / "firmware" / "main.py", (1_700_007_200, 1_700_007_200))
        self.assertEqual(show(project)[0]["data"]["guide"]["now"]["says"], "Your firmware changed after the image. Ask Claude to make the image again, then run the scenario.")
        self.assertEqual([step["op"] for step in show(self.a_checked(project))[0]["next"]], ["flash-image", "run-scenario"])

    def test_an_image_the_toml_cannot_name_leaves_the_scenario_run_alone_after_the_checks(self):
        from spark.flow import phase_steps
        project = self.a_checked(a_firmware(a_project_built_with_no_simulation()))
        (project / "sim").mkdir()
        (project / "sim" / "wokwi.toml").write_text('[wokwi]\nversion = 1\nfirmware = 42\n')
        self.assertEqual(phase_steps.free_steps(project, None), [])

    def test_a_deploy_that_saw_ready_on_an_image_no_run_tested_closes_the_simulate(self):
        # P1738: the guide leaves the simulate once the deploy is ok on the image now, though no run tested it
        project = a_board_log(a_simulate_now(a_built_project(), "a.scenario.yaml"), "ready seen", SEEN_SENTENCE)
        said, _ = show(project)
        self.assertEqual((statuses(said)["deploy"], said["data"]["guide"]["now"], said["next"]), ("ok", None, []))
        self.assertEqual(said["data"]["guide"]["no_open_phase"], "Nothing is waiting on you: the last deploy started the image this project holds now. Tell Claude what to change next.")

    def test_a_run_that_failed_on_an_image_a_deploy_saw_ready_on_keeps_the_simulate_open(self):
        project = a_board_log(a_run(an_image(a_firmware(a_built_project())), "failed"), "ready seen", SEEN_SENTENCE)
        self.assertEqual(show(project)[0]["data"]["guide"]["now"]["phase"], "simulate")

    def test_a_failed_run_and_a_simulate_with_problems_name_no_step(self):
        failed = a_run(an_image(a_firmware(a_built_project())), "failed")
        problems = a_firmware(a_project_built_with_no_simulation())
        (problems / "sim").mkdir()
        (problems / "sim" / "wokwi.toml").write_text('[wokwi]\nversion = 1\nfirmware = 42\n')
        for project in (failed, problems):
            with self.subTest(project=project):
                said, _ = show(project)
                self.assertEqual((said["data"]["guide"]["now"]["phase"], said["next"]), ("simulate", []))
                self.assertNotIn("[next:", now_line(project))

    def test_a_simulate_with_no_sim_files_names_the_build_in_its_sentence_and_its_step(self):
        project = a_firmware(a_built_project())
        said, _ = show(project)
        whole = str(project.absolute())
        self.assertEqual(said["data"]["guide"]["now"], {"phase": "simulate", "by": ["claude"], "says": SIM_FILES_NOW, "offer": None,
                                                        "chat_offer": None, "needs": [], "steps": None, "changes": None, "with_wiring": False, "command": None, "no_command": None, "button_says": None, "heading": "NOW (simulate), by claude", "heading_on_page": "NOW (simulate)", "says_on_page": "No simulation files yet (sim/wokwi.toml). Build the board again with the button below. It takes seconds and costs nothing.",
                                                        "design_checks": DESIGN_NOW, "design_checks_on_page": DESIGN_NOW_PAGE})
        self.assertEqual(said["next"], [{"op": "build-board", "argv": [str(project.absolute() / "requirements.json"), "--keep", whole],
                                         "why": "Build the board", "effects": ["reads", "runs", "writes"], "needs_yes": False,
                                         "env": self.env()}])
        self.assertTrue(now_line(project).endswith(" [next: build-board]"), now_line(project))

    def test_a_deploy_now_names_the_look_for_the_person(self):
        from spark.bench.look_at_board import LookAtBoard
        from platform_base.core.cli import values_of
        project = a_run(an_image(a_firmware(a_built_project())), "passed")
        said, _ = show(project)
        self.assertEqual(said["data"]["guide"]["now"]["phase"], "deploy")
        self.assertEqual(said["next"], [{"op": "look", "argv": ["--project", str(project.absolute())], "why": LOOK_WHY, "effects": [],
                                         "needs_yes": False, "needs_person": True, "env": self.env()}])
        values = values_of(LookAtBoard(), said["next"][0]["argv"])[0]
        self.assertEqual((str(values["project"]), values["no_simulation"]), (str(project.absolute()), False))
        self.assertTrue(now_line(project).endswith(" [next: look, needs you]"), now_line(project))

    def test_a_deploy_with_no_simulation_names_the_look_with_no_simulation(self):
        for project in (a_firmware(a_project_built_with_no_simulation()), an_image(a_firmware(a_project_built_with_no_simulation()))):
            with self.subTest(project=project):
                said, _ = show(project)
                self.assertEqual((said["data"]["guide"]["now"]["phase"], [step["argv"] for step in said["next"]]),
                                 ("deploy", [["--project", str(project.absolute()), "--no-simulation"]]))

    def open_needs(self, *ids):
        return with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [{"id": one, "does": "sense", "what": "soil-moisture"} for one in ids])

    def test_a_parts_now_with_open_needs_and_no_one_offer_names_one_pick_with_a_part_per_need(self):
        # P1141: two open needs give two pick offers, so the now names no offer (`job_offer`) and the parts phase its own step
        from platform_base.core.cli import values_of
        from spark.design.pick_parts import PickParts
        from spark.flow.flow_codes import PICK_OPEN_WHY
        from spark.flow.phase_steps import PART_PLACEHOLDER
        project = self.open_needs("soil", "wet")
        said, _ = show(project)
        self.assertEqual((said["data"]["guide"]["now"]["phase"], said["data"]["guide"]["now"]["offer"]), ("parts", None))
        self.assertEqual(said["next"], [{"op": "pick", "argv": ["--pick", str(project.absolute()), "soil=<part>", "wet=<part>"],
                                         "why": PICK_OPEN_WHY, "effects": ["reads", "writes"], "needs_yes": False, "needs_person": True,
                                         "env": self.env()}])
        self.assertEqual(PART_PLACEHOLDER, "<part>")
        self.assertEqual(values_of(PickParts(), said["next"][0]["argv"])[0]["project_and_picks"][1:], ["soil=<part>", "wet=<part>"])
        self.assertTrue(now_line(project).endswith(" [next: pick, needs you]"), now_line(project))

    def test_a_parts_now_names_only_the_open_needs_and_none_when_every_need_is_aside_or_the_phase_has_problems(self):
        partial = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [
            {"id": "soil", "does": "sense", "what": "soil-moisture"}, {"id": "wet", "does": "sense", "what": "soil-moisture"},
            {"id": "dry", "does": "sense", "what": "soil-moisture", "aside": True},
            {"id": "pump", "does": "sense", "what": "soil-moisture", "pick": [{"part": "x-many"}]}])
        self.assertEqual([step["argv"][2:] for step in show(partial)[0]["next"]], [["soil=<part>", "wet=<part>"]])
        aside = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [{"id": "dry", "does": "sense", "what": "soil-moisture", "aside": True}])
        said = show(aside)[0]
        self.assertEqual((statuses(said)["parts"], said["data"]["guide"]["now"]["phase"], said["next"]), ("ok", "parts", []))
        problems = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [{"id": "soil", "does": "sense", "what": "soil-moisture"},
                                                                        {"id": "wet", "what": "soil-moisture"}])
        said = show(problems)[0]
        self.assertEqual((statuses(said)["parts"], said["data"]["guide"]["now"]["phase"], said["next"]), ("problems", "parts", []))

    def test_the_idea_names_its_brief_step_only_when_it_is_stale(self):
        from spark.flow import phase_steps
        project = self.open_needs("soil")
        guide = {"now": {"phase": "idea"}, "no_simulation": None}
        stale, fresh = Phase("idea", STALE, None, [], [], []), Phase("idea", "ok", None, [], [], [])
        self.assertEqual([step.op for step in phase_steps.steps_of(project, [stale], guide)], ["init-project"])
        self.assertEqual(phase_steps.steps_of(project, [fresh], guide), [])
        self.assertEqual(phase_steps.steps_of(project, [fresh], {"now": None, "no_simulation": None}), [])

    def test_no_next_only_op_is_one_the_page_runs(self):
        from spark.flow.run_request import STEP_OPERATIONS
        from spark.flow.page_file import FlowPageStore, write_page
        simulate, deploy = a_simulate_now(a_built_project(), "a.scenario.yaml"), a_run(an_image(a_firmware(a_built_project())), "passed")
        ops = {step["op"] for project in (simulate, deploy) for step in show(project)[0]["next"]}
        self.assertEqual(ops, {"check-design", "check-firmware", "run-scenario", "look"})
        self.assertFalse(ops & set(STEP_OPERATIONS))
        said = show(deploy)[0]
        self.assertIsNone(said["data"]["guide"]["now"]["offer"])
        self.assertFalse([offer for phase in said["data"]["phases"] for offer in phase["offers"] if offer["key"].startswith("look")])
        write_page(deploy, store=FlowPageStore())
        page = (deploy / "page.html").read_text(encoding="utf-8")  # P1062: the NOW box, its NEXT line with no key
        self.assertIn("<p><strong>NOW (deploy), by ", page)
        self.assertIn('<p class="next"><strong>NEXT</strong> ', page)

    def test_no_step_names_a_home_path_and_only_argv_and_env_name_the_project(self):
        # the projects are under HOME (FlowTest), so a raw argv names the home folder: only argv and env may
        for project in (a_simulate_now(a_built_project(where=self.user_home), "a.scenario.yaml"),
                        a_firmware(a_built_project(where=self.user_home)),
                        a_run(an_image(a_firmware(a_built_project(where=self.user_home))), "passed")):
            with self.subTest(project=project):
                said, _ = show(project)
                self.assertTrue(said["next"])
                self.assertTrue(str(project).startswith(str(Path.home())))
                self.assertTrue(all(str(project.absolute()) in step["argv"] for step in said["next"]))  # raw, as P1030's build step
                outside = dict(said, next=[{key: value for key, value in step.items() if key not in ("argv", "env")} for step in said["next"]])
                self.assertNotIn(str(Path.home()), json.dumps(outside))
                self.assertNotIn(str(project), json.dumps(outside))


def run_main(main, argv):
    """(the stdout lines, the exit code) of a CLI's `main(argv)`, stderr kept away."""
    with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
        code = main(argv)
    return out.getvalue().splitlines(), code


def a_kept_build(project, stages, keep=True, as_json=True):
    """(the stdout lines, the exit code) of check_spine.py's HELP run through the core on `project`'s requirements.json with a
    FakeRequirementsBuild of `stages`, whose work folder holds the project's own circuit, kept into `project` with `keep`."""
    import check_spine
    from fakes import FakeRequirementsBuild
    from spark.flow.build_board import BuildBoard
    from platform_base.core.cli import run_cli
    from platform_base.core.outside import build_bare_outside_world
    work = Path(tempfile.mkdtemp())
    (work / "board.tsx").write_text("// the board")
    (work / "dist" / "board").mkdir(parents=True)
    shutil.copy(project / "dist" / "board" / "circuit.json", work / "dist" / "board" / "circuit.json")
    argv = [str(project / "requirements.json")] + (["--keep", str(project)] if keep else []) + (["--json"] if as_json else [])
    return run_main(lambda given: run_cli(check_spine.HELP, BuildBoard(FakeRequirementsBuild(stages, work)), given,
                                          outside_builder=build_bare_outside_world), argv)


class TheFollowUpTest(FlowTest):
    """P1035: after an ok run that writes to a project, `parts.py --pick` and `check_spine.py --keep` end `next` with the
    step `flow.py show` names now, after their own steps, and their text with its line. The store holds two probes: x-held,
    which another project holds, and x-many (test_run_request's two-probe store)."""

    def setUp(self):
        super().setUp()
        (self.home / "catalog" / "x-unknown.json").unlink()
        (self.home / "drawer" / "unknown.json").unlink()

    def open_needs(self, *ids):
        return with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [{"id": one, "does": "sense", "what": "soil-moisture"} for one in ids])

    def test_a_pick_ends_with_the_flow_s_next_pick_in_its_json_and_its_text(self):
        import parts
        from spark.flow.now_follow_up import FlowFollowUp
        from spark.flow.flow_reading import NEEDS_YOU, flow_and_guide, now_steps
        project = self.open_needs("soil", "wet")
        lines, code = run_main(parts.main, ["--pick", str(project), "soil=x-many", "--json"])
        said = json.loads(lines[0])
        self.assertEqual((code, said["status"]), (0, "ok"))
        self.assertEqual(said["next"], show(project)[0]["next"])
        self.assertEqual([(step["op"], step["argv"]) for step in said["next"]], [("pick", ["--pick", str(project.absolute()), "wet=x-many"])])
        other = self.open_needs("soil", "wet")
        lines, code = run_main(parts.main, ["--pick", str(other), "soil=x-many"])
        step = now_steps(other, *flow_and_guide(other))[0]
        self.assertEqual((code, lines[-1]), (0, FlowFollowUp().line(step)))
        self.assertTrue(lines[-1].startswith("  next: "), lines[-1])
        self.assertIn("/parts.py --pick %s wet=x-many%s — " % (other.absolute(), NEEDS_YOU), lines[-1])  # the review: the mark before the why

    def test_a_first_pick_that_leaves_several_open_needs_ends_with_the_parts_step(self):
        # P1141, the PO's P829 walk: the first pick (board) left two needs open and printed no next: line
        import parts
        from spark.flow.now_follow_up import FlowFollowUp
        from spark.flow.flow_reading import NEEDS_YOU, flow_and_guide, now_steps
        project = self.open_needs("board", "button", "light")
        lines, code = run_main(parts.main, ["--pick", str(project), "board=x-many", "--json"])
        said = json.loads(lines[0])
        self.assertEqual((code, said["status"]), (0, "ok"))
        self.assertEqual([(step["op"], step["argv"][2:], step["needs_person"]) for step in said["next"]],
                         [("pick", ["button=<part>", "light=<part>"], True)])
        other = self.open_needs("board", "button", "light")
        lines, code = run_main(parts.main, ["--pick", str(other), "board=x-many"])
        step = now_steps(other, *flow_and_guide(other))[0]
        self.assertEqual((code, lines[-1]), (0, FlowFollowUp().line(step)))
        self.assertIn("/parts.py --pick %s 'button=<part>' 'light=<part>'%s — " % (other.absolute(), NEEDS_YOU), lines[-1])

    def test_every_command_a_pick_prints_passes_the_copyable_rule(self):
        # P1256: the follow-up's line is step_command's, so the printed text holds it whole, and a shell can paste it
        import parts
        from platform_base.core.renderers import step_command
        from platform_base.core.shell_line import copyable
        from spark.flow.flow_reading import flow_and_guide, now_steps
        project = self.open_needs("board", "button", "light")
        lines, code = run_main(parts.main, ["--pick", str(project), "board=x-many"])
        steps = now_steps(project, *flow_and_guide(project))
        self.assertEqual((code, [step.op for step in steps]), (0, ["pick"]))
        for step in steps:
            self.assertIn(step_command(step, TABLE), "\n".join(lines))
            self.assertTrue(copyable(step_command(step, TABLE), Path(tempfile.gettempdir()).resolve()), step_command(step, TABLE))

    def test_each_placeholder_stands_in_single_quotes_and_the_command_passes_the_copyable_rule(self):
        # P1256 (R3-2): the rule is asked of the command only, never of the whole line, whose why can hold `<part>`
        from platform_base.core.renderers import step_command
        from platform_base.core.shell_line import copyable
        from spark.flow import phase_steps
        from spark.flow.now_follow_up import FlowFollowUp
        from spark.flow.offer_steps import picks_step
        home = Path(tempfile.mkdtemp()).resolve() / "a b"
        project = home / "plant alarm"
        project.mkdir(parents=True)
        steps = {"'<answers.json>'": phase_steps.brief_step(project),
                 "'sim/scenarios/<name>.scenario.yaml'": phase_steps.scenario_steps(project)[0],
                 "'soil=<part>'": picks_step(project, ["soil=<part>"], "pick a part")}
        for quoted, step in steps.items():
            with self.subTest(op=step.op):
                self.assertIn(" %s" % quoted, FlowFollowUp().line(step))
                self.assertIn(" '%s'" % project, step_command(step, TABLE))
                self.assertTrue(copyable(step_command(step, TABLE), home), step_command(step, TABLE))

    def test_a_dry_run_pick_names_no_flow_step(self):
        import parts
        project = self.open_needs("soil")
        self.assertEqual([(step["op"], step["argv"][-1]) for step in show(project)[0]["next"]], [("pick", "soil=x-many")])
        lines, code = run_main(parts.main, ["--pick", str(project), "soil=x-many", "--dry-run", "--json"])
        self.assertEqual((code, json.loads(lines[0])["next"]), (0, []))

    def test_a_refused_pick_names_no_flow_step(self):
        import parts
        project = self.open_needs("soil")  # one open need: the flow names its pick, so the test sees the difference
        lines, code = run_main(parts.main, ["--pick", str(project), "soil=x-held", "--json"])
        said = json.loads(lines[0])
        self.assertEqual((code, said["status"], said["next"]), (1, "problems", []))
        self.assertTrue(show(project)[0]["next"])

    def test_a_kept_build_ends_with_the_flow_s_steps_alone(self):
        # P1292: the build names no look step of its own; its next is show's, and show names a step, so no NOW line
        from spark.build.stages import Stage
        project = an_image(a_firmware(a_built_project()))
        lines, code = a_kept_build(project, [Stage("build", OK, "fine")])
        steps = json.loads(lines[0])["next"]
        flow_steps = show(project)[0]["next"]
        self.assertEqual(code, 0)
        self.assertTrue(flow_steps)
        self.assertEqual(steps, flow_steps)
        self.assertEqual(list(json.loads(lines[0]))[-1], "next")
        text, _ = a_kept_build(project, [Stage("build", OK, "fine")], as_json=False)
        self.assertEqual(len([line for line in text if line.startswith("  next: ")]), len(steps))
        self.assertTrue(text[-1].startswith("  next: ") and "/run_scenario.py " in text[-1], text[-1])
        self.assertFalse([line for line in text if line.startswith("  NOW (")], text)

    def test_a_kept_build_at_a_firmware_now_ends_with_show_s_now_line(self):
        # P1292: show names no step at the firmware (main.py is the conversation's to write), so the last line of a kept
        # build is show's own NOW line, which check_spine's follow-up says (says_now), and its JSON has no next
        from spark.build.stages import Stage
        project = a_built_project()
        said, _ = show(project)
        self.assertEqual((said["data"]["guide"]["now"]["phase"], said["next"]), ("firmware", []))
        lines, code = a_kept_build(project, [Stage("build", OK, "fine")])
        self.assertEqual(code, 0)
        self.assertNotIn("next", json.loads(lines[0]))
        text, _ = a_kept_build(project, [Stage("build", OK, "fine")], as_json=False)
        self.assertFalse([line for line in text if line.startswith("  next: ")], text)
        self.assertEqual(text[-1], lines_of(project)[0])
        self.assertTrue(text[-1].startswith("  NOW (firmware): Two jobs, in any order:"), text[-1])

    def test_a_kept_rebuild_at_the_deploy_names_the_flow_s_step_after_it(self):
        from spark.build.stages import Stage
        project = a_run(an_image(a_firmware(a_built_project())), "passed")
        self.assertEqual(show(project)[0]["data"]["guide"]["now"]["phase"], "deploy")
        lines, code = a_kept_build(project, [Stage("build", OK, "fine")])
        steps, flow_steps = json.loads(lines[0])["next"], show(project)[0]["next"]
        self.assertEqual((code, [step["op"] for step in flow_steps]), (0, ["check-design", "check-firmware", "run-scenario"]))
        self.assertEqual(steps[-len(flow_steps):], flow_steps)

    def test_a_build_that_could_not_run_names_no_flow_step(self):
        import check_spine
        project = a_firmware(a_built_project())
        lines, code = run_main(check_spine.main, [str(project / "none.json"), "--keep", str(project), "--json"])
        said = json.loads(lines[0])
        self.assertEqual((code, said["status"], said.get("next", [])), (2, "could-not-run", []))
        self.assertTrue(show(project)[0]["next"])

    def test_a_build_with_problems_names_no_flow_step(self):
        from spark.build import build_codes
        from spark.build.stages import Stage
        project = an_image(a_firmware(a_built_project()))
        lines, code = a_kept_build(project, [Stage("build", PROBLEMS, "broken", build_codes.DESIGN_NOT_BUILT)])
        said = json.loads(lines[0])
        self.assertEqual((code, said["status"], said.get("next", [])), (1, "problems", []))
        self.assertEqual([step["op"] for step in show(project)[0]["next"]], ["build-board"])

    def test_a_kept_build_whose_flow_names_the_build_again_ends_with_no_step_and_no_line(self):
        # the review, refuter 1: with no sim/wokwi.toml kept, the flow names the build again with the run's own argv, which
        # runs_again drops. P1292: show names a step, so no NOW line comes either; a now with no usable step is P1181 #1725
        from spark.build.stages import Stage
        project = a_firmware(a_built_project())
        lines, code = a_kept_build(project, [Stage("build", OK, "fine")])
        said = show(project)[0]
        self.assertEqual(said["data"]["guide"]["now"]["phase"], "simulate")
        self.assertEqual([(step["op"], step["argv"]) for step in said["next"]],
                         [("build-board", [str(project / "requirements.json"), "--keep", str(project)])])
        self.assertEqual(code, 0)
        self.assertNotIn("next", json.loads(lines[0]))
        text, _ = a_kept_build(project, [Stage("build", OK, "fine")], as_json=False)
        self.assertFalse([line for line in text if line.startswith(("  next: ", "  NOW ("))], text)

    def test_a_build_without_keep_names_no_flow_step(self):
        from spark.build.stages import Stage
        project = an_image(a_firmware(a_built_project()))
        lines, code = a_kept_build(project, [Stage("build", OK, "fine")], keep=False)
        self.assertEqual(code, 0)
        self.assertNotIn("next", json.loads(lines[0]))  # P1292: no look step of its own
        self.assertEqual([step["op"] for step in show(project)[0]["next"]], ["check-design", "check-firmware", "run-scenario"])
        text, _ = a_kept_build(project, [Stage("build", OK, "fine")], keep=False, as_json=False)
        self.assertFalse([line for line in text if line.startswith(("  next: ", "  NOW ("))], text)

    def test_the_line_marks_a_step_that_needs_the_person_s_yes_and_names_its_script(self):
        # round 2, amendment D: the brief step has needs_yes and no needs_person, and its op is its script's name
        from spark.flow.now_follow_up import FlowFollowUp
        from spark.flow.phase_steps import ANSWERS_PLACEHOLDER, brief_step
        from spark.flow.flow_reading import NEEDS_YOU
        project = Path(tempfile.mkdtemp()) / "plant-alarm"
        step = brief_step(project)
        self.assertEqual((step.needs_yes, step.needs_person), (True, None))
        line = FlowFollowUp().line(step)
        self.assertIn("/init_project.py --project %s --answers %s%s — " % (project.absolute(), shlex.quote(ANSWERS_PLACEHOLDER), NEEDS_YOU), line)
        self.assertNotIn(NEEDS_YOU, FlowFollowUp().line(step._replace(needs_yes=False)))

    @staticmethod
    def flow_step_ops():
        """The op of every step that a step function of offer_steps, next_steps or phase_steps builds."""
        import inspect
        import types
        from spark.flow import offer_steps, phase_steps
        from spark.records import next_steps
        project = a_firmware(a_built_project())
        given = {"project": project, "need": "soil", "pick_id": "x-many", "name": "A soil probe", "no_simulation": False,
                 "phase": types.SimpleNamespace(status=NS), "surface": "perfboard", "env": None, "pairs": ["soil=x-many"], "why": "the why",
                 "guide": {"now": {"needs": ["soil"]}, "no_simulation": False}, "fact": "image-untested"}
        ops = set()
        for module in (offer_steps, next_steps, phase_steps):
            for name, builder in inspect.getmembers(module, inspect.isfunction):
                if builder.__module__ == module.__name__ and name.endswith(("_step", "_steps")):
                    made = builder(*[given[parameter] for parameter in inspect.signature(builder).parameters])
                    ops |= {step.op for step in (made if isinstance(made, list) else [made])}
        return ops

    def test_every_op_a_flow_step_names_has_its_script(self):
        ops = self.flow_step_ops()
        self.assertTrue({"pick", "requirements", "build-board", "needs-drop", "init-project", "run-scenario", "look"} <= ops, ops)
        for op in sorted(ops):
            with self.subTest(op=op):
                self.assertTrue((ROOT / "scripts" / TABLE.script_of(op)).is_file())

    def test_every_catalogue_op_a_step_names_has_its_script(self):
        # P1081 #1585: one script_of for the CLI frontend, and every op on the core that a step names runs a script
        from spark.operation_catalogue import CATALOGUE
        named = self.flow_step_ops() & set(CATALOGUE)
        self.assertTrue({"pick", "requirements", "build-board", "needs-drop", "run-scenario", "look"} <= named, named)
        for op in sorted(named):
            with self.subTest(op=op):
                self.assertTrue((ROOT / "scripts" / TABLE.script_of(op)).is_file())
        self.assertEqual((TABLE.script_of("run-scenario"), TABLE.script_of("pick"), TABLE.script_of("look")), ("run_scenario.py", "parts.py", "look.py"))

    def test_every_op_a_next_step_is_built_with_has_its_script(self):
        # P1081 #1585 (the review of P1078): each NextStep(...) in scripts/ whose op is a literal, a module constant or
        # a class's `name` runs the script script_of names, and that script exists
        import ast
        ops = set()
        for module in sorted((ROOT / "scripts").rglob("*.py")):
            tree = ast.parse(module.read_text())
            consts = {}
            for node in tree.body:
                if isinstance(node, ast.Assign) and isinstance(node.value, (ast.Constant, ast.Tuple)):
                    names = node.targets[0].elts if isinstance(node.targets[0], ast.Tuple) else [node.targets[0]]
                    values = node.value.elts if isinstance(node.value, ast.Tuple) else [node.value]
                    consts.update({name.id: value.value for name, value in zip(names, values)
                                   if isinstance(name, ast.Name) and isinstance(value, ast.Constant)})
            for cls in [node for node in ast.walk(tree) if isinstance(node, ast.ClassDef)]:
                for node in cls.body:
                    if isinstance(node, ast.Assign) and [t.id for t in node.targets if isinstance(t, ast.Name)] == ["name"]:
                        value = node.value
                        consts[cls.name + ".name"] = value.value if isinstance(value, ast.Constant) else consts.get(getattr(value, "id", None))
                owner = consts.get(cls.name + ".name")
                for call in [node for node in ast.walk(cls) if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "NextStep"]:
                    first = call.args[0] if call.args else None
                    if isinstance(first, ast.Attribute) and getattr(first.value, "id", None) == "self" and first.attr == "name":
                        ops.add(owner)
            for call in [node for node in ast.walk(tree) if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "NextStep"]:
                first = call.args[0] if call.args else None
                if isinstance(first, ast.Constant):
                    ops.add(first.value)
                elif isinstance(first, ast.Name) and first.id in consts:
                    ops.add(consts[first.id])
                elif isinstance(first, ast.Attribute) and isinstance(first.value, ast.Name) and first.value.id != "self":
                    ops.add(consts.get(first.value.id + ".name"))
        self.assertTrue({"look", "move-hold", "research-part", "run-scenario", "pick", "init-project"} <= ops, ops)
        for op in sorted(ops):
            with self.subTest(op=op):
                self.assertTrue((ROOT / "scripts" / TABLE.script_of(op)).is_file(), TABLE.script_of(op))
        self.assertEqual((TABLE.script_of("move-hold"), TABLE.script_of("research-part")), ("parts.py", "research.py"))


class TheClosingLineTest(FlowTest):
    """P1292: FlowFollowUp with `says_now` ends a run's text with show's own NOW line when show names no step. It reads the
    flow once, in `steps`, and its `closing_line` takes that reading for the same project."""

    def test_guide_now_line_is_the_first_line_show_prints(self):
        # the review (lens 3): a second source, the CLI's printed line, not guide_lines, which calls guide_now_line
        from spark.flow.flow_reading import guide_now_line, now_steps
        for project in (a_built_project(), an_image(a_firmware(a_built_project()))):
            with self.subTest(project=project.parent.name):
                phases, guide = flow_and_guide(project)
                steps = now_steps(project, phases, guide)
                self.assertEqual(guide_now_line(guide, steps), lines_of(project)[0])
        self.assertIsNone(guide_now_line({"now": None}))

    def test_without_the_flag_there_is_no_closing_line(self):
        from spark.flow.now_follow_up import FlowFollowUp
        project, follow_up = a_built_project(), FlowFollowUp()
        self.assertEqual(follow_up.steps(project), [])
        self.assertIsNone(follow_up.closing_line(project))

    def test_with_the_flag_at_a_firmware_now_the_closing_line_is_show_s_now_line(self):
        from spark.flow.now_follow_up import FlowFollowUp
        project, follow_up = a_built_project(), FlowFollowUp(says_now=True)
        said, _ = show(project)
        self.assertEqual((said["data"]["guide"]["now"]["phase"], said["next"]), ("firmware", []))
        self.assertEqual(follow_up.steps(project), [])
        line = follow_up.closing_line(project)
        self.assertEqual(line, lines_of(project)[0])
        self.assertTrue(line.startswith("  NOW (firmware): Two jobs, in any order:"), line)

    def test_the_closing_line_carries_show_s_mask_and_the_build_prints_it_as_show_does(self):
        # P1292 review (refuter 1): a failed run's log named like a secret; show masks its NOW line with privacy_for, and
        # check_spine's BuildBoard has no privacy_for, so FlowFollowUp masks the closing line with show's own mask
        from spark.flow.build_board import BuildBoard
        from spark.build.stages import Stage
        from spark.flow.now_follow_up import FlowFollowUp
        project = with_secrets(a_run(an_image(a_firmware(a_built_project())), "failed"), 'WIFI_PASSWORD = "%s"\n' % SECRET)
        (project / "sim" / "runs" / "one.log").rename(project / "sim" / "runs" / (SECRET + ".log"))
        follow_up = FlowFollowUp(says_now=True)
        self.assertEqual(follow_up.steps(project), [])
        line = follow_up.closing_line(project)
        self.assertEqual(line, lines_of(project)[0])
        self.assertTrue(line.startswith("  NOW (simulate): A run failed on this image (***.log)."), line)
        self.assertIsNone(BuildBoard.privacy_for)
        text, code = a_kept_build(project, [Stage("build", OK, "fine")], as_json=False)
        self.assertEqual((code, text[-1]), (0, lines_of(project)[0]))
        self.assertNotIn(SECRET, "\n".join(text))

    def test_with_the_flag_where_show_names_a_step_there_is_no_closing_line(self):
        from spark.flow.now_follow_up import FlowFollowUp
        project, follow_up = an_image(a_firmware(a_built_project())), FlowFollowUp(says_now=True)
        self.assertEqual([step.op for step in follow_up.steps(project)], ["check-design", "check-firmware", "run-scenario"])  # P1738: the free step first; P1790: the design's before it
        self.assertIsNone(follow_up.closing_line(project))

    def test_no_closing_line_before_any_steps_or_for_another_project(self):
        from spark.flow.now_follow_up import FlowFollowUp
        project, other, follow_up = a_built_project(), a_built_project(), FlowFollowUp(says_now=True)
        self.assertIsNone(follow_up.closing_line(project))
        follow_up.steps(other)
        self.assertIsNone(follow_up.closing_line(project))

    def test_the_closing_line_takes_the_reading(self):
        # the council's F1: a second closing_line has no reading left
        from spark.flow.now_follow_up import FlowFollowUp
        project, follow_up = a_built_project(), FlowFollowUp(says_now=True)
        follow_up.steps(project)
        self.assertIsNotNone(follow_up.closing_line(project))
        self.assertIsNone(follow_up.closing_line(project))

    def test_the_closing_line_reads_the_flow_of_its_steps_and_nothing_more(self):
        # one steps and one closing_line read the flow once: after steps, the project moves on to a simulate now with a
        # step, and the closing line still says the firmware now that steps read (T2: no mock.patch counts the reads)
        from spark.flow.now_follow_up import FlowFollowUp
        project, follow_up = a_built_project(), FlowFollowUp(says_now=True)
        self.assertEqual(follow_up.steps(project), [])
        an_image(a_firmware(project))
        self.assertTrue(lines_of(project)[0].startswith("  NOW (simulate): "), lines_of(project)[0])
        self.assertTrue(follow_up.closing_line(project).startswith("  NOW (firmware): Two jobs, in any order:"))

    def test_steps_that_raise_leave_no_reading_of_an_earlier_run(self):
        # the flow of no project raises TypeError, as any reading that fails: the earlier run's reading is gone
        from spark.flow.now_follow_up import FlowFollowUp
        project, follow_up = a_built_project(), FlowFollowUp(says_now=True)
        follow_up.steps(project)
        with self.assertRaises(TypeError):
            follow_up.steps(None)
        self.assertIsNone(follow_up.closing_line(project))

    def test_only_check_spine_sets_the_flag(self):
        # P1292: parts.py and run_scenario.py keep their output; a pick prints no NOW line
        import check_spine
        import parts
        import run_scenario
        self.assertEqual((check_spine.HELP.follow_up.says_now, parts.HELP.follow_up.says_now), (True, False))
        self.assertIn("follow_up=FlowFollowUp())", Path(run_scenario.__file__).read_text())  # its main makes it, with no HELP
        project = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [{"id": "soil", "does": "sense", "what": "soil-moisture"}])
        lines, code = run_main(parts.main, ["--pick", str(project), "soil=x-many"])
        self.assertEqual(code, 0)
        self.assertFalse([line for line in lines if line.startswith("  NOW (")], lines)


def wrote_nothing():
    """Operation: a run that writes to `project` and changes nothing there, so two runs read the same flow (P1035 PR 2)."""
    from platform_base.core.operation import COMMON_ARGUMENTS, READS, WRITES, Operation
    from platform_base.core.result import OperationResult

    class WroteNothing(Operation):
        """Operation: a run that wrote to its project and changed nothing there."""

        name, arguments, effects = "wrote-nothing", (COMMON_ARGUMENTS["project"],), (READS, WRITES)

        def written_project(self, values):
            return Path(values["project"])

        def run(self, project, *, outside):
            return OperationResult({"wrote": "nothing"}, lines=["  wrote nothing"])
    return WroteNothing()


def refreshed_and_alone(project, follow_up):
    """(the result of a run in `project` with `follow_up`, and the same run first with a follow-up that refreshes nothing)."""
    from platform_base.core.cli import DEFAULT_RUN
    from spark.flow.now_follow_up import FlowFollowUp

    class NoRefresh(FlowFollowUp):
        """Strategy: the flow's follow-up without its refresh."""

        def refresh(self, project, result):
            return None

    def run(chosen):
        return run_operation(wrote_nothing(), {"project": project}, FakeOutsideWorld(), options=DEFAULT_RUN._replace(follow_up=chosen))
    alone = run(NoRefresh())
    return run(follow_up), alone


class ThePageRefreshTest(FlowTest):
    """P1035 PR 2 (the PO's D16): after an ok run that writes to a project that has a page.html, the flow's follow-up
    writes the page again on disk and never publishes it. Every failure of that write adds one diagnostics line, and the
    run's status, findings, next, data and lines stand. The store is TheFollowUpTest's two-probe store."""

    def setUp(self):
        super().setUp()
        (self.home / "catalog" / "x-unknown.json").unlink()
        (self.home / "drawer" / "unknown.json").unlink()

    def open_needs(self, *ids):
        return with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [{"id": one, "does": "sense", "what": "soil-moisture"} for one in ids])

    def with_page(self, needs=("soil", "wet")):
        project = self.open_needs(*needs)
        (project / "page.html").write_text("an old page", encoding="utf-8")
        return project

    def test_a_pick_writes_the_page_again_and_says_so_in_its_text_and_its_note(self):
        import parts
        from spark.flow.now_follow_up import REFRESHED
        from spark.flow.page_file import FlowPageStore, write_page
        project = self.with_page()
        lines, code = run_main(parts.main, ["--pick", str(project), "soil=x-many", "--json"])
        said = json.loads(lines[0])
        page = (project / "page.html").read_text(encoding="utf-8")
        self.assertEqual((code, said["status"]), (0, "ok"))
        self.assertIn({"subject": "page.html", "sentence": REFRESHED}, said["notes"])
        self.assertNotEqual(page, "an old page")
        write_page(project, store=FlowPageStore())  # the flow's page of the project as it stands now
        self.assertEqual((project / "page.html").read_text(encoding="utf-8"), page)
        self.assertFalse((project / ".spark" / "page.json").exists())  # never published (D16)
        self.assertFalse((project / "page.html.part").exists())
        other = self.with_page()
        lines, code = run_main(parts.main, ["--pick", str(other), "soil=x-many"])
        self.assertEqual((code, lines[-1]), (0, "  " + REFRESHED))
        self.assertEqual(REFRESHED, "wrote page.html again: /spark:page publishes it")

    def test_a_project_with_no_page_gets_none(self):
        import parts
        project = self.open_needs("soil", "wet")
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            code = parts.main(["--pick", str(project), "soil=x-many", "--json"])
        self.assertEqual((code, json.loads(out.getvalue()).get("notes", [])), (0, []))
        self.assertNotIn("refresh:", err.getvalue())  # no page is no failure
        self.assertFalse((project / "page.html").exists())

    def test_a_dry_run_leaves_the_page_and_a_refused_pick_writes_it_again(self):
        # P1069 (D1): a run that writes is refreshed at any status but a crash, so the refused pick writes the page as the
        # project stands, with its note; the dry run writes nothing
        import parts
        from spark.flow.now_follow_up import REFRESHED
        from spark.flow.page_file import FlowPageStore, write_page
        project = self.with_page()
        lines, code = run_main(parts.main, ["--pick", str(project), "soil=x-many", "--dry-run", "--json"])
        self.assertEqual((project / "page.html").read_text(encoding="utf-8"), "an old page")
        self.assertNotIn("page.html", json.dumps(json.loads(lines[0]).get("notes", [])))
        project = self.with_page()
        lines, code = run_main(parts.main, ["--pick", str(project), "soil=x-held", "--json"])
        said = json.loads(lines[0])
        self.assertNotEqual((code, said["status"]), (0, "ok"))
        self.assertIn({"subject": "page.html", "sentence": REFRESHED}, said.get("notes", []))
        page = (project / "page.html").read_text(encoding="utf-8")
        self.assertNotEqual(page, "an old page")
        write_page(project, store=FlowPageStore())  # the flow's page of the project as it stands now
        self.assertEqual((project / "page.html").read_text(encoding="utf-8"), page)

    def test_a_kept_build_that_failed_before_it_kept_anything_writes_the_page_again(self):
        # P1069 (B5, B9): the build could not run, so it kept nothing, and the page is the flow's page of the project as it
        # stands. The build's --json is a flat line with no notes, so its text run holds the refresh's line
        import check_spine
        from spark.flow.now_follow_up import REFRESHED
        from spark.flow.page_file import FlowPageStore, write_page
        for as_json in (["--json"], []):
            with self.subTest(as_json=as_json):
                project = a_firmware(a_built_project())
                (project / "page.html").write_text("an old page", encoding="utf-8")
                lines, code = run_main(check_spine.main, [str(project / "none.json"), "--keep", str(project)] + as_json)
                self.assertEqual(code, 2)
                if as_json:
                    self.assertEqual(json.loads(lines[0])["status"], "could-not-run")
                else:
                    self.assertEqual(lines[-1], "  " + REFRESHED)
                page = (project / "page.html").read_text(encoding="utf-8")
                self.assertNotEqual(page, "an old page")
                write_page(project, store=FlowPageStore())
                self.assertEqual((project / "page.html").read_text(encoding="utf-8"), page)

    def test_a_kept_build_keeps_its_own_page_and_is_not_written_again(self):
        # round 2, amendment A (decision H, measured): write_page after the kept build would call the drawn pictures
        # "Not drawn here", so the page the build wrote with its pictures stands
        from spark.build.stages import Stage
        from spark.flow import flow_codes
        from spark.flow.now_follow_up import REFRESHED
        project = an_image(a_firmware(a_built_project()))
        a_kept_build(project, [Stage("build", OK, "fine")])
        kept = (project / "page.html").read_text(encoding="utf-8")
        self.assertNotIn(flow_codes.NOT_DRAWN_HERE, kept)
        lines, code = a_kept_build(project, [Stage("build", OK, "fine")], as_json=False)
        self.assertEqual(code, 0)
        self.assertNotIn("  " + REFRESHED, lines)
        self.assertNotIn(flow_codes.NOT_DRAWN_HERE, (project / "page.html").read_text(encoding="utf-8"))

    def test_the_run_that_kept_its_page_is_read_from_its_kept_entries(self):
        from platform_base.core.result import OperationResult
        from spark.flow.now_follow_up import kept_its_page
        entry = {"file": "/opt/someone/p/page.html", "did": "wrote"}
        self.assertEqual([kept_its_page(OperationResult(data)) for data in (None, [1], {}, {"kept": [{"file": "/p/board.tsx"}]},
                                                                            {"kept": [entry]}, {"kept": [dict(entry, did="removed")]})],
                         [False, False, False, False, True, True])

    def assert_one_line_and_the_result_stands(self, project, follow_up, raised):
        from platform_base.core.cli import REFRESH_FAILED_MESSAGE
        result, alone = refreshed_and_alone(project, follow_up)
        self.assertEqual(result._replace(diagnostics=()), alone._replace(diagnostics=()))
        self.assertEqual(list(result.diagnostics), list(alone.diagnostics) + [REFRESH_FAILED_MESSAGE % (raised, "page.html")])
        self.assertTrue(result.next)  # the flow's step is there, so the comparison holds something
        self.assertFalse((project / "page.html.part").exists())

    def test_a_page_html_that_is_a_folder_a_fifo_or_a_link_is_not_written(self):
        import stat
        from spark.flow.now_follow_up import FlowFollowUp
        person = Path(tempfile.mkdtemp()) / "a-file-of-the-person.html"
        person.write_text("the person's own", encoding="utf-8")
        for name, make, kind in (("folder", Path.mkdir, stat.S_ISDIR), ("fifo", os.mkfifo, stat.S_ISFIFO),
                                 ("link", lambda page: page.symlink_to(person), stat.S_ISLNK)):
            with self.subTest(name):
                project = self.open_needs("soil")  # one open need: the flow names its pick
                make(project / "page.html")
                self.assert_one_line_and_the_result_stands(project, FlowFollowUp(), "PageNotRegularError")
                self.assertTrue(kind((project / "page.html").lstat().st_mode))
        self.assertEqual(person.read_text(encoding="utf-8"), "the person's own")

    def test_a_link_at_page_html_part_is_refused_and_the_persons_file_is_untouched(self):
        # P1054 (#1551): the store's .part is made new, so a link planted there is refused, never written through
        from spark.flow.write_flow_page import PART_FIX
        person = Path(tempfile.mkdtemp()) / "a-file-of-the-person.html"
        person.write_text("the person's own", encoding="utf-8")
        project = self.open_needs("soil")
        (project / "page.html.part").symlink_to(person)
        said, code = run_main(flow.main, ["page", "--project", str(project), "--json"])
        envelope = json.loads(said[0])
        self.assertEqual((code, envelope["status"]), (2, "could-not-run"))
        [item] = envelope["unchecked"]
        self.assertEqual((item["code"], item["fix"]), ("page_not_written", PART_FIX % "page.html"))
        self.assertIn("page.html.part is in the way", item["sentence"])  # the answer masks the project's path
        self.assertEqual(person.read_text(encoding="utf-8"), "the person's own")
        self.assertFalse((project / "page.html").is_symlink())
        self.assertTrue((project / "page.html.part").is_symlink())

    def test_a_link_at_page_html_part_is_one_line_after_a_pick_and_the_result_stands(self):
        # P1054 (#1551): assert_one_line_and_the_result_stands, but the planted link stays where it was
        from platform_base.core.cli import REFRESH_FAILED_MESSAGE
        from spark.flow.now_follow_up import FlowFollowUp
        person = Path(tempfile.mkdtemp()) / "a-file-of-the-person.html"
        person.write_text("the person's own", encoding="utf-8")
        project = self.with_page(("soil",))  # one open need: the flow names its pick; the refresh writes an old page only
        (project / "page.html.part").symlink_to(person)
        result, alone = refreshed_and_alone(project, FlowFollowUp())
        self.assertEqual(result._replace(diagnostics=()), alone._replace(diagnostics=()))
        self.assertEqual(list(result.diagnostics), list(alone.diagnostics) + [REFRESH_FAILED_MESSAGE % ("PartTakenError", "page.html")])
        self.assertTrue(result.next)
        self.assertEqual(person.read_text(encoding="utf-8"), "the person's own")
        self.assertEqual(((project / "page.html").read_text(encoding="utf-8"), (project / "page.html").is_symlink()), ("an old page", False))
        self.assertTrue((project / "page.html.part").is_symlink())

    def test_a_read_only_folder_a_full_disk_or_a_renderer_that_raises_leaves_the_old_page(self):
        from fakes import FakeFullDiskPageStore, FakePageRenderer
        from spark.flow.now_follow_up import FlowFollowUp
        for name, follow_up, raised in (("full disk", FlowFollowUp(store=FakeFullDiskPageStore()), "OSError"),
                                        ("renderer", FlowFollowUp(renderer=FakePageRenderer(raises=RuntimeError)), "RuntimeError"),
                                        ("half written", FlowFollowUp(renderer=FakePageRenderer("a page \ud800")), "UnicodeEncodeError"),
                                        ("read-only", FlowFollowUp(), "PermissionError")):
            with self.subTest(name):
                project = self.with_page(("soil",))  # one open need: the flow names its pick
                if name == "read-only":
                    project.chmod(0o555)
                    self.addCleanup(project.chmod, 0o755)
                self.assert_one_line_and_the_result_stands(project, follow_up, raised)
                self.assertEqual((project / "page.html").read_text(encoding="utf-8"), "an old page")

    def test_a_secrets_file_that_does_not_parse_leaves_the_old_page_and_shows_none_of_its_text(self):
        # P1060 D5: write_page refuses, and the core says so in one diagnostics line that names the refusal's class only
        from spark.flow.now_follow_up import FlowFollowUp
        project = self.with_page(("soil",))  # one open need: the flow names its pick
        (project / "firmware").mkdir()
        (project / "firmware" / "wifi_secrets.py").write_text('WIFI_PASSWORD = "%s\n' % HALF_TYPED, encoding="utf-8")
        self.assert_one_line_and_the_result_stands(project, FlowFollowUp(), "SecretsUnreadableError")
        self.assertEqual((project / "page.html").read_text(encoding="utf-8"), "an old page")
        self.assertNotIn(HALF_TYPED, repr(refreshed_and_alone(project, FlowFollowUp())[0]))

    def test_a_page_that_is_not_utf_8_is_written_over_by_flow_page_and_by_the_refresh(self):
        # the review, refuter must-fix: main wrote over such a page, so the whole-file write must not compare it first
        import parts
        from spark.flow.now_follow_up import REFRESHED
        project = self.open_needs("soil", "wet")
        (project / "page.html").write_bytes(b"\xff\xfeOLD")
        said, code = run_main(flow.main, ["page", "--project", str(project), "--json"])
        self.assertEqual((code, json.loads(said[0])["status"]), (0, "ok"))
        self.assertIn("<html", (project / "page.html").read_text(encoding="utf-8").lower())
        (project / "page.html").write_bytes(b"\xff\xfeOLD")
        lines, code = run_main(parts.main, ["--pick", str(project), "soil=x-many", "--json"])
        self.assertEqual(code, 0)
        self.assertIn({"subject": "page.html", "sentence": REFRESHED}, json.loads(lines[0])["notes"])
        self.assertIn("<html", (project / "page.html").read_text(encoding="utf-8").lower())

    def test_the_page_store_writes_a_whole_page_or_none(self):
        # round 2, amendment B: a write that fails halfway leaves the old page whole, as store.write_file does
        from spark.flow.page_file import FlowPageStore
        project = self.with_page()
        with self.assertRaises(UnicodeEncodeError):
            FlowPageStore().write(project, "page.html", "a page \ud800")
        self.assertEqual(((project / "page.html").read_text(encoding="utf-8"), (project / "page.html.part").exists()), ("an old page", False))
        self.assertEqual(FlowPageStore().write(project, "page.html", "a new page"), project / "page.html")
        self.assertEqual((project / "page.html").read_text(encoding="utf-8"), "a new page")


#: The moment of a made-up board log, as `BoardLog` writes it (P1043), and a newer one.
LOGGED_AT = datetime.datetime(2026, 11, 23, 14, 9, 49, tzinfo=datetime.timezone(datetime.timedelta(hours=1)))
LOG_NAME = "2026-11-23T14-09-49"
#: The sentences the bench made in real board logs (the refuter's quotes, P1043's plan), with made-up tool text.
FILES_UNREAD_SENTENCE = "mpremote could not read the board's files: mpremote.transport.TransportError: could not enter raw repl"
NOT_STARTED_SENTENCE = "mpremote could not start the firmware: OSError: [Errno 6] Device not configured"
LOST_SENTENCE = ("the firmware printed 'ready', then mpremote lost the board (OSError: [Errno 6] Device not configured), "
                 "and spark found no deepsleep call in firmware/")
SEEN_SENTENCE = "the firmware printed 'ready' and the board's 1 files match the image"
#: The words of the deploy's says line (P1043): brief D10's for a run with no read-back, exactly.
NO_READ_BACK = "written by the flasher, nothing read back, start not seen"


def a_deploy_project():
    """A built project whose firmware a passed run tested on the image it holds now, so the deploy is the phase now and
    every other phase is ok or has no status: the exit says the deploy's status alone."""
    return a_run(an_image(a_firmware(a_built_project())), "passed")


def a_board_log(project, verdict, sentence, image=b"an image", reason=None, name=LOG_NAME, **kw):
    """A board log in sim/runs/board/<name>.log in the real layout (`BoardLog`), with made-up values."""
    from spark.bench.board_log import BoardLog
    folder = project / "sim" / "runs" / "board"
    folder.mkdir(parents=True, exist_ok=True)
    log = BoardLog(LOGGED_AT, "/dev/cu.usbmodem101", hashlib.sha256(image).hexdigest(), "facts file spark.json sha256: f",
                   verdict, sentence, "what the board printed\n", "passed", reason)._replace(**kw)
    (folder / (name + ".log")).write_text(log.text())
    return project


def deploy_of(said):
    """The deploy phase's dict in an envelope."""
    return next(phase for phase in said["data"]["phases"] if phase["phase"] == "deploy")


def logged(words, *more, count=1, image=b"an image"):
    """The deploy's says line for a log of LOGGED_AT on `image`: the verdict's words, more sentences, then the count."""
    return " ".join(["Last deploy 2026-11-23T14:09:49+01:00, image %s: %s." % (hashlib.sha256(image).hexdigest()[:12], words),
                     *more, "%d deploy%s logged." % (count, "" if count == 1 else "s")])


class TheDeployReaderTest(FlowTest):
    """P1043 (#1533): the deploy phase reads the newest board log in sim/runs/board/: its time, image, verdict and cause.
    Only ready seen on the image the project holds now is ok, with a tick. Ready unknown is partial, ready not seen is
    problems, and an image that changed since is stale. A flash that did not finish is problems (P1092). A tool's text, the port and the console never reach an answer."""

    def test_no_board_log_keeps_today_s_phase_and_no_deploy_data(self):
        said, code = show(a_deploy_project())
        self.assertEqual((code, deploy_of(said)["status"], deploy_of(said)["says"]), (0, "not-started", [
            "Ask Claude to look at the board first (/spark:deploy).", "Claude then gives you the deploy line. Run it in your "
            "terminal and type yes, unless you gave Claude a standing yes for this board."]))
        self.assertIsNone(said["data"]["deploy"])
        self.assertEqual(said["data"]["guide"]["now"]["phase"], "deploy")

    def test_a_look_record_puts_the_last_look_before_the_look_first_ask_P1758(self):
        project = a_deploy_project()
        CheckRecordStore(project, "look").save(
            ["sim/flash-with-firmware.bin", "requirements.json"], "2026-12-10T14:02:00+01:00",
            {"status": "could-not-run", "data": {"codes": ["no_port"]}, "lines": ["no board is on USB"]})
        said, _ = show(project)
        self.assertEqual(deploy_of(said)["says"][0], "The last look, 10 Dec 2026, 14:02, found no board on USB.")
        self.assertEqual(deploy_of(said)["says"][1:], ["Ask Claude to look at the board first (/spark:deploy).", "Claude then gives you the deploy line. Run it in your "
                         "terminal and type yes, unless you gave Claude a standing yes for this board."])

    def test_ready_seen_on_the_image_now_is_ok_with_a_tick_and_nothing_is_now(self):
        said, code = show(a_board_log(a_deploy_project(), "ready seen", SEEN_SENTENCE))
        self.assertEqual((code, deploy_of(said)["status"], deploy_of(said)["mark"]), (0, "ok", "✓"))
        self.assertEqual(deploy_of(said)["says"], [logged("written by the flasher, files read back, ready seen")])
        self.assertEqual((said["data"]["guide"]["now"], said["data"]["stands_at"], said["next"]), (None, None, []))
        self.assertEqual(said["data"]["guide"]["done"][-1], "deploy")

    def test_a_deploy_after_a_stale_build_is_never_shown_done_P1741(self):
        def deploy_station(project):
            said, code = show(a_board_log(project, "ready seen", SEEN_SENTENCE))
            station = next(row for row in said["data"]["guide"]["stations"] if row["phase"] == "deploy")
            self.assertEqual((code, deploy_of(said)["status"]), (0, "ok"))  # the phase keeps its own status
            return station
        changed = a_deploy_project()
        written = json.loads((changed / "requirements.json").read_text())
        (changed / "requirements.json").write_text(json.dumps(dict(written, parts=written["parts"] + ["a-new-part"])))
        no_record = a_deploy_project()  # frame 01 of the PO's look: no build record, a sheet from older requirements
        (no_record / ".spark" / "build.json").unlink()
        (no_record / "dist" / "board" / "built-from.json").write_text(json.dumps({"requirements": {"board": "x", "parts": []}}))
        for name, project in (("requirements changed", changed), ("no build record", no_record)):
            with self.subTest(name):
                station = deploy_station(project)
                self.assertEqual((station["place"], station["note"], station["shown_mark"], station["word"]), ("later", "after-stale", "↻", "out of date"))

    def test_ready_unknown_with_no_read_back_says_brief_d10_s_words_and_is_partial(self):
        said, code = show(a_board_log(a_deploy_project(), "ready unknown", FILES_UNREAD_SENTENCE))
        self.assertEqual((code, deploy_of(said)["status"], deploy_of(said)["mark"]), (0, "partial", "◐"))
        self.assertEqual(deploy_of(said)["says"], [logged(NO_READ_BACK, "Cause in the log: spark did not reach the board to read its files.")])
        self.assertEqual((said["problems"], said["unchecked"]), ([], []))
        self.assertEqual([step["op"] for step in said["next"]], ["look"])
        self.assertIs(said["data"]["deploy"]["read_back"], False)

    def test_ready_unknown_after_the_files_were_read_says_start_not_seen_once(self):
        said, _ = show(a_board_log(a_deploy_project(), "ready unknown", NOT_STARTED_SENTENCE))
        says = deploy_of(said)["says"]
        self.assertEqual(says, [logged("written by the flasher, files read back, start not seen",
                                       "Cause in the log: the command that starts the firmware failed.")])
        self.assertEqual([line.count("start not seen") for line in lines_of(a_board_log(a_deploy_project(), "ready unknown",
                                                                                         NOT_STARTED_SENTENCE))
                          if "start not seen" in line], [1])
        self.assertIs(said["data"]["deploy"]["read_back"], True)

    def test_a_board_lost_after_ready_says_ready_was_printed_and_never_that_the_start_was_not_seen(self):
        said, _ = show(a_board_log(a_deploy_project(), "ready unknown", LOST_SENTENCE, reason="board_lost"))
        self.assertEqual(deploy_of(said)["says"], [logged(
            "written by the flasher, files read back, ready printed, then the board was lost",
            "Cause in the log: spark found no deepsleep call in firmware/, so it does not count the ready.")])
        self.assertNotIn("start not seen", " ".join(deploy_of(said)["says"]))
        self.assertEqual((deploy_of(said)["status"], said["data"]["deploy"]["read_back"]), ("partial", True))

    def test_a_port_gone_or_download_mode_says_start_not_confirmed_and_never_nothing_read_back(self):
        for reason, sentence, words in (("port_gone", "the board's port is gone: press its RESET once", "the board's port was gone"),
                                        ("download_mode_stayed", "the board still waits in download mode after 60 s: press its RESET",
                                         "the board stayed in download mode")):
            with self.subTest(reason=reason):
                said, _ = show(a_board_log(a_deploy_project(), "ready unknown", sentence, reason=reason))
                self.assertEqual(deploy_of(said)["says"], [logged("written by the flasher, start not confirmed", "Cause in the log: %s." % words)])
                self.assertIsNone(said["data"]["deploy"]["read_back"])
                self.assertNotIn("nothing read back", json.dumps(said))

    def test_an_unknown_start_is_cause_not_recorded_and_its_cause_is_null(self):
        said, _ = show(a_board_log(a_deploy_project(), "ready unknown", "the board said something new: x"))
        self.assertEqual(deploy_of(said)["says"], [logged("written by the flasher, start not confirmed", "Cause not recorded.")])
        self.assertEqual((said["data"]["deploy"]["cause"], said["data"]["deploy"]["read_back"]), (None, None))

    def test_the_reason_line_wins_over_the_start_and_is_read_from_line_4_only(self):
        project = a_board_log(a_deploy_project(), "ready unknown", FILES_UNREAD_SENTENCE, reason="board_lost")
        self.assertEqual(show(project)[0]["data"]["deploy"]["cause"], "board_lost")
        for heard, reason in (("reason: board_lost\n", None), ("", "a_code_spark_never_wrote")):
            with self.subTest(heard=heard, reason=reason):
                project = a_board_log(a_deploy_project(), "ready unknown", FILES_UNREAD_SENTENCE, reason=reason, heard=heard)
                self.assertEqual(show(project)[0]["data"]["deploy"]["cause"], "files_unread")
        project = a_board_log(a_deploy_project(), "ready unknown", "an unknown start: x", reason="a_code_spark_never_wrote")
        self.assertIsNone(show(project)[0]["data"]["deploy"]["cause"])

    def test_the_newest_log_by_name_wins_and_the_count_says_how_many(self):
        older, newer = "2026-11-23T14-00-00", "2026-11-23T15-00-00"
        project = a_board_log(a_board_log(a_deploy_project(), "ready seen", SEEN_SENTENCE, name=older),
                              "ready unknown", FILES_UNREAD_SENTENCE, name=newer)
        said, _ = show(project)
        self.assertEqual(deploy_of(said)["status"], "partial")
        self.assertTrue(deploy_of(said)["says"][-1].endswith("2 deploys logged."), deploy_of(said)["says"])
        project = a_board_log(a_board_log(a_deploy_project(), "ready unknown", FILES_UNREAD_SENTENCE, name=older),
                              "ready seen", SEEN_SENTENCE, name=newer)
        self.assertEqual(deploy_of(show(project)[0])["status"], "ok")

    def test_a_log_of_another_image_is_stale_and_says_so_first(self):
        said, code = show(a_board_log(a_deploy_project(), "ready seen", SEEN_SENTENCE, image=b"another image"))
        self.assertEqual((code, deploy_of(said)["status"], deploy_of(said)["mark"]), (0, "stale", "↻"))
        self.assertEqual(deploy_of(said)["says"], [  # one line: the opener, then the log (the review of #1579)
            "The last deploy wrote a different image from the one this project has now. "
            + logged("written by the flasher, files read back, ready seen", image=b"another image")])
        self.assertFalse([line for line in lines_of(a_board_log(a_deploy_project(), "ready seen", SEEN_SENTENCE, image=b"another image"))
                          if ".," in line], "no sentence ends before a comma")
        self.assertEqual(said["data"]["deploy"]["fact"], "image-differs")

    def test_no_image_now_is_stale_and_a_firmware_line_spark_cannot_use_could_not_run(self):
        project = a_board_log(a_deploy_project(), "ready seen", SEEN_SENTENCE)
        (project / "sim" / "image.bin").unlink()
        said, _ = show(project)
        self.assertEqual((deploy_of(said)["status"], deploy_of(said)["says"][0].split(" Last deploy")[0], said["data"]["deploy"]["fact"]),
                         ("stale", "This project has no image now.", "no-image"))
        project = a_board_log(a_deploy_project(), "ready seen", SEEN_SENTENCE)
        (project / "sim" / "wokwi.toml").write_text('[wokwi]\nversion = 1\nfirmware = 42\n')
        said, _ = show(project)  # the simulate has problems for the same line, so the exit is 1
        self.assertEqual((statuses(said)["simulate"], deploy_of(said)["status"]), ("problems", "could-not-run"))
        self.assertTrue(deploy_of(said)["says"][0].startswith("sim/wokwi.toml"), deploy_of(said)["says"])
        self.assertIsNone(said["data"]["deploy"])

    def test_ready_not_seen_is_problems_with_one_finding_and_stale_wins_over_it(self):
        project = a_board_log(a_deploy_project(), "ready not seen", "the firmware stopped with an error: Traceback ...")
        said, code = show(project)
        self.assertEqual((code, deploy_of(said)["status"], deploy_of(said)["mark"]), (1, "problems", "✗"))
        self.assertEqual([(problem["subject"], problem["code"]) for problem in said["problems"]], [("deploy", "phase_problems")])
        self.assertEqual(deploy_of(said)["says"], [logged("written by the flasher, files read back, ready not seen",
                                                          "Cause in the log: the firmware stopped with an error.")])
        os.utime(project / "firmware" / "main.py", (1_700_007_200, 1_700_007_200))
        said, _ = show(project)
        self.assertEqual((deploy_of(said)["status"], said["data"]["deploy"]["fact"]), ("stale", "firmware-newer"))
        self.assertIn("ready not seen", deploy_of(said)["says"][-1])  # the says line keeps the verdict

    def test_a_log_with_no_verdict_line_or_a_verdict_spark_never_writes_could_not_run(self):
        for case, verdict in (("no verdict line", "a word"), ("ready not read", "ready not read")):
            with self.subTest(case=case):
                said, code = show(a_board_log(a_deploy_project(), verdict, "x"))
                self.assertEqual((code, deploy_of(said)["status"]), (2, "could-not-run"))
                self.assertEqual([item["subject"] for item in said["unchecked"]], ["deploy"])
                self.assertIn("sim/runs/board/%s.log cannot be read" % LOG_NAME, said["unchecked"][0]["sentence"])

    def test_nothing_private_or_foreign_reaches_the_answer(self):
        project = a_deploy_project()
        (project / "sim" / "runs" / "board").mkdir(parents=True)
        shutil.copy(ROOT / "tests" / "data" / "board_log" / ("%s.log" % LOG_NAME), project / "sim" / "runs" / "board")
        a_board_log(project, "ready unknown", "mpremote could not start the firmware: MARK-TOOL TransportError /dev/cu.x",
                    name="2026-11-23T15-00-00", port="MARK-PORT", facts_line="facts file: not written: MARK-FACTS",
                    heard="MARK-HEARD what the console printed\n")
        said, _ = show(project)
        shown = json.dumps([said["data"]["phases"], said["data"]["guide"], said["data"]["deploy"]]) + "\n".join(lines_of(project))
        for mark in ("MARK-PORT", "MARK-FACTS", "MARK-HEARD", "MARK-TOOL", "TransportError", "/dev/", str(project)):
            with self.subTest(mark=mark):
                self.assertNotIn(mark, shown)

    def test_an_old_log_of_the_c6_sequence_says_nothing_false(self):
        # the review of #1579: a log from before the reason line. A read again may follow a first read that read the files,
        # so its "could not read the board's files" gives no cause; a lost board after ready keeps its own words
        project = a_board_log(a_deploy_project(), "ready unknown", FILES_UNREAD_SENTENCE,
                              heard="the first read: ready unknown: mpremote could not start the firmware: x\nread again\n")
        said, _ = show(project)
        self.assertEqual(deploy_of(said)["says"], [logged("written by the flasher, start not confirmed", "Cause not recorded.")])
        self.assertEqual((said["data"]["deploy"]["cause"], said["data"]["deploy"]["read_back"]), (None, None))
        said, _ = show(a_board_log(a_deploy_project(), "ready unknown", LOST_SENTENCE))
        self.assertEqual((said["data"]["deploy"]["cause"], said["data"]["deploy"]["read_back"]), ("board_lost", True))
        self.assertNotIn("start not", deploy_of(said)["says"][0])

    def test_ready_not_seen_read_the_files_back_whatever_its_cause(self):
        # the review of #1579: only a read of the files gives ready not seen, so read_back agrees with the says line
        said, _ = show(a_board_log(a_deploy_project(), "ready not seen", "the board's /main.py is not the files of the image"))
        self.assertEqual((said["data"]["deploy"]["cause"], said["data"]["deploy"]["read_back"]), (None, True))
        self.assertIn("files read back", deploy_of(said)["says"][0])

    def test_a_log_that_lands_between_the_reads_of_one_run_changes_nothing_of_it(self):
        # the review of #1579: the phase, the guide and data.deploy take one DeployState, read once per run
        from spark.flow.phase_readers import IdeaReader
        from spark.flow.flow_reading import READERS

        class Lander(IdeaReader):
            PHASE = "lander"

            def read(self, project):
                (project / "sim" / "runs" / "board" / "2026-11-23T23-00-00.log").write_text("not a board log\n")
                return self.phase(None, ["landed"])
        project = a_board_log(a_deploy_project(), "ready seen", SEEN_SENTENCE, image=b"another image")
        result = ShowFlow(readers=READERS + (Lander(),)).run(project, outside=None)
        self.assertEqual((deploy_of({"data": result.data})["status"], result.data["deploy"]["fact"]), ("stale", "image-differs"))
        self.assertTrue(result.data["guide"]["now"]["says"].startswith("The last deploy wrote a different image"))

    def test_the_deploy_data_holds_the_six_fields_of_the_newest_log(self):
        said, _ = show(a_board_log(a_deploy_project(), "ready unknown", NOT_STARTED_SENTENCE))
        self.assertEqual(said["data"]["deploy"], {"at": "2026-11-23T14:09:49+01:00", "image": hashlib.sha256(b"an image").hexdigest(),
                                                  "verdict": "ready unknown", "cause": "firmware_not_started",
                                                  "fact": "current", "read_back": True})


#: The guide's line when no phase is open (P1043).
NOTHING_WAITS = ("Nothing is waiting on you: the last deploy started the image this project holds now. Tell Claude what to "
                 "change next.")
NO_START_NOW = ("Spark could not confirm that the firmware started after the last deploy. Ask Claude to look at the board with "
                "you. If the look asks for it, run the deploy again in your terminal.")


#: The page's own words (P1733) of each open deploy's NOW, by the chat sentence of `test_each_open_deploy_has_its_own_now`.
PAGE_DEPLOY_NOW = {
    NO_START_NOW: ("Spark could not confirm that the firmware started after the last deploy. Look at the board with spark. If the look asks for "
                   "it, run the deploy again in your own terminal."),
    ("Spark saw ready after the last deploy, then lost the board, and cannot tell from here whether the firmware still runs. "
     "If your gadget works, nothing is wrong. Else ask Claude to look at the board with you."):
        ("Spark saw ready after the last deploy, then lost the board, and cannot tell from here whether the firmware still runs. "
         "If your gadget works, nothing is wrong. Else look at the board with spark."),
    "After the last deploy, the board's port was gone. Ask Claude to look at the board with you.":
        "After the last deploy, the board's port was gone. Look at the board with spark.",
    "After the last deploy, the board stayed in download mode. Ask Claude to look at the board with you.":
        "After the last deploy, the board stayed in download mode. Look at the board with spark.",
    "The log does not say whether the firmware started after the last deploy. Ask Claude to look at the board with you.":
        "The log does not say whether the firmware started after the last deploy. Look at the board with spark.",
    "After the last deploy, the firmware stopped with an error. Ask Claude to go through the board log with you.":
        "After the last deploy, the firmware stopped with an error. In Claude Code, Claude goes through the board log with you.",
    "After the last deploy, spark did not see ready. Ask Claude to go through the board log with you.":
        "After the last deploy, spark did not see ready. In Claude Code, Claude goes through the board log with you."}


class TheDeployNowTest(FlowTest):
    """P1043: who acts on an open deploy, and the one sentence when nothing is open. Each NOW says the job in words, never
    what the board does now; a lost board after ready says what spark saw and never that the start was not seen."""

    def now(self, said):
        return said["data"]["guide"]["now"]

    def test_a_deploy_that_saw_ready_leaves_nothing_open_and_one_sentence_says_so(self):
        project = a_board_log(a_deploy_project(), "ready seen", SEEN_SENTENCE)
        said, _ = show(project)
        self.assertEqual((self.now(said), said["data"]["guide"]["no_open_phase"]), (None, NOTHING_WAITS))
        self.assertEqual(said["data"]["guide"]["no_open_phase_on_page"],
                         "Nothing is waiting on you. The board started the firmware you last put on the board.")  # P1733: the page's words, beside
        self.assertEqual(lines_of(project)[0], "  " + NOTHING_WAITS)

    def test_each_open_deploy_has_its_own_now(self):
        lost = "Spark saw ready after the last deploy, then lost the board, and cannot tell from here whether the firmware still runs. "
        # P1122: a partial deploy's sentence asks Claude to look at the board; a deploy with problems asks for the log
        look, log = "look-at-board", None
        for name, verdict, sentence, reason, now, chat in (
                ("no read-back", "ready unknown", FILES_UNREAD_SENTENCE, None, NO_START_NOW, look),
                ("not started", "ready unknown", NOT_STARTED_SENTENCE, None, NO_START_NOW, look),
                ("lost", "ready unknown", LOST_SENTENCE, "board_lost",
                 lost + "If your gadget works, nothing is wrong. Else ask Claude to look at the board with you.", look),
                ("port gone", "ready unknown", "the board's port is gone: x", "port_gone",
                 "After the last deploy, the board's port was gone. Ask Claude to look at the board with you.", look),
                ("download mode", "ready unknown", "x", "download_mode_stayed",
                 "After the last deploy, the board stayed in download mode. Ask Claude to look at the board with you.", look),
                ("not recorded", "ready unknown", "the board said something new: x", None,
                 "The log does not say whether the firmware started after the last deploy. Ask Claude to look at the board with you.", look),
                ("firmware error", "ready not seen", "the firmware stopped with an error: Traceback ...", None,
                 "After the last deploy, the firmware stopped with an error. Ask Claude to go through the board log with you.", log),
                ("old files differ", "ready not seen", "the board's /main.py is not the files of the image", None,
                 "After the last deploy, spark did not see ready. Ask Claude to go through the board log with you.", log)):
            with self.subTest(name=name):
                said, _ = show(a_board_log(a_deploy_project(), verdict, sentence, reason=reason))
                self.assertEqual(self.now(said), {"phase": "deploy", "by": ["your terminal"], "says": now, "offer": None,
                                                  "chat_offer": chat, "needs": [], "steps": None, "changes": None, "with_wiring": True,
                                                  "command": None, "no_command": NO_LINE_TO_TYPE_SAYS, "button_says": None, "heading": "NOW (deploy), by your terminal", "heading_on_page": "NOW (deploy)", "says_on_page": PAGE_DEPLOY_NOW[now], "design_checks": DESIGN_NOW, "design_checks_on_page": DESIGN_NOW_PAGE})
                self.assertEqual([step["op"] for step in said["next"]], ["look"])
                self.assertIsNone(said["data"]["guide"]["no_open_phase"])

    def test_a_lost_board_never_says_spark_did_not_see_the_firmware_start(self):
        project = a_board_log(a_deploy_project(), "ready unknown", LOST_SENTENCE, reason="board_lost")
        self.assertNotIn("did not see the firmware start", json.dumps(show(project)[0]) + "\n".join(lines_of(project)))

    def test_a_stale_deploy_names_who_acts_by_its_fact(self):
        project = a_board_log(a_deploy_project(), "ready seen", SEEN_SENTENCE, image=b"another image")
        self.assertEqual((self.now(show(project)[0])["by"], self.now(show(project)[0])["says"]), (["your terminal"],
                         "The last deploy wrote a different image from the one this project has now. Ask Claude to look at "
                         "the board, then run the deploy line in your terminal."))
        # with no image, a project with a Wokwi model has the simulate first: a board with none reaches the deploy
        project = a_board_log(an_image(a_firmware(a_project_built_with_no_simulation())), "ready seen", SEEN_SENTENCE)
        (project / "sim" / "image.bin").unlink()
        self.assertEqual((self.now(show(project)[0])["by"], self.now(show(project)[0])["says"]), (["claude"],
                         "This project has no image now. Ask Claude to make the image and to look at the board. Then run "
                         "the deploy line in your terminal."))

    def test_firmware_newer_than_the_deployed_image_is_claude_s_first_with_no_tick(self):
        # test 8, P1043-D4: on a board Wokwi has no model of, the simulate is counted as done, so the deploy is now
        for verdict, sentence in (("ready seen", SEEN_SENTENCE), ("ready unknown", FILES_UNREAD_SENTENCE)):
            with self.subTest(verdict=verdict):
                project = a_board_log(an_image(a_firmware(a_project_built_with_no_simulation())), verdict, sentence)
                os.utime(project / "firmware" / "main.py", (1_700_007_200, 1_700_007_200))
                said, _ = show(project)
                self.assertEqual((deploy_of(said)["status"], deploy_of(said)["mark"]), ("stale", "↻"))
                self.assertEqual((self.now(said)["phase"], self.now(said)["by"], self.now(said)["says"]), ("deploy", ["claude"],
                                 "Your firmware changed after the image that the last deploy wrote. Ask Claude to make the "
                                 "image again and to look at the board. Then run the deploy line in your terminal."))
                self.assertNotIn("deploy", said["data"]["guide"]["done"])

    def test_with_a_model_the_simulate_s_image_older_comes_first(self):
        project = a_board_log(a_deploy_project(), "ready seen", SEEN_SENTENCE)
        os.utime(project / "firmware" / "main.py", (1_700_007_200, 1_700_007_200))
        said, _ = show(project)
        self.assertEqual((self.now(said)["phase"], deploy_of(said)["status"]), ("simulate", "stale"))
        self.assertEqual(self.now(said)["says"], "Your firmware changed after the image. Ask Claude to make the image again, then run the scenario.")

    def test_no_open_phase_is_null_whenever_now_is_set_and_with_other_readers(self):
        # test 14: a phase list a test swaps in, whose now is None, gets no sentence: only an ok deploy says nothing waits
        from spark.flow.phase_readers import IdeaReader
        project = Path(tempfile.mkdtemp())

        class Done(IdeaReader):
            def read(self, project):
                return self.phase(OK, ["done"])
        phases, guide = flow_and_guide(project, (Done(),))
        self.assertEqual((guide["now"], guide["no_open_phase"]), (None, None))
        for each in (a_deploy_project(), a_board_log(a_deploy_project(), "ready unknown", FILES_UNREAD_SENTENCE)):
            with self.subTest(project=each):
                self.assertIsNone(show(each)[0]["data"]["guide"]["no_open_phase"])


def firmware_station(said):
    """The firmware's (phase, place, note) in the guide's stations of an envelope."""
    return next((row["phase"], row["place"], row["note"]) for row in said["data"]["guide"]["stations"] if row["phase"] == "firmware")


class TheFirmwareWrittenTest(FlowTest):
    """P1106 (#1626, the PO, 2026-11-24): while a deploy is partial and spark did not see the start, the firmware before now
    says "firmware (written)" in DONE, as "build (no simulation)" does. A lost board after ready, ready not seen, a flash that
    did not finish, a stale deploy, ready seen and no log keep a plain firmware. A_DEPLOY_PROJECT holds a passed run, so its DONE
    goes on to the simulate: these tests read membership and the station, never the end of the line."""

    def test_a_written_firmware_with_no_status_has_no_next(self):
        said, _ = show(a_firmware(a_built_project()))
        self.assertNotIn("check-firmware", [step["op"] for step in said["next"]])

    def test_each_partial_deploy_but_a_lost_board_says_the_firmware_is_written(self):
        for name, sentence, reason in (("no read-back", FILES_UNREAD_SENTENCE, None), ("not started", NOT_STARTED_SENTENCE, None),
                                       ("port gone", "the board's port is gone: x", "port_gone"),
                                       ("download mode", "x", "download_mode_stayed"),
                                       ("not recorded", "the board said something new: x", None)):
            with self.subTest(name=name):
                project = a_board_log(a_deploy_project(), "ready unknown", sentence, reason=reason)
                said, _ = show(project)
                self.assertIn("firmware (written)", said["data"]["guide"]["done"])
                self.assertNotIn("firmware", said["data"]["guide"]["done"])
                self.assertEqual(firmware_station(said), ("firmware", "done", "start-not-seen"))
                self.assertIn("firmware (written)", " ".join(line for line in lines_of(project) if "DONE" in line))

    def test_every_other_deploy_keeps_a_plain_firmware(self):
        stale = a_board_log(a_deploy_project(), "ready seen", SEEN_SENTENCE, image=b"another image")
        for name, project in (
                ("lost with a reason", a_board_log(a_deploy_project(), "ready unknown", LOST_SENTENCE, reason="board_lost")),
                ("lost with no reason", a_board_log(a_deploy_project(), "ready unknown", LOST_SENTENCE)),
                ("firmware error", a_board_log(a_deploy_project(), "ready not seen", "the firmware stopped with an error: Traceback ...")),
                ("old files differ", a_board_log(a_deploy_project(), "ready not seen", "the board's /main.py is not the files of the image")),
                ("not finished", a_not_finished_log(a_deploy_project())),
                ("stale", stale),
                ("ready seen", a_board_log(a_deploy_project(), "ready seen", SEEN_SENTENCE)),
                ("no log", a_deploy_project())):
            with self.subTest(name=name):
                said, _ = show(project)
                self.assertIn("firmware", said["data"]["guide"]["done"])
                self.assertNotIn("firmware (written)", said["data"]["guide"]["done"])
                self.assertEqual(firmware_station(said), ("firmware", "done", None))

    def test_ready_seen_goes_on_to_the_deploy_in_done(self):
        said, _ = show(a_board_log(a_deploy_project(), "ready seen", SEEN_SENTENCE))
        self.assertEqual(said["data"]["guide"]["done"][-3:], ["firmware", "simulate", "deploy"])  # the fixture's passed run

    def test_with_no_simulation_the_written_firmware_ends_done(self):
        project = a_board_log(an_image(a_firmware(a_project_built_with_no_simulation())), "ready unknown", FILES_UNREAD_SENTENCE)
        said, _ = show(project)
        self.assertEqual(said["data"]["guide"]["done"][-1], "firmware (written)")
        self.assertEqual([line for line in lines_of(project) if line.strip().startswith("DONE")][0][-len("firmware (written)"):],
                         "firmware (written)")

    def test_a_failed_run_keeps_the_simulate_now_and_the_deploy_later_beside_a_written_firmware(self):
        # the refuter's finding 2 (P1106 plan): wanted, the PO's rule is about the firmware's station alone
        project = a_board_log(a_run(an_image(a_firmware(a_built_project())), "failed"), "ready unknown", FILES_UNREAD_SENTENCE)
        said, _ = show(project)
        guide = said["data"]["guide"]
        self.assertEqual(guide["now"]["phase"], "simulate")
        self.assertEqual(firmware_station(said), ("firmware", "done", "start-not-seen"))
        self.assertIn("firmware (written)", guide["done"])
        self.assertIn("deploy", guide["later"])



class ThePinMapTest(FlowTest):
    """P882 (#1250): the firmware phase is problems when the current check record names a pin name that firmware/pins.py lacks."""

    USES_JOY_SW = "import pins\nfrom machine import Pin\nJOY = Pin(pins.JOY_SW, Pin.IN)\n"
    LINE = "pin map: 0 of 1 uses found in firmware/pins.py, not found: JOY_SW (firmware/main.py:3)"

    def checked(self, pins):
        """A built project whose firmware uses pins.JOY_SW and whose pin map is `pins`, with a check record from the CLI."""
        project = a_firmware(a_built_project())
        (project / "firmware" / "main.py").write_text(self.USES_JOY_SW)
        (project / "firmware" / "pins.py").write_text(pins)
        with contextlib.redirect_stdout(io.StringIO()):
            check_firmware.main(["--project", str(project)])
        return project

    def test_a_missing_pin_name_makes_the_firmware_problems_with_the_pin_line_first_and_the_written_line_after(self):
        project = self.checked("LED = 2\n")
        said, code = show(project)
        self.assertEqual(statuses(said)["firmware"], "problems")
        first, second = says(said, "firmware")
        self.assertEqual(first, self.LINE)
        self.assertTrue(second.startswith("firmware/main.py written "), second)
        self.assertEqual(code, 1)
        self.assertIn("JOY_SW", [found for found in said["problems"] if found["subject"] == "firmware"][0]["sentence"])

    def test_the_firmware_is_now_with_the_problems_sentence_and_no_chat_offer(self):
        said, _ = show(self.checked("LED = 2\n"))
        now = said["data"]["guide"]["now"]
        self.assertEqual((now["phase"], now["says"], now["chat_offer"]),
                         ("firmware", "The firmware phase has problems. Ask Claude to go through them with you.", None))

    def test_the_free_checks_line_says_the_pin_line_too_so_it_shows_twice_on_purpose(self):
        said, _ = show(self.checked("LED = 2\n"))
        self.assertIn(self.LINE, said["data"]["guide"]["simulation"]["line"])

    def test_every_name_present_gives_no_status(self):
        said, code = show(self.checked("JOY_SW = 4\n"))
        self.assertEqual((statuses(said)["firmware"], code), (None, 0))

    def test_a_record_older_than_the_firmware_gives_no_status(self):
        project = self.checked("LED = 2\n")
        (project / "firmware" / "main.py").write_text(self.USES_JOY_SW + "# changed\n")
        self.assertIsNone(statuses(show(project)[0])["firmware"])
        self.assertEqual(says(show(project)[0], "firmware")[0][:len("firmware/main.py written")], "firmware/main.py written")

    def test_with_no_pin_map_show_says_it_is_not_there_and_not_a_count_of_found_uses(self):
        project = a_firmware(a_built_project())
        (project / "firmware" / "main.py").write_text(self.USES_JOY_SW)
        with contextlib.redirect_stdout(io.StringIO()):
            check_firmware.main(["--project", str(project)])
        said, code = show(project)
        self.assertEqual((statuses(said)["firmware"], code, says(said, "firmware")[0]),
                         ("problems", 1, "pin map: firmware/pins.py is not there, and 1 use needs it, first firmware/main.py:3"))

    def test_no_check_record_gives_no_status(self):
        project = a_firmware(a_built_project())
        self.assertIsNone(statuses(show(project)[0])["firmware"])


class TheStalePinNamesTest(FlowTest):
    """P1270 (#1829): the firmware is out of date when an older check record read other pin names than firmware/pins.py binds now."""

    USES_JOY_SW = ThePinMapTest.USES_JOY_SW
    LINE = "firmware/pins.py gained LED since the free checks read the pin names on "

    def stale(self):
        """A project checked with pins.py holding JOY_SW, then pins.py with LED too: the record is older, with other names."""
        project = ThePinMapTest.checked(self, "JOY_SW = 4\n")
        (project / "firmware" / "pins.py").write_text("JOY_SW = 4\nLED = 2\n")
        return project

    def test_the_firmware_is_out_of_date_with_the_names_first(self):
        said, _ = show(self.stale())
        self.assertEqual((statuses(said)["firmware"], marks(said)["firmware"]), ("stale", "↻"))
        first, second = says(said, "firmware")
        self.assertTrue(first.startswith(self.LINE), first)
        self.assertTrue(second.startswith("firmware/main.py written "), second)

    def test_now_on_a_stale_firmware_asks_claude_to_check_the_pin_names(self):
        now = show(self.stale())[0]["data"]["guide"]["now"]
        self.assertEqual((now["phase"], now["by"], now["says"]), ("firmware", ["claude"], "The pin names changed after the free checks last read them. Ask Claude to check the firmware's pin names against the new pins.py, for free."))

    def test_the_text_view_marks_the_firmware_out_of_date(self):
        row = next(row for row in lines_of(self.stale()) if " firmware: " in row)
        self.assertIn("↻", row)
        self.assertIn("out of date", row)
        self.assertIn(self.LINE, row)

    def test_the_page_marks_the_firmware_out_of_date(self):
        project = self.stale()
        write_page(project)
        page = (project / "page.html").read_text()
        self.assertIn("out of date", page)
        self.assertIn(html.escape(self.LINE), page)

    def test_a_missing_name_on_a_current_record_stays_problems(self):
        said, _ = show(ThePinMapTest.checked(self, "LED = 2\n"))
        self.assertEqual(statuses(said)["firmware"], "problems")

    def test_next_is_the_check_firmware_step(self):
        said, _ = show(self.stale())
        self.assertEqual([(step["op"], step["why"]) for step in said["next"]], [("check-firmware", PIN_NAMES_WHY)])

    def test_a_moved_pin_keeps_the_firmware_with_no_status(self):
        project = ThePinMapTest.checked(self, "JOY_SW = 4\n")
        (project / "firmware" / "pins.py").write_text("JOY_SW = 5\n")
        self.assertIsNone(statuses(show(project)[0])["firmware"])


class TheRewireTest(FlowTest):
    """P1270 (#1829): after a rebuild that changes the wiring, NOW says to rewire with the count of the changes the sheet lists,
    until a check or a board log comes after the list's first sheet. It is a fact that opens the breadboard, which keeps no status."""

    def a_rebuilt_project(self):
        """A project with firmware and a check record of the button-only design, then rebuilt as button-light: its sheet lists
        changes and its pins.py gained LED. The record is older than the sheet or in its second, and the build is current."""
        project = a_firmware(a_built_project())
        golden_breadboard.rebuild_as(project, "button-only-xiao")
        (project / "firmware" / "pins.py").write_text(pin_map_writer.pin_module_for(str(project / "requirements.json")).module)
        sheet_module.write(project / "requirements.json", project / "breadboard.md")
        with contextlib.redirect_stdout(io.StringIO()):
            check_firmware.main(["--project", str(project)])
        return self.rebuilt_as(project, "button-light-xiao")

    def rebuilt_as(self, project, fixture):
        """`project` rebuilt as `fixture`: the sheet written again, pins.py and the build record too, as a `--keep` build does."""
        golden_breadboard.rebuild_as(project, fixture)
        sheet_module.write(project / "requirements.json", project / "breadboard.md", None, wired_board.acted_at(project))
        (project / "firmware" / "pins.py").write_text(pin_map_writer.pin_module_for(str(project / "requirements.json")).module)
        record = BuildRecordStore(project).read()  # the helper writes the record again after the last rebuild: else the sheet reads stale
        BuildRecordStore(project, clock=FakeClock()).write({key: value for key, value in dict(
            record, requirements_sha256=sha256_of(project / "requirements.json")).items() if key not in ("schema", "at")})
        return project

    @staticmethod
    def built_again(project):
        """The same design built once more, as a `--keep` build does: the sheet and pins.py written again from the requirements."""
        sheet_module.write(project / "requirements.json", project / "breadboard.md")
        (project / "firmware" / "pins.py").write_text(pin_map_writer.pin_module_for(str(project / "requirements.json")).module)

    @staticmethod
    def listed_at(project, moment):
        """`base.listed_at` of the wiring record of `project` set to `moment`."""
        path = project / "wiring-record.json"
        held = json.loads(path.read_text())
        held["base"]["listed_at"] = moment
        path.write_text(json.dumps(held))

    def listing(self, project, *lines):
        """breadboard.md with a change section of `lines`, its time kept: what the sheet says is what the guide reads."""
        text = "\n".join(["## Wiring", "", "### Changes since the sheet spark wrote on 2026-11-21 10:00", "", "Use this list only if.", ""]
                         + ["- " + line for line in lines] + ["", "### Steps", "", "1. Put the board in."])
        stat = (project / "breadboard.md").stat()
        (project / "breadboard.md").write_text(text)
        os.utime(project / "breadboard.md", ns=(stat.st_atime_ns, stat.st_mtime_ns))
        return project

    @staticmethod
    def record_at(project, moment):
        """The check-firmware record of `project` as if it was saved at `moment`."""
        path = project / ".spark" / "check-firmware.json"
        path.write_text(json.dumps(dict(json.loads(path.read_text()), at=moment)))

    def guide(self, project):
        return show(project)[0]["data"]["guide"]

    def test_a_rebuild_with_a_new_pin_moves_now_off_the_simulation(self):
        project = self.a_rebuilt_project()
        said, _ = show(project)
        now = said["data"]["guide"]["now"]
        self.assertEqual((now["phase"], now["by"]), ("breadboard", ["you", "claude"]))
        self.assertEqual(now["changes"], bench_changes.listed_count((project / "breadboard.md").read_text()))
        self.assertGreater(now["changes"], 0)
        self.assertEqual(statuses(said)["firmware"], "stale")

    def test_a_moved_pin_says_rewire_and_the_firmware_is_not_stale(self):
        project = self.a_rebuilt_project()
        self.listing(project, "Move the green jumper from board D10: it now goes to the row of TactileButton A (it went to B).")
        kept = json.loads((project / ".spark" / "check-firmware.json").read_text())["data"]["pin_map"]["names"]
        (project / "firmware" / "pins.py").write_text("".join("%s = %d\n" % (name, 30 + index) for index, name in enumerate(kept)))
        said, _ = show(project)  # the record read the same names on other numbers: it is older, and its names are pins.py's
        self.assertIsNone(statuses(said)["firmware"])
        self.assertEqual((said["data"]["guide"]["now"]["phase"], said["data"]["guide"]["now"]["changes"]), ("breadboard", 1))

    def test_next_is_the_check_firmware_step(self):
        said, _ = show(self.a_rebuilt_project())
        self.assertEqual([(step["op"], step["why"]) for step in said["next"]], [("check-firmware", REWIRE_WHY)])

    def test_the_count_is_the_sheet_s_own(self):
        project = self.a_rebuilt_project()
        three = self.guide(self.listing(project, "Take out R1.", "Take out R2.", "Take out R3."))["now"]
        self.assertEqual((three["changes"], three["says"].startswith("breadboard.md lists 3 changes under")), (3, True))
        one = self.guide(self.listing(project, "Take out R1."))["now"]
        self.assertEqual((one["changes"], one["says"].startswith("breadboard.md lists 1 change under")), (1, True))

    def test_the_sentence_states_only_the_sheet(self):
        says_now = self.guide(self.a_rebuilt_project())["now"]["says"]
        self.assertTrue(says_now.startswith("breadboard.md lists "), says_now)
        self.assertIn("If you have not made them yet", says_now)
        self.assertNotIn("changed the wiring", says_now)

    def test_a_check_after_the_list_s_first_sheet_closes_the_rewire(self):
        project = self.a_rebuilt_project()
        self.listed_at(project, "2026-11-20T09:00:00+01:00")  # the check below is stamped with the real clock: the same second closes nothing
        check_firmware_main(project)
        guide = self.guide(project)
        self.assertNotEqual(guide["now"]["phase"], "breadboard")
        self.assertEqual(next(row for row in guide["stations"] if row["phase"] == "breadboard")["place"], "done")
        self.assertEqual(next(row for row in guide["stations"] if row["phase"] == "breadboard")["note"], "unseen")
        self.assertIsNone(statuses(show(project)[0])["firmware"])

    def test_a_board_log_after_the_list_s_first_sheet_closes_the_rewire(self):
        project = self.a_rebuilt_project()
        self.listed_at(project, "2026-11-20T09:00:00+01:00")  # a board log of LOGGED_AT (23 Nov) is later, and the sheet's own time is the real clock
        self.record_at(project, "2026-11-19T09:00:00+01:00")  # and the check is earlier
        self.assertEqual(self.guide(project)["now"]["phase"], "breadboard")
        a_board_log(project, "ready seen", SEEN_SENTENCE)
        self.assertNotEqual(self.guide(project)["now"]["phase"], "breadboard")

    def test_a_rebuild_of_the_same_design_after_a_check_names_no_rewire(self):
        """P1363: the list's first sheet is old and the check came after it; building the same design again rewrites the sheet
        (a newer mtime) but keeps the list's time. `listed_at` is set by hand: `sheet.write` makes its WiringLogStore with no clock,
        and the real order (first sheet, check, rebuild) runs in one second, where a check is no follow-up."""
        project = self.a_rebuilt_project()
        self.listed_at(project, "2026-11-20T09:00:00+01:00")
        check_firmware_main(project)
        self.built_again(project)
        self.assertGreater(bench_changes.listed_count((project / "breadboard.md").read_text()), 0)
        self.assertEqual(json.loads((project / "wiring-record.json").read_text())["base"]["listed_at"], "2026-11-20T09:00:00+01:00")
        guide = self.guide(project)
        self.assertNotEqual(guide["now"]["phase"], "breadboard")
        self.assertIsNone(guide["now"]["changes"])
        self.assertEqual(next(row for row in guide["stations"] if row["phase"] == "breadboard")["place"], "done")
        self.assertEqual([row for row in lines_of(project) if row.strip().startswith("NOW (breadboard)")], [])

    def test_a_rebuild_of_another_design_after_a_check_names_the_rewire_with_the_count(self):
        project = self.a_rebuilt_project()
        self.listed_at(project, "2026-11-20T09:00:00+01:00")
        check_firmware_main(project)
        checked_at = json.loads((project / ".spark" / "check-firmware.json").read_text())["at"]
        self.rebuilt_as(project, "button-only-xiao")
        count = bench_changes.listed_count((project / "breadboard.md").read_text())
        now = self.guide(project)["now"]
        self.assertEqual((now["phase"], now["changes"]), ("breadboard", count))
        self.assertGreater(count, 0)
        self.assertTrue([row for row in lines_of(project) if row.strip().startswith("NOW (breadboard)") and "lists %d change" % count in row])
        listed_at = json.loads((project / "wiring-record.json").read_text())["base"]["listed_at"]
        self.assertFalse(datetime.datetime.fromisoformat(listed_at) < datetime.datetime.fromisoformat(checked_at))

    def test_no_firmware_keeps_the_two_jobs(self):
        project = self.a_rebuilt_project()
        (project / "firmware" / "main.py").unlink()
        now = self.guide(project)["now"]
        self.assertEqual((now["phase"], now["changes"], now["says"]), ("firmware", None, "Two jobs, in any order: wire the breadboard (%d steps, power off), and ask Claude to write the firmware. Spark cannot see your wiring. Keep main.py thin, with the code in modules it calls, so the free checks can import them." % now["steps"]))
        self.assertEqual(next(row for row in self.guide(project)["stations"] if row["phase"] == "breadboard")["place"], "now")

    def test_a_stale_sheet_asks_for_the_build_not_the_rewire(self):
        project = self.a_rebuilt_project()
        (project / "dist" / "board" / "built-from.json").write_text(json.dumps({"requirements": {"board": "another"}}))
        now = self.guide(project)["now"]
        self.assertEqual(now["says"], "The wiring sheet is out of date. Ask Claude to build the board again.")
        self.assertIsNone(now["changes"])
        self.assertEqual(show(project)[0]["next"][0]["op"], "build-board")  # P1413

    def test_changes_is_null_on_every_other_now(self):
        for project in (a_built_project(), a_firmware(a_built_project()), a_project_built_with_no_simulation_now()):
            with self.subTest(project=project):
                self.assertIsNone(self.guide(project)["now"]["changes"])
                self.assertIn("changes", self.guide(project)["now"])

    def test_changes_is_null_while_an_earlier_phase_is_now_though_a_rewire_is_open(self):
        project = with_needs(self.a_rebuilt_project(), [{"id": "soil", "does": "sense", "what": "soil-moisture"}])
        now = self.guide(project)["now"]
        self.assertNotEqual(now["phase"], "breadboard")
        self.assertIsNone(now["changes"])

    def test_the_text_view_says_now_breadboard(self):
        project = self.a_rebuilt_project()
        count = self.guide(project)["now"]["changes"]
        self.assertTrue([row for row in lines_of(project) if row.strip().startswith("NOW (breadboard)") and "lists %d change" % count in row],
                        lines_of(project))

    def test_the_json_says_it(self):
        project = self.a_rebuilt_project()
        with contextlib.redirect_stdout(io.StringIO()) as out:
            flow.main(["show", "--project", str(project), "--json"])
        self.assertGreater(json.loads(out.getvalue())["data"]["guide"]["now"]["changes"], 0)

    def test_the_page_shows_the_rewire_sentence_and_opens_the_wiring_fold(self):
        project = self.a_rebuilt_project()
        write_page(project)
        page = (project / "page.html").read_text()
        self.assertIn("</strong> %s</p>" % html.escape(self.guide(project)["now"]["says"]), page)  # NEXT's paragraph
        self.assertIn('data-fold="wiring" open', page)

    def test_show_reads_the_check_record_twice(self):
        project = self.a_rebuilt_project()
        counted, real = [], checks_reading.read_check
        checks_reading.read_check = lambda folder, name: counted.append(name) or real(folder, name)  # no mock.patch (T2)
        self.addCleanup(setattr, checks_reading, "read_check", real)
        run_operation(ShowFlow(), {"project": str(project)}, FakeOutsideWorld(clock=FakeClock()))
        self.assertEqual(counted.count("check-firmware"), 2)


def check_firmware_main(project):
    """The free checks run on `project`, as the CLI runs them: the record is stamped with the real clock."""
    with contextlib.redirect_stdout(io.StringIO()):
        check_firmware.main(["--project", str(project)])


#: The bench's sentence in a board log of a flash that did not finish (P1092), and the flow's words for it.
NOT_FINISHED_SENTENCE = "a flash command failed, so the board may be erased and not written"
FLASH_NOT_FINISHED_WORDS = "flash not finished, nothing read back, the board may be erased"
NOT_FINISHED_NOW = ("The last flash did not finish, so the board may be erased. The board log says what failed. Ask Claude "
                    "to look at the board with you, then run the deploy again in your terminal.")


def a_not_finished_log(project, reason="flash_failed", **kw):
    """A board log of a flash that did not finish after the yes (P1092), in the layout the bench writes."""
    return a_board_log(project, "flash not finished", NOT_FINISHED_SENTENCE, reason=reason,
                       facts_line="facts file: not written: the flash did not finish", **kw)


class DeployInAHome(FlowTest):
    """P1286: a project whose now is the deploy. HOME is a resolved temp folder that holds the project, the store is its
    default one (no XDG_DATA_HOME), and the scripts are a stub folder under it. `line` is the look's line to type, and
    `shown` runs show with those scripts. It holds no test: TheLineToTypeTest and the page's test build on it."""

    def setUp(self):
        super().setUp()
        self.project = a_firmware(a_project_built_with_no_simulation()).resolve()  # the deploy is now
        self.person = self.project.parent
        self.store = self.person / ".local" / "share" / "spark"
        shutil.copytree(self.home, self.store)
        self.scripts = self.person / "spark" / "scripts"
        self.scripts.mkdir(parents=True)
        (self.scripts / "look.py").write_text("")
        patch_environ(self, "XDG_DATA_HOME", HOME=str(self.person), SPARK_HOME=str(self.store))
        self.line = '"$HOME"/spark/scripts/look.py --project "$HOME"%s --no-simulation' % shlex.quote("/" + self.project.name)

    def shown(self, project=None):
        return run_operation(ShowFlow(table=TABLE._replace(folder=self.scripts)), {"project": str(project or self.project)}, FakeOutsideWorld(clock=FakeClock()))


class TheLineToTypeTest(DeployInAHome):
    """P1286 step 3: the deploy's now carries `command`, the line a person types for its step in the `"$HOME"` form, or
    `no_command`, the one sentence why there is none; every other now has both null. With the suite's scratch store,
    `command` is null. `next` keeps its steps and their env."""

    def test_the_deploy_now_holds_the_look_s_line_and_next_keeps_its_env(self):
        result = self.shown()
        now = result.data["guide"]["now"]
        self.assertEqual((now["phase"], now["command"], now["no_command"]), ("deploy", self.line, None))
        self.assertEqual([(step.op, step.env) for step in result.next], [("look", {"SPARK_HOME": str(self.store)})])

    def test_the_text_view_prints_the_line_under_now(self):
        lines = list(self.shown().lines)
        self.assertTrue(lines[0].startswith("  NOW (deploy): "), lines[0])
        self.assertEqual(lines[1], "  %s: %s" % (LINE_TO_TYPE_LABEL, self.line))

    def test_with_the_suite_s_scratch_store_the_deploy_says_why_there_is_no_line(self):
        with mock.patch.dict(os.environ, {"SPARK_HOME": str(self.home)}):
            now = self.shown().data["guide"]["now"]
            self.assertEqual((now["command"], now["no_command"]), (None, NO_LINE_TO_TYPE_SAYS))
            self.assertEqual(lines_of(self.project)[1], "  " + NO_LINE_TO_TYPE_SAYS)

    def test_a_now_that_is_not_the_deploy_has_both_null(self):
        project = a_project_built_with_no_simulation().resolve()
        with mock.patch.dict(os.environ, {"HOME": str(project.parent)}):
            now = self.shown(project).data["guide"]["now"]
        self.assertEqual((now["phase"], now["command"], now["no_command"]), ("firmware", None, None))

    def test_the_reading_adds_the_keys_and_the_guide_alone_does_not(self):
        self.assertNotIn("command", flow_and_guide(self.project)[1]["now"])


class TheFlashNotFinishedTest(FlowTest):
    """P1092 tests 6 to 8: a board log of a flash that did not finish after the yes is problems: the board may be erased.
    It wins over a stale image, because each stale opener speaks of the image that the last deploy wrote, and nothing was
    read back. The newest log wins, either way."""

    def test_a_flash_not_finished_is_problems_and_says_the_board_may_be_erased(self):
        for reason, words in (("flash_failed", "a flash command failed"), ("grant_ended", "your yes ended before the erase's retry")):
            with self.subTest(reason=reason):
                said, code = show(a_not_finished_log(a_deploy_project(), reason))
                self.assertEqual((code, deploy_of(said)["status"], deploy_of(said)["mark"]), (1, "problems", "✗"))
                self.assertEqual(deploy_of(said)["says"], [logged(FLASH_NOT_FINISHED_WORDS, "Cause in the log: %s." % words)])
                self.assertEqual(said["data"]["deploy"], {"at": "2026-11-23T14:09:49+01:00", "image": hashlib.sha256(b"an image").hexdigest(),
                                                          "verdict": "flash not finished", "cause": reason, "fact": "current",
                                                          "read_back": False})
                self.assertEqual((said["data"]["guide"]["now"]["by"], said["data"]["guide"]["now"]["says"]),
                                 (["your terminal"], NOT_FINISHED_NOW))

    def test_a_crash_and_a_ctrl_c_in_the_flash_have_their_own_words(self):
        # P1096 test 6: the two new causes of a flash that did not finish
        for reason, words in (("crash", "spark crashed during the deploy"), ("interrupted", "a Ctrl-C interrupted the deploy")):
            with self.subTest(reason=reason):
                said, _ = show(a_not_finished_log(a_deploy_project(), reason))
                self.assertEqual(deploy_of(said)["says"], [logged(FLASH_NOT_FINISHED_WORDS, "Cause in the log: %s." % words)])
                self.assertIs(said["data"]["deploy"]["read_back"], False)

    def test_a_verify_that_did_not_finish_is_partial_and_says_the_start_was_not_confirmed(self):
        # P1110 test 5: the flash finished, so the board log says ready unknown, and nothing claims a read-back either way
        from spark.flow.flow_codes import DEPLOY_NO_START_NOW, UNSURE_WORDS
        for reason, words in (("crash", "spark crashed during the deploy"), ("interrupted", "a Ctrl-C interrupted the deploy")):
            with self.subTest(reason=reason):
                said, _ = show(a_board_log(a_deploy_project(), "ready unknown", "spark crashed while it read the board after the flash",
                                           reason=reason, facts_line="facts file: not known: the read after the flash did not finish"))
                self.assertEqual((deploy_of(said)["status"], said["data"]["deploy"]["read_back"]), ("partial", None))
                self.assertEqual(deploy_of(said)["says"], [logged(UNSURE_WORDS, "Cause in the log: %s." % words)])
                self.assertEqual(said["data"]["guide"]["now"]["says"], DEPLOY_NO_START_NOW)

    def test_it_wins_over_a_stale_image_and_the_fact_is_still_said_in_the_data(self):
        other = a_not_finished_log(a_deploy_project(), image=b"another image")
        # on a board Wokwi has no model of, the simulate is counted as done, so the deploy's NOW is the guide's
        newer = a_not_finished_log(an_image(a_firmware(a_project_built_with_no_simulation())))
        os.utime(newer / "firmware" / "main.py", (1_700_007_200, 1_700_007_200))
        none = a_not_finished_log(an_image(a_firmware(a_project_built_with_no_simulation())))
        (none / "sim" / "image.bin").unlink()
        for project, fact, image in ((other, "image-differs", b"another image"), (newer, "firmware-newer", b"an image"),
                                     (none, "no-image", b"an image")):
            with self.subTest(fact=fact):
                said, _ = show(project)
                self.assertEqual((deploy_of(said)["status"], said["data"]["deploy"]["fact"]), ("problems", fact))
                self.assertEqual(deploy_of(said)["says"], [logged(FLASH_NOT_FINISHED_WORDS, "Cause in the log: a flash command failed.", image=image)])
                self.assertEqual(said["data"]["guide"]["now"]["says"], NOT_FINISHED_NOW)

    def test_the_newest_log_wins_both_ways(self):
        older, newer = "2026-11-23T14-00-00", "2026-11-23T15-00-00"
        said, _ = show(a_not_finished_log(a_board_log(a_deploy_project(), "ready seen", SEEN_SENTENCE, name=older), name=newer))
        self.assertEqual(deploy_of(said)["status"], "problems")
        self.assertTrue(deploy_of(said)["says"][-1].endswith("2 deploys logged."), deploy_of(said)["says"])
        said, _ = show(a_board_log(a_not_finished_log(a_deploy_project(), name=older), "ready seen", SEEN_SENTENCE, name=newer))
        self.assertEqual(deploy_of(said)["status"], "ok")


def with_secrets(project, text):
    """`project` with firmware/wifi_secrets.py holding `text`."""
    (project / "firmware").mkdir(parents=True, exist_ok=True)
    (project / "firmware" / "wifi_secrets.py").write_text(text, encoding="utf-8")
    return project


def chat_offer(project):
    """The guide's `now.chat_offer` of `project` (P1122)."""
    return show(project)[0]["data"]["guide"]["now"]["chat_offer"]


class TheChatOfferTest(FlowTest):
    """P1122, D3: the guide's now names the chat offer whose job its NOW sentence asks Claude for, one row of the plan's
    table per test, and None beside any sentence that asks for something else. The keys are literals here."""

    def test_a_firmware_not_started_asks_claude_to_write_the_firmware_with_two_jobs_or_one(self):
        for project in (a_project_built_with_no_simulation(), a_built_project()):
            with self.subTest(project=project):
                self.assertEqual(chat_offer(project), "write-firmware")

    def test_a_simulate_with_no_sim_files_asks_for_the_build_so_it_names_none(self):
        project = a_firmware(a_built_project())
        self.assertEqual((show(project)[0]["data"]["guide"]["now"]["phase"], chat_offer(project)), ("simulate", None))

    def test_a_simulate_not_started_asks_to_run_the_simulation_with_a_scenario_or_none(self):
        for scenario in ((), ("a.scenario.yaml",)):
            with self.subTest(scenario=scenario):
                project = a_firmware(a_built_project())
                (project / "sim").mkdir()
                (project / "sim" / "wokwi.toml").write_text('[wokwi]\nversion = 1\nfirmware = "image.bin"\n')
                for name in scenario:
                    (project / "sim" / "scenarios").mkdir()
                    (project / "sim" / "scenarios" / name).write_text("name: a\n")
                self.assertEqual((statuses(show(project)[0])["simulate"], chat_offer(project)), ("not-started", "run-simulation"))

    def test_an_image_no_run_tested_asks_to_run_the_simulation_with_a_scenario_or_none(self):
        for scenario in ((), ("a.scenario.yaml",)):
            with self.subTest(scenario=scenario):
                project = a_simulate_now(a_built_project(), *scenario)
                self.assertEqual((statuses(show(project)[0])["simulate"], chat_offer(project)), (None, "run-simulation"))

    def test_a_failed_run_or_an_image_older_than_the_firmware_names_none(self):
        failed = a_run(an_image(a_firmware(a_built_project())), "failed")
        older = a_run(an_image(a_firmware(a_built_project())), "passed")
        os.utime(older / "firmware" / "main.py", (1_700_007_200, 1_700_007_200))
        for project in (failed, older):
            with self.subTest(project=project):
                self.assertEqual((show(project)[0]["data"]["guide"]["now"]["phase"], chat_offer(project)), ("simulate", None))

    def test_a_firmware_with_problems_or_that_could_not_run_names_none(self):
        # FirmwareReader gives problems only from a check record's missing pin name (P882) and never could-not-run, so D3's last
        # firmware row is reached with a Phase value
        for status in ("problems", "could-not-run"):
            with self.subTest(status=status):
                self.assertIsNone(chat_offer_of(who_and_sentence(Phase("firmware", status, "?", "Claude", ["said"], []), [], NO_IMAGE_FACT)))

    def test_a_simulate_with_problems_names_none(self):
        project = a_firmware(a_project_built_with_no_simulation())
        (project / "sim").mkdir()
        (project / "sim" / "wokwi.toml").write_text('[wokwi]\nversion = 1\nfirmware = 42\n')
        self.assertEqual((statuses(show(project)[0])["simulate"], chat_offer(project)), ("problems", None))

    def test_a_deploy_not_started_asks_claude_to_look_at_the_board_and_next_is_still_the_look(self):
        said = show(a_deploy_project())[0]
        self.assertEqual((said["data"]["guide"]["now"]["chat_offer"], said["data"]["guide"]["now"]["offer"]), ("look-at-board", None))
        self.assertEqual([step["op"] for step in said["next"]], ["look"])

    def test_a_flash_that_did_not_finish_asks_to_look_at_the_board_even_on_another_image(self):
        for image in (b"an image", b"another image"):
            with self.subTest(image=image):
                project = a_not_finished_log(a_deploy_project(), image=image)
                self.assertEqual((deploy_of(show(project)[0])["status"], chat_offer(project)), ("problems", "look-at-board"))

    def test_a_deploy_of_another_image_asks_to_look_at_the_board(self):
        project = a_board_log(a_deploy_project(), "ready seen", SEEN_SENTENCE, image=b"another image")
        self.assertEqual((deploy_of(show(project)[0])["status"], chat_offer(project)), ("stale", "look-at-board"))

    def test_a_stale_deploy_that_needs_the_image_made_first_names_none(self):
        # making the image is no chat offer yet (the plan's Q2), so no block shows beside "make the image again"
        newer = a_board_log(an_image(a_firmware(a_project_built_with_no_simulation())), "ready seen", SEEN_SENTENCE)
        os.utime(newer / "firmware" / "main.py", (1_700_007_200, 1_700_007_200))
        none = a_board_log(an_image(a_firmware(a_project_built_with_no_simulation())), "ready seen", SEEN_SENTENCE)
        (none / "sim" / "image.bin").unlink()
        for project, fact in ((newer, "firmware-newer"), (none, "no-image")):
            with self.subTest(fact=fact):
                said = show(project)[0]
                self.assertEqual((said["data"]["deploy"]["fact"], said["data"]["guide"]["now"]["chat_offer"]), (fact, None))

    def test_a_deploy_log_that_cannot_be_read_names_none(self):
        project = a_board_log(a_deploy_project(), "ready not read", "x")
        self.assertEqual((deploy_of(show(project)[0])["status"], chat_offer(project)), ("could-not-run", None))

    def test_a_deploy_phase_that_is_partial_with_no_board_log_says_could_not_run_and_names_none(self):
        # P1133: a phase list the guide's own deploy read does not match (a swapped list) used to name the look's tell
        # beside "could not run"; the sentence's value, could-not-run, has no chat offer
        project = Path(tempfile.mkdtemp())
        now = guide_of(project, [Phase("deploy", "partial", "?", "you", ["said"], [])], steps=lambda _project: None)["now"]
        self.assertEqual((now["says"], now["chat_offer"]), ("The deploy phase could not run. Ask Claude to read you why.", None))

    def test_any_other_phase_names_none_and_a_build_now_keeps_its_offer(self):
        idea = Path(tempfile.mkdtemp()) / "plant-alarm"
        idea.mkdir()
        build = with_needs(Path(tempfile.mkdtemp()) / "plant-alarm", [
            {"id": "board", "does": "compute", "what": "microcontroller", "pick": [{"board": "xiao-esp32-c6"}]}])
        (build / "requirements.json").write_text(json.dumps({"board": "xiao-esp32-c6", "parts": [], "board_only": True}))
        self.assertIsNone(chat_offer(idea))
        now = show(build)[0]["data"]["guide"]["now"]
        self.assertEqual((now["phase"], now["offer"], now["chat_offer"]), ("build", "build", None))


class TheNextWordsOnThePageTest(FlowTest):
    """P1290: over a tell the page's NEXT says the situation, and `show` and its JSON keep the guide's whole sentence."""

    def test_the_two_jobs_keep_their_whole_sentence_in_show_and_say_the_short_one_on_the_page(self):
        from spark.flow.page_file import FlowPageStore, write_page
        project = a_project_built_with_no_simulation()
        said = show(project)[0]
        self.assertTrue(said["data"]["guide"]["now"]["says"].startswith("Two jobs, in any order: wire the breadboard (9 steps, power off), and ask Claude to write the firmware."))
        self.assertTrue(now_line(project).startswith("  NOW (firmware): Two jobs, in any order: wire the breadboard (9 steps, power off), and ask Claude to write the firmware."))
        write_page(project, store=FlowPageStore())
        page = (project / "page.html").read_text(encoding="utf-8")
        self.assertIn("NEXT</strong> Two jobs, in any order: wire the breadboard (9 steps, power off), and get the firmware from Claude. "
                      "Spark cannot see your wiring. Paste the line below in Claude Code.", page)
        self.assertNotIn("and ask Claude to write the firmware", page)

    def test_the_simulation_keeps_its_sentence_in_show_and_says_the_short_one_on_the_page(self):
        from spark.flow.page_file import FlowPageStore, write_page
        project = a_simulate_now(a_built_project(), "a.scenario.yaml")
        said = show(project)[0]
        self.assertEqual(said["data"]["guide"]["now"]["says"], FREE_PATH_SAYS)
        write_page(project, store=FlowPageStore())
        page = (project / "page.html").read_text(encoding="utf-8")
        self.assertIn("NEXT</strong> No simulation tested this firmware yet. Paste the line below in Claude Code. "
                      "You run the scenario in your own terminal. It uses Wokwi CI minutes.", page)


class TheNowSentenceTest(unittest.TestCase):
    """P1133: each NOW sentence picker returns a NowSentence, whose `chosen_by` is the (phase, value) it chose the sentence by,
    and `chat_offer_of` is the one lookup of that pair in CHAT_NOW. The pairs and the words are literals here."""

    def test_each_guide_sentence_carries_the_value_it_was_chosen_by(self):
        for phase, fact, written, chosen_by, starts in (
                (Phase("simulate", "not-started", "?", "you", ["said"], []), ImageFact("no-sim-files", None), True,
                 ("simulate", "no-sim-files"), "No simulation files yet"),
                (Phase("simulate", "not-started", "?", "you", ["said"], []), NO_IMAGE_FACT, False,
                 ("simulate", "no-scenario"), "No scenario is written yet"),
                (Phase("simulate", None, "?", "you", ["said"], []), ImageFact("run-failed", "a.log"), True,
                 ("simulate", "run-failed"), "A run failed on this image (a.log)"),
                (Phase("firmware", "not-started", "?", "Claude", ["said"], []), NO_IMAGE_FACT, True,
                 ("firmware", "not-started"), "Ask Claude in the chat to write the firmware"),
                (Phase("firmware", "problems", "?", "Claude", ["said"], []), NO_IMAGE_FACT, True,
                 ("firmware", "problems"), "The firmware phase has problems"),
                (Phase("deploy", "partial", "?", "you", ["said"], []), NO_IMAGE_FACT, True,
                 ("deploy", "could-not-run"), "The deploy phase could not run")):
            with self.subTest(chosen_by=chosen_by):
                told = who_and_sentence(phase, [], fact, written)
                self.assertEqual(told.chosen_by, chosen_by)
                self.assertTrue(told.says.startswith(starts), told.says)

    def test_each_open_deploy_sentence_carries_the_value_it_was_chosen_by(self):
        logged = board_log.LoggedDeploy("2026-11-26T10:00:00+01:00", "abc", "ready unknown", "board_lost")
        not_finished = board_log.LoggedDeploy("2026-11-26T10:00:00+01:00", "abc", "flash not finished", None)
        for state, chosen_by in (
                (DeployState(1, logged, "image-differs", "stale", None), ("deploy", "image-differs")),
                (DeployState(1, not_finished, "current", "problems", None), ("deploy", "flash not finished")),
                (DeployState(1, logged._replace(verdict="ready not seen"), "current", "problems", None), ("deploy", "problems")),
                (DeployState(1, logged, "current", "partial", None), ("deploy", "partial"))):
            with self.subTest(chosen_by=chosen_by):
                self.assertEqual(deploy_reading.deploy_now(state).chosen_by, chosen_by)

    def test_the_chat_offer_is_one_lookup_of_that_value(self):
        for chosen_by, offer in ((("deploy", "flash not finished"), "look-at-board"), (("simulate", "no-scenario"), "run-simulation"),
                                 (("deploy", "problems"), None), (("deploy", "could-not-run"), None)):
            with self.subTest(chosen_by=chosen_by):
                self.assertEqual(chat_offer_of(flow_codes.NowSentence(["claude"], "x", chosen_by)), offer)

    def test_a_stale_parts_list_is_a_picker_too_and_names_no_chat_offer(self):
        for written in (True, False, None):
            with self.subTest(written=written):
                told = requirements_now(["Claude"], written)
                self.assertEqual((told.chosen_by, chat_offer_of(told)), (("requirements", "stale"), None))

    def test_every_key_of_the_chat_offer_table_is_a_value_some_picker_returns(self):
        # the pairs the pickers return for the phases that have a chat offer, and the stale parts list (the plan's table)
        returned = {("simulate", "no-sim-files"), ("simulate", "no-scenario"), ("simulate", "run-failed"),
                    ("simulate", "image-older"), ("simulate", "image-untested"), ("simulate", "not-started"),
                    ("firmware", "not-started"), ("firmware", "problems"), ("firmware", "could-not-run"),
                    ("simulate", "problems"), ("simulate", "could-not-run"),
                    ("deploy", "not-started"), ("deploy", "problems"), ("deploy", "could-not-run"), ("deploy", "partial"),
                    ("deploy", "firmware-newer"), ("deploy", "no-image"), ("deploy", "image-differs"),
                    ("deploy", "flash not finished"), ("requirements", "stale")}
        self.assertLessEqual(set(flow_codes.CHAT_NOW), returned)
        for key, offer in flow_codes.CHAT_NOW.items():
            with self.subTest(key=key):
                self.assertTrue(flow_codes.OFFER_KINDS[offer].tell)


class TheOfferKindsTableTest(unittest.TestCase):
    """P1115, P1122: the rules of the one table of offer kinds. The kinds, the keys and the words are literals here."""

    def test_the_table_holds_the_seven_kinds_in_order(self):
        self.assertEqual(list(flow_codes.OFFER_KINDS),
                         ["pick", "requirements", "build", "needs-drop", "write-firmware", "run-simulation", "look-at-board"])

    def test_a_kind_with_a_tell_is_never_sent_from_the_page_and_a_sent_kind_has_no_tell(self):
        for kind, row in flow_codes.OFFER_KINDS.items():
            with self.subTest(kind=kind):
                self.assertFalse(row.tell and row.from_page)

    def test_a_tell_names_the_job_never_the_how(self):
        tells = [row.tell for row in flow_codes.OFFER_KINDS.values() if row.tell]
        self.assertEqual(len(tells), 3)
        for tell in tells:
            with self.subTest(tell=tell):
                self.assertFalse([part for part in ("/spark:", ".py", "--", "/") if part in tell])
                self.assertTrue(tell.endswith("."))

    def test_every_chat_offer_the_guide_names_has_a_tell(self):
        named = set(flow_codes.CHAT_NOW.values())
        self.assertEqual(named, {"write-firmware", "run-simulation", "look-at-board"})
        self.assertEqual([kind for kind in named if not flow_codes.OFFER_KINDS[kind].tell], [])

    def test_kind_of_is_the_word_before_the_first_colon(self):
        self.assertEqual(flow_codes.kind_of("pick:light:led-red-5mm"), "pick")
        self.assertEqual(flow_codes.kind_of("needs-drop:light"), "needs-drop")
        self.assertEqual(flow_codes.kind_of("build"), "build")

    def test_only_a_pick_the_parts_list_and_the_build_are_sendable(self):
        for key in ("pick:light:led-red-5mm", "pick", "requirements", "build"):
            with self.subTest(key=key):
                self.assertTrue(flow_codes.is_sendable(key))
                self.assertFalse(flow_codes.in_chat(key))
        for key in ("needs-drop:light", "write-firmware", "run-simulation", "look-at-board"):
            with self.subTest(key=key):
                self.assertFalse(flow_codes.is_sendable(key))
                self.assertTrue(flow_codes.in_chat(key))
        for key in ("deploy", "simulate:main", ""):
            with self.subTest(key=key):
                self.assertFalse(flow_codes.is_sendable(key))
                self.assertFalse(flow_codes.in_chat(key))  # a kind spark does not know is in no chat either
        self.assertEqual(flow_codes.SENDABLE, ("pick", "requirements", "build"))

    def test_one_row_s_from_page_turns_the_button_off_for_the_guide_the_page_and_the_run(self):
        build_offer = {"key": "build", "label": "Build the board", "effect": "e", "makes_stale": []}
        now = SimpleNamespace(offers=[Offer("build", "Build the board", "e", [], NextStep("build-board", [], "w"))])
        offered = {"build": now.offers[0]}
        request = run_request.PageRequest("00000000-0000-0000-0000-000000000000", "build", "0" * 12)
        self.assertEqual(job_offer(now), "build")
        self.assertEqual(list(flow_page.page_words([{"offers": [build_offer]}])["offers"]), ["build"])
        self.assertIsNone(run_request.refusal_of(request, offered, "0" * 64))
        on = flow_codes.OFFER_KINDS
        off = dict(flow_codes.OFFER_KINDS, build=flow_codes.OFFER_KINDS["build"]._replace(from_page=False))
        flow_codes.OFFER_KINDS = off  # no mock.patch (T2): put back below, whatever the asserts say
        try:
            self.assertIsNone(job_offer(now))
            self.assertEqual(flow_page.page_words([{"offers": [build_offer]}])["offers"], {})
            self.assertEqual(str(run_request.refusal_of(request, offered, "0" * 64)), "request_in_chat")
        finally:
            flow_codes.OFFER_KINDS = on

    def test_the_words_of_a_request_whose_offer_left_the_page_are_those_of_the_sendable_kinds(self):
        self.assertEqual(set(page_script_words.LAST_REQUEST_KINDS), set(flow_codes.SENDABLE))
        self.assertEqual(set(page_script_words.RAN_OK_SAYS), set(flow_codes.SENDABLE))


class TheSecretMaskTest(FlowTest):
    """P1060 (#1558): `show` masks the values of the project's secrets file as `***`. A file that cannot be read or parsed
    does not stop `show` (D5: `show` fails open): it masks what it can and says in a note that the mask is off for it."""

    def test_a_secret_value_in_a_phase_sentence_is_masked(self):
        project = with_secrets(with_needs(Path(tempfile.mkdtemp()) / "plant", [{"id": SECRET, "does": "sense", "what": "soil-moisture"}]),
                               'WIFI_PASSWORD = "%s"\n' % SECRET)
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            flow.main(["show", "--project", str(project), "--json"])
        self.assertNotIn(SECRET, out.getvalue())
        self.assertIn("1 need(s): ***", says(json.loads(out.getvalue()), "needs"))
        self.assertNotIn(SECRET, "\n".join(lines_of(project)))

    def test_a_secret_in_the_project_s_path_is_masked_in_next_s_argv_too_the_known_risk(self):
        # A11: a raw place keeps its paths and loses its tokens, so a project whose path holds a secret gets a `next`
        # argv that no longer runs. The plan names this risk and takes it: the mask comes first.
        project = self.user_home / SECRET / "xiao"
        shutil.copytree(BUILT, project)  # never built: `next` is the build, whose argv holds the project's path
        with_secrets(project, 'WIFI_PASSWORD = "%s"\n' % SECRET)
        envelope, _code = show(project)
        argv = [part for step in envelope["next"] for part in step["argv"]]
        self.assertTrue(argv)
        self.assertNotIn(SECRET, json.dumps(envelope))
        self.assertTrue(any("/***/" in part for part in argv), argv)

    def test_a_secrets_file_that_does_not_parse_adds_a_note_and_shows_none_of_its_text(self):
        from spark.flow.show_flow import MASK_OFF
        project = with_secrets(with_needs(Path(tempfile.mkdtemp()) / "plant", [{"id": "soil", "does": "sense", "what": "soil-moisture"}]),
                               'WIFI_PASSWORD = "%s\n' % HALF_TYPED)
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            code = flow.main(["show", "--project", str(project), "--json"])
        envelope = json.loads(out.getvalue())
        self.assertEqual((code, envelope["status"]), (0, OK))
        self.assertEqual(envelope["notes"], [{"subject": "firmware/wifi_secrets.py", "sentence": MASK_OFF % "firmware/wifi_secrets.py"}])
        self.assertEqual(MASK_OFF % "firmware/", "the mask is off for firmware/: it cannot be read or parsed, so spark cannot mask "
                                                 "its values. Repair or remove it")  # the lens of #1610: no firmware/firmware
        self.assertNotIn(HALF_TYPED, out.getvalue() + err.getvalue())
        text = "\n".join(lines_of(project))
        self.assertIn(MASK_OFF % "firmware/wifi_secrets.py", text)
        self.assertNotIn(HALF_TYPED, text)


def in_prague(test):
    """Pin the zone of `test` to Europe/Prague for its run, so a time said in words is known."""
    import time
    patcher = mock.patch.dict(os.environ, {"TZ": "Europe/Prague"})
    patcher.start()
    test.addCleanup(time.tzset)
    test.addCleanup(patcher.stop)
    time.tzset()


class TheDeployedLineTest(unittest.TestCase):
    """P1062 (test 9): ON THE BOARD's sentence on the page, from `data.deploy`: a readable time in the machine's zone, the
    verdict's words, the cause unless ready was seen, and a stale fact's opener first, by the one rule of deployed_says."""

    AT = "2026-11-23T13:09:41+00:00"

    def setUp(self):
        in_prague(self)

    def line(self, verdict, cause=None, fact="current"):
        from spark.flow.deploy_reading import deployed_line
        return deployed_line({"at": self.AT, "image": "ab" * 32, "verdict": verdict, "cause": cause, "fact": fact, "read_back": None})

    def test_ready_unknown_with_a_known_cause_says_the_verdict_and_the_cause(self):
        self.assertEqual(self.line("ready unknown", "files_unread"),
                         "Last deploy 23 Nov 2026, 14:09. Written by the flasher, nothing read back, start not seen. "
                         "Cause in the log: spark did not reach the board to read its files.")

    def test_ready_unknown_with_no_cause_says_the_cause_is_not_recorded(self):
        self.assertEqual(self.line("ready unknown"),
                         "Last deploy 23 Nov 2026, 14:09. Written by the flasher, start not confirmed. Cause not recorded.")

    def test_ready_seen_has_no_cause_sentence(self):
        self.assertEqual(self.line("ready seen"), "Last deploy 23 Nov 2026, 14:09. Written by the flasher, files read back, ready seen.")

    def test_a_stale_fact_with_ready_seen_opens_with_its_sentence_so_it_never_reads_as_a_pass(self):
        self.assertEqual(self.line("ready seen", fact="firmware-newer"),
                         "Your firmware changed after the image that the last deploy wrote. Last deploy 23 Nov 2026, 14:09. "
                         "Written by the flasher, files read back, ready seen.")

    def test_a_flash_not_finished_has_no_stale_opener(self):
        # P1092 test 11: each opener speaks of the image the last deploy wrote, and this one wrote none
        self.assertEqual(self.line("flash not finished", "flash_failed", fact="image-differs"),
                         "Last deploy 23 Nov 2026, 14:09. Flash not finished, nothing read back, the board may be erased. "
                         "Cause in the log: a flash command failed.")

    def test_no_deploy_gives_none_and_a_line_holds_no_iso_time_and_no_image(self):
        from spark.flow.deploy_reading import deployed_line
        self.assertIsNone(deployed_line(None))
        said = self.line("ready not seen", "no_ready_line")
        self.assertNotIn(self.AT, said)
        self.assertNotIn("abab", said)
        self.assertIn("Cause in the log: the firmware printed no ready line.", said)

    def test_the_day_and_time_of_a_stored_time_is_the_machine_s_and_one_that_does_not_parse_stays(self):
        self.assertEqual(zone_time.day_and_time("2026-11-02T23:30:05+00:00"), "3 Nov 2026, 00:30")
        self.assertEqual(zone_time.day_and_time("not a time"), "not a time")
        self.assertEqual(zone_time.day_and_time("2026-01-15T12:00:00+00:00"), "15 Jan 2026, 13:00")


class TheWiringWithNowTest(unittest.TestCase):
    """The review of #1619 (E16 as a fact): `now.with_wiring` says whether the job now holds the wiring: the two jobs beside a
    current sheet, or the deploy beside a current sheet. The page opens its wiring fold by it and decides nothing."""

    def now(self, phases, sheet=True):
        from spark.flow.phase_readers import Phase
        project = Path(tempfile.mkdtemp())
        if sheet:
            (project / "breadboard.md").write_text("# a sheet\n")
        return guide_of(project, [Phase(*each, "you", ["said"], []) for each in phases], steps=lambda _project: 3)["now"]

    def test_the_deploy_beside_a_current_sheet_holds_the_wiring(self):
        self.assertIs(self.now([("breadboard", None, "·"), ("deploy", "not-started", "○")])["with_wiring"], True)

    def test_the_deploy_with_no_kept_sheet_or_a_sheet_not_current_does_not(self):
        self.assertIs(self.now([("breadboard", None, "·"), ("deploy", "not-started", "○")], sheet=False)["with_wiring"], False)
        self.assertIs(self.now([("breadboard", "stale", "↻"), ("deploy", "not-started", "○")])["with_wiring"], False)

    def test_the_two_jobs_hold_it_and_another_now_does_not(self):
        two = self.now([("breadboard", None, "·"), ("firmware", "not-started", "○")])
        self.assertEqual((two["steps"], two["with_wiring"]), (3, True))
        self.assertIs(self.now([("build", "not-started", "○"), ("breadboard", None, "·")])["with_wiring"], False)


class TheDefaultStoreEnvTest(unittest.TestCase):
    """P1286 step 1: `without_default_store(step)` drops a SPARK_HOME that names the default store (`store.default_store()`,
    both sides resolved), so the page's line needs no env there; any other env and the step's other fields stay. HOME is a
    temp folder, never the person's; `next` keeps its env (only the page's line reads this)."""

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.folder, True)
        patch_environ(self, "XDG_DATA_HOME", HOME=str(self.folder / "h"))
        self.default = self.folder / "h" / ".local" / "share" / "spark"

    def step(self, env):
        return NextStep("look", ["--project", "/x"], "why", ["effect"], False, True, env)

    def without(self, step):
        from spark.flow.flow_reading import without_default_store
        return without_default_store(step)

    def test_an_env_that_names_the_default_store_is_dropped(self):
        self.assertEqual(self.without(self.step({"SPARK_HOME": str(self.default)})), self.step(None))

    def test_both_sides_are_resolved(self):
        self.default.mkdir(parents=True)
        (self.folder / "link").symlink_to(self.folder / "h")
        named = self.folder / "link" / ".local" / "share" / "spark"
        self.assertEqual(self.without(self.step({"SPARK_HOME": str(named)})), self.step(None))
        with mock.patch.dict(os.environ, {"HOME": str(self.folder / "link")}):
            self.assertEqual(self.without(self.step({"SPARK_HOME": str(self.default)})), self.step(None))

    def test_another_store_keeps_its_env(self):
        other = {"SPARK_HOME": str(self.folder / "scratch")}
        self.assertEqual(self.without(self.step(other)), self.step(other))

    def test_the_other_variables_of_an_env_and_the_other_fields_stay(self):
        env = {"SPARK_HOME": str(self.default), "OTHER": "1"}
        self.assertEqual(self.without(self.step(env)), self.step({"OTHER": "1"}))
        self.assertEqual(self.without(self.step({"OTHER": "1"})), self.step({"OTHER": "1"}))
        self.assertEqual(self.without(self.step(None)), self.step(None))

    def test_the_xdg_data_home_store_is_the_default_when_it_is_set(self):
        with mock.patch.dict(os.environ, {"XDG_DATA_HOME": str(self.folder / "xdg")}):
            self.assertEqual(self.without(self.step({"SPARK_HOME": str(self.folder / "xdg" / "spark")})), self.step(None))
            self.assertEqual(self.without(self.step({"SPARK_HOME": str(self.default)})), self.step({"SPARK_HOME": str(self.default)}))


GOAL = "a button switches a light on and off"
GOAL_LINE = "your goal is “%s”" % GOAL
NO_GOAL_LINE = "the brief holds no goal"


def with_brief(project, text):
    """`project` with `.spark/project.json` holding `text` as it is."""
    (project / ".spark").mkdir(parents=True, exist_ok=True)
    (project / ".spark" / "project.json").write_text(text)
    return project


def a_project_with_a_brief(text):
    project = Path(tempfile.mkdtemp()) / "plant-alarm"
    project.mkdir()
    return with_brief(project, text)


def idea_of(said):
    idea = next(each for each in said["data"]["phases"] if each["phase"] == "idea")
    return idea["status"], idea["mark"], idea["says"]


class TheIdeaGoalTest(FlowTest):
    """P1142: the idea phase reads the brief's goal, and show's first line is the guide's NOW."""

    def test_a_brief_with_a_goal_makes_the_idea_ok_and_says_the_goal(self):
        said, _ = show(a_project_with_a_brief(json.dumps({"goal": GOAL})))
        self.assertEqual(idea_of(said), ("ok", "✓", [GOAL_LINE]))

    def test_a_goal_is_said_whatever_must_holds(self):
        said, code = show(a_project_with_a_brief(json.dumps({"goal": "a lamp", "must": "x"})))
        self.assertEqual((idea_of(said), code), (("ok", "✓", ["your goal is “a lamp”"]), 0))

    def test_no_goal_a_null_goal_or_a_blank_goal_says_so_with_no_status(self):
        empty = Path(tempfile.mkdtemp()) / "plant-alarm"
        empty.mkdir()
        for project in (empty, a_project_with_a_brief('{"goal": null}'), a_project_with_a_brief('{"goal": "  "}'),
                        a_project_with_a_brief('{"goal": 7}')):
            with self.subTest(project=project.name, brief=(project / ".spark").exists()):
                self.assertEqual(idea_of(show(project)[0]), (None, "·", [NO_GOAL_LINE]))

    def test_a_brief_that_cannot_be_read_says_why_with_no_status(self):
        said, code = show(a_project_with_a_brief("{not json"))
        self.assertEqual((idea_of(said), code), ((None, "·", ["the brief cannot be read (bad-json)"]), 0))
        status, _, lines = idea_of(show(a_project_with_a_brief("[" * 100000))[0])
        self.assertEqual((status, len(lines), lines[0].startswith("the brief cannot be read (")), (None, 1, True))

    def test_the_goal_is_data_goal_and_none_for_none_blank_or_unreadable_P1257(self):
        said, _ = show(a_project_with_a_brief(json.dumps({"goal": GOAL})))
        self.assertEqual(said["data"]["goal"], GOAL)
        empty = Path(tempfile.mkdtemp()) / "plant-alarm"
        empty.mkdir()
        for project in (empty, a_project_with_a_brief('{"goal": "  "}'), a_project_with_a_brief('{"goal": 7}'), a_project_with_a_brief("{not json")):
            with self.subTest(brief=(project / ".spark").exists()):
                self.assertIsNone(show(project)[0]["data"]["goal"])

    def test_the_goal_is_masked_as_a_path_is_P1257(self):
        said, _ = show(a_project_with_a_brief(json.dumps({"goal": "a lamp at %s" % Path.home()})))
        self.assertNotIn(str(Path.home()), json.dumps(said))

    def test_a_goal_with_no_needs_stands_at_the_needs(self):
        said, _ = show(a_project_with_a_brief(json.dumps({"goal": GOAL})))
        guide = said["data"]["guide"]
        self.assertEqual(guide["now"], {"phase": "needs", "by": ["claude"], "says": "Ask Claude in the chat to write the needs from your goal.",
                                        "offer": None, "chat_offer": None, "needs": [], "steps": None, "changes": None, "with_wiring": False, "command": None, "no_command": None, "button_says": None, "heading": "NOW (needs), by claude", "heading_on_page": "NOW (needs)", "says_on_page": "Claude writes the needs from your goal, in Claude Code.",
                                        "design_checks": None})
        self.assertEqual(([each["place"] for each in guide["stations"] if each["phase"] == "idea"], said["next"], said["data"]["stands_at"]),
                         (["done"], [], "needs"))

    def test_the_walk_s_project_starts_with_now_and_its_done_idea_says_the_goal(self):
        project = with_needs(a_project_with_a_brief(json.dumps({"goal": GOAL, "must": ["one line"]})), [
            {"id": "soil", "does": "sense", "what": "soil-moisture", "pick": [{"part": "x-many"}]}])
        lines = lines_of(project)
        self.assertTrue(lines[0].startswith("  NOW ("), lines[0])
        self.assertIn("  ✓ idea: %s (you)" % GOAL_LINE, lines)
        self.assertFalse([line for line in lines if "Tell Claude your goal" in line])

    def test_a_goal_with_no_needs_starts_with_the_needs_and_not_the_goal_question(self):
        lines = lines_of(a_project_with_a_brief(json.dumps({"goal": "a lamp", "must": "x"})))
        self.assertEqual(lines[0], "  NOW (needs): Ask Claude in the chat to write the needs from your goal.")
        self.assertFalse([line for line in lines if "Tell Claude your goal" in line])

    def test_an_idea_with_a_goal_is_no_finding_and_keeps_the_exit(self):
        said, code = show(a_project_with_a_brief(json.dumps({"goal": GOAL})))
        self.assertEqual((code, said["status"], said["problems"]), (0, "ok", []))


FAILED_NOW = "A run failed on this image (one.log)."
CANNOT_TELL = "Spark cannot tell. The simulation phase says why."


def runs_folder_state(project):
    """{file: mtime_ns} of every file under sim/runs/: a reader that wrote or ran something changes it."""
    return {path.as_posix(): path.stat().st_mtime_ns for path in sorted((project / "sim" / "runs").rglob("*")) if path.is_file()}


def a_project_at_the_board(verdict="failed"):
    """An image, a run of it that ended in `verdict`, and a board log of it that saw ready: the deploy is ok (P1220)."""
    project = a_run(an_image(a_firmware(a_built_project())), verdict)
    return a_board_log(project, "ready seen", SEEN_SENTENCE)


def gate_a_of_project(project):
    return show(project)[0]["data"]["guide"]["gate_a"]


class TheGateATest(FlowTest):
    """P1220 (#1769): gate A's one free condition, no failed run on the current image (D10), and its row "Tested before the board"."""

    def test_a_failed_run_on_the_image_shuts_gate_a_and_the_row_says_which_log(self):
        self.assertEqual(gate_a_of_project(a_project_at_the_board()),
                         {"shut_by": ["run-failed"], "fact": "run-failed", "says": FAILED_NOW})

    def test_reading_gate_a_costs_no_minutes_through_show_and_the_page(self):
        """The fake run raises, and the files under sim/runs/ keep their mtimes: nothing ran and nothing was written there."""
        from spark.flow.write_flow_page import WriteFlowPage
        project = a_project_at_the_board()
        before = runs_folder_state(project)
        self.assertEqual(sorted(path.name for path in (project / "sim" / "runs").glob("*.log")), ["one.log"])
        for operation, values in ((ShowFlow(), {"project": str(project)}), (WriteFlowPage(), {"project": str(project), "artifact": None})):
            with self.subTest(operation=operation.name):
                outside = FakeOutsideWorld(run=mock.Mock(side_effect=AssertionError("a program ran")))
                result = run_operation(operation, values, outside)
                self.assertEqual((outside.ran, result.data["guide"]["gate_a"]["shut_by"]), ([], ["run-failed"]))
                self.assertEqual(runs_folder_state(project), before)

    def test_show_prints_the_row_after_the_now_line_and_prints_none_before_the_station(self):
        lines = lines_of(a_project_at_the_board())
        self.assertEqual(lines[1], "  TESTED BEFORE THE BOARD: A run failed on this image (one.log).")
        self.assertTrue(lines[0].startswith("  NOW (simulate)"), lines[0])
        self.assertFalse([line for line in lines_of(a_run(an_image(a_firmware(a_built_project())), "failed")) if "TESTED BEFORE" in line])
        self.assertFalse([line for line in lines_of(Path(tempfile.mkdtemp())) if "TESTED BEFORE" in line])

    def test_show_prints_a_null_shut_by_row(self):
        """A null `shut_by` is not a null `gate_a`: the deploy has a board log and a log cannot be read."""
        project = a_board_log(a_deploy_project(), "ready seen", SEEN_SENTENCE)
        log = project / "sim" / "runs" / "one.log"
        self.addCleanup(log.chmod, 0o644)
        log.chmod(0)
        self.assertIn("  TESTED BEFORE THE BOARD: " + CANNOT_TELL, lines_of(project))

    def test_show_prints_the_row_after_the_line_that_says_nothing_is_open(self):
        lines = lines_of(a_project_at_the_board("passed"))
        self.assertEqual(lines[0], "  " + NOTHING_WAITS)
        self.assertEqual(lines[1], "  TESTED BEFORE THE BOARD: A run passed on this image.")

    def test_a_passed_run_and_a_board_log_leave_nothing_shutting_gate_a(self):
        self.assertEqual(gate_a_of_project(a_project_at_the_board("passed")),
                         {"shut_by": [], "fact": "image-tested", "says": "A run passed on this image."})

    def test_a_failed_run_beside_a_later_passed_run_still_shuts_gate_a(self):
        project = a_project_at_the_board()
        (project / "sim" / "runs" / "two.log").write_text("verdict: passed\nimage sha256: %s\n\nx\n" % hashlib.sha256(b"an image").hexdigest())
        self.assertEqual(gate_a_of_project(project)["shut_by"], ["run-failed"])

    def test_a_failed_run_on_another_image_shuts_nothing(self):
        project = a_board_log(a_run(an_image(a_firmware(a_built_project())), "failed", image=b"older"), "ready seen", SEEN_SENTENCE)
        self.assertEqual(gate_a_of_project(project),
                         {"shut_by": [], "fact": "image-untested", "says": "No run tested this image."})

    def test_a_rebuild_after_an_older_board_log_and_a_failed_run_on_the_new_image_shuts_gate_a(self):
        project = a_board_log(a_firmware(a_built_project()), "ready seen", SEEN_SENTENCE, image=b"the older image")
        a_run(an_image(project, b"the new image"), "failed", image=b"the new image")
        self.assertEqual(gate_a_of_project(project)["shut_by"], ["run-failed"])

    def test_firmware_changed_after_the_image_is_said_in_the_row(self):
        project = a_project_at_the_board("passed")
        os.utime(project / "firmware" / "main.py", (1_700_007_200, 1_700_007_200))
        self.assertEqual(gate_a_of_project(project), {
            "shut_by": [], "fact": "image-older", "says": "Your firmware changed after the image, so no run tested it as it is now."})

    def test_before_the_on_the_board_station_gate_a_is_null(self):
        for name, project in (("a fresh project", Path(tempfile.mkdtemp())), ("the simulate now", a_run(an_image(a_firmware(a_built_project())), "failed"))):
            with self.subTest(name):
                self.assertIsNone(gate_a_of_project(project))

    def test_the_deploy_now_reaches_the_station_and_a_log_that_cannot_be_read_gives_null(self):
        project = a_deploy_project()
        self.assertEqual(gate_a_of_project(project)["fact"], "image-tested")  # the deploy is now, with no board log
        a_board_log(project, "ready seen", SEEN_SENTENCE)
        self.assertEqual(gate_a_of_project(project), {"shut_by": [], "fact": "image-tested", "says": "A run passed on this image."})
        log = project / "sim" / "runs" / "one.log"
        self.addCleanup(log.chmod, 0o644)
        log.chmod(0)
        self.assertEqual(gate_a_of_project(project), {"shut_by": None, "fact": None, "says": CANNOT_TELL})

    def test_a_board_with_no_wokwi_model_says_no_model_and_a_failed_run_still_shuts_it(self):
        project = a_board_log(a_firmware(a_project_built_with_no_simulation()), "ready seen", SEEN_SENTENCE)
        self.assertEqual(gate_a_of_project(project),
                         {"shut_by": [], "fact": "no-model", "says": "No simulator run: none covers this board."})
        project = a_board_log(a_run(an_image(a_firmware(a_project_built_with_no_simulation())), "failed"), "ready seen", SEEN_SENTENCE)
        self.assertEqual(gate_a_of_project(project)["shut_by"], ["run-failed"])

    def a_no_model_board_with_the_default_image(self):
        """A real no-model board (P1001): no sim/wokwi.toml, and the image sim/flash-with-firmware.bin."""
        project = a_firmware(a_project_built_with_no_simulation())
        (project / "sim").mkdir(exist_ok=True)
        (project / "sim" / "flash-with-firmware.bin").write_bytes(b"an image")
        return project

    def test_a_no_model_board_with_no_toml_reads_the_default_image_as_the_deploy_does(self):
        project = a_run(self.a_no_model_board_with_the_default_image(), "failed")
        a_board_log(project, "ready seen", SEEN_SENTENCE)
        self.assertEqual(gate_a_of_project(project), {"shut_by": ["run-failed"], "fact": "run-failed", "says": FAILED_NOW})
        log = project / "sim" / "runs" / "one.log"
        self.addCleanup(log.chmod, 0o644)
        log.chmod(0)
        self.assertEqual(gate_a_of_project(project), {"shut_by": None, "fact": None, "says": CANNOT_TELL})

    def test_a_no_model_board_with_the_default_image_and_no_failed_run_says_no_model(self):
        project = a_board_log(self.a_no_model_board_with_the_default_image(), "ready seen", SEEN_SENTENCE)
        self.assertEqual(gate_a_of_project(project)["fact"], "no-model")

    def test_a_failed_log_with_no_sim_wokwi_toml_is_not_seen_and_the_row_says_no_simulation_files(self):
        """The risk the plan names: image_fact reads no image without sim/wokwi.toml, though the deploy refuses a failed log
        on sim/flash-with-firmware.bin. Pinned so a change shows."""
        project = a_board_log(a_run(a_firmware(a_built_project()), "failed"), "ready seen", SEEN_SENTENCE)
        self.assertEqual(gate_a_of_project(project), {
            "shut_by": [], "fact": "no-sim-files", "says": "No run tested this image: the project has no simulation files."})

    def test_no_row_with_an_empty_shut_by_says_a_word_of_permission(self):
        from spark.flow import flow_codes as codes
        projects = (a_project_at_the_board("passed"), a_board_log(a_firmware(a_project_built_with_no_simulation()), "ready seen", SEEN_SENTENCE),
                    a_board_log(a_run(an_image(a_firmware(a_built_project())), "failed", image=b"older"), "ready seen", SEEN_SENTENCE),
                    a_board_log(a_run(a_firmware(a_built_project()), "failed"), "ready seen", SEEN_SENTENCE))
        said = [gate_a_of_project(project) for project in projects] + [{"says": text} for text in codes.GATE_A_SAYS.values()]
        for row in said:
            with self.subTest(row["says"]):
                self.assertFalse(re.search(r"\b(open|ok|allowed|ready|permitted)\b", row["says"], re.IGNORECASE), row["says"])
        self.assertEqual(len(said), 4 + len(codes.GATE_A_SAYS))


class TheSheetEditsTest(FlowTest):
    """P1413: a layout edit after the build makes the breadboard stale, and its next step is the build."""
    MOVE = ["--part", "TactileButton", "--pin", "1.l", "--hole", "50t.e", "--turn", "90"]

    def built_with_the_record(self):
        """A built project whose built-from names the edits it drew, as a build after P1413 writes it."""
        project = a_built_project(source=ROOT / "tests" / "data" / "breadboard" / "button-light")
        sheet_module.record_built_from(project / "requirements.json", project / sheet_module.BUILT_FROM)
        return project

    def edit(self, project, *argv):
        import layout
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            code = layout.main([*argv, "--project", str(project), "--json"])
        self.assertEqual(code, 0, out.getvalue())
        return json.loads(out.getvalue())

    def the_breadboard(self, project):
        said, code = show(project)
        return said, code, {phase["phase"]: (phase["status"], phase["says"]) for phase in said["data"]["phases"]}["breadboard"]

    def test_an_edit_after_the_build_makes_the_sheet_stale_and_its_next_is_the_build_the_edit_names(self):
        project = self.built_with_the_record()
        self.assertEqual(self.the_breadboard(project)[2], (None, ["breadboard.md, spark does not judge the wiring"]))
        written = self.edit(project, "edit", *self.MOVE)
        said, code, breadboard = self.the_breadboard(project)
        self.assertEqual((breadboard, said["data"]["stands_at"]), (("stale", ["breadboard.md is from other layout edits than .spark/layout-edits.json"]), "breadboard"))
        self.assertEqual(said["next"][0], written["next"][1])

    def test_an_undo_back_to_the_drawn_edits_makes_the_sheet_current_again(self):
        project = self.built_with_the_record()
        self.edit(project, "edit", *self.MOVE)
        self.edit(project, "undo")
        self.assertEqual(self.the_breadboard(project)[2], (None, ["breadboard.md, spark does not judge the wiring"]))

    def test_an_older_build_with_no_record_of_its_edits_is_stale_only_while_the_layout_record_holds_one(self):
        project = self.built_with_the_record()
        kept = json.loads((project / sheet_module.BUILT_FROM).read_text())  # P2111: only the edits key is dropped, so this still tests the edits rule
        del kept["layout_edits"]
        (project / sheet_module.BUILT_FROM).write_text(json.dumps(kept))
        self.assertEqual(self.the_breadboard(project)[2][0], None)
        TheGuideTest.with_layout_record(project, TheGuideTest.PERFBOARD_RECORD)
        self.assertEqual(self.the_breadboard(project)[2][0], None)
        TheGuideTest.with_layout_record(project, json.dumps({"schema": 1, "surfaces": {"breadboard": {"kind": "breadboard", "parts": []}}}))
        self.assertEqual(self.the_breadboard(project)[2][0], None)
        self.edit(project, "edit", *self.MOVE)
        self.assertEqual(self.the_breadboard(project)[2], ("stale", ["breadboard.md is from a build that kept no record of its layout edits, and .spark/layout-edits.json holds some"]))

    def test_a_layout_record_that_cannot_be_read_makes_the_breadboard_could_not_run_and_the_command_exit_2(self):
        project = self.built_with_the_record()
        before = {name: status for name, (status, _) in table(show(project)[0]).items() if name != "breadboard"}
        TheGuideTest.with_layout_record(project, "not json")
        said, code, breadboard = self.the_breadboard(project)
        self.assertEqual((breadboard[0], code, said["next"]), ("could-not-run", 2, []))
        self.assertEqual({name: status for name, (status, _) in table(said).items() if name != "breadboard"}, before)

    def test_a_build_that_met_a_broken_record_wrote_null_and_the_moved_aside_record_is_then_stale(self):
        project = self.built_with_the_record()
        TheGuideTest.with_layout_record(project, "not json")
        sheet_module.record_built_from(project / "requirements.json", project / sheet_module.BUILT_FROM)
        (project / ".spark" / "layout-edits.json").unlink()
        self.assertEqual(self.the_breadboard(project)[2], ("stale", ["breadboard.md is from other layout edits than .spark/layout-edits.json"]))

    BUTTON_COPY = ("the part record tactile-button (the project copy parts/tactile-button.json) differs from the one breadboard.md was "
                   "built with: build again in the project folder: `check_spine.py requirements.json --keep .`")

    def with_a_button_copy(self, project):
        """P2111: the folder is a project, and its copy of the button, edited after the build, wins over spark's record."""
        (project / ".spark").mkdir(exist_ok=True)
        (project / "parts").mkdir()
        record = json.loads((ROOT / "parts" / "tactile-button.json").read_text())
        record["power"][0]["rail"] = "logic"
        (project / "parts" / "tactile-button.json").write_text(json.dumps(record))

    def test_a_record_that_differs_after_the_build_makes_the_sheet_stale_and_its_next_is_the_build(self):
        project = self.built_with_the_record()
        self.assertEqual(self.the_breadboard(project)[2], (None, ["breadboard.md, spark does not judge the wiring"]))
        self.with_a_button_copy(project)
        said, code, breadboard = self.the_breadboard(project)
        self.assertEqual(breadboard, ("stale", [self.BUTTON_COPY]))
        self.assertEqual(table(said)["build"][0], "stale")  # P2121: the build phase reads the record fingerprints too (it said ok)
        self.assertEqual(said["data"]["stands_at"], "build")
        self.assertEqual(said["next"][0]["op"], "build-board")

    def test_a_record_that_differs_after_the_build_makes_the_build_stale_in_plain_words_P2121(self):
        project = self.built_with_the_record()
        self.assertEqual(table(show(project)[0])["build"][0], "ok")
        self.with_a_button_copy(project)
        build = {phase["phase"]: phase for phase in show(project)[0]["data"]["phases"]}["build"]
        self.assertEqual((build["status"], build["says"][0]), ("stale", "a part or board record changed after the build"))

    def test_a_build_that_kept_no_record_hashes_leaves_the_build_phase_as_it_was_P2121(self):
        project = self.built_with_the_record()
        kept = json.loads((project / sheet_module.BUILT_FROM).read_text())
        del kept["records_sha256"]
        (project / sheet_module.BUILT_FROM).write_text(json.dumps(kept))
        self.assertEqual(table(show(project)[0])["build"][0], "ok")

    def test_a_build_that_kept_no_record_hashes_makes_the_breadboard_could_not_run(self):
        project = self.built_with_the_record()
        kept = json.loads((project / sheet_module.BUILT_FROM).read_text())
        del kept["records_sha256"]
        (project / sheet_module.BUILT_FROM).write_text(json.dumps(kept))
        said, code, breadboard = self.the_breadboard(project)
        self.assertEqual(breadboard, ("could-not-run", [
            "breadboard.md was built before spark kept record fingerprints: build again in the project folder to check it: "
            "`check_spine.py requirements.json --keep .`"]))
        self.assertEqual(table(said)["build"][0], "ok")
        self.assertEqual((said["data"]["guide"]["now"]["says"], said["next"]), (flow_codes.COULD_NOT_RUN_NOW % "breadboard", []))


if __name__ == "__main__":
    unittest.main()
