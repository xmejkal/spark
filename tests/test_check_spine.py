"""
Proof that the definition of done cannot be satisfied by a board with no copper on it.

`check_spine` is the one gate that runs the whole chain, so the ways it can be wrong are the ways
every other check here has already been wrong at least once: reporting a pass it did not earn,
and reporting a crash as a verdict.

The load-bearing case is a circuit with zero traces and zero errors. tscircuit produces exactly
that when one net is unroutable — every component placed, every port present, no copper, no
exception. It is what this plugin emitted for weeks, and any gate that only asks "did the build
raise?" calls it a pass.

    python3 -m unittest discover -s tests
"""

import argparse
import ast
import contextlib
import hashlib
import io
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
#: How a kept entry ends for spark's pin map that a refused file leaves in place (P1109), a literal as the card says it.
PIN_MAP_EARLIER = "; the pin map is from the earlier requirements, so it is an earlier build's"
sys.path.insert(0, str(ROOT / "scripts"))

from spark.design import pin_map_writer  # noqa: E402
from spark.records import board_records  # noqa: E402
from spark.records import build_record  # noqa: E402
import check_spine  # noqa: E402
from spark.build import board_engine  # noqa: E402
from spark.build import build_codes, build_service  # noqa: E402
from spark.design import design_codes  # noqa: E402
from spark.build import requirements_build  # noqa: E402
from spark.build import kept_files, kept_traces  # noqa: E402
from spark.flow import build_board  # noqa: E402
from platform_base.core.events import Event  # noqa: E402
from spark.build.stages import BUILD_STAGES, DESIGN_ERROR, Stage  # noqa: E402
from suite_runs import slow, needs_tool, NO_NODE  # noqa: E402
from spark.design import loader  # noqa: E402
from spark.design import board_emitter  # noqa: E402
from spark.design import board_sections  # noqa: E402
from spark.design import power_rails  # noqa: E402
import emit_footprint  # noqa: E402
from spark.records import missing_facts  # noqa: E402
import parts  # noqa: E402
from spark.sourcing import part_facts  # noqa: E402
from spark.records import store  # noqa: E402
from spark.breadboard import tabbed_page  # noqa: E402
from spark.flow import phase_readers  # noqa: E402
import test_converter  # noqa: E402

needs_tsci = needs_tool(board_engine.find_toolchain(ROOT), "tsci", "/spark:setup add tscircuit")
from fakes import FakeBuildService, FakeOutsideWorld, FakeRequirementsBuild, FakeToolFinder, FakeTscircuitEngine, run_build_board, environ_without  # noqa: E402
from platform_base.core import outcomes  # noqa: E402
from platform_base.core.cli import run_operation  # noqa: E402
from platform_base.core.result import OperationResult  # noqa: E402


def build_stages(requirements, workdir, toolchain=None, find_tool=None, **inputs):
    """The build as `main` runs it: the real engine over `toolchain` (None: found from the project) and the real emitter,
    with `find_tool` (a test's finder; None: the real one), on `BuildInputs(requirements, workdir, **inputs)`; the stages."""
    return build_service.BuildService.for_toolchain(toolchain, find_tool).build(build_service.BuildInputs(requirements, workdir, **inputs))
from fakes import FakeTscircuitExport, amplifier_alone, fake_tsci  # noqa: E402


def stage(name, status):
    # P935 PR 5: a Stage that does not end ok holds a Code of build_codes, as stages.py makes it (a Finding takes the fix from it); no test here reads which one
    return Stage(name, status, "", None if status in (check_spine.OK, check_spine.SKIPPED) else
                 build_codes.DESIGN_NOT_BUILT if status == check_spine.PROBLEMS else build_codes.TOOL_MISSING)


class ABoardWithNoCopperIsNotBuiltTest(unittest.TestCase):
    def test_a_circuit_with_traces_and_no_errors_counts_as_built(self):
        traces, errors = build_service.count_in(
            [{"type": "pcb_trace"}, {"type": "pcb_trace"}, {"type": "source_component"}])
        self.assertEqual((traces, errors), (2, []))

    def test_traces_are_counted_not_assumed(self):
        # The whole gate rests on this number, so it is read from the netlist and nothing else.
        self.assertEqual(build_service.count_in([{"type": "source_component"}])[0], 0)

    def test_every_kind_of_error_element_is_found(self):
        # They do not share a prefix — pcb_port_not_connected_error, pcb_trace_missing_error,
        # source_*_error — so the match is on the word, not on a list somebody has to maintain.
        _, errors = build_service.count_in([
            {"type": "pcb_port_not_connected_error"},
            {"type": "pcb_trace_missing_error"},
            {"type": "pcb_trace"}])
        self.assertEqual(len(errors), 2)

    def test_a_warning_is_not_an_error(self):
        # `pcb_component_missing_courtyard_warning` and friends are present on a good board.
        # Counting them would make the gate unpassable, and an unpassable gate gets removed.
        _, errors = build_service.count_in([
            {"type": "pcb_component_missing_courtyard_warning"},
            {"type": "source_unnamed_trace_warning"}])
        self.assertEqual(errors, [])


class WhatTheExitCodeMeansTest(unittest.TestCase):
    """
    Three outcomes, never two. The distinction this project is built on is that a chain nobody
    could exercise has not passed, and the exit code is where that either survives or is lost.
    """

    def test_everything_ok_is_ok(self):
        self.assertEqual(build_service.verdict([stage("board", check_spine.OK),
                                              stage("build", check_spine.OK)]),
                         check_spine.EXIT_OK)

    def test_a_stage_that_could_not_run_is_not_a_pass(self):
        self.assertEqual(build_service.verdict([stage("board", check_spine.OK),
                                              stage("build", check_spine.COULD_NOT_RUN)]),
                         check_spine.EXIT_COULD_NOT_RUN)

    def test_a_real_problem_outranks_a_stage_that_could_not_run(self):
        # Both present: the thing that is known broken is the more urgent news.
        self.assertEqual(build_service.verdict([stage("schematic", check_spine.PROBLEMS),
                                              stage("build", check_spine.COULD_NOT_RUN)]),
                         check_spine.EXIT_PROBLEMS)

    def test_the_rendering_never_calls_an_unexercised_chain_a_pass(self):
        rendered = build_board.render([stage("build", check_spine.COULD_NOT_RUN)],
                                      check_spine.EXIT_COULD_NOT_RUN)
        self.assertIn("NOT exercised", rendered)
        self.assertNotIn("runs end to end", rendered)


class EveryComponentNeedsAGroundTest(unittest.TestCase):
    """
    The defect that prompted this check, and the wrong detector that was tried first.

    A generated board's microcontroller shared a net with NONE of its 32 pins — no ground, no
    3.3 V — while every module around it was correctly wired to a ground the processor was not
    on. It built, it routed, tscircuit reported zero errors, and the gate called it done.
    Nothing in a build flags this: tscircuit checks that each trace you asked for is satisfiable,
    never that you asked for the ones a circuit needs.

    The first attempt compared connections asked for against `pcb_trace` count, and was wrong
    twice: a net with N members needs N-1 traces, and a pin on a poured net (V33 and GND are
    poured — 53 pours on the reference board) is connected by copper with no trace at all. It
    failed a correct board, which is the mirror of the defect it was chasing.
    """

    @staticmethod
    def circuit(*, ground_the_mcu):
        elements = [
            {"type": "source_net", "source_net_id": "n_gnd", "name": "GND"},
            {"type": "source_net", "source_net_id": "n_v33", "name": "V33"},
            {"type": "source_component", "source_component_id": "c_mcu", "name": "Mcu"},
            {"type": "source_component", "source_component_id": "c_mod", "name": "Module"},
            {"type": "source_port", "source_port_id": "p_mcu_sda", "source_component_id": "c_mcu"},
            {"type": "source_port", "source_port_id": "p_mcu_gnd", "source_component_id": "c_mcu"},
            {"type": "source_port", "source_port_id": "p_mod_sda", "source_component_id": "c_mod"},
            {"type": "source_port", "source_port_id": "p_mod_gnd", "source_component_id": "c_mod"},
            # a signal trace: the MCU is wired to something, just not to a ground
            {"type": "source_trace", "source_trace_id": "t1",
             "connected_source_port_ids": ["p_mcu_sda", "p_mod_sda"],
             "connected_source_net_ids": []},
            {"type": "source_trace", "source_trace_id": "t2",
             "connected_source_port_ids": ["p_mod_gnd"],
             "connected_source_net_ids": ["n_gnd"]},
        ]
        if ground_the_mcu:
            elements.append({"type": "source_trace", "source_trace_id": "t3",
                             "connected_source_port_ids": ["p_mcu_gnd"],
                             "connected_source_net_ids": ["n_gnd"]})
        return elements

    def test_a_component_wired_to_signals_but_no_ground_is_caught(self):
        # It has a trace, so "does it connect to anything" would pass it. The question is
        # whether it shares a RETURN PATH, and that is a different question.
        self.assertEqual(
            build_service.islands_in(self.circuit(ground_the_mcu=False)), ["Mcu reaches no ground"])

    def test_grounding_it_clears_the_finding(self):
        self.assertEqual(
            build_service.islands_in(self.circuit(ground_the_mcu=True)), [])

    def test_a_ground_under_another_name_still_counts(self):
        # A design with an analogue return calls it AGND, and "the net called GND" stops being
        # true. Naming them beats guessing from the netlist.
        circuit = self.circuit(ground_the_mcu=True)
        for element in circuit:
            if element.get("name") == "GND":
                element["name"] = "AGND"
        self.assertEqual(build_service.islands_in(circuit), [])

    def test_a_passive_between_a_pin_and_a_rail_is_not_an_island(self):
        # P6 placed the first pull-ups a generated board ever carried, and this check reported
        # them as reaching no ground — which is what a pull-up is. A passive is asked whether an
        # end dangles, not whether it touches ground.
        circuit = self.circuit(ground_the_mcu=True) + [
            {"type": "source_component", "source_component_id": "c_r", "name": "SdaPullup", "ftype": "simple_resistor"},
            {"type": "source_port", "source_port_id": "p_r1", "source_component_id": "c_r", "name": "pin1"},
            {"type": "source_port", "source_port_id": "p_r2", "source_component_id": "c_r", "name": "pin2"},
            {"type": "source_trace", "source_trace_id": "t4", "connected_source_port_ids": ["p_r1", "p_mod_sda"], "connected_source_net_ids": []},
            {"type": "source_trace", "source_trace_id": "t5", "connected_source_port_ids": ["p_r2"], "connected_source_net_ids": ["n_v33"]},
        ]
        self.assertEqual(build_service.islands_in(circuit), [])
        dangling = [e for e in circuit if e.get("source_trace_id") != "t5"]
        self.assertEqual(build_service.islands_in(dangling), ["SdaPullup.pin2 (a terminal connected to nothing)"])

    def test_a_component_in_no_trace_at_all_is_not_reported_here(self):
        # Already covered by the generators, which refuse to emit a part they cannot wire.
        # Reporting it twice, in different words, is how a finding gets scrolled past.
        circuit = self.circuit(ground_the_mcu=True) + [
            {"type": "source_component", "source_component_id": "c_lonely", "name": "Lonely"}]
        self.assertNotIn("Lonely", build_service.islands_in(circuit))


class TheSupplyThePartRecordsPromiseTest(unittest.TestCase):
    """
    P29. A module whose record says something feeds it, on a board where nothing does.

    Reproduced on the irrigation controller before this was written: its buck's record says
    "Feeds the FireBeetle's 5 V/VCC input and the sensors", `net.V5V` joined the buck's VOUT to
    the flow meter's VCC, no trace reached the processor, and the build stage said `[ok]`.
    """

    @staticmethod
    def circuit(*, feed_the_mcu):
        elements = [
            {"type": "source_net", "source_net_id": "n_gnd", "name": "GND"},
            {"type": "source_net", "source_net_id": "n_5v", "name": "V5V"},
            {"type": "source_component", "source_component_id": "c_mcu", "name": "Mcu"},
            {"type": "source_port", "source_port_id": "p_mcu_gnd", "source_component_id": "c_mcu", "name": "GND1"},
            {"type": "source_port", "source_port_id": "p_mcu_vcc", "source_component_id": "c_mcu", "name": "VCC"},
            {"type": "source_trace", "source_trace_id": "t1",
             "connected_source_port_ids": ["p_mcu_gnd"], "connected_source_net_ids": ["n_gnd"]},
        ]
        if feed_the_mcu:
            elements.append({"type": "source_trace", "source_trace_id": "t2",
                             "connected_source_port_ids": ["p_mcu_vcc"],
                             "connected_source_net_ids": ["n_5v"]})
        return elements

    def test_a_pin_the_design_feeds_and_the_board_does_not_is_named(self):
        self.assertEqual(
            build_service.islands_in(self.circuit(feed_the_mcu=False), [("Mcu", "VCC", "V5V")]),
            ["Mcu.VCC is fed by net.V5V in this design and is not on it"])

    def test_wiring_it_clears_the_finding(self):
        self.assertEqual(
            build_service.islands_in(self.circuit(feed_the_mcu=True), [("Mcu", "VCC", "V5V")]), [])

    def test_a_rail_the_build_never_created_is_named_too(self):
        # The failure mode that is easy to miss: the trace was asked for, tscircuit dropped it,
        # and the net does not exist at all. `net_named` returns None and that must not read as
        # "no claim to check".
        circuit = [e for e in self.circuit(feed_the_mcu=True) if e.get("name") != "V5V"]
        self.assertEqual(
            build_service.islands_in(circuit, [("Mcu", "VCC", "V5V")]),
            ["Mcu.VCC is fed by net.V5V in this design and is not on it"])

    def test_no_claims_asks_no_supply_question(self):
        # A button has no supply pin, and asking every component whether it reaches a rail is how
        # a check that fires on correct designs gets ignored. Only what a record states is asked.
        self.assertEqual(build_service.islands_in(self.circuit(feed_the_mcu=False)), [])


class WhichOfTheModulesOwnPadsGetWiredTest(unittest.TestCase):
    """P29's other half, in the generator: a pad that RECEIVES is conditional, one that drives is not."""

    BOARD = {"power_pads": {"GND1": {"rail": "ground", "direction": "out"},
                            "3V3": {"rail": "logic", "direction": "out"},
                            "VCC": {"rail": "5v", "direction": "in"}}}

    @staticmethod
    def part(direction, rail):
        return {"id": "psu", "name": "Psu", "power": [{"pin": "VOUT", "rail": rail, "direction": direction}]}

    def test_a_receiving_pad_is_left_open_when_nothing_drives_its_rail(self):
        wired = {pad: on for pad, _, on in power_rails.mcu_power_nets(self.BOARD, [])}
        self.assertEqual(wired, {"GND1": True, "3V3": True, "VCC": False})

    def test_a_supply_on_that_rail_wires_it(self):
        wired = dict((pad, on) for pad, _, on in
                     power_rails.mcu_power_nets(self.BOARD, [self.part("out", "5v")]))
        self.assertTrue(wired["VCC"])

    def test_another_consumer_of_the_rail_does_not_count_as_a_source(self):
        # Two sinks and no source is a rail nobody drives, which is the state this exists to
        # refuse to paper over.
        wired = dict((pad, on) for pad, _, on in
                     power_rails.mcu_power_nets(self.BOARD, [self.part("in", "5v")]))
        self.assertFalse(wired["VCC"])

    def test_the_generated_file_says_why_a_pad_was_left_open(self):
        # W1's shape: a connection that was reasoned about and one that was forgotten must not
        # look the same in the output.
        lines = "\n".join(board_sections.mcu_power_lines(self.BOARD, [], {}, set()))
        self.assertIn("Mcu.VCC receives net.V5V and NOTHING ON THIS BOARD DRIVES", lines)
        self.assertNotIn('from=".Mcu > .VCC"', lines)

    def test_the_claim_the_spine_checks_is_the_trace_the_generator_wrote(self):
        # One home: if these two could disagree the check would be worthless, and three defects
        # in this file's history are exactly that disagreement.
        parts = [self.part("out", "5v")]
        lines = "\n".join(board_sections.mcu_power_lines(self.BOARD, parts, {}, set()))
        self.assertIn('from=".Mcu > .VCC" to="net.V5V"', lines)
        self.assertIn(("Mcu", "VCC", "V5V"), power_rails.supply_inputs(self.BOARD, parts))

    def test_a_grounds_direction_is_never_asked_about(self):
        # A connector declares its GND as `out` and a module declares its GND as `in`; neither is
        # a rail anybody drives, and making ground conditional would unwire every board.
        board = {"power_pads": {"GND1": {"rail": "ground", "direction": "in"}}}
        self.assertEqual([on for _, _, on in power_rails.mcu_power_nets(board, [])], [True])
        self.assertEqual(power_rails.supply_inputs(board, []), [])


