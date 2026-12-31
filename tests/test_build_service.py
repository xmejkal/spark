"""
P706: `BuildService` runs the six stages over the engine and the emitter it is given, in process. The engine is
`FakeTscircuitEngine`; the emitter is the real `BoardEmitter` on the plugin's library, or a subclass that records or
crashes. The goldens of `test_golden_design` hold the CLI's bytes; here the stop rule, the crash sentences, the notes
and the engine's runner. The codes and the limit are literals here, as in test_check_spine.
"""
# story: story-build-the-design

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from fakes import FakeBuildService, FakeToolFinder, FakeTscircuitEngine, FakeTscircuitExport  # noqa: E402
from golden_design import fed_circuit  # noqa: E402
from spark.build import board_engine, build_codes, kept_files  # noqa: E402
from spark.flow import build_board  # noqa: E402
from spark.records import tool_finder  # noqa: E402
from spark.build.build_service import BuildInputs, BuildService, board_alone  # noqa: E402
from spark.build.requirements_build import RequirementsBuildService  # noqa: E402
from spark.design import board_emitter  # noqa: E402
from platform_base.core.outcomes import COULD_NOT_RUN, EXIT_COULD_NOT_RUN, EXIT_OK, OK, PROBLEMS, SKIPPED  # noqa: E402
from spark.build.build_service import every_part_skipped, findings_of, verdict, vouches_for_a_build  # noqa: E402

REFERENCE = {"board": "firebeetle2-esp32s3", "parts": ["l9110s-module", "vl6180x-breakout", "jst-ph-2-power-inlet"]}
#: The display whose record skips the simulation (Wokwi has no ST7789V part), and a diagram of the board alone: no wire but the serial monitor's.
DISPLAY = json.loads((ROOT / "tests" / "data" / "parts" / "dfr0664-tft-2in.json").read_text())
BOARD_ALONE_DIAGRAM = {"version": 1, "parts": [{"type": "board-xiao-esp32-c6", "id": "esp"}],
                       "connections": [["esp:TX", "$serialMonitor:RX", "", []], ["esp:RX", "$serialMonitor:TX", "", []]]}


class ARecordingEmitter(board_emitter.BoardEmitter):
    """The real emitter, counting its `emit` calls, with `read` or `emit` raising `crash` when the test gives one."""

    def __init__(self, read_crash=None, emit_crash=None, reported=()):
        super().__init__(assume_missing_sizes=True)
        self.read_crash, self.emit_crash, self.emitted = read_crash, emit_crash, 0
        self.reported, self.reported_at_emit = reported, None  # P1700: the events the build had reported when `emit` ran

    def read(self, path, project, board_id=None):
        if self.read_crash:
            raise self.read_crash
        return super().read(path, project, board_id)

    def emit(self, inputs):
        self.emitted += 1
        self.reported_at_emit = [event.code for event in self.reported]
        if self.emit_crash:
            raise self.emit_crash
        return super().emit(inputs)


def a_build(requirements=REFERENCE, engine=None, emitter=None, runner=None, find_tool=None, report=None, **inputs):
    """The stages of one build in a fresh work folder, with the requirements file written as `main` writes it; `runner`
    runs the converter's command and `find_tool` finds a tool, as BuildService's; `report` is `build`'s (P1700)."""
    workdir = Path(tempfile.mkdtemp())
    (workdir / "requirements.json").write_text(json.dumps(requirements))
    service = BuildService(engine or FakeTscircuitEngine(), emitter or board_emitter.BoardEmitter(assume_missing_sizes=True),
                           find_tool=find_tool, runner=runner)
    return workdir, service.build(BuildInputs(requirements, workdir, **inputs), report)


class TheStopRuleTest(unittest.TestCase):
    def test_a_refused_read_stops_before_the_board_is_emitted(self):
        emitter = ARecordingEmitter()
        _, stages = a_build({"board": "xiao-esp32-c6", "parts": ["led-red-5mm"], "signals": [{"name": "X", "needs": ["teleport"]}]},
                            emitter=emitter)
        self.assertEqual((stages[-1].name, stages[-1].status), ("schematic", PROBLEMS))  # P671: unknown_need is an ImpossibleError
        self.assertIn("X asks for teleport", stages[-1].detail)
        self.assertEqual(emitter.emitted, 0)

    def test_a_part_with_no_record_stops_the_parts_stage_and_names_its_id_P1743(self):
        _, stages = a_build({"board": "xiao-esp32-c6", "parts": ["no-such-part"]})
        self.assertEqual((stages[-1].name, stages[-1].code, stages[-1].part_id), ("parts", "part_unusable", "no-such-part"))

    def test_a_record_that_breaks_the_contract_names_no_id_P1743(self):
        project = Path(tempfile.mkdtemp())
        (project / "parts").mkdir()
        (project / "parts" / "broken-part.json").write_text(json.dumps({"id": "broken-part"}))
        _, stages = a_build({"board": "xiao-esp32-c6", "parts": ["broken-part"]}, project=project)
        self.assertEqual((stages[-1].name, stages[-1].code, stages[-1].part_id), ("parts", "part_unusable", None))

    def test_an_engine_nobody_found_is_tool_missing_and_the_build_stage_ends_the_run(self):
        engine = FakeTscircuitEngine(found=False)
        workdir, stages = a_build(engine=engine)
        self.assertEqual((stages[-1].name, stages[-1].status, stages[-1].code), ("build", COULD_NOT_RUN, "tool_missing"))
        self.assertEqual([stage.name for stage in stages], ["board", "schematic", "footprint", "build"])
        self.assertEqual(engine.looked_from, [ROOT])  # the project, resolved: never the work folder
        self.assertTrue((workdir / "board.tsx").is_file())

    def test_a_tools_file_the_engine_lookup_cannot_read_ends_with_its_own_code(self):
        # P1058 (#1555): no install fixes a tools file spark cannot read or that is no tools list, so no /spark:setup tail
        for code, sentence in (("file_refused", "<store>/tools.json cannot be read (Permission denied) — fix it or its permissions"),
                               ("tools_list_broken", "<store>/tools.json is not JSON (Expecting value) — fix it or delete it")):
            with self.subTest(code=code):
                finder = FakeToolFinder({"board-engine": tool_finder.ToolError(sentence, code=code)})
                _, stages = a_build(engine=FakeTscircuitEngine(found=False), find_tool=finder.find)
                self.assertEqual((stages[-1].name, stages[-1].status, stages[-1].code), ("build", COULD_NOT_RUN, code))
                self.assertTrue(stages[-1].detail.startswith(sentence), stages[-1].detail)
                self.assertNotIn("/spark:setup", stages[-1].detail)

    def test_a_tool_that_built_nothing_is_probed_and_named_with_its_version(self):
        engine = FakeTscircuitEngine(circuit=None, version="1.2.3-fake", probe=(False, "Cannot find package 'react'"))
        workdir, stages = a_build(engine=engine)
        self.assertEqual((stages[-1].name, stages[-1].status, stages[-1].code), ("build", COULD_NOT_RUN, "tool_cannot_build"))
        self.assertIn("fake-tsci (1.2.3-fake) cannot build even a trivial board", stages[-1].detail)
        self.assertIn("Cannot find package 'react'", stages[-1].detail)
        self.assertEqual(engine.built_in, [workdir])


