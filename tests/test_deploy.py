"""P192 (#144): deploy.py puts the flash image that passed the simulation onto the board, and no other image."""
# story: story-flash-after-my-yes

import contextlib
import io
import json
import os
import shlex
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit
from suite_runs import needs_littlefs  # noqa: E402
from micropython_fakes import fake_interpreter  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.bench import board_envelope  # noqa: E402
import deploy  # noqa: E402
from spark.bench import deploy_service  # noqa: E402
from spark.bench.deploy_stages import PHASE_WHY, DeployPhase  # noqa: E402
from spark.firmware import image_builder  # noqa: E402
from spark.bench import firmware_platform  # noqa: E402
from spark.firmware.project_image import DeployError  # noqa: E402
from spark.firmware import scenario_run  # noqa: E402
from spark.firmware import scenario_steps  # noqa: E402
from spark.firmware import sim_project  # noqa: E402
from spark.bench import image_evidence  # noqa: E402
from spark.records import tool_finder  # noqa: E402
from fakes import FAKE_TOOL_VARIABLES, FakeOutsideWorld, FakeReporter, FakeToolFinder, RealChildRun, program_world  # noqa: E402
from spark.bench import build_project_outside_world  # noqa: E402
from platform_base.core.operation import READS  # noqa: E402
from spark.bench.deploy_image import DeployImage  # noqa: E402
from platform_base.core.cli import view_for  # noqa: E402

FAKE_CLI = [sys.executable, str(ROOT / "tests" / "fake_wokwi_cli.py")]
READY_MATCHED = '[s] Expected text matched: "ready"\n'
SCENARIO = 'name: s\nversion: 1\nsteps:\n  - wait-serial: "LED on"\n'
PYTHON = "/opt/python3"
#: esptool, mpremote and littlefs as tool_finder.find returns them once /spark:setup installed them for the Python at
#: PYTHON.
FOUND = {"flasher": tool_finder.Tool("esptool", "flasher",
                                     {"kind": "python", "module": "esptool", "silent_step": "hold_boot"},
                                      [PYTHON]),
         "board-shell": tool_finder.Tool("mpremote", "board-shell",
                                               {"kind": "python", "module": "mpremote",
                                                "silent_step": "press_reset"}, [PYTHON]),
         "littlefs": tool_finder.Tool("littlefs", "littlefs", {"kind": "python", "module": "littlefs"},
                                      [PYTHON])}  # P436: the image check asks for it
PORT = "/dev/cu.usbmodem1101"


def real_littlefs(project):
    """The `find_tool` a world built for `project` holds, with the fakes for every role but littlefs, which the real tools
    lists answer for that project (P457, P725): a tools file of the project that turns it off is named."""
    return FakeToolFinder({name: tool for name, tool in FOUND.items() if name != "littlefs"},
                          fall_back=lambda name, _: tool_finder.find(name, project)).find


def found(name, *args, **kwargs):
    """tool_finder.find for the roles and tools deploy.py and the image check ask for."""
    # P436: as tool_finder.find does for a tool nothing installed, so a test can meet a missing tool with no patch
    if name not in FOUND:
        raise tool_finder.ToolError("%s is not installed — install: /spark:setup add %s" % (name, name),
                                      code="tool_missing")
    return FOUND[name]