class TheBuiltBoardLandsWhereTheChecksLookTest(unittest.TestCase):
    """
    P51. The chain built in a temp directory and deleted it, so after the one documented command a
    stranger's project held only `requirements.json` and `check_all --project .` answered "not
    asked for" — the word **checked** was unreachable from the documented path. `--keep` printed
    the temp path instead, which is not a place anyone looks, and was documented nowhere.
    """

    def workdir(self):
        work = Path(tempfile.mkdtemp())
        (work / "board.tsx").write_text("// the board")
        (work / "FireBeetle2Esp32S3.tsx").write_text("// the footprint")
        (work / "dist" / "board").mkdir(parents=True)
        (work / "dist" / "board" / "circuit.json").write_text("[]")
        return work

    def test_the_board_its_footprint_and_dist_all_arrive(self):
        into = Path(tempfile.mkdtemp()) / "project"
        said = [k["line"] for k in kept_files.kept_into(self.workdir(), into)]
        self.assertTrue((into / "board.tsx").is_file())
        self.assertTrue((into / "FireBeetle2Esp32S3.tsx").is_file())
        # dist is the one that matters: it is what design.CIRCUIT_PATHS names.
        self.assertTrue((into / "dist" / "board" / "circuit.json").is_file())
        self.assertTrue(any("every check reads" in line for line in said))

    def test_a_destination_that_does_not_exist_yet_is_made(self):
        into = Path(tempfile.mkdtemp()) / "not" / "there"
        kept_files.kept_into(self.workdir(), into)
        self.assertTrue((into / "board.tsx").is_file())

    def test_a_board_someone_has_edited_is_left_alone_and_said(self):
        # `board.tsx` is the thing a person edits — the smart bin's is hand-maintained. Silently
        # overwriting it is how a tool loses somebody's afternoon.
        into = Path(tempfile.mkdtemp())
        (into / "board.tsx").write_text("// MINE, hand-edited")
        said = [k["line"] for k in kept_files.kept_into(self.workdir(), into)]
        self.assertEqual((into / "board.tsx").read_text(), "// MINE, hand-edited")
        self.assertTrue(any("left alone" in line and "board.tsx" in line for line in said),
                        "an untouched file must be named, not silently skipped: %s" % said)

    def test_dist_is_replaced_because_it_is_pure_output(self):
        into = Path(tempfile.mkdtemp())
        (into / "dist" / "board").mkdir(parents=True)
        (into / "dist" / "board" / "circuit.json").write_text("stale")
        kept_files.kept_into(self.workdir(), into)
        self.assertEqual((into / "dist" / "board" / "circuit.json").read_text(), "[]")

    def test_report_actually_calls_it_and_still_clears_the_temp_directory(self):
        # The helper was tested and its one caller was not — R2.2's shape, and a mutation putting
        # `report` back to printing a /var/folders path escaped a green suite because of it.
        import argparse
        import contextlib
        import io
        work = self.workdir()
        into = Path(tempfile.mkdtemp()) / "project"
        args = argparse.Namespace(json=False, keep=into)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            run_build_board([Stage("build", check_spine.OK, "fine")], args, work)
        self.assertTrue((into / "dist" / "board" / "circuit.json").is_file(),
                        "report did not put the board where the checks look")
        self.assertFalse(work.exists(), "the temp directory is still cleared away")
        self.assertIn("every check reads", err.getvalue())

    def test_keeping_a_project_s_build_writes_its_breadboard_sheet_beside_it(self):
        # P191 (#143): the parts and how to wire them, where /spark:build leaves the board.
        import argparse
        import contextlib
        import io
        import shutil
        fixture = Path(__file__).resolve().parent / "data" / "breadboard" / "button-light"
        work = self.workdir()
        shutil.copy(fixture / "dist" / "board" / "circuit.json", work / "dist" / "board" / "circuit.json")
        into = Path(tempfile.mkdtemp()) / "project"
        args = argparse.Namespace(json=False, keep=into, requirements=str(fixture / "requirements.json"))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            run_build_board([Stage("build", check_spine.OK, "fine")], args, work)
        self.assertIn("board D3", (into / "breadboard.md").read_text())
        self.assertIn("the parts and how to wire them on a breadboard", err.getvalue())

    def keep_a_build_of(self, fixture_name):
        """`report` keeping one breadboard fixture's built circuit into a new project folder: the folder, and stderr."""
        import argparse
        import contextlib
        import io
        import shutil
        fixture = Path(__file__).resolve().parent / "data" / "breadboard" / fixture_name
        work = self.workdir()
        shutil.copy(fixture / "dist" / "board" / "circuit.json", work / "dist" / "board" / "circuit.json")
        into = Path(tempfile.mkdtemp()) / "project"
        args = argparse.Namespace(json=False, keep=into, requirements=str(fixture / "requirements.json"))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            run_build_board([Stage("build", check_spine.OK, "fine")], args, work)
        return into, err.getvalue()

    def test_keeping_a_xiao_build_writes_its_drawn_breadboard_beside_the_sheet(self):
        # P267 (#300): the sheet's steps on a Wokwi breadboard, and the build says where.
        into, said = self.keep_a_build_of("button-light-xiao")
        drawn = json.loads((into / "breadboard.json").read_text())
        self.assertEqual(drawn["parts"][0]["type"], "wokwi-breadboard-half")
        self.assertIn("wrote %s — an example layout" % (into / "breadboard.json"), said)
        self.assertIn("An example layout is in breadboard.json", (into / "breadboard.md").read_text())

    def test_a_board_drawn_from_its_record_gets_the_picture_and_no_wokwi_diagram_by_design(self):
        # P412: Wokwi has no part with the FireBeetle's pins, so only breadboard.svg is written
        into, said = self.keep_a_build_of("button-light")
        self.assertFalse((into / "breadboard.json").exists())
        self.assertTrue((into / "breadboard.svg").is_file())
        self.assertIn("no drawn breadboard: ", said)
        self.assertNotIn("not written: ", (into / "breadboard.md").read_text())
        self.assertIn("There is no Wokwi diagram: Wokwi has no part for the board. Use the picture.",
                      (into / "breadboard.md").read_text())

    def test_the_kept_entries_say_the_diagram_is_not_written_by_design_and_the_picture_is_from_the_record(self):
        import argparse
        import contextlib
        import io
        import shutil
        fixture = Path(__file__).resolve().parent / "data" / "breadboard" / "button-light"
        work = self.workdir()
        shutil.copy(fixture / "dist" / "board" / "circuit.json", work / "dist" / "board" / "circuit.json")
        into = Path(tempfile.mkdtemp()) / "project"
        into.mkdir()
        (into / "breadboard.json").write_text("{}")  # an old drawing, which describes another build
        args = argparse.Namespace(json=True, keep=into, requirements=str(fixture / "requirements.json"))
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            run_build_board([Stage("build", check_spine.OK, "fine")], args, work)
        kept = json.loads(out.getvalue())["kept"]
        by_file = {Path(entry["file"]).name: entry for entry in kept if Path(entry["file"]).name.startswith("breadboard.")}
        self.assertEqual((by_file["breadboard.svg"]["did"], by_file["breadboard.svg"]["drawn_from"]), ("wrote", "record"))
        gone = by_file["breadboard.json"]
        self.assertEqual((gone["did"], gone["code"], gone["subject"], gone["expected"]), ("not written", "no_wokwi_part", None, True))
        self.assertFalse((into / "breadboard.json").exists())

    def kept_json_of(self, fixture_name):
        """`report` with --json keeping one breadboard fixture's built circuit: the `kept` entries."""
        import argparse
        import contextlib
        import io
        import shutil
        fixture = Path(__file__).resolve().parent / "data" / "breadboard" / fixture_name
        work = self.workdir()
        shutil.copy(fixture / "dist" / "board" / "circuit.json", work / "dist" / "board" / "circuit.json")
        args = argparse.Namespace(json=True, keep=Path(tempfile.mkdtemp()) / "project", requirements=str(fixture / "requirements.json"))
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            run_build_board([Stage("build", check_spine.OK, "fine")], args, work)
        return [entry for entry in json.loads(out.getvalue())["kept"] if Path(entry["file"]).name.startswith("breadboard.")]

    def epaper_project(self, physical=True, under=None):
        """A copy of the e-paper project in a new folder under `under` (None: a temp folder), its record with or without
        its physical block (P945), and a work folder that holds its board: (the project folder, the work folder)."""
        import shutil
        project = Path(under or tempfile.mkdtemp()) / "epaper"
        shutil.copytree(Path(__file__).resolve().parent / "data" / "breadboard" / "epaper", project)
        record_path = project / "parts" / "epaper-2in9-bwr-mh-et-live.json"
        if not physical:
            record = json.loads(record_path.read_text())
            del record["physical"], record["physical_proof"]
            record_path.write_text(json.dumps(record))
        work = self.workdir()
        shutil.copy(project / "dist" / "board" / "circuit.json", work / "dist" / "board" / "circuit.json")
        return project, work

    def kept_epaper_result(self, under=None):
        """The OperationResult of an ok build of the e-paper project with no physical facts, kept into itself: its `next`
        holds the research step (P945), and no look step of its own (P1292)."""
        project, work = self.epaper_project(physical=False, under=under)
        values = {"requirements": str(project / "requirements.json"), "keep": str(project), "sim_dir": None, "firmware": None}
        return run_operation(build_board.BuildBoard(FakeRequirementsBuild([Stage("build", check_spine.OK, "fine")], work)),
                             values, FakeOutsideWorld())

    def test_each_own_next_line_is_its_step_s_command_as_a_pasted_line(self):
        # P1256 (B4): the build's next: lines come from step_command, the one builder, after the split, so the mask keeps
        # their real paths
        from platform_base.core.follow_up import STEP_LINE
        from platform_base.core.privacy import PastedLine
        from platform_base.core.renderers import step_command
        from spark.records.spark_app import TABLE
        result = self.kept_epaper_result()
        said = [line for line in result.lines if line.startswith("  next: ")]
        self.assertEqual([step.op for step in result.next], ["research"])
        self.assertEqual(said, [STEP_LINE % (step_command(step, TABLE), step.why) for step in result.next])
        self.assertEqual([type(line) for line in said], [PastedLine])
        self.assertEqual(list(result.lines[-1:]), said)
        self.assertTrue(result.lines[-2].startswith("  the chain runs end to end"), result.lines[-2])  # no blank line between

    def test_the_research_step_carries_the_store_and_the_line_quotes_a_space(self):
        # P1292: moved from P517's look step, which went; the research step (P945) carries the store the same way
        home = Path(tempfile.mkdtemp(), "home store").resolve()
        with mock.patch.dict(os.environ, {"SPARK_HOME": str(home)}):
            result = self.kept_epaper_result()
        step, last = result.next[0], result.lines[-1]
        self.assertEqual((step.op, step.env), ("research", {"SPARK_HOME": str(home)}))
        self.assertTrue(last.startswith("  next: SPARK_HOME=%s " % shlex.quote(str(home))), last)

    def test_a_kept_build_with_a_research_step_at_a_firmware_now_ends_with_it_then_show_s_now_line(self):
        # P1292's council (the PO assistant's F1): the build's own research step first, then show's NOW line, because
        # show names no step at the firmware: check_spine's follow-up says show's own line there
        import flow
        from platform_base.core.cli import run_cli
        from platform_base.core.outside import build_bare_outside_world
        project, work = self.epaper_project(physical=False)
        argv = [str(project / "requirements.json"), "--keep", str(project)]
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            code = run_cli(check_spine.HELP, build_board.BuildBoard(FakeRequirementsBuild([Stage("build", check_spine.OK, "fine")], work)),
                           argv, outside_builder=build_bare_outside_world)
        lines = out.getvalue().splitlines()
        with contextlib.redirect_stdout(io.StringIO()) as shown:
            flow.main(["show", "--project", str(project)])
        self.assertEqual(code, 0)
        self.assertTrue(lines[-2].startswith("  next: ") and "/research.py --part " in lines[-2], lines[-2])
        self.assertEqual(lines[-1], shown.getvalue().splitlines()[0])
        self.assertTrue(lines[-1].startswith("  NOW (firmware): "), lines[-1])
        # P1341: no check-design record, so the build's last line ends with NOW's text of the design checks
        self.assertTrue(lines[-1].endswith(" The design checks have not run yet. They compare the circuit with the facts of the board, "
                                           "its parts and the project's rules. Ask Claude to run the design checks."), lines[-1])

    def test_the_text_view_shows_the_heading_of_each_begun_stage_and_json_keeps_its_bytes(self):  # P1700
        from platform_base.core.cli import run_cli
        from platform_base.core.outside import build_bare_outside_world
        ran = {}
        for flag in ([], ["--json"]):
            fake = FakeRequirementsBuild([Stage("build", check_spine.OK, "fine")], begun=("requirements", "board"))
            with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
                run_cli(check_spine.HELP, build_board.BuildBoard(fake), flag, outside_builder=build_bare_outside_world)
            ran[bool(flag)] = out.getvalue()
        headings = [line for line in ran[False].splitlines() if line.startswith("[")]
        self.assertEqual([line.split("] ")[1] for line in headings], ["requirements", "board"])  # the numbers are the view's, tested there
        self.assertEqual(json.loads(ran[True])["stages"][0]["name"], "build")  # the envelope alone: stdout parses whole
        self.assertNotIn("[1/", ran[True])

    def test_every_command_the_build_prints_passes_the_copyable_rule(self):
        # P1256: a home folder with a space, so the rule has a space to find; the line quotes the whole path
        from platform_base.core.renderers import step_command
        from spark.records.spark_app import TABLE
        from platform_base.core.shell_line import copyable
        home = Path(tempfile.mkdtemp()).resolve() / "a b"
        home.mkdir()
        result = self.kept_epaper_result(under=home)
        self.assertEqual([step.op for step in result.next], ["research"])
        for step in result.next:
            with self.subTest(op=step.op):
                command = step_command(step, TABLE)
                self.assertIn(command, "\n".join(result.lines))
                self.assertIn(" '%s/epaper'" % home, command)
                self.assertTrue(copyable(command, home), command)

    def keep_the_epaper(self, physical=True):
        """`report` with --json on a copy of the e-paper project, kept into itself, its record with or without its
        physical block (P945): the exit code, the JSON said and the project folder."""
        import argparse
        import contextlib
        import io
        project, work = self.epaper_project(physical)
        args = argparse.Namespace(json=True, keep=project, requirements=str(project / "requirements.json"))
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            code = run_build_board([Stage("build", check_spine.OK, "fine")], args, work)
        return code, json.loads(out.getvalue()), project

    def test_a_module_nothing_draws_exits_0_with_the_sheet_the_pin_map_and_a_research_step_next(self):
        code, said, project = self.keep_the_epaper(physical=False)
        self.assertEqual((code, said["status"]), (0, "ok"))
        self.assertTrue((project / "breadboard.md").is_file())
        self.assertTrue((project / "firmware" / "pins.py").is_file())
        refused = [entry for entry in said["kept"] if entry.get("code") == "no_drawing_fact"]
        self.assertEqual(sorted(Path(entry["file"]).name for entry in refused), ["breadboard.json", "breadboard.svg"])
        for entry in refused:
            self.assertEqual((entry["subject"], entry["record"], entry["fix"], entry["expected"]),
                             ("Epaper2in9BwrMhEtLive", "epaper-2in9-bwr-mh-et-live",
                              "research.py --part epaper-2in9-bwr-mh-et-live --project . asks for the physical facts that draw it", False))
        research = [step for step in said["next"] if step["op"] == "research"]
        self.assertEqual(len(research), 1)
        self.assertEqual(research[0]["argv"], ["--part", "epaper-2in9-bwr-mh-et-live", "--project", str(project.resolve())])
        self.assertEqual(said["next"][0]["op"], "research")

    def test_a_module_drawn_from_its_record_gives_no_research_step(self):
        code, said, project = self.keep_the_epaper()
        self.assertEqual(code, 0)
        self.assertTrue((project / "breadboard.svg").is_file())
        self.assertEqual([step for step in said.get("next", []) if step["op"] == "research"], [])
        self.assertEqual([entry for entry in said["kept"] if "record" in entry or "fix" in entry], [])

    def test_a_part_with_no_drawing_fact_names_its_code_and_a_wrote_entry_of_wokwi_geometry_has_no_drawn_from(self):
        for entry in self.kept_json_of("motor"):
            if entry["did"] == "not written" and entry["file"].endswith((".json", ".svg")):
                with self.subTest(file=entry["file"]):
                    self.assertEqual((entry["code"], entry["subject"], entry["expected"]),
                                     ("no_drawing_fact", "L9110sModule", False))
        wrote = [entry for entry in self.kept_json_of("button-light-xiao") if entry["did"] == "wrote"]
        self.assertTrue(wrote)
        self.assertTrue(all("drawn_from" not in entry for entry in wrote))

    def test_a_drawing_spark_does_not_make_yet_is_expected_in_both_kept_entries(self):
        # P783: a rail, an off-board supply or a resistor with both legs joined is a refusal a retry gives again, so
        # both drawings' entries say `expected`, and the agent tells the person to wire it from the sheet's steps
        from spark.breadboard import drawing, sheet
        for renderer in sheet.DRAWING_RENDERERS:
            with self.subTest(drawing=renderer.FILE_NAME):
                one = drawing.NotWritten(Path(renderer.FILE_NAME), renderer, "not_drawn_yet", "VBAT",
                                         "VBAT is not drawn yet")
                entry = kept_files.not_written_entry(one)
                self.assertEqual((entry["file"], entry["did"], entry["code"], entry["subject"], entry["expected"]),
                                 (renderer.FILE_NAME, "not written", "not_drawn_yet", "VBAT", True))
        self.assertEqual(sorted(renderer.FILE_NAME for renderer in sheet.DRAWING_RENDERERS),
                         ["breadboard.json", "breadboard.svg"])
        for code in ("row_full", "planner_fault"):  # a fault to report stays unexpected
            with self.subTest(code=code):
                one = drawing.NotWritten(Path("breadboard.svg"), sheet.DRAWING_RENDERERS[0], code, "x", "why")
                self.assertFalse(kept_files.not_written_entry(one)["expected"])

    def test_a_drawing_from_an_earlier_build_is_left_alone_and_named_when_a_build_does_not_finish(self):
        # P1093: it describes the earlier dist/ that stays, so it is named as an earlier build's
        import argparse
        import contextlib
        import io
        fixture = Path(__file__).resolve().parent / "data" / "breadboard" / "button-light-xiao"
        into = Path(tempfile.mkdtemp()) / "project"
        into.mkdir(); (into / "breadboard.json").write_text("{}")
        args = argparse.Namespace(json=False, keep=into, requirements=str(fixture / "requirements.json"))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            run_build_board([Stage("build", check_spine.PROBLEMS, "1 error", build_codes.DESIGN_NOT_BUILT)], args, self.workdir())
        self.assertEqual((into / "breadboard.json").read_text(), "{}")
        self.assertIn("left alone: %s (the build did not finish in this run, so it is an earlier build's)" % (into / "breadboard.json"),
                      err.getvalue())

    def test_a_breadboard_json_that_holds_parts_is_left_when_a_build_does_not_finish(self):
        # P273: it may hold the person's moves, and a typo in requirements.json must not wipe them.
        import argparse
        import shutil
        from spark.breadboard import sheet
        fixture = Path(__file__).resolve().parent / "data" / "breadboard" / "button-light-xiao"
        into = Path(tempfile.mkdtemp()) / "project"
        shutil.copytree(fixture, into)
        with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}):
            sheet.write(into / "requirements.json", into / "breadboard.md")
        earlier = (into / "breadboard.json").read_text()
        args = argparse.Namespace(json=False, keep=into, requirements=str(fixture / "requirements.json"))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            run_build_board([Stage("build", check_spine.PROBLEMS, "1 error", build_codes.DESIGN_NOT_BUILT)], args, self.workdir())
        self.assertEqual((into / "breadboard.json").read_text(), earlier)
        self.assertIn("left alone: %s (it may hold your moves" % (into / "breadboard.json"), err.getvalue())
        self.assertTrue((into / "breadboard.svg").is_file())  # P1093: the earlier build's picture stays, named
        self.assertIn("left alone: %s (the build did not finish in this run, so it is an earlier build's)" % (into / "breadboard.svg"),
                      err.getvalue())

    def test_a_build_that_did_not_finish_writes_no_sheet_and_says_why(self):
        # P191's council: a failed build wrote a sheet from the earlier dist/, wiring parts the requirements had dropped.
        import argparse
        import contextlib
        import io
        fixture = Path(__file__).resolve().parent / "data" / "breadboard" / "button-light"
        into = Path(tempfile.mkdtemp()) / "project"
        args = argparse.Namespace(json=False, keep=into, requirements=str(fixture / "requirements.json"))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            run_build_board([Stage("build", check_spine.PROBLEMS, "1 error", build_codes.DESIGN_NOT_BUILT)], args, self.workdir())
        self.assertFalse((into / "breadboard.md").exists())
        self.assertIn("no breadboard sheet: the build did not finish", err.getvalue())

    def test_a_sheet_from_an_earlier_build_is_left_alone_and_named_when_a_build_does_not_finish(self):
        # P191's refuter: it described another board, and sat beside the new requirements. P1093: it is the witness that
        # the board can be wired (P1044), so it stays, named as an earlier build's.
        import argparse
        import contextlib
        import io
        fixture = Path(__file__).resolve().parent / "data" / "breadboard" / "button-light"
        into = Path(tempfile.mkdtemp()) / "project"
        into.mkdir(); (into / "breadboard.md").write_text("# an earlier build's sheet")
        args = argparse.Namespace(json=False, keep=into, requirements=str(fixture / "requirements.json"))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            run_build_board([Stage("build", check_spine.PROBLEMS, "1 error", build_codes.DESIGN_NOT_BUILT)], args, self.workdir())
        self.assertEqual((into / "breadboard.md").read_text(), "# an earlier build's sheet")
        self.assertIn("left alone: %s (the build did not finish in this run, so it is an earlier build's)" % (into / "breadboard.md"),
                      err.getvalue())
        self.assertNotIn("removed", err.getvalue())

    def keep_with_pins(self, into, requirements=None, stages=None):
        """`report` keeping into `into` with --json: what --json printed under `kept`, and what stderr said."""
        import argparse
        import contextlib
        import io
        fixture = Path(__file__).resolve().parent / "data" / "breadboard" / "button-light"
        args = argparse.Namespace(json=True, keep=into, requirements=str(requirements or fixture / "requirements.json"))
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            run_build_board(stages or [Stage("build", check_spine.OK, "fine")], args, self.workdir())
        return json.loads(out.getvalue())["kept"], err.getvalue()

    def emitted_pins(self, requirements):
        """What `assign_pins.py requirements.json --emit-pins FILE` writes: the card's measure of the kept pin map."""
        import assign_pins
        import contextlib
        import io
        target = Path(tempfile.mkdtemp()) / "pins.py"
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(assign_pins.main([str(requirements), "--emit-pins", str(target)]), 0)
        return target.read_text()

    def test_keeping_a_project_s_build_writes_the_pin_map_its_firmware_imports(self):
        # P196 (#155): after /spark:build the firmware had no pins.py until a second command wrote it.
        fixture = Path(__file__).resolve().parent / "data" / "breadboard" / "button-light"
        into = Path(tempfile.mkdtemp()) / "project"
        kept, err = self.keep_with_pins(into)
        self.assertEqual((into / "firmware" / "pins.py").read_text(), self.emitted_pins(fixture / "requirements.json"))
        self.assertIn({"file": str(into / "firmware" / "pins.py"), "did": "wrote",
                       "why": "the pins the firmware imports"}, kept)
        self.assertIn("wrote %s — the pins the firmware imports" % (into / "firmware" / "pins.py"), err)

    def test_the_pin_map_needs_no_finished_build(self):
        # It is made from the requirements alone, so a machine without the board engine still gets it.
        into = Path(tempfile.mkdtemp()) / "project"
        self.keep_with_pins(into, stages=[Stage("build", check_spine.COULD_NOT_RUN, "no tsci", build_codes.TOOL_MISSING)])
        self.assertTrue((into / "firmware" / "pins.py").is_file())

    def test_a_pin_map_spark_wrote_earlier_is_rewritten(self):
        # It says "Regenerate it; do not edit it.", and one left from an earlier design sends the firmware to wrong pins.
        fixture = Path(__file__).resolve().parent / "data" / "breadboard" / "button-light"
        into = Path(tempfile.mkdtemp()) / "project"
        (into / "firmware").mkdir(parents=True)
        stale = self.emitted_pins(fixture / "requirements.json") + "OLD_SIGNAL = 99\n"
        (into / "firmware" / "pins.py").write_text(stale)
        self.keep_with_pins(into)
        self.assertEqual((into / "firmware" / "pins.py").read_text(), self.emitted_pins(fixture / "requirements.json"))

    def test_a_pins_file_spark_did_not_write_is_left_alone_and_said(self):
        # A person's own pins.py is theirs, as an edited board.tsx is.
        into = Path(tempfile.mkdtemp()) / "project"
        (into / "firmware").mkdir(parents=True)
        (into / "firmware" / "pins.py").write_text("LED = 5  # mine\n")
        kept, err = self.keep_with_pins(into)
        self.assertEqual((into / "firmware" / "pins.py").read_text(), "LED = 5  # mine\n")
        self.assertIn({"file": str(into / "firmware" / "pins.py"), "did": "left alone",
                       "why": "spark did not write it; delete it to have it written"}, kept)
        self.assertIn("left alone: %s" % (into / "firmware" / "pins.py"), err)

    def test_a_pin_map_that_cannot_be_replaced_stays_whole_and_the_next_build_writes_it(self):
        fixture = Path(__file__).resolve().parent / "data" / "breadboard" / "button-light"
        into = Path(tempfile.mkdtemp()) / "project"
        (into / "firmware").mkdir(parents=True)
        pins = into / "firmware" / "pins.py"
        stale = self.emitted_pins(fixture / "requirements.json") + "OLD_SIGNAL = 99\n"
        pins.write_text(stale)
        (into / "firmware" / "pins.py.part").mkdir()  # replace_file cannot stage the new map over a folder
        kept, _ = self.keep_with_pins(into)
        self.assertEqual([each["did"] for each in kept if each["file"].endswith("pins.py")], ["not written"])
        self.assertEqual(pins.read_text(), stale)
        (into / "firmware" / "pins.py.part").rmdir()
        kept, _ = self.keep_with_pins(into)
        self.assertEqual([each["did"] for each in kept if each["file"].endswith("pins.py")], ["wrote"])
        self.assertEqual(pins.read_text(), self.emitted_pins(fixture / "requirements.json"))

    def test_a_pin_map_from_an_earlier_design_is_removed_when_the_pins_cannot_be_placed(self):
        fixture = Path(__file__).resolve().parent / "data" / "breadboard" / "button-light"
        broken = Path(tempfile.mkdtemp()) / "requirements.json"
        broken.write_text(json.dumps({"board": "firebeetle2-esp32s3", "parts": ["no-such-part"]}))
        into = Path(tempfile.mkdtemp()) / "project"
        (into / "firmware").mkdir(parents=True)
        (into / "firmware" / "pins.py").write_text(self.emitted_pins(fixture / "requirements.json"))
        kept, err = self.keep_with_pins(into, requirements=broken)
        self.assertFalse((into / "firmware" / "pins.py").exists())
        self.assertEqual([entry["did"] for entry in kept if entry["file"].endswith("pins.py")], ["removed"])
        self.assertIn("no pin map: ", err)
        self.assertIn("no-such-part", err)

    def test_a_pin_map_from_an_earlier_design_stays_when_the_pins_cannot_be_placed_and_no_build_finished(self):
        fixture = Path(__file__).resolve().parent / "data" / "breadboard" / "button-light"
        broken = Path(tempfile.mkdtemp()) / "requirements.json"
        broken.write_text(json.dumps({"board": "firebeetle2-esp32s3", "parts": ["no-such-part"]}))
        into = Path(tempfile.mkdtemp()) / "project"
        (into / "firmware").mkdir(parents=True)
        earlier = self.emitted_pins(fixture / "requirements.json")
        (into / "firmware" / "pins.py").write_text(earlier)
        stages = [Stage("build", check_spine.COULD_NOT_RUN, "no tsci", build_codes.TOOL_MISSING)]
        kept, err = self.keep_with_pins(into, requirements=broken, stages=stages)
        self.assertEqual((into / "firmware" / "pins.py").read_text(), earlier)
        entry = [each for each in kept if each["file"].endswith("pins.py")]
        self.assertEqual([each["did"] for each in entry], ["left alone"])
        self.assertIn("the pin map is from the earlier requirements", entry[0]["why"])

    def test_the_one_command_keeps_the_simulation_project_too(self):
        # JB1: `--keep .` kept the board, dist/ and the sheet, but the Wokwi diagram only with `--sim-dir sim`.
        import contextlib
        import io
        fixture = Path(__file__).resolve().parent / "data" / "breadboard" / "button-light"

        def a_build_that_simulated(requirements, workdir, *rest, **named):
            (workdir / "sim").mkdir()
            (workdir / "sim" / "diagram.json").write_text('{"parts": []}')
            return [Stage("build", check_spine.OK, "fine")]

        into, elsewhere = Path(tempfile.mkdtemp()) / "project", Path(tempfile.mkdtemp()) / "sim"
        with mock.patch.object(requirements_build, "BuildService", FakeBuildService(a_build_that_simulated)), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            check_spine.main([str(fixture / "requirements.json"), "--keep", str(into)])
            self.assertTrue((into / "sim" / "diagram.json").is_file())
            # A --sim-dir of the person's own still decides where it goes.
            other = Path(tempfile.mkdtemp()) / "project"
            check_spine.main([str(fixture / "requirements.json"), "--keep", str(other), "--sim-dir", str(elsewhere)])
        self.assertTrue((elsewhere / "diagram.json").is_file())
        self.assertFalse((other / "sim").exists())

    def a_kept_project(self):
        """(a build's workdir with a sim/ and no note, a project's sim/ with an older note, a diagram and a scenario of the person's)."""
        work, into = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp()) / "sim"
        (work / "sim").mkdir()
        (work / "sim" / "board.json").write_text("{}")
        into.mkdir()
        (into / "diagram.json").write_text('{"parts": ["older"]}')
        (into / "WHAT-THIS-CANNOT-SHOW.md").write_text("- **Old** — from an earlier build\n")
        (into / "scenarios").mkdir()
        (into / "scenarios" / "mine.scenario.yaml").write_text("steps:\n")
        return work, into

    def test_an_older_limits_note_goes_when_the_simulation_stage_finished_and_wrote_none(self):
        # The build runs in a fresh folder and keep_simulation merges into the project's sim/, so only keep_simulation can remove it.
        work, into = self.a_kept_project()
        (work / "sim" / "diagram.json").write_text("{}")
        done = [Stage("build", check_spine.OK, "fine"), Stage("simulation", check_spine.OK, "ran")]
        self.assertEqual(kept_files.keep_simulation(work, into, done)["did"], "wrote")
        self.assertFalse((into / "WHAT-THIS-CANNOT-SHOW.md").exists())
        self.assertTrue((into / "scenarios" / "mine.scenario.yaml").is_file())  # a person's scenarios stay
        self.assertEqual((into / "diagram.json").read_text(), "{}")
        (work / "sim" / "WHAT-THIS-CANNOT-SHOW.md").write_text("- **New** — from this build\n")
        kept_files.keep_simulation(work, into, done)
        self.assertEqual((into / "WHAT-THIS-CANNOT-SHOW.md").read_text(), "- **New** — from this build\n")

    def test_the_older_note_and_diagram_stay_when_the_simulation_stage_did_not_finish(self):
        # The stage writes board.json and wokwi-mapping.json before it can stop; the older diagram stays, so its note must too.
        for status in (check_spine.COULD_NOT_RUN, check_spine.PROBLEMS):
            work, into = self.a_kept_project()
            stopped = [Stage("build", check_spine.OK, "fine"), Stage("simulation", status, "stopped")]
            with self.subTest(status=status):
                kept_files.keep_simulation(work, into, stopped)
                self.assertEqual((into / "WHAT-THIS-CANNOT-SHOW.md").read_text(), "- **Old** — from an earlier build\n")
                self.assertEqual((into / "diagram.json").read_text(), '{"parts": ["older"]}')
        work, into = self.a_kept_project()  # a build that stopped before the simulation stage has no simulation stage at all
        kept_files.keep_simulation(work, into, [Stage("board", check_spine.COULD_NOT_RUN, "no board")])
        self.assertTrue((into / "WHAT-THIS-CANNOT-SHOW.md").is_file())

    def keep_through_main(self, *argv, requirements=None):
        """`main` with a run that simulated, --json: the verdict it printed, and the firmware the run was handed."""
        import contextlib
        import io
        fixture = Path(__file__).resolve().parent / "data" / "breadboard" / "button-light"
        handed = {}

        def a_build_that_simulated(requirements, workdir, *rest, firmware=None, **named):
            handed["firmware"] = firmware
            (workdir / "sim").mkdir()
            (workdir / "sim" / "diagram.json").write_text('{"parts": []}')
            return [Stage("build", check_spine.OK, "fine")]

        with mock.patch.object(requirements_build, "BuildService", FakeBuildService(a_build_that_simulated)), \
                contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            check_spine.main([str(requirements or fixture / "requirements.json"), "--json"] + [str(a) for a in argv])
        return json.loads(out.getvalue()), handed.get("firmware")

    def test_the_kept_simulation_is_listed_with_the_other_kept_files(self):
        into = Path(tempfile.mkdtemp()) / "project"
        said, _ = self.keep_through_main("--keep", into)
        self.assertIn({"file": str(into / "sim"), "did": "wrote",
                       "why": "the simulation project: diagram.json, wokwi.toml and the chips"}, said["kept"])

    def test_a_keep_into_a_file_still_prints_the_verdict_when_the_build_simulated(self):
        # The refuter: the sim/ copy ran outside any guard, so `--keep <a file>` ended in a traceback and no verdict.
        blocked = Path(tempfile.mkdtemp()) / "a-file"; blocked.write_text("not a folder")
        said, _ = self.keep_through_main("--keep", blocked)
        self.assertEqual(said["status"], "ok")
        self.assertIn("not kept", [entry["did"] for entry in said["kept"] if entry["file"] == str(blocked / "sim")])

    def test_a_firmware_folder_that_cannot_hold_the_pin_map_still_prints_the_verdict(self):
        into = Path(tempfile.mkdtemp()) / "project"
        into.mkdir(); (into / "firmware").write_text("a file where the folder goes")
        said, _ = self.keep_through_main("--keep", into)
        self.assertEqual(said["status"], "ok")
        self.assertEqual([entry["did"] for entry in said["kept"] if entry["file"].endswith("pins.py")], ["not written"])

    def test_a_pins_file_that_is_not_text_is_left_alone(self):
        # A person's own pins.py in another encoding raised UnicodeDecodeError, and the verdict never printed.
        into = Path(tempfile.mkdtemp()) / "project"
        (into / "firmware").mkdir(parents=True)
        (into / "firmware" / "pins.py").write_bytes("LED = 5  # žluťoučký\n".encode("cp1250"))
        said, _ = self.keep_through_main("--keep", into)
        self.assertEqual([entry["did"] for entry in said["kept"] if entry["file"].endswith("pins.py")], ["left alone"])

    def test_pins_that_cannot_be_placed_write_no_pin_map(self):
        # The ordinary refusal is assign_pins.ImpossibleError, not a DesignError: a need no pin can meet.
        wanted = Path(tempfile.mkdtemp()) / "requirements.json"
        wanted.write_text(json.dumps({"board": "firebeetle2-esp32s3", "parts": ["led-red-5mm"],
                                      "signals": [{"name": "X", "needs": ["teleport"]}]}))
        into = Path(tempfile.mkdtemp()) / "project"
        kept, err = self.keep_with_pins(into, requirements=wanted)
        self.assertEqual([entry["did"] for entry in kept if entry["file"].endswith("pins.py")], ["not written"])
        self.assertIn("teleport", err)

    def test_a_need_that_is_not_a_word_is_refused_where_the_file_is_read(self):
        # The refuter: `needs: [["wake"]]` passed the reader and crashed the pin map with an unhashable list.
        wanted = Path(tempfile.mkdtemp()) / "requirements.json"
        wanted.write_text(json.dumps({"board": "firebeetle2-esp32s3", "parts": ["led-red-5mm"],
                                      "signals": [{"name": "X", "needs": [["wake"]]}]}))
        with self.assertRaises(loader.DesignError):
            loader.read(wanted)

    def test_a_rebuild_runs_the_flash_image_the_kept_simulation_already_names(self):
        # The refuter: `--keep .` after the simulate steps rewrote wokwi.toml with its firmware line commented out.
        into = Path(tempfile.mkdtemp()) / "project"
        (into / "sim").mkdir(parents=True)
        (into / "sim" / "wokwi.toml").write_text('[wokwi]\nversion = 1\nfirmware = "flash-with-firmware.bin"\n')
        self.assertEqual(self.keep_through_main("--keep", into)[1], "flash-with-firmware.bin")
        self.assertEqual(self.keep_through_main("--keep", into, "--firmware", "other.bin")[1], "other.bin")

    def rebuild_over(self, toml_text, *argv, writes=True):
        """
        (the firmware the run was handed, stderr) of a `--keep` rebuild over a sim/wokwi.toml of this text (None: no file).
        The run writes a new wokwi.toml unless `writes` is False: a build that stopped before its simulation stage.
        """
        import contextlib
        import io
        into = Path(tempfile.mkdtemp()) / "project"
        (into / "sim").mkdir(parents=True)
        if toml_text is not None:
            (into / "sim" / "wokwi.toml").write_text(toml_text)
        fixture = Path(__file__).resolve().parent / "data" / "breadboard" / "button-light"
        handed = {}

        def a_build_that_simulated(requirements, workdir, *rest, firmware=None, **named):
            handed["firmware"] = firmware
            if writes:
                (workdir / "sim").mkdir()
                (workdir / "sim" / "wokwi.toml").write_text("[wokwi]\n")
            return [Stage("build", check_spine.OK, "fine")]

        with mock.patch.object(requirements_build, "BuildService", FakeBuildService(a_build_that_simulated)), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            check_spine.main([str(fixture / "requirements.json"), "--keep", str(into)] + list(argv))
        return handed["firmware"], err.getvalue()

    def test_a_rebuild_over_a_firmware_line_it_cannot_read_says_the_line_goes(self):
        # P429: the rewritten wokwi.toml dropped the line without a word
        handed, said = self.rebuild_over("[wokwi]\nversion = 1\nfirmware = 3\n")
        self.assertIsNone(handed)
        self.assertIn("  sim/wokwi.toml line 3 names the firmware in a form spark cannot read. "
                      "The rebuild wrote it again with no image named, and a scenario run then names the default one.\n", said)
        # and nothing for a line it kept, no line, no file, a --firmware of the person's own, or a build that stopped early
        for text in ('firmware = "x.bin"\n', "[wokwi]\nversion = 1\n", None):
            self.assertNotIn("The rebuild wrote it again", self.rebuild_over(text)[1], text)
        handed, said = self.rebuild_over("firmware = 3\n", "--firmware", "other.bin")
        self.assertEqual((handed, said.count("The rebuild wrote it again")), ("other.bin", 0))
        self.assertNotIn("The rebuild wrote it again", self.rebuild_over("firmware = 3\n", writes=False)[1])

    def test_a_file_spark_cannot_read_has_its_own_sentence_in_the_rebuild_line(self):
        with mock.patch.object(requirements_build.sim_project, "firmware_in", return_value=requirements_build.sim_project.FirmwareLine(
                "not-checked", None, "cannot be read: Permission denied.")):
            handed, said = self.rebuild_over("anything")
        self.assertIn("  sim/wokwi.toml cannot be read: Permission denied. The rebuild wrote it again", said)

    def test_that_line_is_one_the_terminal_prints_as_itself(self):
        # a reason that holds a character a terminal does not print: the line goes through guard_lines like the others
        with mock.patch.object(requirements_build.sim_project, "firmware_in", return_value=requirements_build.sim_project.FirmwareLine(
                "not-checked", None, "a\u202eb")):
            handed, said = self.rebuild_over("anything")
        self.assertIn("  sim/wokwi.toml a?b The rebuild wrote it again", said)

    def test_kept_files_reach_the_envelope_as_they_reach_the_text(self):
        # P124 (#58), CH-16: with --json the lines of --keep went to stderr only, so an agent never read which files it
        # wrote and which it left alone.
        import argparse
        import contextlib
        import io
        into = Path(tempfile.mkdtemp()) / "project"
        into.mkdir(); (into / "board.tsx").write_text("// MINE")
        args = argparse.Namespace(json=True, keep=into)
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            run_build_board([Stage("build", check_spine.OK, "fine")], args, self.workdir())
        kept = json.loads(out.getvalue())["kept"]
        self.assertIn({"file": str(into / "board.tsx"), "did": "left alone", "why": "delete it to have it regenerated"}, kept)
        self.assertIn({"file": str(into / "dist"), "did": "wrote", "why": "this is what every check reads"}, kept)
        self.assertIn("left alone: %s" % (into / "board.tsx"), err.getvalue())

    def test_a_keep_that_cannot_write_still_prints_the_verdict_and_says_so(self):
        import argparse
        import contextlib
        import io
        blocked = Path(tempfile.mkdtemp()) / "a-file"; blocked.write_text("not a folder")
        args = argparse.Namespace(json=True, keep=blocked)
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            run_build_board([Stage("build", check_spine.OK, "fine")], args, self.workdir())
        said = json.loads(out.getvalue())
        self.assertEqual((said["status"], said["kept"][0]["did"]), ("ok", "not kept"))
        self.assertIn("not kept", err.getvalue())

    def test_without_it_the_temp_directory_is_still_removed(self):
        import argparse
        import contextlib
        import io
        work = self.workdir()
        args = argparse.Namespace(json=False, keep=None)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            run_build_board([Stage("build", check_spine.OK, "fine")], args, work)
        self.assertFalse(work.exists())

    def test_the_documented_one_command_leaves_the_board_behind(self):
        # The document is the product: a stranger runs what build.md prints, and without `--keep`
        # their project holds only requirements.json after a perfect build (P51).
        import re
        text = (ROOT / "commands" / "build.md").read_text()
        heading = text.index("## The one command")
        block = re.search(r"```\n(.*?)```", text[heading:], re.S).group(1)
        self.assertIn("check_spine.py", block)
        self.assertIn("--keep", block,
                      "the one command builds in a temp directory and deletes it: %r" % block)

    def test_it_is_a_directory_now_not_a_flag(self):
        # W16: the old `--keep` printed a /var/folders path. One behaviour replaced the other.
        import contextlib
        import io
        out = io.StringIO()
        with contextlib.redirect_stderr(out), self.assertRaises(SystemExit):
            check_spine.main(["--keep"])
        self.assertIn("expected one argument", out.getvalue())