class ACrashInTheEmitterIsAStageTest(unittest.TestCase):
    """F5: a crash in the board emitter is could-not-run, named as the emitter's, and keeps the stages before it."""

    def test_a_crash_in_reading_the_input(self):
        _, stages = a_build(emitter=ARecordingEmitter(read_crash=ValueError("a fault of its own")))
        self.assertEqual([(s.name, s.status) for s in stages], [("board", OK), ("schematic", COULD_NOT_RUN)])
        self.assertEqual((stages[-1].detail, stages[-1].code), ("the board emitter crashed: ValueError: a fault of its own", "stage_crashed"))
        self.assertEqual(verdict(stages), EXIT_COULD_NOT_RUN)

    def test_a_crash_in_emitting_the_board(self):
        workdir, stages = a_build(emitter=ARecordingEmitter(emit_crash=RuntimeError("a fault of its own")))
        self.assertEqual((stages[-1].name, stages[-1].status), ("schematic", COULD_NOT_RUN))
        self.assertEqual(stages[-1].detail, "the board emitter crashed: RuntimeError: a fault of its own")
        self.assertFalse((workdir / "board.tsx").exists())


class TheNotesAreOneStageTest(unittest.TestCase):
    def test_a_design_with_notes_has_one_schematic_notes_stage_with_a_line_per_note(self):
        requirements = {"board": "firebeetle2-esp32s3", "parts": ["speaker-terminal"]}  # the two sides of the pair, nothing drives either
        workdir, stages = a_build(requirements)
        notes = board_emitter.design_notes(board_emitter.read_inputs(workdir / "requirements.json", ROOT))
        self.assertEqual(len(notes), 2, notes)
        self.assertTrue(all(note.startswith("note: ") for note in notes), notes)
        said = [stage for stage in stages if stage.name == "schematic-notes"]
        self.assertEqual([(s.status, s.code, s.detail) for s in said], [(PROBLEMS, "schematic_noted", "\n".join(notes))])
        self.assertEqual(said[0].detail.count("\n"), 1)
        self.assertEqual([stage.name for stage in stages[:3]], ["board", "schematic", "schematic-notes"])

    def test_a_design_without_notes_has_none(self):
        _, stages = a_build()
        self.assertNotIn("schematic-notes", [stage.name for stage in stages])


class TheEngineRunsWithTheRunnerItIsGivenTest(unittest.TestCase):
    def test_build_runs_tsci_in_the_work_folder_under_the_builds_limit(self):
        asked = []

        def a_runner(command, **named):
            asked.append((command, named))
            return subprocess.CompletedProcess(command, 0, "", "routed")

        workdir = Path(tempfile.mkdtemp())
        built = board_engine.TscircuitEngine(Path("/x/tsci"), runner=a_runner).build(workdir)
        self.assertEqual(built, (workdir / "dist" / "board" / "circuit.json", "routed"))
        self.assertEqual(asked[0][0], ["/x/tsci", "build", "board.tsx"])
        self.assertEqual((asked[0][1]["cwd"], asked[0][1]["timeout"]), (str(workdir), 900))

    def test_found_from_keeps_its_toolchain_and_its_runner(self):
        runner = object()
        engine = board_engine.TscircuitEngine(Path("/x/tsci"), runner=runner)
        self.assertIs(engine.found_from(ROOT), engine)
        self.assertIs(board_engine.TscircuitEngine(None, runner=runner)._runner, runner)



class TheBuildsChildrenGetOnlyTheirVariablesTest(unittest.TestCase):
    """P1784: every program that spark starts gets only the variables it needs, the build's too."""

    def test_a_limited_run_gives_a_real_child_only_the_child_variables(self):
        names = [sys.executable, "-c", "import json, os; print(json.dumps(sorted(os.environ)))"]
        with mock.patch.dict(os.environ, SPARK_MCP_TOKEN="t", ANTHROPIC_API_KEY="k"):
            seen = set(json.loads(board_engine.LimitedRun()(names, capture_output=True, text=True).stdout))
        self.assertIn("PATH", seen)
        self.assertFalse(seen & {"SPARK_MCP_TOKEN", "ANTHROPIC_API_KEY"}, seen)

    def test_the_engine_s_version_asks_with_only_the_child_variables(self):
        envs = []

        def recording(command, **named):
            envs.append(named["env"])
            return subprocess.CompletedProcess(command, 0, "1.0\n", "")
        with mock.patch.dict(os.environ, SPARK_MCP_TOKEN="t"):
            board_engine.TscircuitEngine(Path("/x/tsci"), runner=recording).version()
        self.assertIn("PATH", set(envs[0]))
        self.assertNotIn("SPARK_MCP_TOKEN", set(envs[0]))

    def test_the_converter_gets_its_board_file_and_no_other_variable(self):
        envs = []
        project = Path(tempfile.mkdtemp())
        (project / ".spark").mkdir()
        (project / ".spark" / "tools.json").write_text(json.dumps(a_converter_shim(project, {})))
        sim_dir = project / "work" / "sim"
        sim_dir.mkdir(parents=True)
        with mock.patch.dict(os.environ, SPARK_MCP_TOKEN="t"):
            board_engine.convert(project, None, ["--circuit", "c.json"], sim_dir,
                                 lambda command, **named: envs.append(named["env"]) or subprocess.CompletedProcess(command, 1, "", ""))
        self.assertIn("SPARK_BOARD_JSON", set(envs[0]))
        self.assertNotIn("SPARK_MCP_TOKEN", set(envs[0]))