class ProjectCase(unittest.TestCase):
    """A built project whose folder name has a space, with firmware, a scenario and the board in requirements.json."""

    def setUp(self):
        self.project = Path(tempfile.mkdtemp()) / "my bin"
        sim = self.project / "sim"
        (sim / "scenarios").mkdir(parents=True)
        (sim / "diagram.json").write_text("{}")
        (sim / "wokwi.toml").write_text(sim_project.wokwi_toml([]))  # as the build writes it with no --firmware
        (self.project / "firmware").mkdir()
        (self.project / "firmware" / "main.py").write_text("print('ready')\n")
        (self.project / "requirements.json").write_text(json.dumps({"board": "firebeetle2-esp32s3", "parts": []}))
        self.scenario = sim / "scenarios" / "s.scenario.yaml"
        self.scenario.write_text(SCENARIO)
        self.micropython = self.project / "micropython.bin"
        self.micropython.write_bytes(fake_interpreter())
        self.image = sim / "flash-with-firmware.bin"

    def run_the_scenario(self, exit_code=0, scenario=None):
        """A scenario (default: s) runs with a fake wokwi-cli: it writes the image and the log, as a person's run does."""
        told = {"SPARK_PASS_ENV": FAKE_TOOL_VARIABLES, "FAKE_WOKWI_SERIAL": "ready\nLED on\n", "FAKE_WOKWI_EXIT": str(exit_code), "FAKE_WOKWI_OUT": READY_MATCHED,
                "FAKE_WOKWI_ERR": "" if exit_code == 0 else "Error: stuck\n"}
        with mock.patch.dict(os.environ, told):
            scenario_run.ScenarioRun(self.project, scenario or self.scenario, micropython=self.micropython,
                                     outside=program_world(self.project)).run(FAKE_CLI)

    def plan(self, port=None, ignore_older_runs=False):
        """The DeployPlan of a DeployService over this project's MicroPython platform, whose tools are FOUND's (P725)."""
        evidence = image_evidence.PassedRunEvidence(ignore_older_runs)  # the default is the refusal
        platform = firmware_platform.MicroPythonPlatform(self.project, FakeToolFinder(FOUND).find)
        return deploy_service.DeployService(self.project, platform, evidence, FakeOutsideWorld()).plan(port)

    def deploy(self, *argv, find=found, run=None):
        """(exit code, stdout, stderr, the commands run) of deploy.py in this project, through a FakeOutsideWorld whose
        tools come from `find` and whose `run` keeps each command (or is the one given)."""
        ran = []
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            outside = FakeOutsideWorld(run or RealChildRun(lambda argv, **kw: ran.append(argv)), find_tool=find,
                                       reporter=view_for(DeployImage(), "--json" in argv, (sys.stdout, sys.stderr), {}).reporter)  # P458: the compile child is real, and not in `ran`; P478: the reporter as run_cli shows it
            code = deploy.main(["--project", str(self.project), *argv], outside=outside, operation=DeployImage())
        return code, out.getvalue(), err.getvalue(), ran


@needs_littlefs
class TheDryRunTest(ProjectCase):
    def test_the_dry_run_prints_the_two_flash_lines_and_how_to_see_it_start(self):
        self.run_the_scenario()
        code, said, problems, ran = self.deploy("--port", PORT, "--dry-run")
        self.assertEqual((code, problems, ran), (deploy.EXIT_OK, "", []))
        self.assertEqual(said.splitlines(), [
            "[1/5] plan",  # P478: the stage's heading, and the status line last
            "  " + PHASE_WHY[DeployPhase.PLAN],
            "  would run: /opt/python3 -m esptool --chip esp32s3 --port %s erase-flash" % PORT,
            "  would run: /opt/python3 -m esptool --chip esp32s3 --port %s --after watchdog-reset write-flash 0x0 %s" % (PORT, shlex.quote(str(self.image))),
            "  board: not looked at: run look.py",
            "  then, to see it start: /opt/python3 -m mpremote connect %s repl, press Ctrl-C, then Ctrl-D: "
            "the firmware prints `ready`. Then leave mpremote's console with Ctrl-X: an open console holds the port, "
            "and the next deploy cannot open it" % PORT,
            "",
            "✓ deploy: ok. Dry run: nothing was flashed, and the board was not looked at."])

    def test_without_a_port_esptool_and_mpremote_find_the_board(self):
        self.run_the_scenario()
        code, said, _, _ = self.deploy("--dry-run")
        self.assertEqual(code, deploy.EXIT_OK)
        self.assertNotIn("--port", said)
        self.assertIn("/opt/python3 -m mpremote repl, press", said)


    def test_an_image_in_a_subfolder_of_sim_is_tested_by_the_logs_in_sim_runs(self):
        sim = self.project / "sim"
        (sim / "wokwi.toml").write_text(sim_project.wokwi_toml([], "images/flash.bin"))
        (sim / "images").mkdir()
        self.run_the_scenario()
        code, said, problems, _ = self.deploy("--dry-run")
        self.assertEqual((code, problems), (deploy.EXIT_OK, ""))
        self.assertIn(shlex.quote(str(sim / "images" / "flash.bin")), said)
        self.assertTrue((sim / "images" / "flash.bin").is_file())