class TheBuildReplacesItsOwnBoardTest(unittest.TestCase):
    """
    P874: a build replaces the `board.tsx` that spark wrote when nobody changed it since (the build record holds the sha256
    of the bytes spark wrote), keeps one previous version in `.spark/previous/board.tsx.txt`, and leaves any other
    `board.tsx` alone. Four words: wrote, replaced, unchanged, left alone.
    """

    FIXTURE = Path(__file__).resolve().parent / "data" / "breadboard" / "button-light-xiao"
    BOARD_A = '<board>\n  <trace from="A.1" to="B.1" />\n</board>\n'
    BOARD_B = '<board>\n  <trace from="A.1" to="B.2" />\n</board>\n'
    BOARD_C = '<board>\n  <trace from="A.1" to="B.3" />\n</board>\n'

    def setUp(self):
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.project = Path(tempfile.mkdtemp()) / "xiao"
        shutil.copytree(self.FIXTURE, self.project)
        self.board = self.project / "board.tsx"
        self.previous = self.project / ".spark" / "previous"

    def build(self, text, requirements=True, stages=None):
        """One build run into the project with a work folder that holds `text` as board.tsx; the entries of board.tsx."""
        work = Path(tempfile.mkdtemp())
        (work / "board.tsx").write_text(text)
        args = argparse.Namespace(json=True, keep=self.project, requirements=str(self.project / "requirements.json") if requirements else None)
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            run_build_board(stages or [Stage("build", check_spine.OK, "fine")], args, work)
        return [entry for entry in json.loads(out.getvalue())["kept"] if Path(entry["file"]).name == "board.tsx"]

    def record(self):
        return json.loads((self.project / ".spark" / "build.json").read_text())

    @staticmethod
    def sha256(text):
        return hashlib.sha256(text.encode()).hexdigest()

    def test_a_second_build_over_the_board_spark_wrote_replaces_it_and_names_no_traces_differ(self):
        self.assertEqual([entry["did"] for entry in self.build(self.BOARD_A)], ["wrote"])
        entries = self.build(self.BOARD_B)
        self.assertEqual([entry["did"] for entry in entries], ["replaced"])
        self.assertEqual(self.board.read_text(), self.BOARD_B)

    def test_the_replaced_board_is_the_one_previous_version_and_a_third_build_keeps_only_the_newest(self):
        self.assertNotEqual(self.BOARD_A, self.BOARD_B)
        self.build(self.BOARD_A)
        entries = self.build(self.BOARD_B)
        self.assertEqual([path.name for path in self.previous.iterdir()], ["board.tsx.txt"])
        self.assertEqual((self.previous / "board.tsx.txt").read_text(), self.BOARD_A)
        self.assertEqual(entries[0]["previous"], str(self.previous / "board.tsx.txt"))
        self.assertEqual(sorted(path.name for path in self.project.glob("*.new")), [])
        self.build(self.BOARD_C)
        self.assertEqual([path.name for path in self.previous.iterdir()], ["board.tsx.txt"])
        self.assertEqual((self.previous / "board.tsx.txt").read_text(), self.BOARD_B)

    def test_a_board_with_one_byte_changed_is_left_alone_and_its_other_traces_are_named(self):
        self.build(self.BOARD_A)
        mine = self.BOARD_C + "\n"
        self.board.write_text(mine)
        for _ in range(2):
            entries = self.build(self.BOARD_B)
            self.assertEqual([entry["did"] for entry in entries], ["left alone", "traces differ"])
            self.assertEqual(self.board.read_text(), mine)
        self.assertFalse(self.previous.exists())

    def test_a_project_built_before_the_record_held_a_sha256_is_left_alone(self):
        self.build(self.BOARD_A)
        record = {key: value for key, value in self.record().items() if key != "written_sha256"}
        for held in (None, ["a list"], 7):
            with self.subTest(held=held):
                self.board.write_text(self.BOARD_A)
                (self.project / ".spark" / "build.json").write_text(json.dumps(dict(record, **({} if held is None else {"written_sha256": held}))))
                self.assertEqual([entry["did"] for entry in self.build(self.BOARD_B)], ["left alone", "traces differ"])
                self.assertEqual(self.board.read_text(), self.BOARD_A)

    def test_the_build_page_and_the_help_say_replaced_unchanged_and_where_the_previous_version_is(self):
        page = (ROOT / "commands" / "build.md").read_text()
        keep_help = next(argument.help for argument in build_board.BuildBoard.arguments if "--keep" in argument.flags)
        for text in (page, keep_help):
            for phrase in ("replaced", "unchanged", ".spark/previous/board.tsx.txt"):
                self.assertIn(phrase, text)

    def test_a_build_that_made_no_board_keeps_the_sha256_so_the_next_build_replaces(self):
        self.build(self.BOARD_A)
        args = argparse.Namespace(json=True, keep=self.project, requirements=str(self.project / "requirements.json"))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            # P935 PR 5: the planted Stage holds the Code of its real ending; without one, Finding.of raised and this run crashed unseen
            code = run_build_board([Stage("requirements", check_spine.COULD_NOT_RUN, "not JSON", design_codes.REQUIREMENTS_UNREADABLE)], args)
        self.assertEqual(code, check_spine.EXIT_COULD_NOT_RUN)
        self.assertEqual(self.record()["written_sha256"], {"board.tsx": self.sha256(self.BOARD_A)})
        self.assertEqual([entry["did"] for entry in self.build(self.BOARD_B)], ["replaced"])

    def test_a_build_that_made_the_same_board_writes_nothing_and_keeps_the_last_different_previous_version(self):
        self.build(self.BOARD_A)
        entries = self.build(self.BOARD_A)
        self.assertEqual(([entry["did"] for entry in entries], entries[0]["sha256"]), (["unchanged"], self.sha256(self.BOARD_A)))
        self.assertFalse(self.previous.exists())
        self.build(self.BOARD_B)
        self.assertEqual([entry["did"] for entry in self.build(self.BOARD_B)], ["unchanged"])
        self.assertEqual((self.previous / "board.tsx.txt").read_text(), self.BOARD_A)

    def test_a_board_that_is_a_link_is_left_alone_and_the_file_outside_is_unchanged(self):
        self.build(self.BOARD_A)
        outside = Path(tempfile.mkdtemp()) / "board.tsx"
        outside.write_text(self.BOARD_A)
        self.board.unlink()
        self.board.symlink_to(outside)
        self.assertEqual([entry["did"] for entry in self.build(self.BOARD_B)], ["left alone", "traces differ"])
        self.assertEqual(outside.read_text(), self.BOARD_A)

    def test_a_previous_version_that_cannot_be_kept_leaves_the_board_and_dist_as_they_were(self):
        self.build(self.BOARD_A)
        (self.project / ".spark" / "previous").write_text("a file where the folder goes")
        entries = self.build(self.BOARD_B)
        self.assertEqual(entries[0]["did"], "left alone")
        self.assertIn("previous version", entries[0]["why"])
        self.assertEqual(self.board.read_text(), self.BOARD_A)
        self.assertFalse((self.project / "board.tsx.new").exists())
        self.assertEqual(self.record()["written_sha256"], {"board.tsx": self.sha256(self.BOARD_A)})

    def test_a_new_board_that_cannot_be_staged_leaves_the_board_and_writes_no_previous_version(self):
        self.build(self.BOARD_A)
        (self.project / "board.tsx.new").mkdir()
        entries = self.build(self.BOARD_B)
        self.assertEqual(entries[0]["did"], "left alone")
        self.assertEqual(self.board.read_text(), self.BOARD_A)
        self.assertFalse(self.previous.exists())
        self.assertTrue((self.project / "board.tsx.new").is_dir())

    def test_a_keep_with_no_requirements_file_writes_no_record_so_it_replaces_nothing(self):
        self.build(self.BOARD_A)
        self.assertEqual([entry["did"] for entry in self.build(self.BOARD_B, requirements=False)], ["left alone", "traces differ"])
        self.assertEqual(self.board.read_text(), self.BOARD_A)

    def test_a_save_between_the_board_write_and_the_record_write_leaves_the_record_with_the_bytes_spark_wrote(self):
        work = Path(tempfile.mkdtemp())
        (work / "board.tsx").write_text(self.BOARD_A)
        kept = kept_files.kept_into(work, self.project)
        self.board.write_text("// a person saved here")
        kept_files.keep_build_record(self.project, self.project / "requirements.json", [Stage("build", check_spine.OK, "fine")], kept)
        self.assertEqual(self.record()["written_sha256"], {"board.tsx": self.sha256(self.BOARD_A)})


    def test_a_stage_name_that_is_a_link_is_never_written_through(self):
        # F1: the staged copy is made exclusively and without following a link
        self.build(self.BOARD_A)
        outside = Path(tempfile.mkdtemp()) / "outside.txt"
        outside.write_text("outside")
        (self.project / "board.tsx.new").symlink_to(outside)
        entries = self.build(self.BOARD_B)
        self.assertEqual(entries[0]["did"], "left alone")
        self.assertIn("board.tsx.new is in the way", entries[0]["why"])
        self.assertEqual((outside.read_text(), self.board.is_symlink(), self.board.read_text()), ("outside", False, self.BOARD_A))
        self.assertTrue((self.project / "board.tsx.new").is_symlink())

    def test_a_leftover_stage_file_of_a_person_keeps_its_bytes_and_is_not_removed(self):
        self.build(self.BOARD_A)
        for mode in (0o444, 0o644):
            with self.subTest(mode=oct(mode)):
                (self.project / "board.tsx.new").write_text("mine")
                (self.project / "board.tsx.new").chmod(mode)
                entries = self.build(self.BOARD_B)
                self.assertEqual(entries[0]["did"], "left alone")
                self.assertIn("board.tsx.new is in the way: delete it if it is not yours", entries[0]["why"])
                self.assertEqual(((self.project / "board.tsx.new").read_text(), self.board.read_text()), ("mine", self.BOARD_A))
                (self.project / "board.tsx.new").unlink()

    def test_a_previous_version_stage_that_is_a_link_is_never_written_through(self):
        # F2
        self.build(self.BOARD_A)
        outside = Path(tempfile.mkdtemp()) / "outside.txt"
        outside.write_text("outside")
        self.previous.mkdir(parents=True)
        (self.previous / "board.tsx.txt.new").symlink_to(outside)
        entries = self.build(self.BOARD_B)
        self.assertEqual(entries[0]["did"], "left alone")
        self.assertEqual((outside.read_text(), self.board.read_text()), ("outside", self.BOARD_A))
        self.assertFalse((self.previous / "board.tsx.txt").exists())

    @unittest.skipUnless(hasattr(os, "chflags"), "needs a file that can be locked against a replace")
    def test_a_board_that_cannot_be_swapped_in_leaves_the_previous_version_as_it_was(self):
        # F3: the previous version is committed only after the board is swapped in
        self.build(self.BOARD_A)
        self.build(self.BOARD_B)
        os.chflags(self.board, stat.UF_IMMUTABLE)
        self.addCleanup(os.chflags, self.board, 0)
        entries = self.build(self.BOARD_C)
        self.assertEqual(entries[0]["did"], "left alone")
        self.assertEqual(((self.previous / "board.tsx.txt").read_text(), self.board.read_text()), (self.BOARD_A, self.BOARD_B))
        self.assertEqual([path.name for path in self.previous.iterdir()], ["board.tsx.txt"])
        self.assertEqual(sorted(path.name for path in self.project.glob("*.new")), [])

    def test_a_build_that_did_not_finish_replaces_no_board(self):
        # F4
        self.build(self.BOARD_A)
        for _ in range(2):
            entries = self.build(self.BOARD_B, stages=[Stage("build", check_spine.COULD_NOT_RUN, "timed out", build_codes.STAGE_TIMED_OUT)])
            self.assertEqual(entries[0]["did"], "left alone")
            self.assertEqual(self.board.read_text(), self.BOARD_A)
        self.assertFalse(self.previous.exists())

    def test_a_footprint_is_not_recorded_and_is_left_alone(self):
        # F5: the record holds board.tsx only
        def build(footprint):
            work = Path(tempfile.mkdtemp())
            (work / "board.tsx").write_text(self.BOARD_A)
            (work / "Chip.tsx").write_text(footprint)
            kept = kept_files.kept_into(work, self.project, build_record.BuildRecordStore(self.project).written_sha256())
            kept_files.keep_build_record(self.project, self.project / "requirements.json", [Stage("build", check_spine.OK, "fine")], kept)
            return {Path(entry["file"]).name: entry["did"] for entry in kept if entry["file"].endswith(".tsx")}
        self.assertEqual(build("// one"), {"board.tsx": "wrote", "Chip.tsx": "wrote"})
        self.assertEqual(list(self.record()["written_sha256"]), ["board.tsx"])
        self.assertEqual(build("// two"), {"board.tsx": "unchanged", "Chip.tsx": "left alone"})

    def test_a_record_that_is_not_json_leaves_the_board_alone(self):
        # F6
        self.build(self.BOARD_A)
        (self.project / ".spark" / "build.json").write_text("not json")
        self.assertEqual([entry["did"] for entry in self.build(self.BOARD_B)], ["left alone", "traces differ"])
        self.assertEqual(self.board.read_text(), self.BOARD_A)

    def test_a_board_that_cannot_be_read_is_left_alone(self):
        # F8
        if os.geteuid() == 0:
            self.skipTest("root reads a file whatever its mode")
        self.build(self.BOARD_A)
        self.board.chmod(0)
        self.addCleanup(self.board.chmod, 0o644)
        entries = self.build(self.BOARD_B)
        self.assertEqual((entries[0]["did"], entries[0]["why"]), ("left alone", "delete it to have it regenerated"))
        self.board.chmod(0o644)
        self.assertEqual(self.board.read_text(), self.BOARD_A)

    def test_a_previous_folder_that_is_a_link_is_never_written_through(self):
        # G1
        self.build(self.BOARD_A)
        outside = Path(tempfile.mkdtemp())
        (self.project / ".spark" / "previous").symlink_to(outside)
        entries = self.build(self.BOARD_B)
        self.assertEqual(entries[0]["did"], "left alone")
        self.assertEqual((list(outside.iterdir()), self.board.read_text()), ([], self.BOARD_A))

    def test_an_unfinished_build_says_why_it_did_not_replace_the_board(self):
        # G3
        self.build(self.BOARD_A)
        entries = self.build(self.BOARD_B, stages=[Stage("build", check_spine.COULD_NOT_RUN, "timed out", build_codes.STAGE_TIMED_OUT)])
        self.assertEqual((entries[0]["did"], entries[0]["why"]), ("left alone", "this build did not finish, so spark did not replace it"))

    def test_a_previous_version_that_cannot_be_put_in_place_is_named_where_it_waits(self):
        # G4: step 4 fails after the swap; the old board is not lost
        self.build(self.BOARD_A)
        self.previous.mkdir(parents=True)
        (self.previous / "board.tsx.txt").mkdir()
        entries = self.build(self.BOARD_B)
        waiting = self.previous / "board.tsx.txt.new"
        self.assertEqual((entries[0]["did"], entries[0]["previous"]), ("replaced", str(waiting)))
        self.assertEqual((waiting.read_text(), self.board.read_text()), (self.BOARD_A, self.BOARD_B))

    def build_with_dist(self, text, stages=None):
        """One build run whose work folder holds its `dist/board/circuit.json` and a `dist/blocked/x.json` too (a link to
        nothing after `block_dist`); every kept entry, as {file name: its first entry}."""
        work = Path(tempfile.mkdtemp())
        (work / "board.tsx").write_text(text)
        (work / "dist" / "blocked").mkdir(parents=True)
        (work / "dist" / "board").mkdir()
        (work / "dist" / "board" / "circuit.json").write_text("[]")
        if getattr(self, "blocked", False):
            (work / "dist" / "blocked" / "x.json").symlink_to("no-such-file")
        else:
            (work / "dist" / "blocked" / "x.json").write_text("{}")
        args = argparse.Namespace(json=True, keep=self.project, requirements=str(self.project / "requirements.json"))
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            run_build_board(stages or [Stage("build", check_spine.OK, "fine")], args, work)
        return {Path(entry["file"]).name: entry for entry in reversed(json.loads(out.getvalue())["kept"])}  # the first entry of a file wins

    def block_dist(self):
        """A link to nothing at the work folder's `dist/blocked/x.json` (P1088): the copy of its `dist/` cannot be finished."""
        self.blocked = True

    def test_a_board_replaced_before_a_dist_copy_that_fails_is_unchanged_then_replaced_by_the_next_builds(self):
        self.build(self.BOARD_A)
        self.block_dist()
        self.build_with_dist(self.BOARD_B)
        self.blocked = False
        self.assertEqual(self.build_with_dist(self.BOARD_B)["board.tsx"]["did"], "unchanged")
        self.assertEqual(self.build_with_dist(self.BOARD_C)["board.tsx"]["did"], "replaced")
        self.assertEqual(self.board.read_text(), self.BOARD_C)

    def test_a_dist_copy_that_fails_is_its_own_not_kept_entry_beside_the_replaced_board(self):
        self.build(self.BOARD_A)
        self.block_dist()
        entries = self.build_with_dist(self.BOARD_B)
        self.assertEqual((entries["board.tsx"]["did"], entries["board.tsx"]["sha256"]), ("replaced", self.sha256(self.BOARD_B)))
        self.assertEqual((entries["dist"]["did"], entries["dist"]["file"]), ("not kept", str(self.project / "dist")))
        self.assertIn("blocked", entries["dist"]["why"])
        self.assertEqual(self.record()["written_sha256"], {"board.tsx": self.sha256(self.BOARD_B)})
        self.assertEqual((self.board.read_text(), (self.previous / "board.tsx.txt").read_text()), (self.BOARD_B, self.BOARD_A))

    def test_a_first_board_written_before_a_dist_copy_that_fails_is_recorded_and_later_replaced(self):
        self.block_dist()
        entries = self.build_with_dist(self.BOARD_A)
        self.assertEqual((entries["board.tsx"]["did"], entries["dist"]["did"]), ("wrote", "not kept"))
        self.assertEqual(self.record()["written_sha256"], {"board.tsx": self.sha256(self.BOARD_A)})
        self.blocked = False
        self.assertEqual(self.build_with_dist(self.BOARD_B)["board.tsx"]["did"], "replaced")

    def test_an_unfinished_build_whose_dist_copy_fails_replaces_nothing_and_keeps_the_sha256(self):
        # pin: the unfinished build never reaches a replace
        self.build(self.BOARD_A)
        self.block_dist()
        entries = self.build_with_dist(self.BOARD_B, stages=[Stage("build", check_spine.COULD_NOT_RUN, "timed out", build_codes.STAGE_TIMED_OUT)])
        self.assertEqual((entries["board.tsx"]["did"], entries["dist"]["did"]), ("left alone", "not kept"))
        self.assertEqual((self.board.read_text(), self.record()["written_sha256"]), (self.BOARD_A, {"board.tsx": self.sha256(self.BOARD_A)}))

    def test_a_board_that_cannot_be_staged_still_says_left_alone_when_the_dist_copy_fails_too(self):
        # pin: the failure of the board's own write is not changed
        self.build(self.BOARD_A)
        (self.project / "board.tsx.new").mkdir()
        self.block_dist()
        entries = self.build_with_dist(self.BOARD_B)
        self.assertEqual((entries["board.tsx"]["did"], entries["dist"]["did"]), ("left alone", "not kept"))
        self.assertEqual((self.board.read_text(), self.record()["written_sha256"]), (self.BOARD_A, {"board.tsx": self.sha256(self.BOARD_A)}))

    def test_a_dist_that_is_a_file_is_one_not_kept_entry_that_names_it_beside_the_replaced_board(self):
        # a plain OSError, not a shutil.Error
        self.build(self.BOARD_A)
        shutil.rmtree(self.project / "dist")
        (self.project / "dist").write_text("a file where the folder goes")
        entries = self.build_with_dist(self.BOARD_B)
        self.assertEqual((entries["board.tsx"]["did"], entries["board.tsx"]["sha256"]), ("replaced", self.sha256(self.BOARD_B)))
        self.assertEqual((entries["dist"]["did"], entries["dist"]["file"]), ("not kept", str(self.project / "dist")))

    def test_a_dist_copy_that_fails_still_leaves_no_page(self):
        # pin: no dist entry says wrote, so there is no page
        self.build(self.BOARD_A)
        self.block_dist()
        entries = self.build_with_dist(self.BOARD_B)
        self.assertIn("the build was not kept in this run", entries["page.html"]["why"])

    def test_a_dangling_link_at_board_tsx_is_left_alone_and_nothing_is_written_outside(self):
        outside = Path(tempfile.mkdtemp()) / "board.tsx"
        self.board.symlink_to(outside)
        self.assertEqual(self.build(self.BOARD_A)[0]["did"], "left alone")
        self.assertEqual((outside.exists(), self.board.is_symlink()), (False, True))


class AKeptBoardWithOtherPinsIsNamedTest(unittest.TestCase):
    """
    P660 (#886): on the P581 bench a kept board.tsx still joined the amplifier to the screen's pins after the pin map
    changed, and the only line was "left alone". The build never reads it, but a person who wires from it or builds
    it by hand does. Its traces are compared with this build's, and each that differs is named; the exit stays.
    """

    BUILT = ('    <trace from=".Mcu > .D6" to=".Amp > .BCLK" />  {/* I2S_BCLK */}\n'
             '    <trace from=".Mcu > .GND1" to="net.GND" thickness="0.5mm" />\n')

    def kept(self, kept_text, built_text=BUILT):
        work, into = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        (work / "board.tsx").write_text(built_text)
        board = into / "board.tsx"
        board.write_bytes(kept_text) if isinstance(kept_text, bytes) else board.write_text(kept_text)
        return board, kept_files.kept_into(work, into)

    def differs(self, kept):
        return [entry for entry in kept if entry["did"] in ("traces differ", "traces not compared")]

    def test_a_moved_pin_is_named_on_each_side_and_the_file_is_left_alone(self):
        old = self.BUILT.replace(".D6", ".D12")
        board, kept = self.kept(old)
        self.assertEqual(board.read_text(), old)
        self.assertIn("left alone", [entry["did"] for entry in kept])
        entry, = self.differs(kept)
        self.assertEqual((entry["did"], entry["only_in_kept"], entry["only_in_build"]),
                         ("traces differ", [".Mcu > .D12 to .Amp > .BCLK"], [".Mcu > .D6 to .Amp > .BCLK"]))
        self.assertIn("\n  only in yours: .Mcu > .D12 to .Amp > .BCLK\n  only in this build: .Mcu > .D6 to .Amp > .BCLK",
                      entry["line"])

    def test_placement_comments_a_swapped_trace_and_the_same_board_are_no_difference(self):
        moved = ('<chip name="Amp" pcbX={3} />\n    {/* mine */}\n'
                 '    <trace from=".Amp > .BCLK" to=".Mcu > .D6" />  // swapped\n'
                 '    <trace\n      from=".Mcu > .GND1"\n      to="net.GND" />\n')
        for kept_text in (self.BUILT, moved):
            with self.subTest(kept_text=kept_text):
                self.assertEqual(self.differs(self.kept(kept_text)[1]), [])

    def test_a_commented_out_trace_is_not_a_trace(self):
        commented = self.BUILT + '    {/* <trace from=".Mcu > .D9" to=".Amp > .SD" /> */}\n    // <trace from="a" to="b" />\n'
        self.assertEqual(self.differs(self.kept(commented)[1]), [])

    def test_a_note_that_holds_two_slashes_keeps_the_trace_after_it(self):
        # a record's note goes into a {/* */} comment, and one says "see //sources" (the DS3231 RTC's)
        noted = '    {/* see //sources */}\n' + self.BUILT
        self.assertEqual(self.differs(self.kept(self.BUILT, noted)[1]), [])
        self.assertEqual(kept_traces._traces(noted), ([(".Mcu > .D6", ".Amp > .BCLK"), (".Mcu > .GND1", "net.GND")], 0))

    def test_a_trace_in_a_form_spark_does_not_read_is_not_compared_and_said(self):
        hand_kept = self.BUILT + "    <trace from={`.Mcu > .${MCU.GND}`} to=\"net.GND\" />\n"
        entry, = self.differs(self.kept(hand_kept)[1])
        self.assertEqual((entry["did"], entry["why"]),
                         ("traces not compared", "1 trace(s) in it are in a form spark does not read"))

    def test_a_file_that_is_not_text_or_not_a_file_is_no_crash(self):
        _, kept = self.kept(b"\xff\xfe" + self.BUILT.encode())
        self.assertEqual(self.differs(kept), [])
        work, into = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        (work / "board.tsx").write_text(self.BUILT); (into / "board.tsx").mkdir()
        self.assertEqual(self.differs(kept_files.kept_into(work, into)), [])

    def test_a_kept_file_that_cannot_be_read_is_not_compared_and_the_rest_is_kept(self):
        # a read error must not reach `_kept`, which would turn the whole run into one "not kept" and copy no dist/
        if os.geteuid() == 0:
            self.skipTest("root reads a file whatever its mode")
        board = Path(tempfile.mkdtemp()) / "board.tsx"; board.write_text(self.BUILT); board.chmod(0)
        work = Path(tempfile.mkdtemp()); (work / "board.tsx").write_text(self.BUILT)
        (work / "dist" / "board").mkdir(parents=True); (work / "dist" / "board" / "circuit.json").write_text("[]")
        try:
            kept = kept_files.kept_into(work, board.parent)
        finally:
            board.chmod(0o644)
        self.assertEqual([entry["did"] for entry in kept], ["left alone", "traces not compared", "wrote"])
        self.assertTrue(kept[1]["why"].startswith("it cannot be read: [Errno 13]"), kept[1]["why"])

    def test_a_footprint_with_no_traces_gets_no_entry(self):
        work, into = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        for folder in (work, into):
            (folder / "FireBeetle2Esp32S3.tsx").write_text("// Generated by spark's emit_footprint.py\nexport const F = 1\n")
        self.assertEqual(self.differs(kept_files.kept_into(work, into)), [])

    def test_the_line_names_ten_a_side_and_the_json_names_all(self):
        built = "".join('<trace from=".Mcu > .D%d" to=".Amp > .P%d" />\n' % (n, n) for n in range(12))
        kept = "".join('<trace from=".Mcu > .A%d" to=".Amp > .P%d" />\n' % (n, n) for n in range(12))
        entry, = self.differs(self.kept(kept, built)[1])
        self.assertEqual((len(entry["only_in_kept"]), len(entry["only_in_build"])), (12, 12))
        self.assertEqual(entry["line"].count("\n  only in yours: .Mcu"), 10)
        self.assertIn("\n  only in yours: 2 more not shown", entry["line"])
        self.assertIn("\n  only in this build: 2 more not shown", entry["line"])
        ten = lambda pin: "".join('<trace from=".Mcu > .%s%d" to=".Amp > .P%d" />\n' % (pin, n, n) for n in range(10))  # noqa: E731
        entry, = self.differs(self.kept(ten("A"), ten("D"))[1])
        self.assertEqual(entry["line"].count("\n  only in yours: "), 10)
        self.assertNotIn("more not shown", entry["line"])

    def test_a_trace_only_the_kept_board_has_is_named_on_its_side_alone(self):
        added = self.BUILT + '    <trace from=".Mcu > .D9" to=".Amp > .SD" />\n'
        entry, = self.differs(self.kept(added)[1])
        self.assertEqual((entry["only_in_kept"], entry["only_in_build"]), ([".Mcu > .D9 to .Amp > .SD"], []))
        self.assertNotIn("only in this build", entry["line"])

    def test_the_envelope_carries_it_without_its_line_and_the_exit_stays(self):
        work, into = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        (work / "board.tsx").write_text(self.BUILT)
        (into / "board.tsx").write_text(self.BUILT.replace(".D6", ".D12"))
        args = argparse.Namespace(json=True, keep=into)
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            code = run_build_board([Stage("build", check_spine.OK, "fine")], args, work)
        said = json.loads(out.getvalue())
        entry, = self.differs(said["kept"])
        self.assertNotIn("line", entry)
        self.assertEqual((code, said["status"]), (check_spine.EXIT_OK, "ok"))
        self.assertIn("traces differ: %s" % (into / "board.tsx"), err.getvalue())