class AnEngineBuildPastItsLimitKeepsTheStagesBeforeItTest(unittest.TestCase):
    """P664: a `tsci build` past its limit was one `build` stage that replaced every other; the stages that ran stand."""

    class LateEngine(FakeTscircuitEngine):
        def build(self, workdir):
            raise board_engine.TimedOutError("`tsci build` did not finish in 900s")

    def test_the_stages_before_the_build_stand_and_the_build_names_the_limit(self):
        _, stages = a_build(engine=self.LateEngine())
        self.assertEqual([stage.status for stage in stages[:-1]], [OK] * (len(stages) - 1))
        self.assertGreater(len(stages), 1)
        self.assertEqual((stages[-1].name, stages[-1].status, stages[-1].code, stages[-1].detail),
                         ("build", COULD_NOT_RUN, "stage_timed_out", "`tsci build` did not finish in 900s"))
        self.assertEqual(kept_files.why_not_built(stages, "board only"), "the build did not finish in this run")

    def test_the_engine_turns_its_own_timeout_into_the_sentence(self):
        def late(command, **named):
            raise subprocess.TimeoutExpired(command, named["timeout"], stderr="routing\n")
        with self.assertRaises(board_engine.TimedOutError) as raised:
            board_engine.TscircuitEngine(Path("/x/tsci"), runner=late).build(Path(tempfile.mkdtemp()))
        self.assertEqual(str(raised.exception), "`tsci build` did not finish in 900s; its last words: routing")

    def test_a_probe_past_its_limit_is_said_apart_from_the_build(self):
        def late(command, **named):
            raise subprocess.TimeoutExpired(command, named["timeout"])
        with self.assertRaises(board_engine.TimedOutError) as raised:
            board_engine.TscircuitEngine(Path("/x/tsci"), runner=late).probe(Path(tempfile.mkdtemp()))
        self.assertEqual(str(raised.exception), "the probe on a trivial board: `tsci build` did not finish in 120s")

if __name__ == "__main__":
    unittest.main()


#: Where `a_converter_shim` writes the arguments it was run with.
SHIM_ARGS = "converter-args.json"


def a_converter_shim(folder, diagram):
    """The tools list entry of a diagram converter in `folder` that writes `diagram` to its --out, run by this Python, and
    its arguments to `folder`/SHIM_ARGS."""
    shim = Path(folder) / "fake-circuit-to-wokwi"
    shim.write_text("#!%s\nimport json, sys\nargs = sys.argv[1:]\nwith open(args[args.index('--out') + 1], 'w') as out:\n"
                    "    json.dump(%s, out)\nwith open(%r, 'w') as said:\n    json.dump(args, said)\n"
                    % (sys.executable, json.dumps(diagram), str(Path(folder) / SHIM_ARGS)))
    shim.chmod(0o755)
    return {"circuit-to-wokwi": {"kind": "path", "exe": str(shim), "also": [], "fetch": None, "needs": []}}