@needs_littlefs
class TheNoSimulationDryRunTest(ProjectCase):
    """P337 B: --no-simulation plans an image of firmware/ that no run tested."""

    def setUp(self):
        super().setUp()
        patcher = mock.patch.object(image_builder, "interpreter_for",
                                    side_effect=lambda given, project=None, find_tool=None: image_builder.Interpreter(self.micropython, 0))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.image.write_bytes(image_builder.image(self.micropython.read_bytes(), image_builder.files_under(self.project / "firmware")))

    def test_a_dry_run_declares_reads_alone_and_runs_with_no_simulation_and_a_deploy_everything(self):
        # P655: `outside.run` refuses in a dry run, whose only child is the compile check of --no-simulation
        effects_of = DeployImage().effects_of
        self.assertEqual(effects_of({"dry_run": True, "no_simulation": False}), ("reads",))
        self.assertEqual(effects_of({"dry_run": True, "no_simulation": True}), ("reads", "runs"))
        self.assertEqual(effects_of({"dry_run": False, "no_simulation": False}), ("reads", "runs", "board", "deletes", "writes", "asks"))

    def turn_littlefs(self, on):
        """The project's .spark/tools.json turns littlefs-python on or off (P457)."""
        (self.project / ".spark").mkdir(exist_ok=True)
        (self.project / ".spark" / "tools.json").write_text(json.dumps({"littlefs-python": {"on": on}}))

    def test_littlefs_turned_off_in_the_project_is_named_by_the_dry_run_and_the_scenario_run_and_on_changes_nothing(self):
        # P457: the three sites ask with the project, so the sentence names the file that turned it off
        self.turn_littlefs(False)
        code, _, problems, ran = self.deploy("--dry-run", "--no-simulation", find=real_littlefs(self.project))
        self.assertEqual((code, ran), (deploy.EXIT_COULD_NOT_RUN, []))
        self.assertIn("littlefs-python is turned off in this project's .spark/tools.json", problems)
        status, sentence, log = scenario_run.ScenarioRun(self.project, self.scenario, micropython=self.micropython,
                                                        outside=program_world(self.project)).run(FAKE_CLI)
        self.assertEqual((status, log), (scenario_run.COULD_NOT_RUN, None))
        self.assertIn("littlefs-python is turned off in this project's .spark/tools.json", sentence)
        self.turn_littlefs(True)
        code, _, problems, _ = self.deploy("--dry-run", "--no-simulation", find=real_littlefs(self.project))
        self.assertEqual((code, problems), (deploy.EXIT_OK, ""))

    def test_the_flag_plans_the_flash_lines_with_no_run_log(self):
        code, said, problems, ran = self.deploy("--port", PORT, "--dry-run", "--no-simulation")
        self.assertEqual((code, problems, ran), (deploy.EXIT_OK, "", []))
        self.assertIn("would run: /opt/python3 -m esptool --chip esp32s3 --port %s erase-flash" % PORT, said)
        self.assertNotIn("changed after this image was made", said)

    def test_without_the_flag_it_is_refused_as_today(self):
        code, _, problems, _ = self.deploy("--dry-run")
        self.assertEqual(code, deploy.EXIT_COULD_NOT_RUN)
        self.assertIn("no run in sim/runs/ tested flash-with-firmware.bin as it is now", problems)

    def test_the_flag_refuses_firmware_that_does_not_compile(self):
        (self.project / "firmware" / "main.py").write_text("print(\n")
        code, _, problems, ran = self.deploy("--dry-run", "--no-simulation")
        self.assertEqual((code, ran), (deploy.EXIT_COULD_NOT_RUN, []))
        self.assertIn("firmware/main.py, line", problems)

    def test_the_image_check_asks_the_finder_the_world_holds_which_the_bench_builds_for_the_project(self):
        # P457, P725: the image check asks the world's finder by name alone; the bench builds that finder for the project
        # (`ToolFinder(project).find`), so a project's tools file that turns littlefs off is named
        finder = FakeToolFinder(FOUND)
        code, _, problems, _ = self.deploy("--dry-run", "--no-simulation", find=finder.find)
        self.assertEqual((code, problems), (deploy.EXIT_OK, ""))
        self.assertIn(("littlefs", None), finder.asked)
        self.turn_littlefs(False)
        with self.assertRaises(tool_finder.ToolError) as off:
            build_project_outside_world(self.project, (READS,), FakeReporter()).find_tool("littlefs")
        self.assertIn("littlefs-python is turned off in this project's .spark/tools.json", str(off.exception))

    def test_the_dry_run_json_names_the_look_step_with_the_flag(self):
        code, said, _, _ = self.deploy("--dry-run", "--no-simulation", "--json")
        envelope = json.loads(said)
        # a dry run reads no board, so no look states what tested the image (P345)
        self.assertEqual((code, envelope["data"]["simulation"]), (deploy.EXIT_OK, None))
        self.assertIn("--no-simulation", envelope["next"][0]["argv"])

    def test_the_look_after_a_passed_dry_run_needs_no_person_and_a_changed_image_names_the_image_step(self):
        # P1738: the page presses the look, and presses the image step when the plan refused an image that is not a build of firmware/
        envelope = json.loads(self.deploy("--dry-run", "--no-simulation", "--json")[1])
        self.assertEqual([(step["op"], step.get("needs_person")) for step in envelope["next"]], [("look", None)])
        (self.project / "firmware" / "main.py").write_text("print('ready')\nprint(2)\n")
        code, said, _, _ = self.deploy("--dry-run", "--no-simulation", "--json")
        envelope = json.loads(said)
        self.assertEqual((code, envelope["unchecked"][0]["code"]), (deploy.EXIT_COULD_NOT_RUN, "evidence_refuses"))
        step = envelope["next"][0]
        self.assertEqual((len(envelope["next"]), step["op"], step["why"], step["effects"], step["needs_yes"]),
                         (1, "flash-image", "The image is not a build of firmware/ as it is now: make it again. It costs nothing and touches no board.", ["reads", "writes"], False))
        self.assertEqual(step["argv"], ["--project", str(self.project.resolve()), "--files", str(self.project.resolve() / "firmware"),
                                        "-o", str(self.image.resolve())])

    def test_both_flags_are_an_argument_error(self):
        err = io.StringIO()
        with self.assertRaises(SystemExit) as raised, contextlib.redirect_stderr(err):
            deploy.main(["--project", str(self.project), "--dry-run", "--no-simulation", "--ignore-older-runs"])
        self.assertEqual(raised.exception.code, 2)
        self.assertTrue(err.getvalue().startswith("usage: deploy.py "), err.getvalue())
        self.assertIn("deploy.py: error: argument --ignore-older-runs: not allowed with argument --no-simulation", err.getvalue())

    def test_the_error_text_shows_a_control_character_as_a_question_mark(self):
        err = io.StringIO()
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(err):
            deploy.main(["--project", str(self.project), "--bad\x1b[2J"])
        self.assertIn("deploy.py: error: unrecognized arguments: --bad?[2J\n", err.getvalue())
        self.assertNotIn("\x1b", err.getvalue())

    def test_a_bad_flag_with_json_is_an_envelope_and_no_usage(self):
        code, said, err, ran = self.deploy("--dry-run", "--no-simulation", "--ignore-older-runs", "--json")
        self.assertEqual((code, err, ran), (deploy.EXIT_COULD_NOT_RUN, "", []))
        envelope = json.loads(said)
        self.assertEqual((envelope["tool"], envelope["op"], envelope["status"], envelope["data"], envelope["problems"], envelope["next"]),
                         ("deploy", "deploy", "could-not-run", None, [], []))
        self.assertEqual([item["code"] for item in envelope["unchecked"]], ["bad_argument"])
        self.assertIn("not allowed with argument --no-simulation", envelope["unchecked"][0]["sentence"])