class ACommandThatRunsPastItsLimitIsCouldNotRunTest(unittest.TestCase):
    """P659: the build's limit fits a real build (496 s on the bench), and a late command is named with its own limit."""

    def main_with(self, *, build=None):
        """`main` on the reference design, every child run late; the verdict as JSON, the exit code and the limits asked."""
        import contextlib
        import io
        limits = []
        really = subprocess.run

        def a_child_that_ran_late(cmd, *rest, **named):
            if "emit_board.py" in str(cmd) or "emit_footprint.py" in str(cmd) or "assign_pins.py" in str(cmd):
                return really(cmd, *rest, **named)
            limits.append(named.get("timeout"))
            raise subprocess.TimeoutExpired(cmd, named.get("timeout"), stderr=b"routing net 3\nrouting net 4\n")

        patches = [mock.patch.object(requirements_build.subprocess, "run", a_child_that_ran_late),
                   mock.patch.object(board_engine, "find_toolchain", lambda start: Path("/x/node_modules/.bin/tsci"))]
        if build:
            patches.append(mock.patch.object(requirements_build, "BuildService", FakeBuildService(build)))
        with contextlib.ExitStack() as stack:
            for patch in patches:
                stack.enter_context(patch)
            out = stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
            code = check_spine.main(["--json"])
        return json.loads(out.getvalue()), code, limits

    def test_a_build_that_runs_past_its_limit_names_the_command_and_900_seconds(self):
        said, code, limits = self.main_with()
        build = [stage for stage in said["stages"] if stage["name"] == "build"][0]
        self.assertEqual("could-not-run", build["status"])
        self.assertIn("`tsci build` did not finish in 900s", build["detail"])
        self.assertIn("routing net 4", build["detail"])
        self.assertEqual(2, code)
        self.assertEqual([900], limits)

    def test_the_builds_limit_is_at_least_ten_minutes(self):
        _, _, limits = self.main_with()
        self.assertGreaterEqual(limits[0], 600)

    def test_the_probe_that_runs_past_its_limit_names_120_seconds(self):
        def a_build_that_probed(requirements, workdir, **named):
            board_engine.TscircuitEngine(Path("/x/tsci")).probe(workdir)
        said, code, limits = self.main_with(build=a_build_that_probed)
        detail = said["stages"][0]["detail"]
        self.assertIn("`tsci build` did not finish in 120s", detail)
        self.assertEqual(2, code)
        self.assertEqual([120], limits)

    def test_the_converter_that_runs_past_its_limit_names_120_seconds(self):
        # P664: convert returns the timed-out simulation stage, so the stages before it stand
        def a_build_that_converted(requirements, workdir, **named):
            (workdir / "sim").mkdir()
            with mock.patch.object(board_engine, "converter_command", lambda project, own: ["/x/convert-wokwi", "--circuit"]):
                _, stopped, _ = board_engine.convert(None, None, ["--circuit", "c.json"], workdir / "sim")
            self.assertEqual((stopped.name, stopped.code), ("simulation", "stage_timed_out"))
            return [stopped]
        said, code, limits = self.main_with(build=a_build_that_converted)
        self.assertIn("`convert-wokwi --circuit` did not finish in 120s", said["stages"][0]["detail"])
        self.assertEqual(2, code)
        self.assertEqual([120], limits)


    def test_the_sentence_reads_text_a_string_command_a_runtime_and_no_words(self):
        late = subprocess.TimeoutExpired
        self.assertEqual("`tsci build` did not finish in 900s; its last words: routing net 4",
                         requirements_build.timed_out_sentence(late("/opt/spark/x/tsci build board.tsx", 900, stderr="routing net 4\n")))
        self.assertEqual("`bun run cli.ts` did not finish in 120s",
                         requirements_build.timed_out_sentence(late(["/opt/bun", "run", "/opt/spark/tools/cli.ts"], 120)))
        self.assertEqual("`convert-wokwi --circuit` did not finish in 120s; its last words: wrote 3 parts",
                         requirements_build.timed_out_sentence(late(["convert-wokwi", "--circuit"], 120, output=b"wrote 3 parts\n", stderr=b"")))

    def test_the_last_words_keep_their_end_and_no_more_than_800_characters(self):
        said = requirements_build.timed_out_sentence(subprocess.TimeoutExpired(["tsci", "build"], 900, stderr="x" * 5000 + "END"))
        self.assertTrue(said.endswith("END"))
        self.assertLessEqual(len(said), 900)



class FindingTheToolchainTest(unittest.TestCase):
    def test_a_projects_own_tsci_is_preferred_over_the_global_one(self):
        # A project pins a version for a reason; silently building with a different one produces
        # a netlist that does not match what the project's own commands produce.
        import tempfile
        root = Path(tempfile.mkdtemp())
        binary = root / "node_modules" / ".bin" / "tsci"
        binary.parent.mkdir(parents=True)
        binary.write_text("#!/bin/sh\n")
        deep = root / "a" / "b"
        deep.mkdir(parents=True)
        self.assertEqual(board_engine.find_toolchain(deep), binary)

    def test_no_toolchain_anywhere_is_none_not_a_guess(self):
        # PATH has to be emptied: this machine has a global tsci, so without it the test passes
        # or fails on what happens to be installed rather than on the function.
        import tempfile
        with environ_without(PATH=""):
            self.assertIsNone(board_engine.find_toolchain(Path(tempfile.mkdtemp())))


class ReachingSimulationTest(unittest.TestCase):
    """
    The last step of the product goal, and the one the chain used to stop short of.

    A board that builds is not the goal — `idea -> parts -> schema -> simulation` is, in Petr's
    words. A spine that ended at `build` and called itself complete was measuring four fifths of
    the thing and reporting five.
    """

    def test_a_diagram_with_connections_is_counted(self):
        self.assertEqual(build_service.wires_in({"connections": [["a", "b"], ["c", "d"]]}), 2)

    def test_a_diagram_with_no_connections_counts_zero(self):
        # The same failure shape as a board with no copper: every part placed, nothing joined.
        # It is what an unmapped component looks like once the converter has given up on it.
        self.assertEqual(build_service.wires_in({"parts": [{"id": "mcu"}], "connections": []}), 0)

    def test_the_serial_monitor_s_wires_are_not_counted_so_an_unwired_board_still_counts_zero(self):
        # P190: the two serial wires are in every S3 diagram; counted, the 0-connections guard could never fire.
        serial = [["mcu:TX", "$serialMonitor:RX", "", []], ["mcu:RX", "$serialMonitor:TX", "", []]]
        self.assertEqual(build_service.wires_in({"connections": serial}), 0)
        self.assertEqual(build_service.wires_in({"connections": serial + [["mcu:38", "btn:1.l", "", []]]}), 1)

    def test_a_diagram_with_no_serial_monitor_is_said_in_the_stage_line(self):
        # P190: a board part with no pins named TX and RX gets no serial wires, so a scenario hears nothing.
        self.assertFalse(build_service.serial_wired({"connections": [["mcu:38", "btn:1.l", "", []]]}))
        self.assertTrue(build_service.serial_wired({"connections": [["mcu:TX", "$serialMonitor:RX", "", []]]}))
        said = build_service.simulation_detail(3, {}, 0, [], serial=False)
        self.assertIn("no serial monitor is wired", said)
        self.assertNotIn("serial", build_service.simulation_detail(3, {}, 0, [], serial=True))

    def test_serial_heard_is_wired_or_the_boards_record_says_true(self):
        # P468: a record's `serial_without_wires` counts only as the value true, never "yes", 1 or a missing record
        bare = {"connections": []}
        wired = {"connections": [["mcu:TX", "$serialMonitor:RX", "", []]]}
        self.assertTrue(build_service.serial_heard(bare, {"serial_without_wires": True}))
        self.assertFalse(build_service.serial_heard(bare, {}))
        self.assertFalse(build_service.serial_heard(bare, None))
        self.assertFalse(build_service.serial_heard(bare, {"serial_without_wires": "yes"}))
        self.assertTrue(build_service.serial_heard(wired, {}))

    def test_the_shipped_xiao_and_firebeetle_records_say_their_serial_needs_no_wires(self):
        self.assertIs(board_records.load(ROOT, "xiao-esp32-c6")["serial_without_wires"], True)
        self.assertIs(board_records.load(ROOT, "firebeetle2-esp32s3")["serial_without_wires"], True)

    def test_a_diagram_missing_the_key_entirely_counts_zero_rather_than_raising(self):
        self.assertEqual(build_service.wires_in({}), 0)

    def test_the_converter_is_found_from_a_directory_below_it(self):
        import tempfile
        root = Path(tempfile.mkdtemp())
        converter = root / "tools" / "circuit-to-wokwi" / "cli.ts"
        converter.parent.mkdir(parents=True)
        converter.write_text("// stand-in\n")
        deep = root / "a" / "b"
        deep.mkdir(parents=True)
        # Both sides resolved: on macOS /var is a symlink to /private/var, so the finder's own
        # `.resolve()` — which is right, it normalises what it returns — would otherwise make
        # this fail on a path difference that is not one.
        self.assertEqual(board_engine.find_converter(deep), converter.resolve())

    def test_a_directory_with_nothing_beside_it_gets_the_plugins_own(self):
        # THE CONTRACT CHANGED WITH P32a, and again with P82: a project with no converter of its own
        # gets the plugin's — now the bundle the tools list names, run on Node, never the plugin's
        # TypeScript source (which needs node_modules an installed plugin lacks).
        import tempfile
        from spark.records import tool_finder
        self.assertIsNone(board_engine.find_converter(Path(tempfile.mkdtemp())))
        with mock.patch.object(tool_finder, "PERSONAL", Path(tempfile.mkdtemp()) / "absent.json"):
            command = board_engine.converter_command(None, None)
        self.assertTrue(command[-1].endswith("dist/converter.mjs"), command)

    def test_the_plugins_converter_is_really_there(self):
        # The fallback is only worth having if it resolves. If this file ever moves, the stage
        # goes quietly back to could-not-run for every project that has no converter of its own.
        bundle = ROOT / "tools" / "circuit-to-wokwi" / "dist" / "converter.mjs"
        self.assertTrue(bundle.is_file(), "%s is gone, so no project without its own converter can simulate" % bundle)

    def test_a_project_with_its_own_converter_still_wins(self):
        # A project may carry a modified one; the plugin's is the fallback, not an override.
        import tempfile
        root = Path(tempfile.mkdtemp())
        mine = root / "tools" / "circuit-to-wokwi"
        mine.mkdir(parents=True)
        (mine / "cli.ts").write_text("// mine\n")
        self.assertEqual(board_engine.find_converter(root), (mine / "cli.ts").resolve())

    def test_no_converter_at_all_is_could_not_run_not_a_guess(self):
        from unittest import mock
        import tempfile
        from spark.records import tool_finder
        with mock.patch.object(tool_finder, "PLUGIN", Path("/nowhere")):
            stage = board_engine.converter_stage_problem(Path(tempfile.mkdtemp()))
        self.assertEqual(stage.status, check_spine.COULD_NOT_RUN)
        self.assertIn("circuit-to-wokwi", stage.detail)

    def test_the_stage_appears_in_the_rendering(self):
        # If the banner still stops at `build`, a reader is told the chain is shorter than it is.
        rendered = build_board.render([stage("build", check_spine.OK)], check_spine.EXIT_OK)
        self.assertIn("simulation", rendered)


class TheReferenceDesignTest(unittest.TestCase):
    def test_it_names_only_parts_the_library_actually_has(self):
        # If it drifts, the gate fails for a reason that has nothing to do with the chain, and
        # somebody switches it off.
        from spark.records import record_kind
        available = set(record_kind.available())
        for part_id in requirements_build.REFERENCE["parts"]:
            with self.subTest(part=part_id):
                self.assertIn(part_id, available)

    def test_it_includes_something_that_sources_a_rail(self):
        # Without it the design has a net with one member, the autorouter skips routing, and the
        # gate's own reference design demonstrates the defect the gate exists to catch.
        from spark.sourcing import part_records
        sources = [part_id for part_id in requirements_build.REFERENCE["parts"]
                   if any(supply.get("direction") == "out"
                          for supply in part_records.load(part_id).get("power") or [])]
        self.assertTrue(sources, "no part in the reference design supplies a rail")



class TheInputIsReadBeforeAnythingRunsTest(unittest.TestCase):
    """
    Two of the audit's claims (A8, A10) in one place: the requirements file was read outside any
    `try`, so malformed JSON was a traceback and exit 1 — "the chain is broken" — and the project
    was resolved from the current directory, so from anywhere else the spine could not find a
    part sitting beside the file.
    """

    @staticmethod
    def _main(argv, cwd):
        out = io.StringIO()
        was = os.getcwd()
        os.chdir(cwd)
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                code = check_spine.main(argv)
        finally:
            os.chdir(was)
        return code, out.getvalue()

    def test_malformed_requirements_are_could_not_run_not_a_traceback(self):
        path = Path(tempfile.mkdtemp()) / "bad.json"
        path.write_text("{not json")
        code, out = self._main([str(path)], tempfile.mkdtemp())
        self.assertEqual(code, check_spine.EXIT_COULD_NOT_RUN)
        self.assertIn("NOT exercised", out)
        self.assertIn("not JSON", out)

    def test_two_part_names_that_differ_only_in_capitals_stop_at_the_requirements_stage(self):
        # P163 (#100): the chain built this — two GPIOs on one pad, 0 errors — and the converter's duplicate-id was the only
        # thing that said anything. A requirements file is refused where it is read, naming both spellings; nothing runs.
        path = Path(tempfile.mkdtemp()) / "bin.json"
        path.write_text(json.dumps({"board": "firebeetle2-esp32s3",
                                    "parts": [{"part": "tactile-button", "name": "OpenLid"},
                                              {"part": "tactile-button", "name": "Openlid"}]}))
        code, out = self._main([str(path)], tempfile.mkdtemp())
        self.assertEqual(code, check_spine.EXIT_COULD_NOT_RUN)
        self.assertIn("[????] requirements", out)
        self.assertIn("parts[0] is called OpenLid and parts[1] Openlid", out)
        self.assertIn("capitals do not make two names", out)
        self.assertIn("NOT exercised", out)
        for stage_run in ("] board", "] schematic", "] build"):
            self.assertNotIn(stage_run, out, "nothing ran, nothing was emitted")

    # --- MVP --- (P438)
    def test_a_requirements_file_of_the_wrong_kind_stops_at_the_requirements_stage(self):
        for listed, signals, field in (
                (["tactile-button"], 5, "signals is a number"),
                (["tactile-button"], [{"name": "X", "pin": ["D0"]}], "signals[0].pin is a list"),
                (5, None, "parts is a number"), ("led-red-5mm", None, "parts is text")):
            with self.subTest(field=field):
                path = Path(tempfile.mkdtemp()) / "bin.json"
                path.write_text(json.dumps({"board": "firebeetle2-esp32s3", "parts": listed, "signals": signals}))
                code, out = self._main([str(path)], tempfile.mkdtemp())
                self.assertEqual(code, check_spine.EXIT_COULD_NOT_RUN)
                self.assertIn("[????] requirements", out)
                self.assertIn("bin.json: " + field, out)
                for stage_run in ("] board", "] schematic", "] build"):
                    self.assertNotIn(stage_run, out, "nothing ran")

    def test_a_hand_written_signal_under_an_instances_signal_name_stops_at_the_requirements_stage(self):
        # P163's other route: with `signals` holding OPENLID_BUTTON beside an instance called OpenLid, the generator traced
        # D3 and A5 to one pad, `tsci build` passed and the spine said "the chain runs end to end", exit 0. Refused where
        # the signals are derived — the schematic stage, the first with the part records that say OpenLid asks for
        # BUTTON; the requirements stage reads the file alone — so nothing is emitted and no later stage runs.
        path = Path(tempfile.mkdtemp()) / "bin.json"
        path.write_text(json.dumps({"board": "firebeetle2-esp32s3",
                                    "parts": [{"part": "tactile-button", "name": "OpenLid"}],
                                    "signals": [{"name": "OPENLID_BUTTON", "needs": []}]}))
        code, out = self._main([str(path)], tempfile.mkdtemp())
        self.assertEqual(code, check_spine.EXIT_COULD_NOT_RUN)
        self.assertIn("[????] schematic", out)
        self.assertIn("cannot emit a board: OpenLid's BUTTON and signals[0] are both OPENLID_BUTTON", out)
        self.assertIn("NOT exercised", out)
        for stage_run in ("] footprint", "] build", "] simulation"):
            self.assertNotIn(stage_run, out, "nothing was emitted, nothing built")

    # P280 (#318): a refused file kept nothing and cleaned nothing, so an earlier build's sheet and page stayed beside a
    # requirements file that no longer builds, describing another board. P1093: the sheet and its drawings stay, each
    # named as an earlier build's (the sheet is P1044's witness); the page is removed. P1109: so does spark's pin map,
    # which the firmware imports, named as from the earlier requirements.
    EARLIER_BUILD = ("breadboard.md", "breadboard.json", "breadboard.svg", "page.html")
    EARLIER_SHEET = ("breadboard.md", "breadboard.json", "breadboard.svg")

    @staticmethod
    def _main_with_stderr(argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = check_spine.main(argv)
        return code, out.getvalue(), err.getvalue()

    def _an_earlier_build(self, requirements_text="{not json"):
        project = Path(tempfile.mkdtemp())
        for name in self.EARLIER_BUILD:
            (project / name).write_text("from an earlier build")
        (project / "firmware").mkdir()
        (project / "firmware" / "pins.py").write_text(kept_files.pin_map_writer.PIN_MODULE_HEADER + "\n")
        if requirements_text is not None:
            (project / "requirements.json").write_text(requirements_text)
        return project

    def test_a_refused_file_leaves_the_earlier_sheet_drawings_and_pin_map_and_removes_the_page(self):
        project = self._an_earlier_build()
        pins = (project / "firmware" / "pins.py").read_bytes()
        code, _, err = self._main_with_stderr([str(project / "requirements.json"), "--keep", str(project)])
        self.assertEqual(code, check_spine.EXIT_COULD_NOT_RUN)
        for name in self.EARLIER_SHEET:
            self.assertEqual((project / name).read_text(), "from an earlier build", name)
        self.assertFalse((project / "page.html").exists())
        self.assertEqual((project / "firmware" / "pins.py").read_bytes(), pins)
        self.assertIn("not JSON", err)
        sheet_line = next(line for line in err.splitlines() if line.strip().startswith("left alone: %s (" % (project / "breadboard.md")))
        self.assertIn("not JSON", sheet_line)
        self.assertTrue(sheet_line.endswith(", so it is an earlier build's)"), sheet_line)

    def test_with_json_each_earlier_file_is_a_kept_entry_with_the_reason(self):
        project = self._an_earlier_build()
        _, out, _ = self._main_with_stderr([str(project / "requirements.json"), "--keep", str(project), "--json"])
        said = json.loads(out)
        detail = said["stages"][0]["detail"]
        by_file = {Path(entry["file"]).name: entry for entry in said["kept"]}
        self.assertEqual(sorted(by_file), sorted(self.EARLIER_BUILD + ("pins.py",)))
        for name in self.EARLIER_SHEET:
            self.assertEqual(by_file[name]["did"], "left alone")
            self.assertEqual(by_file[name]["why"], detail + ", so it is an earlier build's")
        self.assertEqual(by_file["page.html"]["did"], "removed")
        self.assertEqual(by_file["page.html"]["why"], detail + ", and it described an earlier build")
        self.assertEqual(by_file["pins.py"]["did"], "left alone")
        self.assertIn("is not JSON", by_file["pins.py"]["why"])
        self.assertTrue(by_file["pins.py"]["why"].endswith(PIN_MAP_EARLIER), by_file["pins.py"]["why"])

    def test_a_refused_file_keeps_spark_s_pin_map_and_says_it_is_from_the_earlier_requirements(self):
        # P1109 (#1633): main.py imports pins from firmware/, so the earlier pin map stays in place, named (D6)
        project = self._an_earlier_build()
        pins = (project / "firmware" / "pins.py").read_bytes()
        code, _, err = self._main_with_stderr([str(project / "requirements.json"), "--keep", str(project)])
        self.assertEqual(code, check_spine.EXIT_COULD_NOT_RUN)
        self.assertEqual((project / "firmware" / "pins.py").read_bytes(), pins)
        line = next(line.strip() for line in err.splitlines() if "%s (" % (project / "firmware" / "pins.py") in line)
        self.assertTrue(line.startswith("left alone: %s (" % (project / "firmware" / "pins.py")), line)
        self.assertIn("not JSON", line)
        self.assertTrue(line.endswith(PIN_MAP_EARLIER + ")"), line)

    def test_a_refused_board_only_file_leaves_the_earlier_dist_sheet_and_pin_map_and_removes_the_page(self):
        # P1109's council, decision 4: a board-only file can be refused, and then nothing is removed but the page
        project = self._an_earlier_build(json.dumps({"board": "firebeetle2-esp32s3", "board_only": True, "signals": "nope"}))
        (project / "dist" / "board").mkdir(parents=True)
        (project / "dist" / "board" / "circuit.json").write_text("[]")
        code, _, err = self._main_with_stderr([str(project / "requirements.json"), "--keep", str(project)])
        self.assertEqual(code, check_spine.EXIT_COULD_NOT_RUN)
        self.assertIn("signals is", err)
        for name in self.EARLIER_SHEET + ("firmware/pins.py", "dist/board/circuit.json"):
            self.assertTrue((project / name).exists(), name)
        self.assertFalse((project / "page.html").exists())

    def test_a_file_that_reads_but_is_refused_gives_its_own_reason(self):
        project = self._an_earlier_build(json.dumps({"board": "firebeetle2-esp32s3",
                                                     "parts": [{"part": "tactile-button", "name": "OpenLid"},
                                                               {"part": "tactile-button", "name": "Openlid"}]}))
        _, _, err = self._main_with_stderr([str(project / "requirements.json"), "--keep", str(project)])
        self.assertFalse((project / "page.html").exists())
        self.assertTrue((project / "firmware" / "pins.py").exists())
        page_line = next(line for line in err.splitlines() if "no page: " in line)
        self.assertIn("parts[0] is called OpenLid and parts[1] Openlid", page_line)

    def test_a_missing_file_removes_nothing(self):
        # A typo in the file's name must not delete a good build of the file that is there.
        project = self._an_earlier_build(requirements_text=None)
        code, _, _ = self._main_with_stderr([str(project / "requirements.jsn"), "--keep", str(project)])
        self.assertEqual(code, check_spine.EXIT_COULD_NOT_RUN)
        for name in self.EARLIER_BUILD + ("firmware/pins.py",):
            self.assertTrue((project / name).exists(), name)

    def test_a_refused_file_touches_nothing_else(self):
        project = self._an_earlier_build()
        (project / "firmware" / "pins.py").write_text("PIN = 4  # mine\n")
        for name in ("board.tsx", "notes.txt", "dist/board/circuit.json"):
            (project / name).parent.mkdir(parents=True, exist_ok=True)
            (project / name).write_text("kept")
        self._main_with_stderr([str(project / "requirements.json"), "--keep", str(project)])
        for name in ("firmware/pins.py", "board.tsx", "notes.txt", "dist/board/circuit.json"):
            self.assertTrue((project / name).exists(), name)

    def test_a_keep_folder_that_is_not_there_is_not_made(self):
        project = self._an_earlier_build()
        self._main_with_stderr([str(project / "requirements.json"), "--keep", str(project / "elsewhere")])
        self.assertFalse((project / "elsewhere").exists())

    def test_without_keep_nothing_is_removed(self):
        project = self._an_earlier_build()
        self._main_with_stderr([str(project / "requirements.json")])
        for name in self.EARLIER_BUILD:
            self.assertTrue((project / name).exists(), name)

    def test_the_project_is_the_files_not_the_current_directory(self):
        # A project with a part of its own, run from elsewhere. The schematic stage has to find
        # the part; the build stage is could-not-run because no toolchain is offered, which is
        # what keeps this test off tsci and under a second.
        root = Path(tempfile.mkdtemp())
        (root / ".spark").mkdir()
        (root / "parts").mkdir()
        (root / "parts" / "probe.json").write_text(json.dumps(
            {"schema": 1, "id": "probe", "name": "probe", "kind": "connector", "needs": [],
             "power": [{"pin": "VCC", "rail": "logic", "direction": "in"},
                       {"pin": "GND", "rail": "ground", "direction": "in"}],
             "pin_order": ["VCC", "GND"], "pin_order_proof": {"verified": False, "source": "a test fixture"}, "footprint": "jst_ph_2",
             "body_mm": {"width": 5, "height": 5, "verified": True, "source": "t"}}))
        path = root / "car.requirements.json"
        path.write_text(json.dumps({"board": "firebeetle2-esp32s3", "parts": ["probe"]}))
        with mock.patch.object(board_engine, "find_toolchain", return_value=None):
            code, out = self._main([str(path)], tempfile.mkdtemp())
        self.assertNotIn("no part called", out)
        self.assertIn("[ok  ] schematic", out)
        self.assertIn("[????] build", out)
        self.assertEqual(code, check_spine.EXIT_COULD_NOT_RUN)


# --- MVP --- (P512, #708) a broken trace is named in the verdict, in the text and in --json
class ABrokenTraceIsNamedTest(unittest.TestCase):
    """
    P512: the verdict said "2 error(s): source_trace_not_connected_error" and not which trace. It names the selectors
    of the first 2 errors from their `selectors_not_found` field, and an error's message only when it has none. The
    build is a real one (button-light's kept circuit) with 3 errors added, by a fake tsci the project's node_modules holds.
    """
    FIXTURE = ROOT / "tests" / "data" / "breadboard" / "button-light"
    ERRORS = [{"type": "source_trace_not_connected_error", "message": "Could not find port",
               "selectors_not_found": [".Mcu > .MOSI", ".Mcu > .MISO"]},
              {"type": "pcb_trace_error", "message": "a trace crosses another"},
              {"type": "source_trace_not_connected_error", "selectors_not_found": [".Mcu > .SCK"]}]

    def said(self, errors):
        """The build stage's detail in --json, and the text run's output, for button-light's circuit plus `errors`."""
        root = Path(tempfile.mkdtemp())
        circuit = json.loads((self.FIXTURE / "dist" / "board" / "circuit.json").read_text()) + errors
        fake_tsci(root, "true", circuit, binary=root / "node_modules" / ".bin" / "tsci")
        shutil.copy(self.FIXTURE / "requirements.json", root / "requirements.json")
        said = {}
        for flags in ([], ["--json"]):
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                check_spine.main([str(root / "requirements.json")] + flags)
            said[bool(flags)] = out.getvalue()
        return next(stage for stage in json.loads(said[True])["stages"] if stage["name"] == "build")["detail"], said[False]

    def test_the_text_and_the_json_name_the_first_two(self):
        for words in self.said(self.ERRORS):
            self.assertIn("3 error(s): pcb_trace_error, source_trace_not_connected_error; first: .Mcu > .MOSI, .Mcu > .MISO; "
                          "a trace crosses another", words)
            self.assertNotIn(".SCK", words)

    def test_an_odd_field_is_said_as_text_and_a_long_one_is_capped(self):
        detail, _ = self.said([{"type": "source_trace_not_connected_error", "selectors_not_found": ".Mcu > .MOSI"}])
        self.assertIn("first: .Mcu > .MOSI", detail)
        detail, _ = self.said([{"type": "source_trace_not_connected_error", "selectors_not_found": [1, ".Mcu > .SCK"]}])
        self.assertIn("first: 1, .Mcu > .SCK", detail)
        detail, _ = self.said([{"type": "source_trace_not_connected_error", "message": "x" * 2000}])
        self.assertLess(len(detail), 400)


class ASignalNamedLikeTheBoardsOwnPartStopsTheBuildTest(unittest.TestCase):
    """
    P2129 (#3019): a part named "onboard" gives the signal ONBOARD_BUTTON, a name pins.py gives the board's own button.
    The build placed it, built, said ok and wrote no pins.py. It stops at the schematic stage with signal_name_unusable,
    exit 1, and the flow says no built board. The build is button-light's kept circuit, by a fake tsci in node_modules.
    """
    FIXTURE = ROOT / "tests" / "data" / "breadboard" / "button-light"

    def test_the_build_exits_1_with_the_code_and_the_flow_says_no_build(self):
        import flow
        from golden_design import BUILD_TRACES
        root = Path(tempfile.mkdtemp())
        (root / ".spark").mkdir()
        circuit = json.loads((self.FIXTURE / "dist" / "board" / "circuit.json").read_text()) + BUILD_TRACES
        fake_tsci(root, "true", circuit, binary=root / "node_modules" / ".bin" / "tsci")
        requirements = root / "requirements.json"
        requirements.write_text(json.dumps({"board": "firebeetle2-esp32s3",
                                            "parts": [{"part": "tactile-button", "name": "onboard"}, "led-red-5mm"]}))
        shown = io.StringIO()
        with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}):
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                code = check_spine.main([str(requirements), "--keep", str(root)])
            with contextlib.redirect_stdout(shown), contextlib.redirect_stderr(io.StringIO()):
                flow.main(["show", "--project", str(root)])
        record = json.loads((root / ".spark" / "build.json").read_text())
        schematic = next(stage for stage in record["stages"] if stage["name"] == "schematic")
        self.assertEqual((code, record["status"], schematic["status"], schematic.get("code")),
                         (1, "problems", "problems", "signal_name_unusable"))
        self.assertNotIn("build", [stage["name"] for stage in record["stages"]])
        self.assertFalse((root / "firmware" / "pins.py").exists())
        self.assertNotIn("\u2713 build", shown.getvalue())
        self.assertIn("\u2717 build", shown.getvalue())