class TheSimulationStageOfASkippedDesignTest(unittest.TestCase):
    """P778 (p512 row 3): a diagram with no wire is a defect only while a part that is not skipped exists; a design whose
    every part is skipped is a skipped stage that says so, with the limits, and vouches for no build (the PO, 2026-11-12)."""

    SKIPPED = "Display: not simulated at all: Wokwi has no ST7789V part for a 240x320 panel"
    BOARD = "xiao-esp32-c6"
    #: Whether the board's Wokwi part is another board's (`wokwi_is_stand_in`), so the build adds its own LED and button.
    STAND_IN = False

    FEEDS = (("Mcu", "3V3", "V33"), ("Display", "VCC", "V33"))

    def simulation(self, parts, diagram=BOARD_ALONE_DIAGRAM):
        """The simulation stage of `stages`."""
        return self.stages(parts, diagram)[-1]

    def stages(self, parts, diagram=BOARD_ALONE_DIAGRAM, runner=None, records=(), boards=(), signals=(), report=None, emitter=None):
        """The stages of a build on BOARD whose project holds the display's record, `records` and `boards` ((id, record)),
        and a converter that writes `diagram` (run by `runner` when given); the engine builds a circuit that feeds the board
        and the display, so the build stage passes. `signals` is the requirements' own "signals", when given."""
        project = self.project = Path(tempfile.mkdtemp()) / "sim project"
        (project / ".spark").mkdir(parents=True)
        (project / "parts").mkdir()
        (project / "boards").mkdir()
        for record_id, record in (("dfr0664-tft-2in", DISPLAY),) + tuple(records):
            (project / "parts" / (record_id + ".json")).write_text(json.dumps(record))
        for board_id, board in boards:
            (project / "boards" / (board_id + ".json")).write_text(json.dumps(board))
        (project / ".spark" / "tools.json").write_text(json.dumps(a_converter_shim(project, diagram)))
        requirements = dict({"board": self.BOARD, "parts": parts}, **({"signals": list(signals)} if signals else {}))
        self.workdir, stages = a_build(requirements, engine=FakeTscircuitEngine(fed_circuit(self.FEEDS)), runner=runner, project=project,
                                     report=report, emitter=emitter)
        self.assertEqual(stages[-1].name, "simulation", [(stage.name, stage.status, stage.detail) for stage in stages])
        return stages

    def test_every_part_skipped_is_a_skipped_stage_that_says_so_with_the_limits_and_vouches_for_no_build(self):
        # the PO, 2026-11-12: skipped, not ok, so the store notes no build
        stages = self.stages([{"part": "dfr0664-tft-2in", "name": "Display"}])
        stage = stages[-1]
        self.assertEqual((stage.status, stage.code), (SKIPPED, "every_part_skipped"))  # P936, the PO 2026-11-20
        self.assertTrue(stage.detail.startswith("every part is skipped from the simulation, so the diagram holds none of the project's parts, 0 wire(s) in the diagram"), stage.detail)
        self.assertIn("what it cannot show (", stage.detail)
        self.assertIn(self.SKIPPED, stage.detail)
        self.assertEqual((verdict(stages), vouches_for_a_build(stages)), (0, False))

    def test_a_converter_past_its_limit_after_a_passed_build_keeps_the_build_and_names_the_simulation(self):
        # P664: the stages before the late one stand, so the build is said to have built and the sheet and page are kept
        def late(command, **named):
            raise subprocess.TimeoutExpired(command, named["timeout"], stderr="placing parts\n")
        stages = self.stages([{"part": "dfr0664-tft-2in", "name": "Display"}], runner=late)
        self.assertEqual([(stage.name, stage.status) for stage in stages][-2:], [("build", OK), ("simulation", COULD_NOT_RUN)])
        self.assertEqual(stages[-1].code, "stage_timed_out")
        self.assertIn("did not finish in 120s; its last words: placing parts", stages[-1].detail)
        self.assertIsNone(kept_files.why_not_built(stages, "board only"))
        self.assertEqual(verdict(stages), EXIT_COULD_NOT_RUN)

    def test_a_skipped_part_beside_a_real_one_with_no_wire_is_still_the_unwired_diagram(self):
        stage = self.simulation([{"part": "dfr0664-tft-2in", "name": "Display"}, {"part": "led-red-5mm", "name": "Led"}])
        self.assertEqual((stage.status, stage.code), (PROBLEMS, "diagram_unwired"))
        self.assertNotIn("every part is skipped", stage.detail)

    def test_the_unwired_diagram_says_its_detail(self):  # P852
        stage = self.simulation([{"part": "dfr0664-tft-2in", "name": "Display"}, {"part": "led-red-5mm", "name": "Led"}])
        self.assertEqual(stage.detail, "a diagram with 0 connections. Every part is placed and none is wired, which is what an "
                                       "unmapped component looks like once the converter has given up on it")

    def test_the_converter_gets_an_added_netlist_only_on_a_stand_in_board(self):  # P792
        self.stages([{"part": "dfr0664-tft-2in", "name": "Display"}])
        self.assertEqual("--add-netlist" in json.loads((self.project / SHIM_ARGS).read_text()), self.STAND_IN)

    def test_an_empty_mapping_is_not_every_part_skipped_and_a_real_part_is_not_either(self):
        self.assertFalse(every_part_skipped({}))
        self.assertFalse(every_part_skipped({"Display": {"skip": "no part"}, "Led": {"wokwiType": "wokwi-led"}}))
        self.assertTrue(every_part_skipped({"Display": {"skip": "no part"}, "Jack": {"skip": "wiring"}}))


class TheBeginsTest(unittest.TestCase):
    """P1700: the build reports one BEGIN before each stage it starts, so a reader sees where it is while it runs."""

    stages = TheSimulationStageOfASkippedDesignTest.stages  # the helper alone: a case that reaches the simulation
    BOARD = TheSimulationStageOfASkippedDesignTest.BOARD
    FEEDS = TheSimulationStageOfASkippedDesignTest.FEEDS

    def test_a_build_that_reaches_the_simulation_reports_every_stage_in_order(self):
        reported = []
        stages = self.stages([{"part": "dfr0664-tft-2in", "name": "Display"}], report=reported.append)
        self.assertEqual(stages[-1].name, "simulation")
        self.assertEqual([event.kind for event in reported], ["begin"] * 6)
        self.assertEqual([event.code for event in reported], ["board", "parts", "schematic", "footprint", "build", "simulation"])

    def test_an_engine_nobody_found_reports_up_to_the_build_and_nothing_after_it(self):
        reported = []
        a_build(engine=FakeTscircuitEngine(found=False), report=reported.append)
        self.assertEqual([event.code for event in reported], ["board", "parts", "schematic", "footprint", "build"])

    def test_the_schematic_is_reported_before_the_emitter_runs(self):
        reported = []
        emitter = ARecordingEmitter(reported=reported)
        a_build(emitter=emitter, report=reported.append)
        self.assertEqual(emitter.reported_at_emit, ["board", "parts", "schematic"])

    def test_no_report_is_the_base_reporters_nothing(self):
        _, stages = a_build()
        self.assertEqual(stages[0].name, "board")