class OnlyAnImageThatPassedTest(ProjectCase):
    def test_no_image_yet_says_to_run_a_scenario(self):
        code, _, problems, ran = self.deploy("--dry-run")
        self.assertEqual((code, ran), (deploy.EXIT_COULD_NOT_RUN, []))
        self.assertIn("run a scenario first", problems)

    @needs_littlefs
    def test_an_image_whose_run_failed_is_refused(self):
        self.run_the_scenario(exit_code=1)
        code, _, problems, _ = self.deploy("--dry-run")
        self.assertEqual(code, deploy.EXIT_COULD_NOT_RUN)
        self.assertIn("s.log did not pass on this image", problems)

    @needs_littlefs
    def test_an_image_changed_after_its_run_passed_is_refused(self):
        self.run_the_scenario()
        self.image.write_bytes(self.image.read_bytes() + b"\x00")
        code, _, problems, _ = self.deploy("--dry-run")
        self.assertEqual(code, deploy.EXIT_COULD_NOT_RUN)
        self.assertIn("no run in sim/runs/ tested flash-with-firmware.bin as it is now", problems)

    @needs_littlefs
    def test_one_failed_scenario_on_the_same_image_refuses_it_though_another_passed(self):
        self.run_the_scenario()
        passed = self.project / "sim" / "runs" / "s.log"
        passed.with_name("other.log").write_text(
            passed.read_text().replace("verdict: passed", "verdict: failed (wokwi-cli exit 1): Error: stuck"))
        code, _, problems, _ = self.deploy("--dry-run")
        self.assertEqual(code, deploy.EXIT_COULD_NOT_RUN)
        self.assertIn("other.log did not pass on this image", problems)

    @needs_littlefs
    def test_a_log_from_an_older_spark_names_no_image_and_is_refused(self):
        self.run_the_scenario()
        log = self.project / "sim" / "runs" / "s.log"
        log.write_text("\n".join(line for line in log.read_text().splitlines()
                                 if not line.startswith("image sha256: ")) + "\n")
        code, _, problems, _ = self.deploy("--dry-run")
        self.assertEqual(code, deploy.EXIT_COULD_NOT_RUN)
        self.assertIn("names no image", problems)