class APourShortTsciReportsIsMeasuredTest(unittest.TestCase):
    """
    P957 (#1365): the e-paper project's S3 circuit, its pour 39 and its MOSI trace swapped for the walk's C6 ones
    (tests/data/pour-contact), with the error tsci wrote for them, by a fake tsci the project's node_modules holds. The
    copper keeps 0.5124 mm, so the build goes on and names the dropped short; the pour moved 0.6 mm onto the trace stops it.
    """
    FIXTURE = ROOT / "tests" / "data" / "breadboard" / "epaper"
    WALK = ROOT / "tests" / "data" / "pour-contact" / "c6-epaper-mosi.json"

    def said(self, lower_the_pour_by=0.0):
        """The build stage in --json and the text run's output, for the swapped circuit."""
        walk = [element for element in json.loads(self.WALK.read_text()) if element["type"] != "pcb_board"]
        for vertex in next(element for element in walk if element["type"] == "pcb_copper_pour")["brep_shape"]["outer_ring"]["vertices"]:
            vertex["y"] -= lower_the_pour_by
        swapped = {(element["type"], element.get("pcb_copper_pour_id") or element.get("pcb_trace_id")) for element in walk}
        circuit = [element for element in json.loads((self.FIXTURE / "dist" / "board" / "circuit.json").read_text())
                   if (element["type"], element.get("pcb_copper_pour_id") or element.get("pcb_trace_id")) not in swapped]
        root = Path(tempfile.mkdtemp()) / "epaper"
        shutil.copytree(self.FIXTURE, root)
        fake_tsci(root, "true", circuit + walk, binary=root / "node_modules" / ".bin" / "tsci")
        said = {}
        for flags in ([], ["--json"]):
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                check_spine.main([str(root / "requirements.json")] + flags)
            said[bool(flags)] = out.getvalue()
        return next(stage for stage in json.loads(said[True])["stages"] if stage["name"] == "build"), said[False]

    def test_a_short_the_copper_disproves_is_dropped_and_named_with_its_gap(self):
        build, text = self.said()
        self.assertEqual(build["status"], check_spine.OK, build["detail"])
        note = ("a pour short tsci reported is dropped: pcb_copper_pour_39 and source_trace_1_0 on top are 0.5124 mm apart, "
                "at least the board's clearance of 0.1 mm")
        self.assertIn(", 0 errors, tsci 0.0.0-fake", build["detail"])
        self.assertTrue(build["detail"].endswith("; " + note), build["detail"])
        self.assertIn(note, text)

    def test_a_real_contact_still_stops_the_build(self):
        build, text = self.said(lower_the_pour_by=0.6)
        self.assertEqual(build["status"], check_spine.PROBLEMS)
        self.assertIn("1 error(s): pcb_placement_error; first: Copper pour pcb_copper_pour_39 (GND) shorts to trace", build["detail"])
        self.assertNotIn("dropped", build["detail"] + text)


@slow("one tscircuit build of the walk's C6 board, about 7 s on 2026-11-20")
@test_converter.needs_node
@needs_tsci
class TheWalksC6BoardBuildsForRealTest(unittest.TestCase):
    """P957 (#1365): the walk P934's requirements and its C6 board file (14-pin row first), with the e-paper's record,
    built by the real board engine. tsci reports a pour short on the MOSI trace that its copper does not make. Since
    P1010 the assigner puts EPD_RST on D11 and EPD_BUSY on MISO, and that board has no false short; so this copy of the
    requirements pins the walk's map (D3, D7, SDA, SCL), and the scenario stays the one this test is for."""

    def test_the_build_stage_is_ok_and_names_the_dropped_short(self):
        project = Path(tempfile.mkdtemp()) / "epaper-c6"
        shutil.copytree(ROOT / "tests" / "data" / "breadboard" / "epaper-c6", project)
        requirements = json.loads((project / "requirements.json").read_text())
        requirements["signals"] = [{"name": name, "pin": pin} for name, pin in (
            ("EPD_CS", "D3"), ("EPD_DC", "D7"), ("EPD_RST", "SDA"), ("EPD_BUSY", "SCL"))]
        (project / "requirements.json").write_text(json.dumps(requirements))
        (project / ".spark").mkdir()
        (project / "parts").mkdir()
        shutil.copy(ROOT / "tests" / "data" / "breadboard" / "epaper" / "parts" / "epaper-2in9-bwr-mh-et-live.json", project / "parts")
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            check_spine.main([str(project / "requirements.json"), "--json"])
        build = next(stage for stage in json.loads(out.getvalue())["stages"] if stage["name"] == "build")
        self.assertEqual(build["status"], check_spine.OK, build["detail"])
        self.assertIn("; a pour short tsci reported is dropped: pcb_copper_pour_39 and source_trace_1_0 on top are 0.5124 mm "
                      "apart, at least the board's clearance of 0.1 mm", build["detail"])


# --- MVP --- (P512, #708) Done when: an SPI and an I2C part build with 0 errors on both shipped boards
@slow("four tscircuit builds, about 5 s each, 19.0 s on 2026-11-02")
@test_converter.needs_node
@needs_tsci
class AnSpiOrI2cPartBuildsOnEveryShippedBoardTest(unittest.TestCase):
    """
    P512: the emitter traced `.Mcu > .MOSI` where the pad is MO (FireBeetle 2) and `.Mcu > .SDA` where it is D4 (XIAO
    C6), so these builds ended with 2 to 4 errors. The display's record is a fixture copied into a temp project's
    parts/; the store is never read. The build step is asserted, not the whole chain: the XIAO display run's simulation
    stage is skipped (the display has no Wokwi part, P778), exit 0.
    """

    def build_stage(self, board, part, signals=()):
        project = Path(tempfile.mkdtemp())
        (project / ".spark").mkdir()
        (project / "parts").mkdir()
        shutil.copy(ROOT / "tests" / "data" / "parts" / "dfr0664-tft-2in.json", project / "parts")
        (project / "requirements.json").write_text(json.dumps({"board": board, "parts": [part], "signals": list(signals)}))
        self.requirements = project / "requirements.json"
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            check_spine.main([str(project / "requirements.json"), "--json"])
        return next(stage for stage in json.loads(out.getvalue())["stages"] if stage["name"] == "build")

    def test_each_build_ends_with_0_errors(self):
        for board, part in (("firebeetle2-esp32s3", "dfr0664-tft-2in"), ("xiao-esp32-c6", "dfr0664-tft-2in"),
                            ("xiao-esp32-c6", "vl6180x-breakout")):
            with self.subTest(board=board, part=part):
                build = self.build_stage(board, part)
                self.assertEqual(build["status"], check_spine.OK, build["detail"])
                self.assertIn(", 0 errors", build["detail"])

    def test_the_display_builds_with_its_four_gdi_pins_pinned(self):
        # --- MVP --- (P513, #709) Done when: the 4 GDI signals that are no bus line, on the cable's labels, build.
        gdi = [{"name": name, "pin": pin} for name, pin in (("TFT_BL", "D13"), ("TFT_CS", "D6"), ("TFT_RST", "D3"),
                                                              ("SD_CS", "D7"))]
        build = self.build_stage("firebeetle2-esp32s3", "dfr0664-tft-2in", gdi)
        self.assertEqual(build["status"], check_spine.OK, build["detail"])
        self.assertIn(", 0 errors", build["detail"])
        # DC is not pinned (D2 is a strap pin, P527 #726), so it lands on A5, GPIO11 — not the GDI cable's GPIO3.
        self.assertRegex(pin_map_writer.pin_module_for(self.requirements).module, r"(?m)^TFT_DC = 11\b")


@test_converter.needs_node


@needs_tsci
class TheAmplifierAloneBuildsForRealTest(unittest.TestCase):
    """P864 (#1230): the board and the DFR0954 with no speaker terminal build with the real board engine, with no fake."""

    def test_the_amplifier_alone_builds_with_no_terminal_and_no_speaker_net(self):
        project = Path(tempfile.mkdtemp()) / "project"
        project.mkdir()
        (project / "requirements.json").write_text(json.dumps({"board": "firebeetle2-esp32s3", "parts": ["max98357a-dfr0954"]}))
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            check_spine.main([str(project / "requirements.json"), "--keep", str(project), "--json"])
        stages = json.loads(out.getvalue())["stages"]
        build = next(stage for stage in stages if stage["name"] == "build")
        self.assertEqual(build["status"], check_spine.OK, build["detail"])
        self.assertEqual([stage["name"] for stage in stages if stage["status"] not in (check_spine.OK, check_spine.SKIPPED)], [], stages)
        circuit = (project / "dist" / "board" / "circuit.json").read_text()
        self.assertNotIn("SpeakerTerminal", circuit)
        self.assertNotIn("SPEAKER", circuit)


class OnlyAProjectsOwnModulesAreLinkedTest(unittest.TestCase):
    """
    Audit A9, at its cause. The spine linked `toolchain.parent.parent` into the working
    directory as `node_modules`. For a project-local tsci that IS the node_modules; for a global
    one it is the Node prefix, and a `node_modules` with no `react` in it broke a toolchain that
    built the same board on its own. The spine then called that "the chain is broken".
    """

    def test_a_project_local_tsci_names_its_node_modules(self):
        root = Path(tempfile.mkdtemp())
        binary = root / "node_modules" / ".bin" / "tsci"
        binary.parent.mkdir(parents=True)
        binary.write_text("#!/bin/sh\n")
        self.assertEqual(board_engine.modules_for(binary), root / "node_modules")

    def test_a_global_tsci_links_nothing(self):
        # ~/.nvm/versions/node/v18/bin/tsci: its parent.parent is the prefix, not a node_modules.
        prefix = Path(tempfile.mkdtemp())
        binary = prefix / "bin" / "tsci"
        binary.parent.mkdir(parents=True)
        binary.write_text("#!/bin/sh\n")
        self.assertIsNone(board_engine.modules_for(binary))


class AToolchainFaultIsNotADesignFaultTest(unittest.TestCase):
    """
    The build stage's three outcomes, driven with a fake tsci so no tscircuit is needed.

    A tool that cannot build a resistor on a board is not reporting on the design. Calling that
    "the chain is broken" is W1's mirror image — a check that could not look, reading as a check
    that failed — and it sends somebody to debug a design nobody examined.
    """

    def _build_stage(self, builds_when):
        root = Path(tempfile.mkdtemp())
        workdir = root / "work"
        workdir.mkdir()
        binary = fake_tsci(root, builds_when)
        # `main` writes the requirements into the working directory before the build; this drives
        # the service directly, so it does the same.
        (workdir / "requirements.json").write_text(json.dumps(requirements_build.REFERENCE))
        stages = build_stages(dict(requirements_build.REFERENCE), workdir, toolchain=binary)
        build = next((stage for stage in stages if stage.name == "build"), None)
        if build is None:
            self.fail("the chain stopped before the build stage: %s" % stages)
        return build, binary, stages

    def test_a_tool_that_builds_nothing_at_all_is_could_not_run_and_named(self):
        build, binary, stages = self._build_stage("false")
        self.assertEqual(build.status, check_spine.COULD_NOT_RUN, build.detail)
        self.assertIn(str(binary), build.detail)
        self.assertIn("0.0.0-fake", build.detail)
        self.assertIn("toolchain, not the design", build.detail)
        self.assertIn("Cannot find package", build.detail)
        self.assertEqual(build_service.verdict(stages), check_spine.EXIT_COULD_NOT_RUN)

    def test_a_tool_that_builds_a_trivial_board_but_not_this_one_is_a_problem(self):
        # The control: same failure on the design, but the preflight passes, so the design is
        # what is broken — and the verdict says the tool was checked.
        build, binary, stages = self._build_stage('[ "$(basename "$PWD")" = "spark-probe" ]')
        self.assertEqual(build.status, check_spine.PROBLEMS, build.detail)
        self.assertIn("no circuit.json was produced", build.detail)
        self.assertIn("does build a trivial board", build.detail)
        self.assertEqual(build_service.verdict(stages), check_spine.EXIT_PROBLEMS)

    def test_the_preflight_reports_what_the_tool_said(self):
        root = Path(tempfile.mkdtemp())
        can, words = board_engine.TscircuitEngine(fake_tsci(root, "false")).probe(root)
        self.assertFalse(can)
        self.assertIn("react", words)
        can, _ = board_engine.TscircuitEngine(fake_tsci(root, "true")).probe(root)
        self.assertTrue(can)

    def test_the_version_is_asked_of_the_tool_and_never_raises(self):
        root = Path(tempfile.mkdtemp())
        self.assertEqual(board_engine.TscircuitEngine(fake_tsci(root, "true")).version(), "0.0.0-fake")
        self.assertEqual(board_engine.TscircuitEngine(root / "no-such-tsci").version(), "unknown version")


class NothingToBuildIsNotAPassTest(unittest.TestCase):
    def test_an_empty_parts_list_is_could_not_run_before_anything_is_emitted(self):
        # Ran end to end as `ok` with two traces — the MCU's own rails — and two wires. A chain
        # proven on nothing has not been proven. (Intake M3, reproduced 2026-09-29.)
        workdir = Path(tempfile.mkdtemp())
        requirements = {"board": "firebeetle2-esp32s3", "parts": []}
        (workdir / "requirements.json").write_text(json.dumps(requirements))
        stages = build_stages(requirements, workdir, toolchain=Path("/nonexistent/tsci"))
        self.assertEqual([s.name for s in stages], ["board", "parts"])
        self.assertEqual(stages[-1].status, check_spine.COULD_NOT_RUN)
        self.assertIn("nothing to build", stages[-1].detail)
        self.assertEqual(build_service.verdict(stages), check_spine.EXIT_COULD_NOT_RUN)
        self.assertIn('"board_only": true', stages[-1].detail)


class TheTabbedPageTest(unittest.TestCase):
    """P271 (#307): page.html beside the kept board, its three tabs from the one circuit.json kept in this run."""

    def setUp(self):
        self.project = Path(tempfile.mkdtemp())
        self.picture = self.project / "breadboard.svg"
        self.picture.write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
        self.kept = [{"file": str(self.project / "dist"), "did": "wrote"},
                     {"file": str(self.picture), "did": "wrote", "why": "a picture"}]
        self.page = self.project / "page.html"

    def keep(self, stages=(Stage("build", check_spine.OK),), exporter=None):
        self.exporter = exporter or FakeTscircuitExport()
        return kept_files.keep_tabbed_page(self.project, list(stages), self.kept, self.exporter)

    def test_a_build_that_finished_writes_three_tabs_from_the_kept_circuit(self):
        entry = self.keep()
        self.assertEqual((entry["file"], entry["did"]), (str(self.page), "wrote"))
        circuit = str(self.project / "dist" / "board" / "circuit.json")
        self.assertEqual(self.exporter.asked, [(circuit, "schematic-svg"), (circuit, "pcb-svg")])
        self.assertEqual(3, self.page.read_text().count("data:image/svg+xml;base64,"))

    def test_the_title_has_two_to_four_words_from_the_folder_name(self):
        self.keep()
        title = re.search(r"<title>(.*?)</title>", self.page.read_text()).group(1)
        self.assertEqual(title, tabbed_page.page_title(self.project.resolve().name))
        self.assertIn(len(title.split()), (2, 3, 4))

    def test_a_failed_build_removes_an_earlier_page(self):
        self.page.write_text("old")
        entry = self.keep(stages=[Stage("build", check_spine.PROBLEMS)])
        self.assertEqual(entry["did"], "removed")
        self.assertIn("the build did not finish in this run", entry["why"])
        self.assertFalse(self.page.exists())

    def test_a_board_only_build_removes_an_earlier_page(self):
        self.page.write_text("old")
        entry = self.keep(stages=[Stage("build", check_spine.SKIPPED)])
        self.assertEqual((entry["did"], entry["line"].split(";")[0]), ("removed", "no page: board only: nothing to draw"))

    def test_a_dist_that_was_not_kept_removes_an_earlier_page(self):
        self.page.write_text("old")
        self.kept = self.kept[1:]
        entry = self.keep()
        self.assertEqual(entry["did"], "removed")
        self.assertIn("the build was not kept in this run", entry["why"])

    def test_a_breadboard_picture_that_was_not_written_gives_its_why(self):
        self.kept[1] = {"file": str(self.picture), "did": "not written", "why": "no layout fits"}
        self.keep()
        self.assertIn("<p>Breadboard: not drawn, because no layout fits.</p>", self.page.read_text())

    def test_a_breadboard_picture_that_cannot_be_read_gives_its_why(self):
        self.picture.write_bytes(b"\xff")
        self.keep()
        self.assertIn("Breadboard: not drawn, because breadboard.svg cannot be read", self.page.read_text())

    def test_a_failed_export_still_writes_the_page_with_its_why(self):
        from spark.breadboard import tabbed_page
        failed = FakeTscircuitExport({"pcb-svg": tabbed_page.SvgExportResult(None, "tsci is not installed")})
        self.assertEqual(self.keep(exporter=failed)["did"], "wrote")
        self.assertIn("<p>PCB: not drawn, because tsci is not installed.</p>", self.page.read_text())


class TheBoardAloneTest(unittest.TestCase):
    """P236: a project that says `"board_only": true` builds the board alone: the board stages are skipped, never ok."""

    def run_alone(self, **extra):
        workdir = Path(tempfile.mkdtemp())
        requirements = dict({"board": "xiao-esp32-c6", "parts": [], "board_only": True}, **extra)
        (workdir / "requirements.json").write_text(json.dumps(requirements))
        return workdir, build_stages(requirements, workdir, toolchain=Path("/nonexistent/tsci"))

    def test_the_board_stages_are_skipped_and_the_simulation_holds_the_board(self):
        workdir, stages = self.run_alone()
        self.assertEqual([(s.name, s.status) for s in stages],
                         [("board", "ok"), ("parts", "skipped"), ("schematic", "skipped"), ("footprint", "skipped"),
                          ("build", "skipped"), ("simulation", "ok")])
        diagram = json.loads((workdir / "sim" / "diagram.json").read_text())
        self.assertEqual([part["type"] for part in diagram["parts"]], ["board-xiao-esp32-c6"])
        self.assertTrue((workdir / "sim" / "wokwi.toml").is_file())
        self.assertEqual(build_service.verdict(stages), check_spine.EXIT_OK)

    # --- MVP ---
    def test_the_board_alone_names_the_button_no_scenario_can_press(self):
        from test_boards import kept_definition_board
        workdir = Path(tempfile.mkdtemp())
        stages = build_service.board_alone(kept_definition_board(), workdir)
        self.assertEqual((stages[-1].name, stages[-1].status), ("simulation", check_spine.OK))
        self.assertIn("ONBOARD_BUTTON (GPIO9): the Wokwi definition of xiao-esp32-c6 has no pin on GPIO9", stages[-1].detail)
        self.assertIn("ONBOARD_BUTTON (GPIO9)", (workdir / "sim" / "WHAT-THIS-CANNOT-SHOW.md").read_text())
        self.assertEqual(build_service.verdict(stages), check_spine.EXIT_OK)

    def test_a_board_alone_whose_converter_runs_past_its_limit_says_so_in_its_simulation_stage(self):
        # P664: board_alone calls the converter outside BuildService's build; the late run is its simulation stage, and
        # the skipped stages before it stand. The FireBeetle's own LED and button give the converter wires to make (P484).
        def late(command, **named):
            raise subprocess.TimeoutExpired(command, named["timeout"])
        board = json.loads((ROOT / "boards" / "firebeetle2-esp32s3.json").read_text())
        stages = build_service.board_alone(board, Path(tempfile.mkdtemp()), runner=late)
        self.assertEqual([stage.status for stage in stages[:-1]], [check_spine.SKIPPED] * 4)
        self.assertEqual((stages[-1].name, stages[-1].status, stages[-1].code), ("simulation", check_spine.COULD_NOT_RUN, "stage_timed_out"))
        self.assertIn("did not finish in 120s", stages[-1].detail)

    def test_the_board_alone_warns_of_no_serial_monitor_unless_the_record_says_it_needs_no_wires(self):
        # P468: the XIAO's USB serial needs no wires, so only a record without the fact keeps the warning
        for fact, warned in ((True, False), (None, True)):
            board = board_records.load(ROOT, "xiao-esp32-c6")
            board.pop("serial_without_wires", None)
            if fact:
                board["serial_without_wires"] = fact
            stages = build_service.board_alone(board, Path(tempfile.mkdtemp()))
            self.assertEqual("no serial monitor is wired in the diagram" in stages[-1].detail, warned)

    def test_a_definition_not_checked_is_said_in_json_and_still_exits_0(self):
        # The suite's scratch store holds no Wokwi definition, so the library XIAO's line is "not checked".
        workdir = Path(tempfile.mkdtemp())
        (workdir / "requirements.json").write_text(json.dumps({"board": "xiao-esp32-c6", "parts": [], "board_only": True}))
        done = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_spine.py"), str(workdir / "requirements.json"),
                               "--json"], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        simulation = json.loads(done.stdout)["stages"][-1]
        self.assertEqual(simulation["status"], "ok")
        self.assertIn("onboard GPIOs: not checked: spark's store lacks the Wokwi definition", simulation["detail"])
    # --- end MVP ---

    # --- MVP ---
    def test_a_board_without_the_onboard_levels_builds_ok_and_says_what_is_missing_until_the_person_tells_it(self):
        # P464 (#632): the firmware used to guess the LED and button levels; now the build names the gap and `--fact-set` fills it
        from platform_base.core.result import OperationResult, envelope_item
        from test_missing_facts import levelless
        project = Path(tempfile.mkdtemp()) / "project"
        (project / "boards").mkdir(parents=True)
        (project / ".spark").mkdir()
        board = levelless()
        board["id"] = "levelless-board"
        (project / "boards" / "levelless-board.json").write_text(json.dumps(board))
        (project / "requirements.json").write_text(json.dumps({"board": "levelless-board", "parts": [], "board_only": True}))
        into = project / "kept"

        def build():
            with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
                code = check_spine.main([str(project / "requirements.json"), "--keep", str(into), "--json"])
            return code, json.loads(out.getvalue()), err.getvalue()

        code, said, err = build()
        pins = next(entry for entry in said["kept"] if entry["file"].endswith("pins.py"))
        expected = [envelope_item(each) for each in missing_facts.list_missing_facts(board)]
        self.assertEqual((code, said["status"], pins["did"], len(expected)), (0, "ok", "wrote", 2))
        self.assertEqual(pins["missing_facts"], expected)
        self.assertEqual(said["missing_facts"], expected)  # P464: beside `unserved`, so a caller reads it after `status`
        self.assertEqual(pins["missing_facts"], OperationResult(None, missing_facts.list_missing_facts(board)).to_envelope("t", "t")["unchecked"])
        self.assertIn("missing fact: %s. %s" % (expected[0]["sentence"], expected[0]["fix"]), err)
        text = (into / "firmware" / "pins.py").read_text()
        self.assertNotIn("ONBOARD_LED_ON", text)
        levels = project / "levels.json"
        levels.write_text(json.dumps({"pin_roles": {role: {"active_level": {"value": 0, "verified": True, "source": "the bench"}}
                                                    for role in ("onboard_led", "onboard_button")}}))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(parts.main(["--fact-set", "levelless-board", str(levels), "--project", str(project), "--json"]), 0)
        code, said, _ = build()
        self.assertEqual(code, 0)
        self.assertNotIn("missing_facts", next(entry for entry in said["kept"] if entry["file"].endswith("pins.py")))
        self.assertNotIn("missing_facts", said)
        names = {}
        exec((into / "firmware" / "pins.py").read_text(), names)
        self.assertEqual((names["ONBOARD_LED_ON"], names["ONBOARD_BUTTON_ON"]), (0, 0))

    def test_a_build_without_keep_gives_no_missing_facts_yet(self):
        # P464 rows 1 and 2: the docs say the key comes with --keep, so this pins the absence the docs name
        from test_missing_facts import levelless
        project = Path(tempfile.mkdtemp()) / "project"
        (project / "boards").mkdir(parents=True)
        (project / ".spark").mkdir()
        (project / "boards" / "levelless-board.json").write_text(json.dumps(dict(levelless(), id="levelless-board")))
        (project / "requirements.json").write_text(json.dumps({"board": "levelless-board", "parts": [], "board_only": True}))
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            code = check_spine.main([str(project / "requirements.json"), "--json"])
        self.assertEqual(code, 0)
        self.assertNotIn("missing_facts", json.loads(out.getvalue()))

    def test_the_text_mode_says_each_missing_fact_on_stderr_and_keeps_stdout_to_the_verdict(self):
        # P464: no --json, so the person reads the gap from the kept line
        from test_missing_facts import levelless
        project = Path(tempfile.mkdtemp()) / "project"
        (project / "boards").mkdir(parents=True)
        (project / ".spark").mkdir()
        board = levelless()
        board["id"] = "levelless-board"
        (project / "boards" / "levelless-board.json").write_text(json.dumps(board))
        (project / "requirements.json").write_text(json.dumps({"board": "levelless-board", "parts": [], "board_only": True}))
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            code = check_spine.main([str(project / "requirements.json"), "--keep", str(project / "kept")])
        self.assertEqual(code, 0)
        found = missing_facts.list_missing_facts(board)
        self.assertEqual(len(found), 2)
        for each in found:
            self.assertIn("\n  missing fact: %s. %s" % (each.sentence, each.fix), err.getvalue())
        self.assertNotIn("missing fact", out.getvalue())
    # --- end MVP ---

    def test_the_verdict_says_the_board_alone_ran(self):
        _, stages = self.run_alone()
        said = build_board.render(stages, build_service.verdict(stages))
        self.assertIn("[--  ] build", said)
        self.assertIn("the chain runs end to end for the board alone", said)

    def test_a_board_wokwi_cannot_show_is_skipped(self):
        # P1207: D11 ends this stage skipped with its code, not could-not-run
        board = {"name": "No Wokwi Board"}
        stages = build_service.board_alone(board, Path(tempfile.mkdtemp()))
        self.assertEqual((stages[-1].name, stages[-1].status, stages[-1].code),
                         ("simulation", check_spine.SKIPPED, "board_not_in_wokwi"))

    def test_the_breadboard_line_says_there_is_nothing_to_wire(self):
        workdir, stages = self.run_alone()
        kept = kept_files.keep_breadboard(workdir / "requirements.json", workdir, stages)
        self.assertEqual([entry["line"] for entry in kept], ["no breadboard sheet: board only: nothing to wire",
                                                             "no drawn breadboard: board only: nothing to wire",
                                                             "no breadboard picture: board only: nothing to wire"])

    def test_a_board_only_build_removes_an_earlier_sheet(self):
        # P1093: only a board-only build removes an earlier sheet and its drawings (P236): it has nothing to wire
        workdir, stages = self.run_alone()
        earlier = {"breadboard.md": "# an earlier build's sheet", "breadboard.json": "{}", "breadboard.svg": "<svg/>"}
        for name, text in earlier.items():
            (workdir / name).write_text(text)
        kept = kept_files.keep_breadboard(workdir / "requirements.json", workdir, stages)
        for name in earlier:
            self.assertEqual([entry["did"] for entry in kept if entry["file"] == str(workdir / name)], ["removed"], name)
            self.assertFalse((workdir / name).exists(), name)

    def test_the_store_is_never_told_a_board_alone_was_built(self):
        _, stages = self.run_alone()
        self.assertFalse(build_service.vouches_for_a_build(stages))
        self.assertTrue(build_service.vouches_for_a_build([Stage("build", check_spine.OK)]))

    def test_an_earlier_build_s_dist_is_removed_and_said(self):
        workdir, stages = self.run_alone()
        (workdir / "dist" / "board").mkdir(parents=True)
        kept = kept_files.drop_an_older_build(workdir, stages)
        self.assertEqual([entry["did"] for entry in kept], ["removed"])
        self.assertFalse((workdir / "dist").exists())
        self.assertEqual(kept_files.drop_an_older_build(workdir, [Stage("build", check_spine.OK)]), [])

    def test_an_earlier_dist_is_named_only_by_a_record_that_says_so(self):
        project = Path(tempfile.mkdtemp())
        (project / ".spark").mkdir()
        self.assertIsNone(build_record.earlier_dist(project))  # no record
        record = project / ".spark" / "build.json"
        record.write_text(json.dumps({"schema": 1, "at": "2026-11-24T00:38:12+01:00"}))
        (project / "dist").mkdir()
        self.assertIsNone(build_record.earlier_dist(project))  # a record before the key
        record.write_text(json.dumps({"schema": 1, "dist_written": True, "at": "2026-11-24T00:38:12+01:00"}))
        self.assertIsNone(build_record.earlier_dist(project))  # this build wrote it
        record.write_text(json.dumps({"schema": 1, "dist_written": False, "at": "2026-11-24T00:38:12+01:00"}))
        self.assertEqual(build_record.earlier_dist(project), "the last build, 2026-11-24T00:38:12+01:00, did not write dist/: build again with check_spine.py --keep before you rely on this circuit")
        (project / "dist").rmdir()
        self.assertIsNone(build_record.earlier_dist(project))  # nothing there to name
        (project / "dist").mkdir()
        record.write_text("{not json")
        self.assertIsNone(build_record.earlier_dist(project))  # a record it cannot read

    def test_a_string_true_is_not_board_only(self):
        _, stages = self.run_alone(board_only="true")
        self.assertEqual((stages[-1].name, stages[-1].status), ("parts", check_spine.COULD_NOT_RUN))

    def test_the_json_says_ok_and_each_skipped_stage(self):
        workdir = Path(tempfile.mkdtemp())
        (workdir / "requirements.json").write_text(json.dumps({"board": "xiao-esp32-c6", "parts": [], "board_only": True}))
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = check_spine.main([str(workdir / "requirements.json"), "--json"])
        said = json.loads(out.getvalue())
        self.assertEqual((code, said["status"]), (0, "ok"))
        self.assertEqual([s["status"] for s in said["stages"]].count("skipped"), 4)
        # P936, the PO 2026-11-20: each skipped entry carries its code, and an ok entry has no code key
        self.assertEqual([(s["name"], s.get("code", "no key")) for s in said["stages"]],
                         [("board", "no key")] + [(name, "board_only") for name in ("parts", "schematic", "footprint", "build")]
                         + [("simulation", "no key")])

    def test_board_only_with_parts_is_refused(self):
        _, stages = self.run_alone(parts=["tactile-button"])
        self.assertEqual((stages[-1].name, stages[-1].status), ("parts", check_spine.COULD_NOT_RUN))
        self.assertIn("board_only", stages[-1].detail)