class AStandInBoardsOwnPartsInTheFullBuildTest(TheSimulationStageOfASkippedDesignTest):
    """P792: on a stand-in board (the FireBeetle's Wokwi part is the S3 devkit), the full build gives the converter the
    board's own LED and button with --add-netlist, as the board-only build wires them, and says only what the diagram holds."""

    BOARD = "firebeetle2-esp32s3"
    STAND_IN = True
    #: What the converter writes for the board and its two stand-ins: the serial monitor and four wires.
    STAND_INS = {"version": 1, "parts": [{"type": "board-esp32-s3-devkitc-1", "id": "mcu"}, {"type": "wokwi-led", "id": "onboard_led"},
                                         {"type": "wokwi-pushbutton", "id": "onboard_button"}],
                 "connections": BOARD_ALONE_DIAGRAM["connections"] + [
                     ["mcu:21", "onboard_led:A", "green", []], ["mcu:GND.1", "onboard_led:C", "black", []],
                     ["mcu:47", "onboard_button:1.l", "green", []], ["mcu:GND.1", "onboard_button:2.l", "black", []]]}
    BUTTON = "ONBOARD_BUTTON (GPIO47): the Wokwi stand-in has no button on GPIO47, so spark wires Wokwi's pushbutton"

    def test_the_stand_ins_reach_the_converter_and_the_limits_and_every_part_skipped_stays_skipped(self):
        stage = self.simulation([{"part": "dfr0664-tft-2in", "name": "Display"}], self.STAND_INS)
        self.assertEqual((stage.status, stage.code), (SKIPPED, "every_part_skipped"))
        self.assertIn("so the diagram holds none of the project's parts, 4 wire(s) in the diagram", stage.detail)
        self.assertIn(self.BUTTON, stage.detail)
        self.assertIn("ONBOARD_LED (GPIO21): the Wokwi stand-in has no LED on GPIO21", stage.detail)
        args = json.loads((self.project / SHIM_ARGS).read_text())
        self.assertEqual(args[args.index("--add-netlist") + 1], str(self.workdir / "sim" / "netlist.json"))
        mapping = json.loads((self.workdir / "sim" / "wokwi-mapping.json").read_text())
        self.assertEqual(sorted(mapping), ["Display", "onboard_button", "onboard_led"])

    def test_wires_to_the_stand_ins_alone_are_still_the_unwired_diagram(self):
        stage = self.simulation([{"part": "dfr0664-tft-2in", "name": "Display"}, {"part": "led-red-5mm", "name": "Led"}], self.STAND_INS)
        self.assertEqual((stage.status, stage.code), (PROBLEMS, "diagram_unwired"))

    def test_a_stand_in_s_record_without_its_wokwi_part_stops_the_simulation(self):
        led = {key: value for key, value in json.loads((ROOT / "parts" / "led-red-5mm.json").read_text()).items() if key != "simulation"}
        stage = self.stages([{"part": "dfr0664-tft-2in", "name": "Display"}], self.STAND_INS, records=[("led-red-5mm", led)])[-1]
        self.assertEqual((stage.status, stage.code), (COULD_NOT_RUN, "simulation_fact_missing"))
        self.assertIn("the record for 'led-red-5mm' names no signal pin, ground pin or Wokwi part, so spark cannot wire onboard_led", stage.detail)

    def test_a_converter_that_wires_no_stand_in_says_so_and_the_limits_do_not_claim_them(self):
        stage = self.simulation([{"part": "dfr0664-tft-2in", "name": "Display"}], BOARD_ALONE_DIAGRAM)
        self.assertIn("the diagram holds no stand-in for onboard_led and onboard_button: a project's own converter older than P792", stage.detail)
        self.assertNotIn(self.BUTTON, stage.detail)


