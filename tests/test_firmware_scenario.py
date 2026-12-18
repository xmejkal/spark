"""P1078 (#1582): run-scenario, the scenario run as an Operation on the core. No test spends a Wokwi minute: the token is
dropped in setUp, a paid run gets the test token "t" and a fake `run` that starts no program, and a dry run's world
refuses any program."""

import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit
from suite_runs import needs_littlefs  # noqa: E402
from micropython_fakes import fake_interpreter  # noqa: E402
from fakes import FakeReporter, FakeToolFinder  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.core.cli import run_cli, run_operation  # noqa: E402
from spark.records.spark_app import HelpText  # noqa: E402
from spark.core.errors import SparkError  # noqa: E402
from spark.core.outside import build_outside_world  # noqa: E402
from spark.firmware import sim_project  # noqa: E402
from spark.firmware.firmware_scenario import RunScenario, paid_run_step  # noqa: E402
from spark.operation_catalogue import CATALOGUE  # noqa: E402
from spark.records import tool_finder  # noqa: E402

#: The simulator a paid run finds. The fake `run` starts nothing; should a change bypass it, this command is Python that
#: exits 97 at once, never a wokwi-cli on the PATH.
HARMLESS = [sys.executable, "-c", "raise SystemExit(97)"]
SIMULATOR = tool_finder.Tool("wokwi-cli", "simulator", {"account_env": "WOKWI_CLI_TOKEN",
                                                       "needs_account": "a Wokwi token in WOKWI_CLI_TOKEN"}, HARMLESS)
#: What wokwi-cli 0.28.0 printed in a real run (P1323): no line in it says how many Wokwi minutes the run used.
REAL_RUN = (Path(__file__).resolve().parent / "fixtures-wokwi" / "wokwi-cli-0.28.0-run.txt").read_text()
READY_MATCHED = '[s] Expected text matched: "ready"\n'


def fake_run(code, serial, out):
    """A `run` that answers wokwi-cli as it would have run: it writes `serial` to the --serial-log-file and returns `code`
    with `out`, and starts no program. It keeps each argv in `ran`."""
    def run(argv, **options):
        run.ran.append(argv)
        Path(argv[argv.index("--serial-log-file") + 1]).write_text(serial)
        return subprocess.CompletedProcess(argv, code, out, "")
    run.ran = []
    return run


class RunScenarioCase(unittest.TestCase):
    """A built project with firmware and a scenario with no set-control step, and no WOKWI_CLI_TOKEN in the environment."""

    def setUp(self):
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("WOKWI_CLI_TOKEN", None)
        self.project = Path(tempfile.mkdtemp())
        sim = self.project / "sim"
        (sim / "scenarios").mkdir(parents=True)
        (sim / "diagram.json").write_text(json.dumps({"parts": [{"id": "mcu"}]}))
        (sim / "wokwi.toml").write_text(sim_project.wokwi_toml([]))
        (self.project / "firmware").mkdir()
        (self.project / "firmware" / "main.py").write_text("print('ready')\n")
        (sim / "scenarios" / "s.scenario.yaml").write_text('name: s\nversion: 1\nsteps:\n  - wait-serial: "LED on"\n')
        self.micropython = self.project / "micropython.bin"
        self.micropython.write_bytes(fake_interpreter())
        self.worlds = []

    def build(self, run):
        """The outside builder of a test: the core's world for the effects, the project's real finder but for the
        simulator, and `run` in place of a ProgramRunner when the effects hold RUNS. It keeps each world in `worlds`."""
        real = tool_finder.ToolFinder(self.project).find
        finder = FakeToolFinder({"simulator": SIMULATOR}, fall_back=lambda name, project: real(name))

        def builder(project, effects, reporter, values=None):
            world = build_outside_world(effects, reporter, find_tool=finder.find)
            world = world._replace(run=run) if "runs" in effects else world
            self.worlds.append(world)
            return world
        return builder

    def argv(self, *more):
        return ["sim/scenarios/s.scenario.yaml", "--project", str(self.project), "--micropython", str(self.micropython)] + list(more)

    def cli(self, *more, run=None, token=None):
        """(exit code, stdout, stderr) of run_scenario's run through run_cli, with the test token when `token` is given."""
        if token:
            os.environ["WOKWI_CLI_TOKEN"] = token
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            code = run_cli(HelpText("run_scenario.py"), RunScenario(), self.argv(*more),
                           outside_builder=self.build(run or fake_run(0, "ready\n", READY_MATCHED)))
        return code, out.getvalue(), err.getvalue()