class AnEmitBoardCrashIsNotADesignFaultTest(unittest.TestCase):
    """F5: a crash inside the board emitter is could-not-run, never problems (`test_build_service` drives it with a fake
    emitter, P706); here the control: a refusal of the input, in the emitter's own words."""

    def test_a_refusal_of_the_generator_is_could_not_run_in_its_own_words(self):
        # the control: the emitter refusing the input, and its sentence is the stage's detail, whole
        workdir = Path(tempfile.mkdtemp())
        requirements = {"board": "xiao-esp32-c6", "parts": ["led-red-5mm"]}
        (workdir / "requirements.json").write_text(json.dumps(requirements))
        # the board with the gap is the project's own
        import shutil
        from board_library import library_without
        (workdir / "boards").mkdir()
        shutil.copy(library_without("power.io_volts") / "xiao-esp32-c6.json", workdir / "boards")
        stages = build_stages(requirements, workdir, project=workdir)
        self.assertEqual((stages[-1].name, stages[-1].status), ("schematic", check_spine.COULD_NOT_RUN))
        self.assertTrue(stages[-1].detail.startswith("cannot emit a board: led-red-5mm asks for 5 mA"), stages[-1].detail)


class ABoardWithNoFootprintStopsAtTheFootprintStageTest(unittest.TestCase):
    """P407: a board record that cannot give a footprint stops at the footprint stage, names each gap, and says what
    the build still gives a breadboard user."""

    HINT = ("The schematic was not tried. The pin map needs no footprint: with --keep, the kept lines say whether "
            "firmware/pins.py was written. The breadboard sheet and the simulation read the built board, so they wait "
            "for the footprint.")

    def project_without(self, *fields, requirements=None):
        """A project (it holds .spark/) whose own XIAO record lacks each dotted field, with its requirements file."""
        import shutil
        from board_library import library_without
        project = Path(tempfile.mkdtemp()) / "project"
        (project / ".spark").mkdir(parents=True)
        (project / "boards").mkdir()
        record_file = project / "boards" / "xiao-esp32-c6.json"
        shutil.copy(library_without(fields[0]) / "xiao-esp32-c6.json", record_file)
        record = json.loads(record_file.read_text())
        for field in fields[1:]:
            *parents, last = field.split(".")
            holder = record
            for key in parents:
                holder = holder[key]
            del holder[last]
        record_file.write_text(json.dumps(record, indent=2) + "\n")
        wanted = requirements or {"board": "xiao-esp32-c6", "parts": ["led-red-5mm"]}
        (project / "requirements.json").write_text(json.dumps(wanted))
        return project, wanted

    def run_spine(self, project, wanted):
        """The build as `main` runs it: the requirements file in the work folder, the project's own board."""
        workdir = Path(tempfile.mkdtemp())
        (workdir / "requirements.json").write_text(json.dumps(wanted))
        return build_stages(wanted, workdir, project=project)

    def test_no_header_stops_at_the_footprint_stage_and_says_what_still_comes(self):
        project, wanted = self.project_without("physical.header")
        stages = self.run_spine(project, wanted)
        self.assertEqual([(s.name, s.status) for s in stages], [("board", check_spine.OK), ("footprint", check_spine.COULD_NOT_RUN)])
        self.assertEqual(stages[-1].detail,
                         "xiao-esp32-c6 cannot have a footprint generated — these are not recorded, and none of them "
                         "can be derived from the rest:\n  physical.header (no header geometry at all)\n" + self.HINT)
        self.assertEqual(build_service.verdict(stages), check_spine.EXIT_COULD_NOT_RUN)

    def test_a_header_with_no_order_and_no_width_names_each_gap(self):
        project, wanted = self.project_without("physical.header_order", "physical.width_mm")
        stages = self.run_spine(project, wanted)
        self.assertEqual((stages[-1].name, stages[-1].status), ("footprint", check_spine.COULD_NOT_RUN))
        self.assertIn(":\n  physical.width_mm\n  physical.header_order (which label is on which pad — not derivable)\n",
                      stages[-1].detail)

    def edit_record(self, project, edit):
        record_file = project / "boards" / "xiao-esp32-c6.json"
        record = json.loads(record_file.read_text())
        edit(record)
        record_file.write_text(json.dumps(record, indent=2) + "\n")

    def test_a_board_that_disagrees_with_itself_says_how_at_the_footprint_stage(self):
        # P411: the stage said "no footprint could be generated for xiao-esp32-c6", and nothing of what to change
        project, wanted = self.project_without("physical.header.drill_mm")
        self.edit_record(project, lambda record: record["physical"]["header"].update(pins=[6, 6]))
        stages = self.run_spine(project, wanted)
        self.assertEqual([(s.name, s.status) for s in stages][-2:], [("schematic", check_spine.OK), ("footprint", check_spine.COULD_NOT_RUN)])
        self.assertEqual(stages[-1].detail,
                         "the board definition disagrees with itself: header_order.row_left has 7 labels but physical.header.pins says 6 "
                         "— one of the two is wrong, and guessing which would shift every pad after the disagreement")

    def test_a_board_that_disagrees_with_itself_leaves_no_footprint_file(self):  # P852: row 9 of p432-one-refusal escaped
        project, wanted = self.project_without("physical.header.drill_mm")
        self.edit_record(project, lambda record: record["physical"]["header"].update(pins=[6, 6]))
        workdir = Path(tempfile.mkdtemp())
        (workdir / "requirements.json").write_text(json.dumps(wanted))
        stages = build_stages(wanted, workdir, project=project)
        self.assertEqual((stages[-1].name, sorted(path.name for path in workdir.glob("*.tsx"))), ("footprint", ["board.tsx"]))

    def test_a_value_of_the_wrong_kind_in_the_header_stops_the_footprint_stage_too(self):
        # the board file's validation checks no header geometry: a pitch written as text was a TypeError out of the build
        project, wanted = self.project_without("physical.header.drill_mm")
        self.edit_record(project, lambda record: record["physical"]["header"].update(pitch_mm="2.54"))
        stages = self.run_spine(project, wanted)
        self.assertEqual((stages[-1].name, stages[-1].status, stages[-1].detail),
                         ("footprint", check_spine.COULD_NOT_RUN,
                          "the board definition disagrees with itself: physical.header.pitch_mm is not a finite number\n" + self.HINT))

    # --- MVP ---
    def test_a_huge_width_stops_the_footprint_stage_naming_the_field(self):
        # P434: a 400-digit width was an OverflowError out of `board_components.place`, a "crashed" schematic stage
        project, wanted = self.project_without("physical.header.drill_mm")
        self.edit_record(project, lambda record: record["physical"].update(width_mm=10 ** 400))
        stages = self.run_spine(project, wanted)
        self.assertEqual((stages[-1].name, stages[-1].status, stages[-1].detail),
                         ("footprint", check_spine.COULD_NOT_RUN,
                          "the board definition disagrees with itself: physical.width_mm is not a finite number\n" + self.HINT))

    def test_a_project_rule_of_the_wrong_kind_stops_the_inputs_read_naming_the_file(self):
        project, wanted = self.project_without("physical.header.drill_mm")
        (project / ".spark" / "rules.json").write_text(json.dumps({"fabrication": {"drill_step_mm": "0.1"}}))
        workdir, stages = self.run_to_the_footprint(project, wanted)
        self.assertEqual((stages[-1].name, stages[-1].status), ("schematic", check_spine.COULD_NOT_RUN))
        self.assertIn("fabrication.drill_step_mm is not a finite number", stages[-1].detail)
        self.assertEqual(list(workdir.glob("*.tsx")), [])

    def run_to_the_footprint(self, project, wanted):
        """The build with the board engine missing, so it stops after the footprint stage: (the work folder, its stages)."""
        workdir = Path(tempfile.mkdtemp())
        (workdir / "requirements.json").write_text(json.dumps(wanted))
        with mock.patch.object(board_engine, "find_toolchain", return_value=None):
            return workdir, build_stages(wanted, workdir, project=project)

    # --- MVP --- (P432, OC2)
    def test_the_spine_writes_the_footprint_without_calling_the_footprint_cli(self):
        project, wanted = self.project_without("physical.header.drill_mm")
        with mock.patch.object(emit_footprint, "main", side_effect=AssertionError("the footprint CLI ran")):
            workdir, stages = self.run_to_the_footprint(project, wanted)
        footprint = [stage for stage in stages if stage.name == "footprint"]
        self.assertEqual([stage.status for stage in footprint], [check_spine.OK])
        self.assertTrue((workdir / footprint[0].detail).is_file())

    def test_the_spine_s_footprint_is_byte_equal_to_the_cli_s(self):
        project, wanted = self.project_without("physical.header.drill_mm")
        # a drill step of 0.3 mm draws a 1.2 mm hole where the default draws 1.0 mm, so the rules show in the bytes
        (project / ".spark" / "rules.json").write_text(json.dumps({"fabrication": {"drill_step_mm": 0.3}}))
        workdir, stages = self.run_to_the_footprint(project, wanted)
        written = (workdir / [stage for stage in stages if stage.name == "footprint"][0].detail).read_text()
        self.assertNotEqual(written, build_service.footprint_emitter.render(
            board_records.load(project, "xiao-esp32-c6"), None))
        with contextlib.redirect_stdout(io.StringIO()) as printed:
            code = emit_footprint.main(["--board", "xiao-esp32-c6", "--project", str(project)])
        self.assertEqual(code, 0)
        self.assertEqual(written, printed.getvalue())

    def test_the_spine_writes_no_footprint_for_a_board_that_disagrees_with_itself(self):
        project, wanted = self.project_without("physical.header.drill_mm")
        self.edit_record(project, lambda record: record["physical"]["header"].update(pitch_mm="2.54"))
        workdir, stages = self.run_to_the_footprint(project, wanted)
        self.assertEqual(stages[-1].name, "footprint")
        self.assertEqual(list(workdir.glob("*.tsx")), [])  # P434: it stops before the schematic is written, as a missing fact does

    def test_an_unreadable_rules_file_stops_the_build_naming_the_file_and_is_not_no_rules(self):
        project, wanted = self.project_without("physical.header.drill_mm")
        (project / ".spark" / "rules.json").write_text("{not json")
        workdir, stages = self.run_to_the_footprint(project, wanted)
        self.assertEqual((stages[-1].name, stages[-1].status), ("schematic", check_spine.COULD_NOT_RUN))
        self.assertIn("rules.json could not be read", stages[-1].detail)
        self.assertEqual(list(workdir.glob("*.tsx")), [])

    def test_the_board_alone_needs_no_footprint(self):
        # the stop comes after the board-only branch: a board with no header still simulates on its own
        project, wanted = self.project_without("physical.header", requirements={"board": "xiao-esp32-c6", "parts": [],
                                                                                "board_only": True})
        stages = self.run_spine(project, wanted)
        self.assertEqual([(s.name, s.status) for s in stages],
                         [("board", "ok"), ("parts", "skipped"), ("schematic", "skipped"), ("footprint", "skipped"),
                          ("build", "skipped"), ("simulation", "ok")])

    def test_a_part_that_is_not_in_the_library_is_said_before_the_footprint(self):
        project, wanted = self.project_without("physical.header", requirements={"board": "xiao-esp32-c6",
                                                                                "parts": ["no-such-part"]})
        stages = self.run_spine(project, wanted)
        self.assertEqual([(s.name, s.status) for s in stages], [("board", "ok"), ("parts", "could-not-run")])

    def keep_through_main(self, project):
        """`main` with --json --keep into the project, unmocked: the stop comes before any toolchain is needed."""
        home = Path(tempfile.mkdtemp())
        with mock.patch.dict(os.environ, {"SPARK_HOME": str(home)}), \
                contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            check_spine.main([str(project / "requirements.json"), "--json", "--keep", str(project)])
        return json.loads(out.getvalue())

    def test_with_keep_the_pin_map_is_written_and_no_breadboard_sheet(self):
        project, _ = self.project_without("physical.header")
        said = self.keep_through_main(project)
        self.assertEqual((said["status"], said["stages"][-1]["name"]), ("could-not-run", "footprint"))
        self.assertTrue(said["stages"][-1]["detail"].endswith("\n" + self.HINT), said["stages"][-1]["detail"])
        self.assertEqual([entry["did"] for entry in said["kept"] if entry["file"].endswith("pins.py")], ["wrote"])
        self.assertTrue((project / "firmware" / "pins.py").is_file())
        self.assertFalse((project / "breadboard.md").exists())

    def test_a_fault_in_the_requirements_is_said_before_the_footprint(self):
        # the refuter: the footprint stop hid what emit_board says first, so a person fixed the board and met the typo.
        # Reading the input and placing the pins come first, as in emit_board, then the footprint, then the rest.
        # P671: pins that cannot be placed (an ImpossibleError) are problems; a fault in the file is could-not-run
        for extra, fields, said, status in (
                ({"signals": [{"name": "X", "needs": ["teleport"]}]}, (), "X asks for teleport", "problems"),
                ({"parts": [{"part": "led-red-5mm", "name": "A"}, {"part": "led-red-5mm", "name": "A"}]}, (),
                 "parts[0] is called A and parts[1] A", "could-not-run")):
            with self.subTest(said=said):
                project, wanted = self.project_without("physical.header", *fields, requirements=dict(
                    {"board": "xiao-esp32-c6", "parts": ["led-red-5mm"]}, **extra))
                stages = self.run_spine(project, wanted)
                self.assertEqual([(s.name, s.status) for s in stages], [("board", "ok"), ("schematic", status)])
                self.assertTrue(stages[-1].detail.startswith("cannot emit a board: "), stages[-1].detail)
                self.assertIn(said, stages[-1].detail)

    def test_the_stop_says_what_read_inputs_says_on_the_same_project(self):
        # P432: the spine and emit_board refuse in one order, with one function's words; `first` is each case's literal start
        typo = {"signals": [{"name": "X", "needs": ["teleport"]}]}
        gap = "xiao-esp32-c6 cannot have a footprint generated — these are not recorded"
        for fields, extra, first in ((("physical.header",), typo, "cannot emit a board: X asks for teleport, which is not"),
                                     (("physical.header",), {}, gap),
                                     (("physical.width_mm", "physical.header_order"), {}, gap)):
            with self.subTest(fields=fields, extra=extra):
                project, wanted = self.project_without(*fields, requirements=dict(
                    {"board": "xiao-esp32-c6", "parts": ["led-red-5mm"]}, **extra))
                with self.assertRaises(board_emitter.RefusedInputError) as refused:
                    board_emitter.read_inputs(project / "requirements.json", project)
                self.assertTrue(str(refused.exception).startswith(first), str(refused.exception))
                stages = self.run_spine(project, wanted)
                self.assertEqual(stages[-1].name, refused.exception.stage)
                self.assertTrue(stages[-1].detail.startswith(first), stages[-1].detail)
                # only the footprint stop is followed by what the build still gives
                after = "\n" + self.HINT if refused.exception.stage == "footprint" else ""
                self.assertEqual(stages[-1].detail, str(refused.exception) + after)

    def test_a_crash_in_reading_the_input_is_a_stage_and_keeps_the_stages_before_it(self):
        # P432: emit_board ran in a child, so an exception it did not foresee was a stage and not a lost run. A bus written
        # as a list is one (a pin as a list is refused where the file is read, P438).
        project, wanted = self.project_without("physical.header.drill_mm", requirements={
            "board": "xiao-esp32-c6", "parts": ["tactile-button", "led-red-5mm"],
            "signals": [{"name": "X", "needs": ["adc"], "bus": ["i2c"]}]})
        stages = self.run_spine(project, wanted)
        self.assertEqual([(s.name, s.status) for s in stages], [("board", "ok"), ("schematic", check_spine.COULD_NOT_RUN)])
        self.assertEqual(stages[-1].detail, "the board emitter crashed: TypeError: unhashable type: 'list'")

    def test_a_crash_in_drawing_the_footprint_is_a_stage_and_keeps_the_stages_before_it(self):
        project, wanted = self.project_without("physical.header.drill_mm")
        with mock.patch.object(build_service.footprint_emitter, "render", side_effect=ZeroDivisionError("a fault of its own")):
            workdir, stages = self.run_to_the_footprint(project, wanted)
        self.assertEqual([(s.name, s.status) for s in stages],
                         [("board", "ok"), ("schematic", "ok"), ("footprint", check_spine.COULD_NOT_RUN)])
        self.assertEqual(stages[-1].detail, "the footprint emitter crashed: ZeroDivisionError: a fault of its own")

    def said_by_report(self, stages, as_json):
        """`report` for a verdict: what it printed on stdout. A --json run is read back."""
        args = argparse.Namespace(json=as_json, keep=None)
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            run_build_board(stages, args)
        return json.loads(out.getvalue()) if as_json else out.getvalue()

    # --- MVP --- (P430, #569) a crash's text is stored raw and guarded where it is printed
    def test_a_crash_in_drawing_the_footprint_keeps_its_text_raw_and_the_screen_shows_it_guarded(self):
        project, wanted = self.project_without("physical.header.drill_mm")
        with mock.patch.object(build_service.footprint_emitter, "render", side_effect=RuntimeError("a\u202e\x1bb")):
            _, stages = self.run_to_the_footprint(project, wanted)
        self.assertEqual(stages[-1].detail, "the footprint emitter crashed: RuntimeError: a\u202e\x1bb")
        self.assertEqual(self.said_by_report(stages, True)["stages"][-1]["detail"], stages[-1].detail)
        self.assertIn("the footprint emitter crashed: RuntimeError: a??b", self.said_by_report(stages, False))

    def test_a_crash_in_reading_the_input_keeps_its_text_raw_and_the_screen_shows_it_guarded(self):
        project, wanted = self.project_without("physical.header.drill_mm")
        with mock.patch.object(build_service.board_emitter, "read_inputs", side_effect=ValueError("a\u202e\x1bb")):
            stages = self.run_spine(project, wanted)
        self.assertEqual(stages[-1].detail, "the board emitter crashed: ValueError: a\u202e\x1bb")
        self.assertEqual(self.said_by_report(stages, True)["stages"][-1]["detail"], stages[-1].detail)
        self.assertIn("the board emitter crashed: ValueError: a??b", self.said_by_report(stages, False))

    def test_a_newline_in_a_crash_message_shows_as_a_line_break_in_the_text(self):
        # The decided residual (P430): the text keeps a message's own newlines, so a second line can look like a stage.
        # Only a --json reader gets one detail, whole.
        project, wanted = self.project_without("physical.header.drill_mm")
        with mock.patch.object(build_service.footprint_emitter, "render", side_effect=RuntimeError("a\nb")):
            _, stages = self.run_to_the_footprint(project, wanted)
        self.assertIn("crashed: RuntimeError: a\nb\n", self.said_by_report(stages, False))
        self.assertEqual(self.said_by_report(stages, True)["stages"][-1]["detail"], "the footprint emitter crashed: RuntimeError: a\nb")

    def test_a_fault_in_the_requirements_is_said_without_asking_emit_board(self):
        project, wanted = self.project_without("physical.header_order", requirements={
            "board": "xiao-esp32-c6", "parts": ["led-red-5mm"], "signals": [{"name": "X", "needs": ["teleport"]}]})
        with mock.patch.object(board_emitter.BoardEmitter, "emit", side_effect=AssertionError("the board was emitted")):
            stages = self.run_spine(project, wanted)
        self.assertEqual((stages[-1].name, stages[-1].status), ("schematic", check_spine.PROBLEMS))  # P671
        self.assertIn("X asks for teleport", stages[-1].detail)

    def test_pins_that_cannot_be_placed_write_no_pin_map(self):
        project, _ = self.project_without("physical.header", requirements={
            "board": "xiao-esp32-c6", "parts": ["led-red-5mm"], "signals": [{"name": "X", "needs": ["teleport"]}]})
        said = self.keep_through_main(project)
        self.assertEqual(said["stages"][-1]["name"], "schematic")
        self.assertEqual([entry["did"] for entry in said["kept"] if entry["file"].endswith("pins.py")], ["not written"])
        self.assertFalse((project / "firmware" / "pins.py").exists())

    def test_a_pin_two_signals_ask_for_is_a_problems_stage_exit_1_and_writes_no_pin_map(self):
        # P671: the schematic stage is problems, with the pin code, as assign_pins.py and emit_board.py answer
        project, _ = self.project_without("physical.header", requirements={
            "board": "xiao-esp32-c6", "parts": ["led-red-5mm"],
            "signals": [{"name": "LED_A", "pin": "D1"}, {"name": "LED_B", "pin": "D1"}]})
        with mock.patch.dict(os.environ, {"SPARK_HOME": str(tempfile.mkdtemp())}), \
                contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            code = check_spine.main([str(project / "requirements.json"), "--json", "--keep", str(project)])
        said = json.loads(out.getvalue())
        self.assertEqual((code, said["status"], said["stages"][-1]["name"], said["stages"][-1]["status"], said["stages"][-1]["code"]),
                         (1, "problems", "schematic", "problems", "pin_taken"))
        self.assertFalse((project / "firmware" / "pins.py").exists())
        self.assertFalse((project / "dist").exists())


class AConverterLimitIsNotADesignFaultTest(unittest.TestCase):
    def test_a_component_the_converter_cannot_map_is_could_not_look(self):
        # The RC car builds (13 traces) and the converter has no Wokwi part for its servo, buck
        # and inlet; that read as `!! simulation … the chain is broken` (audit B11).
        said = ("3 problem(s) converting the board:\n  - no Wokwi part is mapped to this component. "
                "Add it to lib/mapping.ts, or add a skip rule (component Sg90Servo)")
        self.assertTrue(board_engine.simulation_could_not_look(said))

    def test_any_other_converter_failure_is_still_a_problem(self):
        self.assertFalse(board_engine.simulation_could_not_look("TypeError: cannot read x of undefined"))
        self.assertFalse(board_engine.simulation_could_not_look(""))
        self.assertFalse(board_engine.simulation_could_not_look(None))


class AFileInNoProjectIsSaidToBeTest(unittest.TestCase):
    def test_the_board_stage_says_the_design_came_from_the_library(self):
        # P22: from nowhere the spine builds from the plugin's library; that is a fact about how
        # the design was resolved, said on the board stage — never a `!!` note about the design.
        # The reference design, which sources its own rails: a driver alone would earn a real
        # `!!` note about an unsourced motor rail, which is the design's and not this test's.
        workdir = Path(tempfile.mkdtemp())
        requirements = dict(requirements_build.REFERENCE)
        (workdir / "requirements.json").write_text(json.dumps(requirements))
        with mock.patch.object(board_engine, "find_toolchain", return_value=None):
            stages = build_stages(requirements, workdir, from_library=True)
        self.assertIn("plugin's library", stages[0].detail)
        self.assertEqual(stages[0].status, check_spine.OK)
        self.assertNotIn("schematic-notes", [s.name for s in stages])


class AMissingBoardEngineSaysWhatTheToolsListSaysTest(unittest.TestCase):
    """The cold run (P82 task 7): with bun missing the build said "npm i -g @tscircuit/cli" — a global
    install the tools list does not ask for, and not the thing that was missing."""

    def test_the_build_stage_carries_the_tools_list_s_sentence(self):
        from spark.records import tool_finder
        workdir = Path(tempfile.mkdtemp())
        requirements = dict(requirements_build.REFERENCE)
        (workdir / "requirements.json").write_text(json.dumps(requirements))
        said = "tscircuit needs bun: bun (bun) is not installed — install: npm install -g bun"
        missing = FakeToolFinder({"board-engine": tool_finder.ToolError(said, code="tool_missing")}).find
        with mock.patch.object(board_engine, "find_toolchain", return_value=None):
            stages = build_stages(requirements, workdir, from_library=True, find_tool=missing)
        build = [stage for stage in stages if stage.name == "build"][0]
        self.assertEqual(build.status, check_spine.COULD_NOT_RUN)
        self.assertIn("npm install -g bun", build.detail)
        self.assertNotIn("npm i -g", build.detail)