@needs_littlefs
class ALogThatTestedAnotherImageTest(ProjectCase):
    """A scenario that last ran on another image never tested this one, so it refuses the flash by default (the PO,
    2026-10-12). --ignore-older-runs flashes anyway and names it in a note."""

    def run_two_scenarios(self):
        """Scenario s fails, the firmware changes, and only scenario t runs again and passes."""
        self.run_the_scenario(exit_code=1)
        (self.project / "firmware" / "main.py").write_text("print('ready')\nprint('changed')\n")
        other = self.project / "sim" / "scenarios" / "t.scenario.yaml"
        other.write_text(SCENARIO.replace("name: s", "name: t"))
        self.run_the_scenario(scenario=other)

    def test_a_scenario_that_failed_on_an_older_image_refuses_the_flash(self):
        self.run_two_scenarios()
        code, said, problems, ran = self.deploy("--dry-run")
        self.assertEqual((code, said, ran), (deploy.EXIT_COULD_NOT_RUN, "[1/5] plan\n  %s\n\n? deploy: could-not-run. Not flashed: s.log tested "
                                             "another image, not this one: run that scenario again to test this one.\n" % PHASE_WHY[DeployPhase.PLAN], []))
        self.assertIn("s.log tested another image, not this one: run that scenario again to test this one", problems)
        self.assertIn("pass --ignore-older-runs", problems)

    def test_ignore_older_runs_flashes_and_names_them_in_a_note(self):
        self.run_two_scenarios()
        code, said, problems, _ = self.deploy("--dry-run", "--ignore-older-runs")
        self.assertEqual((code, problems), (deploy.EXIT_OK, ""))
        self.assertIn("  note: s.log tested another image, not this one: run that scenario again to test this one",
                      said.splitlines())

    def test_ignore_older_runs_never_flashes_an_image_whose_own_run_failed(self):
        self.run_the_scenario(exit_code=1)
        code, _, problems, ran = self.deploy("--ignore-older-runs")
        self.assertEqual((code, ran), (deploy.EXIT_COULD_NOT_RUN, []))
        self.assertIn("s.log did not pass on this image", problems)

    def test_a_real_run_refuses_before_any_command(self):
        self.run_two_scenarios()
        code, _, problems, ran = self.deploy()
        self.assertEqual((code, ran), (deploy.EXIT_COULD_NOT_RUN, []))
        self.assertIn("pass --ignore-older-runs", problems)

    def test_plan_refuses_by_default(self):
        self.run_two_scenarios()
        with self.assertRaises(DeployError) as said:
            self.plan()
        self.assertIn("--ignore-older-runs", str(said.exception))

    def test_plan_returns_a_deploy_plan_read_by_name(self):
        self.run_the_scenario()
        plan = self.plan(PORT)
        self.assertIsInstance(plan, deploy_service.DeployPlan)
        self.assertEqual((len(plan.commands), plan.mpremote, plan.notes), (2, [PYTHON, "-m", "mpremote"], []))
        self.assertEqual(plan.commands, plan.flasher.build_commands(self.image, PORT))
        self.assertIn("hold the board's BOOT button", plan.flasher.boot_hint)

    def test_the_log_refusal_comes_before_the_tools(self):
        self.run_two_scenarios()

        def missing(name, *args, **kwargs):
            raise tool_finder.ToolError("flasher (esptool) is not installed", code="tool_missing")
        code, _, problems, _ = self.deploy("--dry-run", find=missing)
        self.assertEqual(code, deploy.EXIT_COULD_NOT_RUN)
        self.assertIn("tested another image", problems)
        self.assertNotIn("not installed", problems)

    def test_several_logs_go_in_one_sentence_and_a_log_from_an_older_spark_is_one_of_them(self):
        self.run_the_scenario()
        runs = self.project / "sim" / "runs"
        (runs / "a.log").write_text("# a.scenario.yaml, run 2026-10-01\nverdict: passed\n\nbody\n")
        (runs / "b.log").write_text("# b.scenario.yaml, run 2026-10-01\nverdict: failed\nimage sha256: 0\n\nbody\n")
        code, _, problems, _ = self.deploy("--dry-run")
        self.assertEqual(code, deploy.EXIT_COULD_NOT_RUN)
        self.assertIn("b.log tested another image, not this one, and a.log names no image (an older spark): run those "
                      "scenarios again", problems)
        code, said, _, _ = self.deploy("--dry-run", "--ignore-older-runs")
        self.assertEqual((code, said.count("note:")), (deploy.EXIT_OK, 1))