class ABoardWithNoWokwiPartInTheFullBuildTest(unittest.TestCase):
    """P955: a board whose record names no Wokwi part (the walk's FireBeetle 2 ESP32-C6) builds, and its simulation stage
    is skipped (P1207, D11) with the reason the board-only build gives, before the converter, whose lint crashed on the null type."""

    BOARD = "xiao-with-no-wokwi-part"
    FEEDS = TheSimulationStageOfASkippedDesignTest.FEEDS
    stages = TheSimulationStageOfASkippedDesignTest.stages  # the helper alone: a subclass would run the parent's tests twice

    def test_the_simulation_is_skipped_names_the_missing_part_type_and_the_converter_is_not_run(self):
        board = dict(json.loads((ROOT / "boards" / "xiao-esp32-c6.json").read_text()), id=self.BOARD, wokwi_part_type=None)
        stages = self.stages([{"part": "dfr0664-tft-2in", "name": "Display"}], boards=[(self.BOARD, board)])
        self.assertEqual([(stage.name, stage.status) for stage in stages][-2:], [("build", OK), ("simulation", SKIPPED)])
        # P977: the board's own code, board_not_in_wokwi, which the flow's guide passes
        self.assertEqual((stages[-1].code, stages[-1].detail), ("board_not_in_wokwi", "the board record names no wokwi_part_type"))
        self.assertFalse((self.project / SHIM_ARGS).exists())  # the converter never ran
        self.assertEqual((verdict(stages), vouches_for_a_build(stages)), (EXIT_OK, False))  # P1207: exit 0, still no vouch

    def test_the_closing_line_names_the_missing_wokwi_part_in_its_codes_words(self):
        # P1207: the line is the code's own meaning, not the every-part-skipped line
        board = dict(json.loads((ROOT / "boards" / "xiao-esp32-c6.json").read_text()), id=self.BOARD, wokwi_part_type=None)
        stages = self.stages([{"part": "dfr0664-tft-2in", "name": "Display"}], boards=[(self.BOARD, board)])
        self.assertEqual(build_board.render(stages, verdict(stages)).splitlines()[-1],
                         "  the chain runs end to end; the board's record names no Wokwi part, so Wokwi has no model of it and "
                         "nothing is simulated")

    def test_the_full_path_still_keeps_the_sheet_the_pin_map_and_the_page_and_tries_the_picture(self):
        # The review of PR #1364: the skipped simulation stops no kept file. The picture is refused here for the display's
        # own missing drawing fact, a part with no Wokwi part and no physical block; the walk's C6 drew it (the PR's manual check).
        board = dict(json.loads((ROOT / "boards" / "xiao-esp32-c6.json").read_text()), id=self.BOARD, wokwi_part_type=None)
        board["physical"] = dict(board["physical"], header=dict(board["physical"]["header"], doubtful_pads=[]))
        stages = self.stages([{"part": "dfr0664-tft-2in", "name": "Display"}], boards=[(self.BOARD, board)])
        requirements = self.project / "requirements.json"
        requirements.write_text((self.workdir / "requirements.json").read_text())
        entries = kept_files.keep_all(stages, self.workdir, kept_files.KeepAsked(str(requirements), self.project, None), FakeTscircuitExport())
        did = {Path(entry["file"]).name: (entry["did"], entry.get("code")) for entry in entries}
        for name in ("breadboard.md", "pins.py", "build.json", "page.html"):
            self.assertEqual(did[name], ("wrote", None), name)
        self.assertEqual(did["breadboard.svg"], ("not written", "no_drawing_fact"))
        self.assertNotIn("sim", did)  # no simulation project: the converter never ran

    def rails_project(self, rules=None):
        """The FakeTscircuitEngine's build of the display on BOARD, kept into a project whose rules name no rail unless `rules`."""
        board = dict(json.loads((ROOT / "boards" / "xiao-esp32-c6.json").read_text()), id=self.BOARD, wokwi_part_type=None)
        stages = self.stages([{"part": "dfr0664-tft-2in", "name": "Display"}], boards=[(self.BOARD, board)])
        requirements = self.project / "requirements.json"
        requirements.write_text((self.workdir / "requirements.json").read_text())
        (self.project / ".spark" / "rules.json").write_text(json.dumps(rules if rules is not None else {"physics": {"rails": {}}}))
        return stages, requirements

    def rules_entries(self, entries):
        return [entry for entry in entries if entry["file"].endswith("rules.json")]

    def test_a_finished_build_into_a_project_with_no_rail_named_names_them_and_says_how_to_change_them(self):
        stages, requirements = self.rails_project()
        entries = kept_files.keep_all(stages, self.workdir, kept_files.KeepAsked(str(requirements), self.project, None), FakeTscircuitExport())
        (entry,) = self.rules_entries(entries)
        self.assertEqual((entry["file"], entry["did"]), (str(self.project / ".spark" / "rules.json"), "merged"))
        self.assertTrue(entry["why"].startswith("the power rails (GND, V33) and the other rules named from this build"), entry["why"])
        self.assertIn("To change them, edit physics.rails", entry["why"])
        self.assertEqual(sorted(json.loads((self.project / ".spark" / "rules.json").read_text())["physics"]["rails"]), ["GND", "V33"])

    def test_a_requirements_file_that_would_not_read_is_a_note_in_the_entry(self):
        stages, requirements = self.rails_project()
        (self.project / "bad.requirements.json").write_text("{broken")
        entries = kept_files.keep_all(stages, self.workdir, kept_files.KeepAsked(str(requirements), self.project, None), FakeTscircuitExport())
        (entry,) = self.rules_entries(entries)
        self.assertIn("bad.requirements.json could not be read", entry["why"])

    def test_a_rules_file_that_names_a_rail_is_not_touched(self):
        stages, requirements = self.rails_project({"physics": {"rails": {"V33": {"max_current_a": 1}}}})
        before = (self.project / ".spark" / "rules.json").read_bytes()
        entries = kept_files.keep_all(stages, self.workdir, kept_files.KeepAsked(str(requirements), self.project, None), FakeTscircuitExport())
        self.assertEqual(self.rules_entries(entries), [])
        self.assertEqual((self.project / ".spark" / "rules.json").read_bytes(), before)

    def test_a_reference_design_build_with_no_requirements_file_seeds_nothing(self):
        stages, requirements = self.rails_project()
        entries = kept_files.keep_all(stages, self.workdir, kept_files.KeepAsked(None, self.project, None), FakeTscircuitExport())
        self.assertEqual(self.rules_entries(entries), [])

    def test_a_build_that_did_not_finish_or_wrote_no_dist_or_is_no_project_seeds_nothing(self):
        stages, requirements = self.rails_project()
        shutil.copytree(self.workdir / "dist", self.project / "dist")  # a circuit to name rails from, so only a guard stops the write
        wrote = [{"file": str(self.project / "dist"), "did": "wrote"}]
        problems = [SimpleNamespace(name="build", status=PROBLEMS)]
        self.assertEqual(kept_files.keep_rails(self.project, requirements, problems, wrote), [])  # the build stage did not end ok
        self.assertEqual(kept_files.keep_rails(self.project, requirements, stages, []), [])  # this build wrote no dist/
        self.assertEqual(kept_files.keep_rails(self.project, requirements, stages, [{"file": str(self.project / "dist"), "did": "not kept"}]), [])
        elsewhere = Path(tempfile.mkdtemp())
        shutil.copytree(self.workdir / "dist", elsewhere / "dist")
        self.assertEqual(kept_files.keep_rails(elsewhere, requirements, stages, [{"file": str(elsewhere / "dist"), "did": "wrote"}]), [])
        self.assertEqual(kept_files.keep_rails(self.project, None, stages, wrote), [])  # no requirements file
        self.assertEqual(json.loads((self.project / ".spark" / "rules.json").read_text()), {"physics": {"rails": {}}})

    def test_a_file_that_refuses_the_write_is_one_not_kept_entry(self):
        stages, requirements = self.rails_project()
        (self.project / ".spark" / "rules.json").chmod(0o400)  # its owner made it read-only, which the writer refuses
        entries = kept_files.keep_all(stages, self.workdir, kept_files.KeepAsked(str(requirements), self.project, None), FakeTscircuitExport())
        (entry,) = self.rules_entries(entries)
        self.assertEqual(entry["did"], "not kept")
        self.assertIn("rules.json", entry["line"])


#: P999: the FireBeetle 2 C6 on its Wokwi stand-in, the ESP32-C6 DevKitC-1, whose hand-made definition lacks GPIO14 (D3).
STAND_IN_C6 = ROOT / "tests" / "data" / "stand-in-c6"