class TheFinalReviewAtTheEntryPointsTest(unittest.TestCase):
    """The whole-branch review (2026-10-03): the expectations held in tool_finder.find and broke at the real entry
    points."""

    def broken_home(self):
        home = Path(tempfile.mkdtemp())
        (home / ".local" / "share" / "spark").mkdir(parents=True)
        (home / ".local" / "share" / "spark" / "tools.json").write_text('{"tscircuit": {"core": "0.0.1",}}')
        return home

    def test_a_broken_personal_file_is_named_by_the_build_stage(self):
        from spark.records import tool_finder
        workdir = Path(tempfile.mkdtemp())
        requirements = dict(requirements_build.REFERENCE)
        (workdir / "requirements.json").write_text(json.dumps(requirements))
        with mock.patch.object(tool_finder, "PERSONAL",
                               self.broken_home() / ".local" / "share" / "spark" / "tools.json"):
            stages = build_stages(requirements, workdir, from_library=True)
        build = [stage for stage in stages if stage.name == "build"][0]
        self.assertEqual(build.status, check_spine.COULD_NOT_RUN)
        self.assertIn("is not JSON", build.detail)

    def test_a_broken_project_file_is_named_not_reported_as_a_missing_engine(self):
        project = Path(tempfile.mkdtemp())
        (project / ".spark").mkdir()
        (project / ".spark" / "tools.json").write_text('{"tscircuit": {"core": "0.0.1",}}')
        workdir = Path(tempfile.mkdtemp())
        requirements = dict(requirements_build.REFERENCE)
        (workdir / "requirements.json").write_text(json.dumps(requirements))
        with mock.patch.object(board_engine, "find_toolchain", return_value=None):
            stages = build_stages(requirements, workdir, project=project, from_library=True)
        build = [stage for stage in stages if stage.name == "build"][0]
        self.assertIn(".spark/tools.json is not JSON", build.detail)

    def test_the_commands_start_with_a_broken_personal_file_and_say_so(self):
        import subprocess
        env = {key: value for key, value in os.environ.items() if key not in ("SPARK_HOME", "XDG_DATA_HOME")}
        env["HOME"] = str(self.broken_home())
        helped = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_spine.py"), "--help"],
                                capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(helped.returncode, 0, helped.stderr[-600:])
        project = Path(tempfile.mkdtemp())
        init = subprocess.run([sys.executable, str(ROOT / "scripts" / "init_project.py"), "--project", str(project),
                               "--board", "firebeetle2-esp32s3"], capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(init.returncode, check_spine.EXIT_COULD_NOT_RUN, init.stderr[-600:])
        self.assertIn("is not JSON", init.stderr)
        self.assertNotIn("Traceback", init.stderr)

    def test_the_plugin_s_own_converter_source_is_never_what_runs(self):
        # A requirements file in no project resolves to the plugin, whose cli.ts needs node_modules an
        # installed plugin does not have; the bundle is what ships (B10).
        self.assertIsNone(board_engine.find_converter(ROOT / "scripts"))
        self.assertIsNone(board_engine.find_converter(ROOT))

    def test_a_project_s_own_converter_runs_with_the_ts_runtime_from_the_list(self):
        from spark.records import tool_finder
        own = Path(tempfile.mkdtemp()) / "cli.ts"
        bun = tool_finder.Tool("bun", "ts-runtime", {"kind": "path"}, ["/opt/bun"])
        finder = FakeToolFinder({"ts-runtime": bun})
        self.assertEqual(board_engine.converter_command(None, own, finder.find), ["/opt/bun", "run", str(own)])
        self.assertEqual(finder.asked[0][0], "ts-runtime")

    def test_the_converter_the_list_names_is_the_one_that_runs(self):
        from spark.records import tool_finder
        swapped = tool_finder.Tool("my-conv", "diagram-converter", {"kind": "path"}, ["/opt/my-conv"])
        node = tool_finder.Tool("node", "js-runtime", {"kind": "path"}, ["/opt/node"])
        bundled = tool_finder.Tool("circuit-to-wokwi", "diagram-converter", {"kind": "bundled"},
                                   ["/plugin/converter.mjs"])
        self.assertEqual(board_engine.converter_command(None, None, FakeToolFinder({"diagram-converter": swapped, "js-runtime": node}).find),
                         ["/opt/my-conv"])
        self.assertEqual(board_engine.converter_command(None, None, FakeToolFinder({"diagram-converter": bundled, "js-runtime": node}).find),
                         ["/opt/node", "/plugin/converter.mjs"])

class TheConverterShipsAsOneFileTest(unittest.TestCase):
    """B10 / P82: an installed spark has no node_modules in tools/circuit-to-wokwi, so the converter ships built."""

    BUNDLE = ROOT / "tools" / "circuit-to-wokwi" / "dist" / "converter.mjs"

    def test_the_bundle_is_built_from_the_sources_as_they_are(self):
        import hashlib
        folder = ROOT / "tools" / "circuit-to-wokwi"
        sources = [folder / "cli.ts"] + sorted((folder / "lib").rglob("*.ts"))
        digest = hashlib.sha256(b"".join(path.read_bytes() for path in sources)).hexdigest()
        self.assertEqual((folder / "dist" / "converter.sources.sha256").read_text().strip(), digest,
                         "the converter changed and the bundle was not rebuilt: sh tools/circuit-to-wokwi/bundle.sh")

    def test_the_notices_name_every_package_the_bundle_holds_P2110(self):
        import re
        held = set(re.findall(r"^// node_modules/((?:@[^/\n]+/)?[^/\n]+)/", self.BUNDLE.read_text(), re.MULTILINE))
        notices = (self.BUNDLE.parent / "converter.notices.md").read_text()
        named = set(re.findall(r"^## (\S+) ", notices, re.MULTILINE))
        self.assertTrue(held, "bun marks each bundled file with its node_modules path")
        self.assertEqual(held - named, set(), "the bundle holds code whose license is not in converter.notices.md: sh tools/circuit-to-wokwi/bundle.sh")
        locked = (self.BUNDLE.parent.parent / "bun.lock").read_text()
        for name, version, text in re.findall(r"^## (\S+) (\S+)\n.*?```text\n(.*?)\n```", notices, re.MULTILINE | re.DOTALL):
            self.assertIn('"%s@%s"' % (name, version), locked, "the notice's version is the one bun.lock installs")
            self.assertGreater(len(text.strip()), 100, "%s's notice holds its license text" % name)

    def test_the_bundle_holds_only_the_packages_the_converter_uses(self):
        import re
        held = set(re.findall(r"^// node_modules/((?:@[^/\n]+/)?[^/\n]+)/", self.BUNDLE.read_text(), re.MULTILINE))
        self.assertEqual(held, {"@wokwi/diagram-lint", "circuit-json-to-connectivity-map"},
                         "a package entered or left what spark ships: change this list only on purpose")

    def test_the_bundle_runs_on_node_with_no_node_modules(self):
        import shutil
        import subprocess
        if not shutil.which("node"):
            self.skipTest(NO_NODE)
        alone = Path(tempfile.mkdtemp()) / "converter.mjs"
        shutil.copy(self.BUNDLE, alone)
        done = subprocess.run(["node", str(alone)], capture_output=True, text=True, timeout=60)
        said = done.stdout + done.stderr
        self.assertNotIn("Cannot find package", said)
        self.assertIn("SPARK_BOARD_JSON is not set", said, "it loaded every module and reached its own first check")

    def test_no_node_means_could_not_run_naming_the_install(self):
        from spark.records import tool_finder
        missing = tool_finder.ToolError("js-runtime (node) is not installed — install: brew install node",
                                          code="tool_missing")
        stage = board_engine.converter_stage_problem(Path(tempfile.mkdtemp()), find_tool=FakeToolFinder({"diagram-converter": missing}).find)
        self.assertEqual(stage.status, check_spine.COULD_NOT_RUN)
        self.assertIn("brew install node", stage.detail)

    def test_the_converter_present_and_node_missing_is_could_not_run(self):
        from spark.records import tool_finder
        real = tool_finder.find

        no_node = FakeToolFinder({"js-runtime": tool_finder.ToolError("js-runtime (node) is not installed — install: brew install node",
                                                                      code="tool_missing")}, fall_back=real)
        stage = board_engine.converter_stage_problem(Path(tempfile.mkdtemp()), find_tool=no_node.find)
        self.assertIsNotNone(stage, "the bundle is here and Node is not: the converter cannot run")
        self.assertIn("brew install node", stage.detail)

    def test_the_plugin_s_converter_is_the_bundle(self):
        from spark.records import tool_finder
        self.assertEqual(tool_finder.find("diagram-converter", None, Path(tempfile.mkdtemp()) / "absent.json").command,
                         [str(self.BUNDLE)])


class ABuildThatRunsEndToEndIsRecordedTest(unittest.TestCase):
    """P97 (§5.7, §8 T): when the chain runs end to end for a project on the person's list, the history says it was built."""

    def setUp(self):
        self.home, self.project = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp()) / "plant-alarm"
        (self.project / ".spark").mkdir(parents=True)
        (self.project / "requirements.json").write_text(json.dumps({"board": "firebeetle2-esp32s3", "parts": ["tactile-button"]}))
        (self.home / "projects.json").write_text(json.dumps({"plant-alarm": str(self.project.resolve())}))
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": str(self.home)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def spine(self, last):
        stages = [stage(name, check_spine.OK) for name in ("board", "schematic", "footprint", "build")] + [stage("simulation", last)]
        with mock.patch.object(requirements_build, "BuildService", FakeBuildService(lambda *_, **__: stages)), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            check_spine.main([str(self.project / "requirements.json")])
        path = self.home / "history.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.is_file() else []

    def answer(self, argv=None):
        """What `check_spine.main` returned and said, stdout then stderr, for a chain whose every stage ended ok."""
        stages = [stage(name, check_spine.OK) for name in ("board", "schematic", "footprint", "build", "simulation")]
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(requirements_build, "BuildService", FakeBuildService(lambda *_, **__: stages)), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = check_spine.main([str(self.project / "requirements.json")] if argv is None else argv)
        return code, out.getvalue(), err.getvalue()

    def meanwhile(self, happens):
        """The history after `check_spine.main` on the person's file, whose chain ends ok and, while it builds, has `happens()` happen."""
        stages = [stage(name, check_spine.OK) for name in ("board", "schematic", "footprint", "build", "simulation")]

        def build(*_, **__):
            happens()
            return stages
        with mock.patch.object(requirements_build, "BuildService", FakeBuildService(build)), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            check_spine.main([str(self.project / "requirements.json")])
        path = self.home / "history.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.is_file() else []

    @staticmethod
    def digest_of(record, facts):
        """The sha256 of the facts of a record, written out here as the history means it (§5.7) rather than asked of parts.py."""
        shown = {key: record[key] for key in facts if key in record}
        return hashlib.sha256(json.dumps(shown, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

    def test_a_chain_that_runs_end_to_end_is_recorded_once_with_each_digest(self):
        self.spine(check_spine.OK)
        built = self.spine(check_spine.OK)
        self.assertEqual([(e["event"], e["project"], e["board"]["id"], [p["id"] for p in e["parts"]]) for e in built],
                         [("built", "plant-alarm", "firebeetle2-esp32s3", ["tactile-button"])])
        self.assertEqual((len(built[0]["board"]["digest"]), len(built[0]["parts"][0]["digest"])), (64, 64))

    def test_a_chain_that_did_not_run_end_to_end_records_nothing(self):
        self.assertEqual(self.spine(check_spine.COULD_NOT_RUN), [])

    def test_each_digest_is_of_the_facts_a_build_reads(self):
        board = json.loads((ROOT / "boards" / "firebeetle2-esp32s3.json").read_text())
        button = json.loads((ROOT / "parts" / "tactile-button.json").read_text())
        built = self.spine(check_spine.OK)[0]
        handed = loader.firmware_pulls(button, board)  # P204: the part as the chain was handed it, on this board
        self.assertEqual((built["board"]["digest"], built["parts"][0]["digest"]),
                         (self.digest_of(board, ("pins", "power_pads", "physical")),
                          self.digest_of(handed, ("needs", "power", "unused_pins", "pin_order", "footprint", "host_parts"))))

    def test_what_the_chain_was_handed_is_what_is_recorded_not_what_the_file_became_meanwhile(self):
        def the_person_edits_the_file():
            (self.project / "requirements.json").write_text(json.dumps({"board": "firebeetle2-esp32s3", "parts": ["l9110s-module"]}))
        built = self.meanwhile(the_person_edits_the_file)
        self.assertEqual([[p["id"] for p in e["parts"]] for e in built], [["tactile-button"]])

    def test_the_facts_recorded_are_those_the_chain_was_handed_not_those_a_record_became_meanwhile(self):
        def the_person_edits_a_record():
            record = json.loads((ROOT / "parts" / "tactile-button.json").read_text())
            record["footprint"] = "pushbutton_id1.2_od2"  # a fact the board's choice of pull-up does not touch (P204)
            (self.project / "parts").mkdir()
            (self.project / "parts" / "tactile-button.json").write_text(json.dumps(record))
        built = self.meanwhile(the_person_edits_a_record)
        button = json.loads((ROOT / "parts" / "tactile-button.json").read_text())
        board = json.loads((ROOT / "boards" / "firebeetle2-esp32s3.json").read_text())
        self.assertEqual([e["parts"][0]["digest"] for e in built],
                         [self.digest_of(loader.firmware_pulls(button, board),
                                         ("needs", "power", "unused_pins", "pin_order", "footprint", "host_parts"))])

    def test_a_design_that_cannot_be_loaded_records_nothing_and_breaks_nothing(self):
        (self.project / "requirements.json").write_text(json.dumps({"board": "firebeetle2-esp32s3", "parts": ["no-such-part"]}))
        code, said, _ = self.answer()
        self.assertEqual((code, "the chain runs end to end" in said, (self.home / "history.jsonl").exists()), (0, True, False))
        (self.project / "requirements.json").write_text(json.dumps({"board": "firebeetle2-esp32s3", "parts": ["tactile-button"]}))
        with mock.patch.object(requirements_build.loader, "load", side_effect=TypeError("a record of a shape nobody foresaw")):
            code, said, _ = self.answer()
        self.assertEqual((code, "the chain runs end to end" in said, (self.home / "history.jsonl").exists()), (0, True, False))

    def test_a_project_that_is_not_on_the_list_keeps_no_history(self):
        (self.home / "projects.json").write_text("{}")
        self.assertEqual(self.spine(check_spine.OK), [])

    def test_the_reference_design_has_no_project_and_records_nothing(self):
        # even when the person listed the plugin's own folder, which a design with no file is built from
        (self.home / "projects.json").write_text(json.dumps({"spark": str(ROOT)}))
        code, said, _ = self.answer(argv=[])
        self.assertEqual((code, "the chain runs end to end" in said, (self.home / "history.jsonl").exists()), (0, True, False))

    def test_a_design_built_from_the_plugin_s_library_is_recorded_for_no_project(self):
        # even when the person listed the plugin's own folder: a file in no project is built from it, and belongs to nobody
        alone = Path(tempfile.mkdtemp()) / "requirements.json"
        alone.write_text(json.dumps({"board": "firebeetle2-esp32s3", "parts": ["tactile-button"]}))
        (self.home / "projects.json").write_text(json.dumps({"spark": str(ROOT)}))
        code, _, _ = self.answer(argv=[str(alone)])
        self.assertEqual((code, (self.home / "history.jsonl").exists()), (0, False))

    def test_the_line_waits_while_another_holds_the_store(self):
        loaded = loader.load(self.project / "requirements.json", self.project)
        recorder = threading.Thread(target=part_facts.note_built, args=(loaded,))
        with store.locked():
            recorder.start()
            time.sleep(0.5)
            self.assertFalse((self.home / "history.jsonl").exists(), "it wrote while another held the store")
        recorder.join(timeout=60)
        self.assertEqual(len((self.home / "history.jsonl").read_text().splitlines()), 1)

    def test_a_history_that_cannot_be_kept_does_not_hide_the_verdict(self):
        (self.home / "history.jsonl").write_text("this is not an event\n")
        code, said, complained = self.answer()
        self.assertEqual((code, "the chain runs end to end" in said), (0, True))
        self.assertIn("history.jsonl line 1 is not a history event", complained)

    def test_whatever_stops_the_recording_the_verdict_stands_and_the_reason_is_said(self):
        for refusal in (store.StoreError("the projects list is not JSON", code="record_file_broken"), OSError("the disk is full")):
            with self.subTest(refusal=refusal), mock.patch.object(requirements_build.part_facts, "note_built", side_effect=refusal):
                code, said, complained = self.answer()
                self.assertEqual((code, "the chain runs end to end" in said), (0, True))
                self.assertIn(str(refusal), complained)


    def test_a_reason_with_a_carriage_return_and_an_override_shows_as_question_marks_on_stderr(self):
        # P423: every text print of the script goes through guard_lines
        with mock.patch.object(requirements_build.part_facts, "note_built", side_effect=OSError("full\u202e\rdisk")):
            _, _, complained = self.answer()
        self.assertIn("  the build was not recorded in your history: full??disk\n", complained)


class ARequirementsBuildServiceTest(unittest.TestCase):
    """P783 PR 3: `requirements_build.RequirementsBuildService` is check_spine's whole run, given a fake BuildService
    (no patch): a refused file is one requirements stage and makes no work folder, a build past its limit and a crash
    are each one stage that could not run with its code, and a history it cannot keep is one line given to
    `add_diagnostics` (P938)."""

    def setUp(self):
        self.home, self.project = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp()) / "plant-alarm"
        (self.project / ".spark").mkdir(parents=True)
        self.requirements = self.project / "requirements.json"
        self.requirements.write_text(json.dumps({"board": "firebeetle2-esp32s3", "parts": ["tactile-button"]}))
        (self.home / "projects.json").write_text(json.dumps({"plant-alarm": str(self.project.resolve())}))
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": str(self.home)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_with(self, build):
        """(the RequirementsBuildResult of the person's file over a fake BuildService whose build is `build`, the lines it
        gave `add_diagnostics`); its work folder removed after."""
        added = []
        run = requirements_build.RequirementsBuildService(FakeBuildService(build)).build(self.requirements, add_diagnostics=added.extend)
        if run.workdir is not None:
            self.addCleanup(shutil.rmtree, run.workdir, True)
        return run, added

    def test_a_refused_file_reports_only_the_requirements_begin(self):  # P1700
        self.requirements.write_text("{not json")
        reported = []
        requirements_build.RequirementsBuildService(FakeBuildService(lambda *_, **__: self.fail("the build ran"))).build(
            self.requirements, add_diagnostics=[].extend, report=reported.append)
        self.assertEqual([(event.kind, event.code) for event in reported], [("begin", "requirements")])

    def test_the_report_reaches_the_build_service_after_the_requirements_begin(self):  # P1700
        reported, fake = [], FakeBuildService(lambda *_, **__: [])
        run = requirements_build.RequirementsBuildService(fake).build(self.requirements, add_diagnostics=[].extend, report=reported.append)
        self.addCleanup(shutil.rmtree, run.workdir, True)
        self.assertEqual([event.code for event in reported], ["requirements"])
        self.assertIsNotNone(fake.report)
        fake.report(Event.begin("board"))  # what BuildService does next, through the callable it was given
        self.assertEqual([event.code for event in reported], ["requirements", "board"])

    def test_a_refused_file_is_one_requirements_stage_with_its_code_and_no_work_folder(self):
        self.requirements.write_text("{not json")
        folders = set(Path(tempfile.gettempdir()).glob("spark-spine-*"))
        run, added = self.run_with(lambda *_, **__: self.fail("the build ran on a refused file"))
        self.assertEqual([(stage.name, stage.status) for stage in run.stages], [("requirements", "could-not-run")])
        self.assertTrue(run.stages[0].code)
        self.assertEqual((run.workdir, run.requirements, run.toolchain, added), (None, None, None, []))
        self.assertEqual(set(Path(tempfile.gettempdir()).glob("spark-spine-*")), folders)

    def test_a_build_past_its_limit_is_stage_timed_out(self):
        def late(*_, **__):
            raise subprocess.TimeoutExpired(["/x/node_modules/.bin/tsci", "build"], 900)
        run, _ = self.run_with(late)
        self.assertEqual([(stage.name, stage.status, stage.code) for stage in run.stages], [("build", "could-not-run", "stage_timed_out")])
        self.assertIn("`tsci build` did not finish in 900s", run.stages[0].detail)
        self.assertTrue(run.workdir.is_dir())

    def test_any_other_exception_is_stage_crashed(self):
        def broken(*_, **__):
            raise ValueError("a fault of its own")
        run, _ = self.run_with(broken)
        self.assertEqual([(stage.name, stage.status, stage.code, stage.detail) for stage in run.stages],
                         [("check_spine", "could-not-run", "stage_crashed", "ValueError: a fault of its own")])

    def test_a_history_it_cannot_keep_is_one_diagnostics_line(self):
        (self.home / "history.jsonl").write_text("this is not an event\n")
        stages = [stage(name, check_spine.OK) for name in ("board", "schematic", "footprint", "build", "simulation")]
        run, added = self.run_with(lambda *_, **__: stages)
        self.assertEqual(run.stages, stages)
        self.assertEqual(len(added), 1)
        self.assertTrue(added[0].startswith("  the build was not recorded in your history: "), added)
        self.assertIn("history.jsonl line 1 is not a history event", added[0])

    def test_a_crash_in_the_history_note_keeps_the_firmware_line_ahead_of_the_traceback(self):
        # P938: the service's own lines reached the core only when it returned, so a crash partway lost them
        sim = Path(tempfile.mkdtemp()) / "sim"
        sim.mkdir()
        (sim / "wokwi.toml").write_text("[wokwi]\nversion = 1\nfirmware = 3\n")
        stages = [stage(name, check_spine.OK) for name in ("board", "schematic", "footprint", "build", "simulation")]

        def a_build_that_simulated(requirements, workdir, **_):
            (workdir / "sim").mkdir()
            (workdir / "sim" / "wokwi.toml").write_text("[wokwi]\n")
            return stages

        def broken(design):
            raise RuntimeError("the history broke")
        service = requirements_build.RequirementsBuildService(FakeBuildService(a_build_that_simulated), note_built=broken)
        values = {"requirements": str(self.requirements), "keep": None, "sim_dir": str(sim), "firmware": None}
        result = run_operation(build_board.BuildBoard(service), values, FakeOutsideWorld())
        self.assertEqual(list(result.diagnostics[:2]), [
            "  sim/wokwi.toml line 3 names the firmware in a form spark cannot read. The rebuild wrote it again with no image "
            "named, and a scenario run then names the default one.", "build-board: crashed, RuntimeError"])

    def test_a_crash_after_the_work_folder_is_made_leaves_no_work_folder(self):
        # P939: BuildBoard removes a folder the service returned, never one it raised past
        def broken(design):
            raise RuntimeError("the history broke")
        stages = [stage(name, check_spine.OK) for name in ("board", "schematic", "footprint", "build", "simulation")]
        folders = set(Path(tempfile.gettempdir()).glob("spark-spine-*"))
        service = requirements_build.RequirementsBuildService(FakeBuildService(lambda *_, **__: stages), note_built=broken)
        with self.assertRaises(RuntimeError):
            service.build(self.requirements, add_diagnostics=[].extend)
        self.assertEqual(set(Path(tempfile.gettempdir()).glob("spark-spine-*")), folders)

    def test_a_working_directory_that_is_gone_leaves_no_work_folder(self):
        # P939: the reference design's toolchain is looked up from the working directory after the folder is made, and
        # a deleted one raises an OSError for every user, root too
        self.addCleanup(os.chdir, os.getcwd())
        gone = Path(tempfile.mkdtemp())
        os.chdir(gone)
        gone.rmdir()
        folders = set(Path(tempfile.gettempdir()).glob("spark-spine-*"))
        service = requirements_build.RequirementsBuildService(FakeBuildService(lambda *_, **__: self.fail("the build ran")))
        with self.assertRaises(FileNotFoundError):
            service.build(add_diagnostics=[].extend)
        self.assertEqual(set(Path(tempfile.gettempdir()).glob("spark-spine-*")), folders)


class ALoadAcrossAPairNeedsNoGroundTest(unittest.TestCase):
    """
    C-3 (the council on PR #98): a speaker terminal sits across the amplifier's bridged output — its return is the pair's
    other side, and a ground on either pin would short the amplifier. It is asked what a two-terminal passive is asked, that
    neither end dangles, and not whether it reaches ground.
    """

    @staticmethod
    def circuit(*, both_ends=True):
        elements = [
            {"type": "source_net", "source_net_id": "n_gnd", "name": "GND"},
            {"type": "source_net", "source_net_id": "n_p", "name": "SPEAKER_P"},
            {"type": "source_net", "source_net_id": "n_n", "name": "SPEAKER_N"},
            {"type": "source_component", "source_component_id": "c_amp", "name": "Amp"},
            {"type": "source_component", "source_component_id": "c_spk", "name": "SpeakerTerminal"},
            {"type": "source_port", "source_port_id": "p_amp_gnd", "source_component_id": "c_amp", "name": "GND"},
            {"type": "source_port", "source_port_id": "p_amp_p", "source_component_id": "c_amp", "name": "SPK_P"},
            {"type": "source_port", "source_port_id": "p_amp_n", "source_component_id": "c_amp", "name": "SPK_N"},
            {"type": "source_port", "source_port_id": "p_spk_p", "source_component_id": "c_spk", "name": "SPK_P"},
            {"type": "source_port", "source_port_id": "p_spk_n", "source_component_id": "c_spk", "name": "SPK_N"},
            {"type": "source_trace", "source_trace_id": "t1", "connected_source_port_ids": ["p_amp_gnd"], "connected_source_net_ids": ["n_gnd"]},
            {"type": "source_trace", "source_trace_id": "t2", "connected_source_port_ids": ["p_amp_p", "p_spk_p"], "connected_source_net_ids": ["n_p"]},
            {"type": "source_trace", "source_trace_id": "t3", "connected_source_port_ids": ["p_amp_n"], "connected_source_net_ids": ["n_n"]}]
        if both_ends:
            elements.append({"type": "source_trace", "source_trace_id": "t4", "connected_source_port_ids": ["p_spk_n"],
                             "connected_source_net_ids": ["n_n"]})
        return elements

    def test_a_terminal_across_a_pair_is_asked_only_whether_an_end_dangles(self):
        self.assertEqual(build_service.islands_in(self.circuit()), ["SpeakerTerminal reaches no ground"])
        self.assertEqual(build_service.islands_in(self.circuit(), across=("SpeakerTerminal",)), [])
        self.assertEqual(build_service.islands_in(self.circuit(both_ends=False), across=("SpeakerTerminal",)),
                         ["SpeakerTerminal.SPK_N (a terminal connected to nothing)"])

    def test_the_build_stage_hands_the_loads_across_a_pair_to_the_island_check(self):
        root = Path(tempfile.mkdtemp())
        workdir = root / "work"
        workdir.mkdir()
        requirements = {"board": "firebeetle2-esp32s3", "parts": ["max98357a-dfr0954", "speaker-terminal"]}
        (workdir / "requirements.json").write_text(json.dumps(requirements))
        with mock.patch.object(build_service, "islands_in", return_value=[]) as islands:
            build_stages(requirements, workdir, toolchain=fake_tsci(root, "true"), from_library=True)
        self.assertEqual(islands.call_args.kwargs["across"], ["SpeakerTerminal"])


class AButtonBetweenAPinAndARailNeedsNoGroundTest(unittest.TestCase):
    """
    P1026 (#1501): the active-high wake button that the tactile-button record recommends, B to 3V3 and a 10 k pull-down on A,
    stopped the build with "WakeButton reaches no ground". Its return is its other pin, as a pull-up's is. The `pushbutton`
    footprint gives it four ports, so it cannot be asked the passive question: pin3 and pin4 are on nothing.
    """

    @staticmethod
    def circuit(*, ground_the_mcu=True):
        elements = [
            {"type": "source_net", "source_net_id": "n_gnd", "name": "GND"},
            {"type": "source_net", "source_net_id": "n_v33", "name": "V33"},
            {"type": "source_component", "source_component_id": "c_mcu", "name": "Mcu"},
            {"type": "source_component", "source_component_id": "c_btn", "name": "WakeButton"},
            {"type": "source_component", "source_component_id": "c_r", "name": "WakeButtonPulldownA", "ftype": "simple_resistor"},
            {"type": "source_port", "source_port_id": "p_mcu_a5", "source_component_id": "c_mcu", "name": "A5"},
            {"type": "source_port", "source_port_id": "p_mcu_gnd", "source_component_id": "c_mcu", "name": "GND"},
            {"type": "source_port", "source_port_id": "p_mcu_3v3", "source_component_id": "c_mcu", "name": "3V3"}]
        elements += [{"type": "source_port", "source_port_id": "p_btn_" + name, "source_component_id": "c_btn", "name": name}
                     for name in ("A", "B", "pin3", "pin4")]
        elements += [{"type": "source_port", "source_port_id": "p_r" + name[-1], "source_component_id": "c_r", "name": name}
                     for name in ("pin1", "pin2")]
        elements += [
            {"type": "source_trace", "source_trace_id": "t1", "connected_source_port_ids": ["p_mcu_a5", "p_btn_A", "p_r1"],
             "connected_source_net_ids": []},
            {"type": "source_trace", "source_trace_id": "t2", "connected_source_port_ids": ["p_btn_B", "p_mcu_3v3"],
             "connected_source_net_ids": ["n_v33"]},
            {"type": "source_trace", "source_trace_id": "t3", "connected_source_port_ids": ["p_r2"], "connected_source_net_ids": ["n_gnd"]}]
        if ground_the_mcu:
            elements.append({"type": "source_trace", "source_trace_id": "t4", "connected_source_port_ids": ["p_mcu_gnd"],
                             "connected_source_net_ids": ["n_gnd"]})
        return elements

    def test_a_button_named_as_having_no_ground_pin_is_not_asked_for_one(self):
        self.assertEqual(build_service.islands_in(self.circuit()), ["WakeButton reaches no ground"])
        self.assertEqual(build_service.islands_in(self.circuit(), no_own_ground=("WakeButton",)), [])

    def test_the_mcu_is_still_asked_for_its_ground(self):
        self.assertEqual(build_service.islands_in(self.circuit(ground_the_mcu=False), no_own_ground=("WakeButton",)),
                         ["Mcu reaches no ground"])

    def test_the_active_high_wake_button_passes_the_build_stage(self):
        root = Path(tempfile.mkdtemp())
        project = root / "project"
        (project / ".spark").mkdir(parents=True)
        (project / "parts").mkdir()
        button = json.loads((ROOT / "parts" / "tactile-button.json").read_text())
        button["id"] = "wake-button"
        button["power"] = [dict(button["power"][0], rail="logic")]
        pulldown = dict(button["host_parts"][0], kind="pulldown")
        pulldown.pop("internal_will_do")  # P204 refuses it on a pull-down
        button["host_parts"] = [pulldown]
        (project / "parts" / "wake-button.json").write_text(json.dumps(button, indent=2))
        requirements = {"board": "firebeetle2-esp32s3", "parts": ["wake-button"]}
        (project / "requirements.json").write_text(json.dumps(requirements))
        circuit = self.circuit() + [{"type": "pcb_trace", "pcb_trace_id": "pt1"}]
        stages = build_stages(requirements, project, toolchain=fake_tsci(root, "true", circuit), project=project)
        built = next(stage for stage in stages if stage.name == "build")
        self.assertNotEqual(built.code, "part_stranded", built.detail)


class TheAmplifierAloneTest(unittest.TestCase):
    """
    P864 (#1230): the DFR0954 alone, with no speaker terminal. The circuit of its build is the amplifier fixture's real build
    cut by hand (`fakes.amplifier_alone`), and `fake_tsci` routes nothing: a real tscircuit build of the amplifier alone is not
    proved here, so these tests read the schematic stage and the cut circuit, never the build's exit.
    """

    REQUIREMENTS = {"board": "firebeetle2-esp32s3", "parts": ["max98357a-dfr0954"]}

    def cut_circuit(self):
        return amplifier_alone(json.loads((ROOT / "tests" / "data" / "breadboard" / "amplifier" / "dist" / "board" / "circuit.json").read_text()))

    def test_the_schematic_stage_writes_no_speaker_trace_and_no_note_for_the_amplifier_alone(self):
        root = Path(tempfile.mkdtemp())
        workdir = root / "work"
        workdir.mkdir()
        (workdir / "requirements.json").write_text(json.dumps(self.REQUIREMENTS))
        stages = build_stages(self.REQUIREMENTS, workdir, toolchain=fake_tsci(root, "true", self.cut_circuit()), from_library=True)
        self.assertEqual([(s.name, s.status) for s in stages if s.name in ("schematic", "schematic-notes")], [("schematic", check_spine.OK)])
        self.assertNotIn("net.SPEAKER", (workdir / "board.tsx").read_text())

    def test_the_cut_circuit_strands_no_chip(self):
        # a pin: the island check finds nothing in the cut circuit on main as well
        self.assertEqual(build_service.islands_in(self.cut_circuit()), [])


class TheVerdictSaysWhatIsNotOnTheBoardTest(unittest.TestCase):
    """C-2 (the PO, 2026-10-08): "the chain runs end to end" never stands alone over needs the requirements file left off the
    board — `--requirements` writes them into the file (`unserved`), and the closing line reads them from there."""

    UNSERVED = [{"need": "soil", "why": "no pick", "picks": []}, {"need": "smell", "why": "a gap", "picks": []},
                {"need": "battery", "why": "no record", "picks": ["lipo", "spare-lipo"]}]

    def answer(self, requirements, *flags):
        path = Path(tempfile.mkdtemp()) / "requirements.json"
        path.write_text(json.dumps(requirements))
        stages = [stage(name, check_spine.OK) for name in ("board", "schematic", "footprint", "build", "simulation")]
        out = io.StringIO()
        with mock.patch.object(requirements_build, "BuildService", FakeBuildService(lambda *_, **__: stages)), contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(io.StringIO()):
            code = check_spine.main([str(path)] + list(flags))
        return code, out.getvalue()

    def test_needs_the_file_leaves_off_the_board_are_said_on_the_verdict_s_line(self):
        code, said = self.answer({"board": "firebeetle2-esp32s3", "parts": ["tactile-button"], "unserved": self.UNSERVED})
        self.assertEqual(code, 0)
        self.assertTrue(said.endswith("  the chain runs end to end — but not every need is on the board: soil (no pick), smell (a gap), "
                                      "battery (no record: lipo, spare-lipo)\n"), said)

    def test_with_json_the_needs_left_off_are_part_of_the_answer(self):
        code, said = self.answer({"board": "firebeetle2-esp32s3", "parts": ["tactile-button"], "unserved": self.UNSERVED}, "--json")
        self.assertEqual((code, json.loads(said)["unserved"]), (0, self.UNSERVED))
        self.assertEqual(json.loads(said)["left_off"], ["soil (no pick)", "smell (a gap)", "battery (no record: lipo, spare-lipo)"])  # P1732: the CLI's words

    def test_a_need_with_an_override_and_a_carriage_return_shows_as_question_marks_and_the_json_keeps_it(self):
        # P423: the verdict's text goes through guard_lines (its own newlines stay); --json carries the raw text
        unserved = [{"need": "soil\u202e\rx", "why": "no pick", "picks": []}]
        requirements = {"board": "firebeetle2-esp32s3", "parts": ["tactile-button"], "unserved": unserved}
        code, said = self.answer(requirements)
        self.assertEqual(code, 0)
        self.assertTrue(said.endswith("  the chain runs end to end — but not every need is on the board: soil??x (no pick)\n"), said)
        self.assertEqual(json.loads(self.answer(requirements, "--json")[1])["unserved"], unserved)

    def test_a_kept_line_with_an_override_shows_as_a_question_mark_on_stderr(self):
        stages = [stage("board", check_spine.OK)]
        args = argparse.Namespace(keep="kept", json=False, requirements=None, sim_dir=None)
        err = io.StringIO()
        with mock.patch.object(kept_files, "_kept", return_value=[{"file": "f", "did": "wrote", "why": "w", "line": "wrote a\u202eb"}]), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            run_build_board(stages, args, workdir=Path(tempfile.mkdtemp()))
        self.assertEqual(err.getvalue(), "  wrote a?b\n")

    def test_a_file_that_leaves_nothing_off_says_the_verdict_alone(self):
        for requirements in ({"board": "firebeetle2-esp32s3", "parts": ["tactile-button"]},
                             {"board": "firebeetle2-esp32s3", "parts": ["tactile-button"], "unserved": []}):
            with self.subTest(requirements=requirements):
                code, said = self.answer(requirements)
                self.assertTrue(said.endswith("\n  the chain runs end to end\n"), said)
                self.assertNotIn("unserved", json.loads(self.answer(requirements, "--json")[1]))


class TheVerdictNamesNoStepOfItsOwnTest(unittest.TestCase):
    """P1292 (it reverses P517, #713): a build that reaches ok in a project without --keep names no step of its own. With
    --keep, check_spine's follow-up names the steps of `flow.py show` (test_flow's TheFollowUpTest)."""

    def answer(self, stages, json_out=False):
        """(the exit code, the printed text) of a build of `stages` in a new project, without --keep."""
        project = (Path(tempfile.mkdtemp()) / "lamp").resolve()
        (project / ".spark").mkdir(parents=True)
        args = argparse.Namespace(keep=None, json=json_out, requirements=str(project / "requirements.json"), sim_dir=None)
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = run_build_board(stages, args)
        return code, out.getvalue()

    def ok(self):
        return [stage(name, check_spine.OK) for name in ("board", "schematic", "footprint", "build", "simulation")]

    def test_with_json_an_ok_build_in_a_project_has_no_next_key(self):
        code, said = self.answer(self.ok(), True)
        self.assertEqual(code, 0)
        self.assertNotIn("next", json.loads(said))

    def test_the_text_ends_with_the_verdict_and_no_next_line(self):
        _, said = self.answer(self.ok())
        self.assertNotIn("  next: ", said)
        self.assertEqual(said.rstrip("\n").split("\n")[-1], "  the chain runs end to end")

    def test_a_problem_and_a_could_not_run_name_no_step(self):
        for label, stages in (("problem", [stage("build", check_spine.PROBLEMS)]),
                              ("could not run", [stage("build", check_spine.COULD_NOT_RUN)])):
            with self.subTest(label):
                self.assertNotIn("next", json.loads(self.answer(stages, True)[1]))
                self.assertNotIn("  next: ", self.answer(stages)[1])


class ARebuildMergesIntoTheKeptDiagramTest(unittest.TestCase):
    """P482 (#661): the build copies the kept sim/diagram.json in before the converter, whose merge keeps the person's edits."""
    FIXTURE = ROOT / "tests" / "data" / "breadboard" / "button-light"

    def build(self, into):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            check_spine.main([str(self.FIXTURE / "requirements.json"), "--keep", str(into)])
        return out.getvalue()

    @test_converter.needs_node

    @needs_tsci
    def test_a_second_build_keeps_a_moved_part_a_hand_added_part_and_its_wire(self):
        into = Path(tempfile.mkdtemp()) / "project"
        first = self.build(into)
        self.assertNotIn("kept from your diagram", first)
        path = into / "sim" / "diagram.json"
        diagram = json.loads(path.read_text())
        diagram["parts"][1]["left"] = 999
        diagram["parts"].append({"type": "wokwi-gnd", "id": "mine", "top": 5, "left": 6, "attrs": {"handAdded": "true"}})
        diagram["connections"].append(["mine:GND", "mcu:GND.3", "red", []])
        path.write_text(json.dumps(diagram))
        second = self.build(into)
        again = json.loads(path.read_text())
        self.assertEqual({part["id"]: part["left"] for part in again["parts"]}["tactilebutton"], 999)
        self.assertIn("mine", [part["id"] for part in again["parts"]])
        self.assertIn(["mine:GND", "mcu:GND.3", "red", []], again["connections"])
        self.assertIn("kept from your diagram: ", second)
        self.assertIn("hand-added: mine", second)

    @test_converter.needs_node

    @needs_tsci
    def test_a_hand_added_led_passes_and_an_unwired_one_is_a_warning(self):
        # P497: the linter knows wokwi-led's attributes, not the handAdded mark, and warns on a part in no wire
        into = Path(tempfile.mkdtemp()) / "project"
        self.build(into)
        path = into / "sim" / "diagram.json"
        diagram = json.loads(path.read_text())
        for name, top in (("wired", 5), ("lone", 6)):
            diagram["parts"].append({"type": "wokwi-led", "id": name, "top": top, "left": 6, "attrs": {"handAdded": "true"}})
        diagram["connections"] += [["wired:A", "mcu:4", "green", []], ["wired:C", "mcu:GND.3", "black", []]]
        path.write_text(json.dumps(diagram))
        second = self.build(into)
        again = json.loads(path.read_text())
        self.assertEqual([part["id"] for part in again["parts"] if part["id"] in ("wired", "lone")], ["wired", "lone"])
        self.assertIn("hand-added: wired, lone", second)
        self.assertIn("lone was added by hand and has no wire yet. It stays in the diagram.", second)
        self.assertNotIn("wired was added by hand and has no wire yet", second)
        self.assertNotIn("no diagram was produced", second)

    @test_converter.needs_node

    @needs_tsci
    def test_a_failing_rebuild_prints_no_hand_added_warning(self):
        # P497: a blocking problem (a misspelt attribute) beside an unwired hand-added part: the build stops and warns nothing
        into = Path(tempfile.mkdtemp()) / "project"
        self.build(into)
        path = into / "sim" / "diagram.json"
        diagram = json.loads(path.read_text())
        diagram["parts"].append({"type": "wokwi-led", "id": "lone", "top": 6, "left": 6, "attrs": {"handAdded": "true", "colr": "red"}})
        path.write_text(json.dumps(diagram))
        second = self.build(into)
        self.assertIn("colr", second)
        self.assertNotIn("was added by hand and has no wire yet", second)

    @test_converter.needs_node

    @needs_tsci
    def test_a_full_build_on_a_board_heard_without_wires_gives_no_serial_warning(self):
        # P468: the XIAO's Wokwi part has no TX and RX, so its diagram gets no $serialMonitor wires, and its record says a
        # run heard it without them
        folder = Path(tempfile.mkdtemp())
        (folder / "requirements.json").write_text('{"board": "xiao-esp32-c6", "parts": ["tactile-button", "led-red-5mm"]}')
        into, out = folder / "project", io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            check_spine.main([str(folder / "requirements.json"), "--keep", str(into)])
        said = out.getvalue()
        wires = json.loads((into / "sim" / "diagram.json").read_text())["connections"]
        self.assertFalse([wire for wire in wires if any(str(end).startswith("$serialMonitor") for end in wire[:2])])
        self.assertNotIn("no serial monitor", said)

    def test_a_converter_that_fails_beside_a_copied_diagram_fails_the_stage(self):
        requirements = json.loads((self.FIXTURE / "requirements.json").read_text())
        workdir = Path(tempfile.mkdtemp())
        (workdir / "requirements.json").write_text(json.dumps(requirements))
        (workdir / "kept-diagram.json").write_text('{"parts": [], "connections": []}')
        broken = subprocess.CompletedProcess([], 1, "", "converter exploded")
        real = subprocess.run
        self.addCleanup(setattr, requirements_build.subprocess, "run", real)
        requirements_build.subprocess.run = lambda command, *rest, **named: broken if "--circuit" in command else real(command, *rest, **named)
        # P723: a fake engine, so no real tsci runs on a machine that has one; its circuit passes the build stage (one
        # trace, the MCU grounded and its 3V3 on the net the design feeds it from), and the faked converter is what fails
        circuit = [{"type": "source_net", "source_net_id": "n_gnd", "name": "GND"},
                   {"type": "source_net", "source_net_id": "n_v33", "name": "V33"},
                   {"type": "source_component", "source_component_id": "c_mcu", "name": "Mcu"},
                   {"type": "source_port", "source_port_id": "p_3v3", "source_component_id": "c_mcu", "name": "3V3"},
                   {"type": "source_port", "source_port_id": "p_gnd", "source_component_id": "c_mcu", "name": "GND"},
                   {"type": "source_trace", "source_trace_id": "t1", "connected_source_port_ids": ["p_3v3"], "connected_source_net_ids": ["n_v33"]},
                   {"type": "source_trace", "source_trace_id": "t2", "connected_source_port_ids": ["p_gnd"], "connected_source_net_ids": ["n_gnd"]},
                   {"type": "pcb_trace"}]
        service = build_service.BuildService(FakeTscircuitEngine(circuit=circuit), board_emitter.BoardEmitter(assume_missing_sizes=True))
        stages = service.build(build_service.BuildInputs(requirements, workdir, project=ROOT))
        self.assertEqual((stages[-1].name, stages[-1].status), ("simulation", check_spine.PROBLEMS))
        self.assertIn("no diagram was produced", stages[-1].detail)


# --- MVP ---
class EachStopOfTheBuildCarriesItsCodeTest(unittest.TestCase):
    """P701: every Stage that does not end ok names its code (build_codes, or the design error's own; a skip too, P936), and the sheet's
    `not written` entry carries its code into --json's `kept`. The codes are literals here."""

    #: The code of each way a stage of the build can end that is not ok, by call site: board_engine's
    #: converter_stage_problem and convert, build_service's BuildService and board_alone, requirements_build's
    #: RequirementsBuildService. A code a design error carries is named by the expression that passes it on.
    CODES_IN_ORDER = [
        "tool_missing",
        "stage_timed_out", "converter_lacks_part", "no_diagram",
        "board_unusable", "board_only_with_parts", "no_parts", "broken.code", "refused.code", "stage_crashed",
        "schematic_refused", "schematic_noted", "disagreement.code", "stage_crashed", "tool_missing",
        "file_refused", "tools_list_broken",  # P1058: a tools file the engine lookup cannot read, or no tools list
        "tool_cannot_build", "design_not_built", "stage_timed_out", "part_stranded", "design_not_built", "not_routed",
        "simulation_fact_missing", "diagram_unwired", "every_part_skipped", "chip_not_compiled",
        "board_not_in_wokwi", "pin_not_in_wokwi_part",  # P977: the board with no Wokwi part has its own code; P999: a pin it lacks
        "stand_in_definition_missing",  # P744: a stand-in whose record cites no kept Wokwi definition
        "board_only", "simulation_fact_missing",
        "broken.code", "stage_timed_out", "stage_crashed",
    ]

    def test_each_stage_that_is_not_ok_names_its_code(self):
        """P852: every Stage in scripts/ is made by a definition of `stages.BUILD_STAGES`, whose `ended` raises for an ending
        with no code (P936), so no Stage( call is left outside stages.py; and the table keeps each code the
        call sites passed, the design errors' as the stages a design error can stop."""
        calls = ["%s:%d" % (path.relative_to(ROOT), node.lineno) for path in sorted((ROOT / "scripts").rglob("*.py"))
                 if path.name != "stages.py" for node in ast.walk(ast.parse(path.read_text()))
                 if isinstance(node, ast.Call) and "Stage" in (getattr(node.func, "id", None), getattr(node.func, "attr", None))]
        self.assertEqual(calls, [])
        self.assertEqual({ending.code for definition in BUILD_STAGES for ending in definition.endings if ending.code},
                         {code for code in self.CODES_IN_ORDER if "." not in code})
        self.assertEqual([definition.name for definition in BUILD_STAGES if DESIGN_ERROR in definition.endings],
                         ["requirements", "parts", "schematic", "footprint"])

    def test_a_board_nobody_has_parts_said_twice_and_no_parts_are_caught_with_their_codes(self):
        workdir = Path(tempfile.mkdtemp())
        for requirements, wanted in (({"board": "no-such-board", "parts": ["x"]}, ("board", "board_unusable")),
                                     ({"board": "firebeetle2-esp32s3", "board_only": True, "parts": ["x"]},
                                      ("parts", "board_only_with_parts")),
                                     ({"board": "firebeetle2-esp32s3"}, ("parts", "no_parts")),
                                     ({"board": "firebeetle2-esp32s3", "parts": ["no-such-part"]}, ("parts", "part_unusable"))):
            last = build_stages(requirements, workdir)[-1]
            self.assertEqual((last.name, last.code), wanted, requirements)
        self.assertIsNone(build_stages({"board": "firebeetle2-esp32s3"}, workdir)[0].code)  # the board stage, ok

    def test_a_store_tools_file_that_is_not_json_ends_the_build_with_its_own_code(self):
        # P1058 (#1555): the real path, no patch. The engine lookup reads the store's tools file before it looks for tsci,
        # so this holds with tsci on PATH or without it (the council's H)
        home, workdir = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        (home / "tools.json").write_text('{"tools": ')
        (workdir / "requirements.json").write_text(json.dumps({"board": "firebeetle2-esp32s3", "parts": [
            "l9110s-module", "vl6180x-breakout", "jst-ph-2-power-inlet"]}))
        done = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_spine.py"), str(workdir / "requirements.json"),
                               "--json"], capture_output=True, text=True, env=dict(os.environ, SPARK_HOME=str(home)),
                              cwd=str(workdir), timeout=120)
        self.assertNotIn("Traceback", done.stderr)
        build = json.loads(done.stdout)["stages"][-1]
        self.assertEqual((done.returncode, build["name"], build["status"], build["code"]),
                         (2, "build", "could-not-run", "tools_list_broken"), done.stderr)
        self.assertIn("is not JSON", build["detail"])
        self.assertNotIn("/spark:setup", build["detail"])

    def test_a_sheet_not_written_carries_its_code_into_the_json(self):
        project = Path(tempfile.mkdtemp())
        (project / "requirements.json").write_text(json.dumps({"board": "firebeetle2-esp32s3", "parts": []}))
        built = [Stage("build", check_spine.OK)]
        entry = kept_files.keep_breadboard(project / "requirements.json", project, built)[0]
        self.assertEqual((entry["did"], entry["code"]), ("not written", "file_unusable"))  # no dist/board to record in
        (project / "dist" / "board").mkdir(parents=True)
        entry = kept_files.keep_breadboard(project / "requirements.json", project, built)[0]
        self.assertEqual((entry["did"], entry["code"]), ("not written", "not_built"))
        self.assertTrue(entry["line"].startswith("no breadboard sheet: nothing is built at "), entry["line"])

    def test_a_sheet_that_crashed_on_a_value_error_carries_stage_crashed(self):
        project = Path(tempfile.mkdtemp())
        (project / "requirements.json").write_text("{not json")  # record_built_from reads it: a ValueError, no refusal
        (project / "dist" / "board").mkdir(parents=True)
        entries = kept_files.keep_breadboard(project / "requirements.json", project, [Stage("build", check_spine.OK)])
        self.assertEqual((entries[0]["did"], entries[0]["code"]), ("not written", "stage_crashed"))
        self.assertTrue(entries[0]["line"].startswith("no breadboard sheet: "), entries[0]["line"])
        self.assertEqual(len(entries), 3)
        for drawn in entries[1:]:
            self.assertEqual(drawn["did"], "not written")
            self.assertTrue(drawn["line"].endswith(": the sheet was not written"), drawn["line"])