@needs_littlefs
class WhatDeployNeedsTest(ProjectCase):
    def test_a_missing_flasher_names_what_installs_it_and_runs_nothing(self):
        self.run_the_scenario()

        def missing(name, *args, **kwargs):
            raise tool_finder.ToolError("flasher (esptool) is not installed — install: python3 -m pip install --user "
                                          "esptool==5.5.0", code="tool_missing")
        code, _, problems, ran = self.deploy("--dry-run", find=missing)
        self.assertEqual((code, ran), (deploy.EXIT_COULD_NOT_RUN, []))
        self.assertIn("pip install --user esptool==5.5.0", problems)

    def test_no_requirements_json_names_where_the_chip_comes_from(self):
        self.run_the_scenario()
        (self.project / "requirements.json").unlink()
        code, _, problems, _ = self.deploy("--dry-run")
        self.assertEqual(code, deploy.EXIT_COULD_NOT_RUN)
        self.assertIn("requirements.json", problems)

    def test_a_folder_named_like_a_log_is_skipped(self):
        self.run_the_scenario()
        (self.project / "sim" / "runs" / "x.log").mkdir()
        code, said, problems, _ = self.deploy("--dry-run")
        self.assertEqual((code, problems), (deploy.EXIT_OK, ""))
        self.assertNotIn("note:", said)

    def test_a_log_that_cannot_be_read_is_a_sentence_not_a_traceback(self):
        self.run_the_scenario()
        with mock.patch.object(scenario_steps, "run_record", side_effect=PermissionError("denied")):
            code, _, problems, ran = self.deploy("--dry-run")
        self.assertEqual((code, ran), (deploy.EXIT_COULD_NOT_RUN, []))
        self.assertIn("cannot read ", problems)
        self.assertIn("s.log: denied", problems)

    def test_a_firmware_file_changed_after_the_image_is_named_but_the_image_still_goes(self):
        self.run_the_scenario()
        later = self.image.stat().st_mtime + 10
        os.utime(self.project / "firmware" / "main.py", (later, later))
        code, said, _, _ = self.deploy("--dry-run")
        self.assertEqual(code, deploy.EXIT_OK)
        self.assertIn("note: firmware/main.py changed after this image was made", said)