class APinTheWokwiPartLacksStopsTheSimulationTest(unittest.TestCase):
    """P999: a design that wires a pad whose GPIO the board's kept Wokwi definition lacks builds, and its simulation stage
    is skipped with pin_not_in_wokwi_part and a sentence that names the signal, the pad, the GPIO and the Wokwi part,
    before the converter, which would refuse the pin with worse words. A definition spark has not kept says nothing."""

    BOARD = "firebeetle2-esp32c6"
    #: The C6 joins 3V3 and 3V3_2, so both are fed for the build stage to pass.
    FEEDS = (("Mcu", "3V3", "V33"), ("Mcu", "3V3_2", "V33"))
    LED = [{"part": "led-red-5mm", "name": "Led"}]
    stages = TheSimulationStageOfASkippedDesignTest.stages  # the helper alone: a subclass would run the parent's tests twice
    ON_D3 = ("LED_STATUS_LED on D3 (GPIO14): Wokwi has no DFRobot FireBeetle 2 ESP32-C6, so it simulates a stand-in, "
             "board-esp32-c6-devkitc-1, which has no pin on GPIO14")

    def board(self, **changed):
        """The fixture record with `changed` keys, its definition kept in this process's scratch store."""
        from spark.records import store
        board = dict(json.loads((STAND_IN_C6 / "boards" / (self.BOARD + ".json")).read_text()), **changed)
        entry = board["documents"]["wokwi-board"]
        self.assertEqual(store.keep((STAND_IN_C6 / entry["file"]).read_bytes(), entry["file"]), entry["sha256"])
        return board

    def build_with(self, board, pad=None):
        signals = [{"name": "LED_STATUS_LED", "pin": pad}] if pad else ()
        return self.stages(self.LED, boards=[(self.BOARD, board)], signals=signals)

    def test_a_signal_pinned_on_d3_skips_the_simulation_names_the_pin_and_the_converter_is_not_run(self):
        stages = self.build_with(self.board(), "D3")
        self.assertEqual([(stage.name, stage.status) for stage in stages][-2:], [("build", OK), ("simulation", SKIPPED)])
        self.assertEqual((stages[-1].code, stages[-1].detail), ("pin_not_in_wokwi_part", self.ON_D3))
        self.assertFalse((self.project / SHIM_ARGS).exists())  # the converter never ran
        self.assertEqual((verdict(stages), vouches_for_a_build(stages)), (EXIT_OK, False))

    NO_DEFINITION = ('wokwi_is_stand_in is true, but documents cites no "wokwi-board", so spark cannot tell which GPIOs the '
                     'simulation reaches. Keep the stand-in\'s Wokwi definition (parts.py --keep <its board.json> --url <its '
                     'URL at a commit>) and cite it as documents["wokwi-board"].')

    def test_a_stand_in_with_no_definition_skips_the_simulation_and_says_what_to_keep(self):
        board = self.board()
        board["documents"] = {key: value for key, value in board["documents"].items() if key != "wokwi-board"}
        stages = self.build_with(board, "D6")
        self.assertEqual([(stage.name, stage.status) for stage in stages][-2:], [("build", OK), ("simulation", SKIPPED)])
        self.assertEqual((stages[-1].code, stages[-1].detail), ("stand_in_definition_missing", self.NO_DEFINITION))
        self.assertFalse((self.project / SHIM_ARGS).exists())  # the converter never ran
        self.assertEqual((verdict(stages), vouches_for_a_build(stages)), (EXIT_OK, False))

    def test_a_stand_in_with_its_definition_still_simulates(self):
        stages = self.build_with(self.board(), "D6")
        self.assertNotEqual(stages[-1].code, "stand_in_definition_missing")
        self.assertTrue((self.project / SHIM_ARGS).exists())

    def test_an_unpinned_led_lands_on_d3_and_is_named_too(self):
        # GPIO14 is the assigner's first pick on the C6 (P1310 #1885 takes a pin the definition lacks last)
        stages = self.build_with(self.board())
        self.assertEqual((stages[-1].code, stages[-1].detail), ("pin_not_in_wokwi_part", self.ON_D3))

    def test_the_same_design_on_d6_reaches_the_converter(self):
        stages = self.build_with(self.board(), "D6")
        self.assertNotEqual(stages[-1].code, "pin_not_in_wokwi_part")
        self.assertTrue((self.project / SHIM_ARGS).exists())

    def test_two_signals_on_two_pins_the_definition_lacks_give_two_lines(self):
        # a definition with no pin 18 either (D7), kept under its own sha256; one line per signal, joined as other details are
        from spark.records import store
        board = self.board()
        entry = board["documents"]["wokwi-board"]
        definition = json.loads((STAND_IN_C6 / entry["file"]).read_text())
        del definition["pins"]["18"]
        board["documents"] = dict(board["documents"], **{"wokwi-board": dict(entry, sha256=store.keep(json.dumps(definition).encode(), entry["file"]))})
        stages = self.stages([{"part": "led-red-5mm", "name": "Led"}, {"part": "led-red-5mm", "name": "Led2"}], boards=[(self.BOARD, board)],
                             signals=[{"name": "LED_STATUS_LED", "pin": "D3"}, {"name": "LED2_STATUS_LED", "pin": "D7"}])
        self.assertEqual((stages[-1].code, stages[-1].detail), ("pin_not_in_wokwi_part", self.ON_D3 + "\n           "
                         "LED2_STATUS_LED on D7 (GPIO18): Wokwi has no DFRobot FireBeetle 2 ESP32-C6, so it simulates a stand-in, "
                         "board-esp32-c6-devkitc-1, which has no pin on GPIO18"))
        self.assertFalse((self.project / SHIM_ARGS).exists())

    def test_a_board_that_is_no_stand_in_names_its_own_wokwi_part(self):
        stages = self.build_with(self.board(wokwi_is_stand_in=False), "D3")
        self.assertEqual(stages[-1].detail, "LED_STATUS_LED on D3 (GPIO14): board-esp32-c6-devkitc-1, the board's Wokwi "
                                            "part, has no pin on GPIO14")

    def test_a_definition_spark_has_not_kept_leaves_the_pin_to_the_converter(self):
        board = self.board()
        board["documents"] = dict(board["documents"], **{"wokwi-board": dict(board["documents"]["wokwi-board"], file="absent.board.json")})
        stages = self.build_with(board, "D3")
        self.assertNotEqual(stages[-1].code, "pin_not_in_wokwi_part")
        self.assertTrue((self.project / SHIM_ARGS).exists())


def crashes(*given, **named):
    """A build that raises what no stage catches."""
    raise RuntimeError("boom")