# --- end MVP ---


if __name__ == "__main__":
    unittest.main()


class AnAllSkippedSimulationKeepsTheBuildTest(unittest.TestCase):
    """P778 PR round: a full build whose simulation stage is skipped (every part's record skips the simulation) built its
    board, so the kept dist/ stays, the page is drawn and the closing line says what happened; only a board-only build
    (its build stage skipped) drops an older dist/."""

    FULL = [Stage("build", check_spine.OK, "3 trace(s)"), Stage("simulation", check_spine.SKIPPED, "every part is skipped")]
    ALONE = [Stage("build", check_spine.SKIPPED, "board only: nothing to wire"), Stage("simulation", check_spine.OK, "4 wire(s)")]

    def test_the_kept_dist_stays_and_nothing_says_no_board_was_built(self):
        workdir = Path(tempfile.mkdtemp())
        (workdir / "dist").mkdir()
        self.assertEqual(kept_files.drop_an_older_build(workdir, self.FULL), [])
        self.assertTrue((workdir / "dist").is_dir())
        self.assertIsNone(kept_files.why_not_built(self.FULL, "board only: nothing to draw"))
        self.assertEqual(kept_files.why_not_built(self.ALONE, "board only: nothing to draw"), "board only: nothing to draw")
        self.assertEqual(kept_files.drop_an_older_build(workdir, self.ALONE)[0]["did"], "removed")

    def test_the_closing_line_says_every_part_is_skipped_and_the_board_only_line_stays(self):
        self.assertEqual(build_board.render(self.FULL, check_spine.EXIT_OK).splitlines()[-1],
                         "  the chain runs end to end; every part is skipped from the simulation, so the diagram holds none of the project's parts")
        self.assertEqual(build_board.render(self.ALONE, check_spine.EXIT_OK).splitlines()[-1],
                         "  the chain runs end to end for the board alone: nothing to wire, so no board was built")
        self.assertEqual(build_board.render([Stage("build", check_spine.OK, "x"), Stage("simulation", check_spine.OK, "y")], check_spine.EXIT_OK).splitlines()[-1],
                         "  the chain runs end to end")

    def closing_line(self, code):
        """The closing line of an ok full build whose simulation stage was skipped with `code`."""
        stages = [Stage("build", check_spine.OK, "3 trace(s)"), Stage("simulation", check_spine.SKIPPED, "x", code)]
        return build_board.render(stages, check_spine.EXIT_OK).splitlines()[-1]

    def test_a_skipped_simulation_says_its_codes_meaning_and_not_simulated_first(self):
        # P999: a pin the Wokwi part lacks says its own words first, never "every part is skipped" and never the pass phrase first
        said = self.closing_line("pin_not_in_wokwi_part")
        self.assertEqual(said, "  not simulated: the design wires a board pin that the board's Wokwi part has no pin for, so no "
                               "diagram is written; the board built; the chain runs end to end up to the simulation")

    def test_every_part_skipped_and_the_board_with_no_wokwi_part_keep_their_words(self):
        self.assertEqual(self.closing_line("every_part_skipped"),
                         "  the chain runs end to end; every part is skipped from the simulation, so the diagram holds none of the project's parts")
        self.assertEqual(self.closing_line("board_not_in_wokwi"),
                         "  the chain runs end to end; the board's record names no Wokwi part, so Wokwi has no model of it and nothing is simulated")

    def test_a_code_the_build_does_not_know_keeps_the_old_line(self):
        self.assertEqual(self.closing_line("no_such_code"),
                         "  the chain runs end to end; every part is skipped from the simulation, so the diagram holds none of the project's parts")



class TheKeepRecordsTheBuildTest(unittest.TestCase):
    """P825: `--keep` with a requirements file writes the project's `.spark/build.json`, which `flow.py show` reads, and lists
    it under `kept`. Only a keep folder that is a project itself gets one: a `.spark/` folder would make any folder one."""

    BUILT = Path(__file__).resolve().parent / "data" / "breadboard" / "button-light-xiao"

    def setUp(self):
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()})
        patcher.start()
        self.addCleanup(patcher.stop)

    def a_project(self, boards=True):
        project = Path(tempfile.mkdtemp()) / "xiao"
        shutil.copytree(self.BUILT, project)
        if not boards:
            shutil.rmtree(project / "boards")
        return project

    @staticmethod
    def keep(project, stages, requirements=None):
        args = argparse.Namespace(json=True, keep=project, requirements=str(requirements or project / "requirements.json"))
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            run_build_board(stages, args)
        return {Path(entry["file"]).name: entry for entry in json.loads(out.getvalue())["kept"]}

    def record(self, project):
        return json.loads((project / ".spark" / "build.json").read_text())

    def test_a_finished_build_records_its_status_stages_file_and_sha256_and_lists_the_record(self):
        project = self.a_project()
        kept = self.keep(project, [Stage("build", check_spine.OK, "9 trace(s)")])
        record = self.record(project)
        self.assertEqual({key: record[key] for key in ("schema", "status", "stages", "requirements", "requirements_sha256")},
                         {"schema": 1, "status": "ok", "stages": [{"name": "build", "status": "ok"}], "requirements": "requirements.json",
                          "requirements_sha256": hashlib.sha256((project / "requirements.json").read_bytes()).hexdigest()})
        self.assertRegex(record["at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d$")
        self.assertEqual((kept["build.json"]["did"], kept["build.json"]["file"]), ("wrote", str(project / ".spark" / "build.json")))

    def test_a_build_that_could_not_run_is_recorded_too(self):
        project = self.a_project()
        self.keep(project, [Stage("requirements", check_spine.COULD_NOT_RUN, "not JSON", design_codes.REQUIREMENTS_UNREADABLE)])
        self.assertEqual((self.record(project)["status"], self.record(project)["stages"]),
                         # P935 PR 5: the Stage holds the Code of its real ending, so its entry carries the code (P936)
                         ("could-not-run", [{"name": "requirements", "status": "could-not-run", "code": "requirements_unreadable"}]))

    def test_a_keep_folder_that_is_no_project_gets_no_record_and_no_spark_folder(self):
        project = self.a_project(boards=False)
        kept = self.keep(project, [Stage("requirements", check_spine.COULD_NOT_RUN, "not JSON", design_codes.REQUIREMENTS_UNREADABLE)])
        self.assertFalse((project / ".spark").exists())
        self.assertNotIn("build.json", kept)

    def test_a_run_with_no_requirements_file_records_the_reference_design(self):  # P1095: was "writes no record"
        project, workdir = self.a_project(), Path(tempfile.mkdtemp())
        args = argparse.Namespace(json=True, keep=project, requirements=None)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            run_build_board([Stage("build", check_spine.OK, "fine")], args, workdir)
        record = json.loads((project / ".spark" / "build.json").read_text())
        self.assertIsNone(record["requirements"])
        self.assertIsNone(record["requirements_sha256"])

    def test_a_record_that_cannot_be_written_is_not_kept_and_says_why(self):
        project = self.a_project()
        (project / ".spark").write_text("a file where the folder goes")
        kept = self.keep(project, [Stage("requirements", check_spine.COULD_NOT_RUN, "not JSON", design_codes.REQUIREMENTS_UNREADABLE)])
        self.assertEqual(kept["build.json"]["did"], "not kept")
        self.assertTrue(kept["build.json"]["why"])

    def test_a_requirements_file_outside_the_project_is_recorded_as_given(self):
        project, elsewhere = self.a_project(), Path(tempfile.mkdtemp()) / "requirements.json"
        shutil.copy(self.BUILT / "requirements.json", elsewhere)
        self.keep(project, [Stage("requirements", check_spine.COULD_NOT_RUN, "not JSON", design_codes.REQUIREMENTS_UNREADABLE)], elsewhere)
        self.assertEqual(self.record(project)["requirements"], str(elsewhere.resolve()))

    def test_paths_typed_relative_to_another_folder_are_recorded_so_flow_reads_the_build_as_current(self):
        # the PR refuter (R1): a relative path is relative to where the build ran, not to the project
        project = self.a_project()
        (project.parent / "reqs").mkdir()
        shutil.copy(project / "requirements.json", project.parent / "reqs" / "requirements.json")
        here = Path.cwd()
        os.chdir(project.parent)
        try:
            for typed, recorded in (("xiao/requirements.json", "requirements.json"),
                                    ("reqs/requirements.json", str((project.parent / "reqs" / "requirements.json").resolve()))):
                with self.subTest(typed=typed):
                    self.keep(Path("xiao"), [Stage("build", check_spine.OK, "9 trace(s)")], Path(typed))
                    self.assertEqual(self.record(project)["requirements"], recorded)
                    self.assertEqual(phase_readers.BuildReader().answer(project).status, check_spine.OK)
        finally:
            os.chdir(here)


class AStageThatCannotBeRead:
    """A stage whose name raises when it is read, which `kept_files.keep_simulation` reads and `verdict` does not."""
    status, detail, code = check_spine.OK, "fine", None

    @property
    def name(self):
        raise RuntimeError("a stage that cannot be read")


class TheBuildIsAnOperationTest(unittest.TestCase):
    """P804: the build is the Operation `build-board`. It takes plain values, its data is the --json line, its Findings
    answer by the rule `verdict` answers by, and it removes the work folder whatever happens in the keep step."""

    @staticmethod
    def work():
        folder = Path(tempfile.mkdtemp())
        (folder / "sim").mkdir()
        (folder / "sim" / "diagram.json").write_text("{}")
        return folder

    def test_the_findings_answer_what_verdict_answers(self):
        cases = {"ok": [Stage("build", check_spine.OK, "fine")],
                 "skipped": [Stage("build", check_spine.SKIPPED, "board only"), Stage("simulation", check_spine.OK, "ran")],
                 "could not run": [Stage("build", check_spine.COULD_NOT_RUN, "no tsci", build_codes.TOOL_MISSING)],
                 "problems and could not run": [Stage("schematic-notes", check_spine.PROBLEMS, "a size", build_codes.SCHEMATIC_NOTED),
                                                Stage("build", check_spine.COULD_NOT_RUN, "no tsci", build_codes.TOOL_MISSING)]}
        for name, stages in cases.items():
            with self.subTest(case=name):
                result = OperationResult(findings=build_service.findings_of(stages))
                self.assertEqual(outcomes.EXIT_FOR[result.status()], build_service.verdict(stages))
        found = build_service.findings_of(cases["could not run"])
        self.assertEqual([(f.severity, f.subject, f.code, f.sentence) for f in found], [(check_spine.COULD_NOT_RUN, "build", "tool_missing", "no tsci")])

    def test_a_coded_skip_is_no_finding_and_each_entry_with_a_code_carries_it_after_its_detail(self):
        # P936, the PO 2026-11-20: "Every stage with a code"; an ok entry stays {name, status, detail}
        stages = [Stage("build", check_spine.OK, "x"), Stage("simulation", check_spine.SKIPPED, "y", "every_part_skipped")]
        self.assertEqual(build_service.findings_of(stages), [])
        entries = build_board.said_of(stages, outcomes.EXIT_OK, None, None)["stages"]
        self.assertEqual([list(entry.items()) for entry in entries],
                         [[("name", "build"), ("status", "ok"), ("detail", "x")],
                          [("name", "simulation"), ("status", "skipped"), ("detail", "y"), ("code", "every_part_skipped")]])

    def test_run_operation_with_plain_strings_gives_the_json_line_and_the_exit(self):
        stages, sim = [Stage("build", check_spine.OK, "fine")], Path(tempfile.mkdtemp()) / "sim"
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = run_build_board(stages, argparse.Namespace(json=True, sim_dir=sim), self.work())
        values = {"requirements": None, "keep": None, "sim_dir": str(sim), "firmware": None}
        result = run_operation(build_board.BuildBoard(FakeRequirementsBuild(stages, self.work())), values, FakeOutsideWorld())
        self.assertEqual(result.data, json.loads(out.getvalue()))
        self.assertEqual([(entry["file"], entry["did"]) for entry in result.data["kept"]], [(str(sim), "wrote")])
        self.assertEqual(outcomes.EXIT_FOR[result.status()], code)

    def test_a_crash_in_the_keep_step_still_removes_the_work_folder_and_answers_could_not_run(self):
        work, into = self.work(), Path(tempfile.mkdtemp()) / "project"
        values = {"requirements": None, "keep": str(into), "sim_dir": None, "firmware": None}
        result = run_operation(build_board.BuildBoard(FakeRequirementsBuild([AStageThatCannotBeRead()], work)), values, FakeOutsideWorld())
        self.assertFalse(work.exists(), "the work folder is left behind")
        self.assertEqual([(f.severity, f.code) for f in result.findings], [(check_spine.COULD_NOT_RUN, "crash")])
        self.assertEqual(result.diagnostics[0], "build-board: crashed, RuntimeError")

    def test_a_crash_in_the_keep_step_keeps_the_builds_own_lines_ahead_of_the_traceback(self):
        # P840: the history line was lost when the keep step crashed (P804's rows, row 20)
        unrecorded = "  the build was not recorded in your history: history.jsonl line 1 is not a history event"
        values = {"requirements": None, "keep": str(Path(tempfile.mkdtemp()) / "project"), "sim_dir": None, "firmware": None}
        built = FakeRequirementsBuild([AStageThatCannotBeRead()], self.work(), diagnostics=[unrecorded])
        result = run_operation(build_board.BuildBoard(built), values, FakeOutsideWorld())
        self.assertEqual([(f.severity, f.code) for f in result.findings], [(check_spine.COULD_NOT_RUN, "crash")])
        self.assertEqual(list(result.diagnostics[:2]), [unrecorded, "build-board: crashed, RuntimeError"])