class TheGuardedPrintTest(ProjectCase):
    """P423 (#556): every text print of deploy.py shows a character a terminal does not print as `?`; --json keeps it raw.
    The lines a person reads are Events now, guarded by TerminalReporter (test_core); here what deploy itself prints."""

    @needs_littlefs
    def test_the_dry_run_on_stdout_shows_a_right_to_left_override_in_the_port_as_a_question_mark(self):
        self.run_the_scenario()
        code, said, problems, _ = self.deploy("--port", "/dev/cu.usb\u202emodem", "--dry-run")
        self.assertEqual((code, problems), (deploy.EXIT_OK, ""))
        self.assertIn("--port '/dev/cu.usb?modem' erase-flash", said)

    def test_a_refusal_naming_the_project_masks_it_on_stderr_and_in_the_json(self):
        # P677: the project path is masked as `<project>`, so no override reaches either; a raw place that keeps one is still
        # guarded on stderr (test_privacy.GuardedRawLineTest)
        bad = str(self.project.with_name("a\u202eb"))
        code, _, problems, _ = self.deploy("--project", bad, "--dry-run")
        self.assertEqual(code, deploy.EXIT_COULD_NOT_RUN)
        self.assertIn("no sim/wokwi.toml in <project>: build", problems)
        self.assertNotIn("\u202e", problems)
        _, said, _, _ = self.deploy("--project", bad, "--dry-run", "--json")
        sentence = json.loads(said)["unchecked"][0]["sentence"]
        self.assertTrue(sentence.startswith("no sim/wokwi.toml in <project>: build"), sentence)
        self.assertEqual(json.loads(said)["next"], [])  # P1692: a plan that failed offers no look; its finding holds the fix

    @needs_littlefs
    def test_a_step_names_a_project_with_a_bidi_mark_raw_in_the_json(self):
        # the pasted-place half of the test above, on a project whose plan passes, so the dry run has its look step
        self.run_the_scenario()
        good = self.project.with_name("a\u202eb")
        shutil.copytree(self.project, good)
        self.addCleanup(shutil.rmtree, good, True)
        _, said, _, _ = self.deploy("--project", str(good), "--dry-run", "--json")
        self.assertTrue(json.loads(said)["next"][0]["argv"][1].endswith("/a\u202eb"))  # a pasted place: --json keeps it raw


    def test_a_relative_project_with_a_line_break_fakes_no_line_and_shows_as_the_placeholder(self):
        # P1320, the card's own: the project is named absolute in the sentence, flat, and Privacy masks its printable form
        parent = self.project.parent
        (parent / "p\nfix: rm -rf ~").mkdir()
        here = os.getcwd()
        os.chdir(parent)
        try:
            code, _, problems, _ = self.deploy("--project", "p\nfix: rm -rf ~", "--dry-run")
            _, said, _, _ = self.deploy("--project", "p\nfix: rm -rf ~", "--dry-run", "--json")
        finally:
            os.chdir(here)
        self.assertEqual(code, deploy.EXIT_COULD_NOT_RUN)
        self.assertEqual([line for line in problems.split("\n") if line.startswith("fix: rm")], [], problems)
        self.assertIn("no sim/wokwi.toml in <project>: build", problems)
        sentence = json.loads(said)["unchecked"][0]["sentence"]
        self.assertTrue(sentence.startswith("no sim/wokwi.toml in <project>: build"), sentence)