class TheOperationTest(unittest.TestCase):
    def test_the_catalogue_lists_it_and_its_input_schema_builds(self):
        self.assertIs(CATALOGUE["run-scenario"], RunScenario)
        schema = RunScenario().input_schema()
        self.assertEqual(sorted(schema["properties"]), ["dry_run", "micropython", "project", "scenario", "timeout_ms"])
        self.assertEqual(schema["required"], ["scenario"])
        self.assertEqual(schema["properties"]["timeout_ms"], {"type": "integer", "description": "simulated time the run may take",
                                                               "default": 60000})

    def test_the_bench_s_world_and_the_firmware_world_find_the_same_tool(self):
        # D7: one builder gives find_tool, and the bench's builder adds its consent and replies to it
        from spark.bench import build_project_outside_world
        project = Path(tempfile.mkdtemp())
        (project / ".spark").mkdir()
        (project / ".spark" / "tools.json").write_text(json.dumps(
            {"wokwi-cli": {"kind": "path", "exe": str(project / "the-shim"), "also": [], "fetch": None}}))
        (project / "the-shim").write_text("#!/bin/sh\n")
        (project / "the-shim").chmod(0o755)
        bench = build_project_outside_world(project, ("reads",), FakeReporter(), {})
        firmware = tool_finder.build_tool_outside_world(project, ("reads",), FakeReporter())
        self.assertEqual(bench.find_tool("simulator").command, [str(project / "the-shim")])
        self.assertEqual(firmware.find_tool("simulator").command, [str(project / "the-shim")])
        with self.assertRaises(SparkError):
            firmware.run(["the-shim"])  # a world for (reads,) starts no program

    def test_the_step_makes_a_relative_project_whole(self):
        # the review of P1078: the person runs the step from anywhere, so its --project names the whole path
        step = paid_run_step(Path("walks") / "lamp", "sim/scenarios/s.scenario.yaml", "the why")
        self.assertEqual(step.argv, ["sim/scenarios/s.scenario.yaml", "--project", os.path.join(os.getcwd(), "walks", "lamp")])

    def test_the_run_s_own_flags_make_a_relative_interpreter_whole(self):
        self.assertEqual(RunScenario.extra_of({"micropython": Path("m.bin"), "timeout_ms": 60000}),
                         ["--micropython", os.path.join(os.getcwd(), "m.bin")])
        self.assertEqual(RunScenario.extra_of({"micropython": None, "timeout_ms": 5000}), ["--timeout-ms", "5000"])

    def test_a_paid_run_writes_to_its_project_and_a_dry_run_to_none(self):
        self.assertEqual(RunScenario().written_project({"dry_run": False, "project": Path("lamp")}), Path("lamp"))
        self.assertIsNone(RunScenario().written_project({"dry_run": True, "project": Path("lamp")}))

    def test_a_dry_run_only_reads_and_a_run_reads_runs_and_writes(self):
        self.assertEqual(RunScenario().effects_of({"dry_run": True}), ("reads",))
        self.assertEqual(RunScenario().effects_of({"dry_run": False}), ("reads", "runs", "writes"))


@needs_littlefs
class TheDryRunTest(RunScenarioCase):
    def test_a_dry_run_s_world_refuses_any_program(self):
        code, out, _ = self.cli("--dry-run")
        self.assertEqual(code, 0, out)
        with self.assertRaises(SparkError) as refused:
            self.worlds[0].run(["wokwi-cli"])
        self.assertEqual(refused.exception.code, "undeclared_effect")

    def test_an_ok_dry_run_names_the_paid_run_with_the_run_s_values(self):
        code, out, _ = self.cli("--dry-run", "--timeout-ms", "5000", "--json")
        said = json.loads(out)
        self.assertEqual((code, said["status"], said["data"]["ran"], said["data"]["log"]), (0, "ok", False, None))
        step = said["next"][0]
        self.assertEqual((step["op"], step["argv"], step["needs_yes"], step["needs_person"], step["effects"]),
                         ("run-scenario", ["sim/scenarios/s.scenario.yaml", "--project", str(self.project.absolute()),
                                           "--micropython", str(self.micropython.absolute()), "--timeout-ms", "5000"],
                          False, True, ["reads", "runs", "writes"]))
        self.assertIn("SPARK_HOME", step["env"])

    def test_a_dry_run_with_no_sim_could_not_run_with_its_code(self):
        (self.project / "sim" / "diagram.json").unlink()
        code, out, _ = self.cli("--dry-run", "--json")
        said = json.loads(out)
        self.assertEqual((code, said["status"], said["unchecked"][0]["code"], said["next"], said["data"]["ran"]),
                         (2, "could-not-run", "no_sim_project", [], False))