class EachEndingSaysItsDetailTest(unittest.TestCase):
    """P852: the detail of each way a stage ends that no golden reaches, filled with known values, word for word."""

    FED = fed_circuit((("Mcu", "3V3", "V33"),))
    LED = {"board": "xiao-esp32-c6", "parts": ["led-red-5mm"]}

    def detail(self, requirements=REFERENCE, **given):
        return a_build(requirements, **given)[1][-1].detail

    def converted(self, said):
        """The Stage `board_engine.convert` stops at when the converter exits 1 and says `said`."""
        project = Path(tempfile.mkdtemp())
        (project / ".spark").mkdir()
        (project / ".spark" / "tools.json").write_text(json.dumps(a_converter_shim(project, {})))
        sim_dir = project / "work" / "sim"
        sim_dir.mkdir(parents=True)
        return board_engine.convert(project, None, ["--circuit", "c.json"], sim_dir,
                                    lambda command, **named: subprocess.CompletedProcess(command, 1, "", said))[1]

    def test_the_parts_stage(self):
        self.assertEqual(self.detail({"board": "firebeetle2-esp32s3", "board_only": True, "parts": ["x"]}),
                         "the requirements say board_only and name parts: say one")
        self.assertEqual(self.detail({"board": "firebeetle2-esp32s3"}),
                         "the requirements name no parts, so there is nothing to build; a board holding only the microcontroller "
                         'proves nothing. A project that runs on the board alone says "board_only": true')

    def test_the_build_stage(self):
        self.assertEqual(self.detail(self.LED, engine=FakeTscircuitEngine(self.FED[:6] + self.FED[7:])),
                         "Mcu reaches no ground. A board builds, routes "
                         "and reports no error with a component joined to nothing — the parts around it are wired to nets it is "
                         "simply not on")
        self.assertEqual(self.detail(self.LED, engine=FakeTscircuitEngine([e for e in self.FED if e["type"] != "pcb_trace"])),
                         "built with 0 pcb_traces — every component is placed and no copper joins any of them. tscircuit skips "
                         "routing entirely when one net is unroutable, and that does not raise")
        self.assertEqual(self.detail(self.LED, engine=FakeTscircuitEngine(self.FED + [{"type": "pcb_trace_missing_error", "message": "x"}])),
                         "1 error(s): pcb_trace_missing_error; first: x")
        self.assertEqual(self.detail(engine=FakeTscircuitEngine(circuit=None, stderr="boom\n")),
                         "no circuit.json was produced by fake-tsci (0.0.0-fake), which does build a trivial board\nboom")
        self.assertEqual(self.detail(engine=FakeTscircuitEngine(circuit=None, version="1.2.3", probe=(False, "no react"))),
                         "fake-tsci (1.2.3) cannot build even a trivial board from here, so this is the toolchain, not the design. "
                         "Use the project's own tsci (npm i @tscircuit/cli in the project) or one that builds on its own.\nno react")
        workdir = Path(tempfile.mkdtemp())
        (workdir / "requirements.json").write_text(json.dumps(REFERENCE))
        service = BuildService(FakeTscircuitEngine(found=False), board_emitter.BoardEmitter(assume_missing_sizes=True),
                               find_tool=lambda name, project: None)
        self.assertEqual(service.build(BuildInputs(REFERENCE, workdir))[-1].detail,
                         "the board engine was not found — so the chain was not exercised; /spark:setup installs it")

    def test_the_simulation_stage(self):
        self.assertEqual(self.converted("no Wokwi part is mapped to Servo").detail,
                         "the converter has no Wokwi part for a component on this board — a mapping to add to its lib/mapping.ts, "
                         "not a defect in the design, which built\nno Wokwi part is mapped to Servo")
        self.assertEqual(self.converted("it broke").detail, "no diagram was produced\nit broke")

    def test_a_board_alone_with_no_wokwi_part(self):
        stages = board_alone({"name": "x"}, Path(tempfile.mkdtemp()))
        self.assertEqual([(stage.name, stage.status, stage.detail, stage.code) for stage in stages],
                         [(name, SKIPPED, "board only: nothing to wire", "board_only") for name in ("parts", "schematic", "footprint", "build")]
                         + [("simulation", SKIPPED, "the board record names no wokwi_part_type", "board_not_in_wokwi")])  # P977, P1207

    def test_a_crash_no_stage_caught(self):
        built = RequirementsBuildService(FakeBuildService(crashes)).build()
        self.addCleanup(shutil.rmtree, built.workdir)
        self.assertEqual([(stage.name, stage.detail) for stage in built.stages], [("check_spine", "RuntimeError: boom")])


class ACustomChipThatIsNotCompiledIsAStageTest(unittest.TestCase):
    """P935 PR 5: the chip_not_compiled ending, through BuildService._sim_folder and stage_chips with nothing mocked inside
    them: the wokwi-cli is a tool that fails, or none is found. The stage holds the build's Code, with its fix, and the
    findings of the build carry that fix."""

    def sim_stage(self, find_tool):
        """The stages `_sim_folder` leaves for one chip whose binary is not there."""
        chips_folder, workdir = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, chips_folder, True)
        self.addCleanup(shutil.rmtree, workdir, True)
        for suffix in (".chip.c", ".chip.json"):
            (chips_folder / ("tof" + suffix)).write_text("x")
        stages = []
        service = BuildService(FakeTscircuitEngine(), board_emitter.BoardEmitter(assume_missing_sizes=True), find_tool=find_tool)
        self.assertIsNone(service._sim_folder(BuildInputs({}, workdir), {}, {}, [(chips_folder, "tof")], stages))
        return stages

    def test_a_wokwi_cli_that_fails_leaves_the_chip_not_compiled_with_its_fix(self):
        stages = self.sim_stage(lambda name, project: SimpleNamespace(command=["/usr/bin/false"]))
        self.assertEqual([(stage.name, stage.status, stage.code) for stage in stages], [("simulation", COULD_NOT_RUN, "chip_not_compiled")])
        self.assertTrue(stages[0].detail.startswith("chip tof did not compile:"))
        self.assertIs(stages[0].code, build_codes.CHIP_NOT_COMPILED)
        [found] = findings_of(stages)
        self.assertEqual((found.code, found.fix), ("chip_not_compiled",
                         "if the sentence says the chip has no compiled binary, ask the person to run /spark:setup. Otherwise fix the "
                         "error it shows in the chip's .chip.c beside its record. Then build again"))

    def test_no_wokwi_cli_leaves_the_chip_not_compiled_with_the_tool_error_in_the_sentence(self):
        def missing(name, project):
            raise tool_finder.ToolError("wokwi-cli is not installed", code="tool_missing")
        stages = self.sim_stage(missing)
        self.assertEqual(stages[0].detail, "chip tof has no compiled binary — wokwi-cli is not installed; `chip compile` runs locally and needs no account")
        self.assertIs(stages[0].code, build_codes.CHIP_NOT_COMPILED)
        self.assertTrue(findings_of(stages)[0].fix.startswith("if the sentence says the chip has no compiled binary, ask the person to run /spark:setup."))