@needs_littlefs
class TheProgressLinesOnOneLineTest(ProjectCase):
    """P1320 (the review's R1): deploy's progress lines go through `guard_lines`, which keeps line breaks, so a firmware
    file name, a port and a project folder with a raw line break are flat where the line is made."""

    def assertNoFakeLine(self, *said):
        lines = "\n".join(said).split("\n")
        self.assertEqual([line for line in lines if line.lstrip().startswith("fix:")], [], "\n".join(said))

    def test_a_firmware_file_name_with_a_line_break_is_one_line_in_the_note(self):
        self.run_the_scenario()
        newer = self.project / "firmware" / "x\nfix: rm -rf ~.py"
        newer.write_text("x = 1\n")
        os.utime(newer, (self.image.stat().st_mtime + 60,) * 2)
        code, said, problems, _ = self.deploy("--port", PORT, "--dry-run")
        self.assertEqual(code, deploy.EXIT_OK, problems)
        self.assertNoFakeLine(said, problems)
        self.assertIn("note: firmware/x?fix: rm -rf ~.py changed after this image was made", said)

    def test_a_port_with_a_line_break_is_one_line_in_the_commands(self):
        self.run_the_scenario()
        code, said, problems, _ = self.deploy("--port", "/dev/x\nfix: y", "--dry-run")
        self.assertEqual(code, deploy.EXIT_OK, problems)
        self.assertNoFakeLine(said, problems)
        self.assertIn("--port '/dev/x?fix: y' erase-flash", said)
        self.assertIn("then, to see it start: ", said)

    def test_a_project_folder_with_a_line_break_is_one_line_in_the_commands(self):
        moved = self.project.with_name("q\nfix: rm -rf ~")
        self.project.rename(moved)
        self.project, self.scenario = moved, moved / "sim" / "scenarios" / "s.scenario.yaml"
        self.micropython, self.image = moved / "micropython.bin", moved / "sim" / "flash-with-firmware.bin"
        self.run_the_scenario()
        code, said, problems, _ = self.deploy("--port", PORT, "--dry-run")
        self.assertEqual(code, deploy.EXIT_OK, problems)
        self.assertNoFakeLine(said, problems)
        self.assertIn("would run: ", said)


class TheHelpTest(unittest.TestCase):
    """P937 (the PO, 2026-11-20): each paragraph of deploy.py --help in its place: the stages' `why:` lines are
    DeployImage's, so they come before the CLI's own --json and exit codes."""

    def test_the_why_paragraph_is_the_operations_and_comes_before_the_json_and_the_exit_codes(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit):
            deploy.main(["--help"])
        said, why = out.getvalue(), "Each stage prints a `why:` line when it starts (plan, look, gate, flash, verify)."
        self.assertTrue(DeployImage.details.endswith(why))
        self.assertEqual(said.count(why), 1)
        self.assertLess(said.index(why), said.index("--json prints one envelope"))
        self.assertLess(said.index("--json prints one envelope"), said.index("Exit codes:"))
        self.assertTrue(said.rstrip().endswith("and the sentence says why."), "the exit codes are the last paragraph")


class TheDeployEnvelopeYesRuleTest(unittest.TestCase):
    """P337 B: the NEXT_DEPLOY step names a deploy grant only where a grant may answer."""

    def step_why(self, evidence, grant_may_answer=True):
        reached = {"project": Path("p"), "evidence": evidence, "stage": "gate", "next_op": "deploy",
                   "token": "t", "port": "/dev/x", "refusal": "no yes", "grant_may_answer": grant_may_answer}
        return board_envelope.deploy_result(reached, 2).next[0].why

    def test_no_simulation_drops_the_grant_clause_and_a_passed_run_keeps_it(self):
        # P1029: a grant given with --no-simulation can answer a deploy with no simulation, unless the store disallows it
        self.assertIn("(or a deploy grant given with --no-simulation stands)", self.step_why(image_evidence.NoSimulationEvidence("p")))
        self.assertNotIn("grant", self.step_why(image_evidence.NoSimulationEvidence("p"), grant_may_answer=False))
        self.assertNotIn("grant", self.step_why(image_evidence.PassedRunEvidence(True), grant_may_answer=False))
        self.assertIn("or a deploy grant stands", self.step_why(image_evidence.PassedRunEvidence()))


if __name__ == "__main__":
    unittest.main()