@needs_littlefs
class ThePaidRunTest(RunScenarioCase):
    def test_no_token_could_not_run_with_its_code_and_starts_nothing(self):
        run = fake_run(0, "ready\n", READY_MATCHED)
        code, out, _ = self.cli("--json", run=run)
        said = json.loads(out)
        self.assertEqual((code, said["unchecked"][0]["code"], said["data"]["ran"], said["data"]["log"], run.ran),
                         (2, "no_token", False, None, []))

    def test_a_run_says_that_wokwi_cli_does_not_report_its_minutes_and_never_a_number(self):
        for argv, ok in ((["--json"], True), (["--json"], False)):
            run = fake_run(0, "ready\n", REAL_RUN) if ok else fake_run(42, "booting\n", "")
            said = json.loads(self.cli(*argv, run=run, token="t")[1])
            self.assertIn("wokwi_minutes", said["data"])
            self.assertIsNone(said["data"]["wokwi_minutes"])
        self.assertNotIn("minute", REAL_RUN.lower())  # the fixture pins the claim
        version = re.search(r"Wokwi CLI v(\S+)", REAL_RUN).group(1)
        text = self.cli(run=fake_run(0, "ready\n", REAL_RUN), token="t")[1]
        self.assertIn("Wokwi minutes: wokwi-cli %s does not report them" % version, text)
        text = self.cli(run=fake_run(0, "ready\n", READY_MATCHED), token="t")[1]
        self.assertIn("Wokwi minutes: this wokwi-cli does not report them", text)

    def test_a_refused_run_and_a_dry_run_carry_the_key_with_no_minutes_line(self):
        for more in (["--dry-run"], []):
            code, out, _ = self.cli(*more, "--json")
            self.assertIsNone(json.loads(out)["data"]["wokwi_minutes"])
            self.assertNotIn("Wokwi minutes", self.cli(*more)[1])

    def test_never_ready_is_a_problem_with_its_code_and_the_log(self):
        code, out, _ = self.cli("--json", run=fake_run(42, "booting\n", ""), token="t")
        said = json.loads(out)
        self.assertEqual((code, said["status"], said["problems"][0]["code"], said["data"]["ran"]),
                         (1, "problems", "never_ready", True))
        self.assertEqual(said["data"]["log"], str(self.project / "sim" / "runs" / "s.log"))

    def test_the_run_starts_wokwi_cli_through_the_world_s_run(self):
        run = fake_run(0, "ready\n", READY_MATCHED)
        self.assertEqual(self.cli(run=run, token="t")[0], 0)
        self.assertEqual(run.ran[0][:len(HARMLESS) + 2], HARMLESS + [str(self.project / "sim"), "--scenario"])

    def test_the_caveat_of_a_pass_is_in_the_text_once_and_a_note_in_json(self):
        caveat = "passed, but it has no set-control step"
        code, out, _ = self.cli(token="t")
        self.assertEqual((code, out.count(caveat)), (0, 1), out)
        said = json.loads(self.cli("--json", token="t")[1])
        self.assertEqual(said["status"], "ok")
        self.assertEqual(len(said["notes"]), 1)
        self.assertTrue(said["notes"][0].startswith(caveat), said["notes"])

    def test_a_not_checked_line_leaves_a_pass_ok_and_reaches_the_text(self):
        (self.project / "sim" / "diagram.json").write_text("{")
        code, out, _ = self.cli(token="t")
        self.assertEqual(code, 0, out)
        self.assertIn("not checked: the scenario's component ids, because", out)
        said = json.loads(self.cli("--json", token="t")[1])
        self.assertEqual(said["status"], "ok")
        self.assertTrue(said["assumptions"][0].startswith("not checked: the scenario's component ids, because"), said)
        self.assertEqual(said["problems"] + said["unchecked"], [])

    def test_a_pass_through_the_cli_ends_with_the_flow_s_next_step(self):
        # the review of P1078: the CLI's follow-up names the flow's now step after a paid run, which writes the project
        import run_scenario
        (self.project / "requirements.json").write_text(json.dumps({"board": "firebeetle2-esp32s3", "parts": []}))
        os.environ["WOKWI_CLI_TOKEN"] = "t"
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
            code = run_scenario.main(self.argv("--json"), self.build(fake_run(0, "ready\n", READY_MATCHED)))
        said = json.loads(out.getvalue())
        self.assertEqual((code, said["status"]), (0, "ok"))
        self.assertEqual([step["op"] for step in said["next"]], ["build-board"], said)

    def test_a_refusal_is_not_ran_and_a_pass_is(self):
        self.assertFalse(json.loads(self.cli("--json")[1])["data"]["ran"])
        self.assertTrue(json.loads(self.cli("--json", token="t")[1])["data"]["ran"])

    def test_run_operation_answers_a_code_caller_as_the_cli_does(self):
        # the later MCP server's door: the catalogue's class, its values and a world
        values = {"scenario": Path("sim/scenarios/s.scenario.yaml"), "project": self.project, "timeout_ms": 60000,
                  "micropython": self.micropython, "dry_run": True}
        result = run_operation(CATALOGUE["run-scenario"](), values, build_outside=lambda effects, reporter: self.build(None)(
            self.project, effects, reporter))
        self.assertEqual((result.status(), result.next[0].op), ("ok", "run-scenario"))


if __name__ == "__main__":
    unittest.main()
