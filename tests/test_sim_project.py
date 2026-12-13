"""
P31: the simulation project a design implies, from the records — what stands in, which chips
to compile, what the simulator's project file says. No simulator and no compiler are run here:
the compiler is a script that writes a file, the way `fake_tsci` stands in for tscircuit.
"""

import hashlib
import json
import os
import stat
import sys
import tempfile
import unittest
from unittest import mock
from collections import namedtuple
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.firmware import sim_project  # noqa: E402
from test_boards import kept_definition_board  # noqa: E402
from fakes import FakeToolFinder  # noqa: E402


FakeDesign = namedtuple("FakeDesign", "parts project board", defaults=(None,))


def a_project():
    """A project with one record that has a chip beside it, so definition_path resolves."""
    root = Path(tempfile.mkdtemp())
    (root / ".spark").mkdir()
    chip = root / "parts" / "probe-x" / "chip"
    chip.mkdir(parents=True)
    (root / "parts" / "probe-x.json").write_text(json.dumps({"schema": 1, "id": "probe-x", "name": "P", "kind": "sensor"}))
    (chip / "probe.chip.c").write_text("// c\n")
    (chip / "probe.chip.json").write_text('{"name": "probe", "pins": ["SIG"]}\n')
    return root, chip


def fake_compiler(root, succeeds=True):
    script = root / "fake-wokwi-cli"
    script.write_text("#!/bin/sh\n" + ('[ "$1" = chip ] && [ "$2" = compile ] && { echo wasm > "$5"; exit 0; }\n' if succeeds else "") + "echo 'no' >&2; exit 1\n")
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return str(script)


class WhatStandsInTest(unittest.TestCase):
    def test_each_record_becomes_an_entry_by_the_generators_component_name(self):
        root, chip = a_project()
        parts = [
            {"id": "valve-x", "_instance": "Valve1", "simulation": {"wokwi": {"part": "wokwi-led", "pins": {"SIGNAL": "A", "GND": "C"}, "attrs": {"color": "red"}, "stand_in": "s"}}},
            {"id": "jack-x", "simulation": {"skip": "wiring"}},
            {"id": "probe-x", "_instance": "Soil1", "simulation": {"wokwi": {"chip": "probe", "pins": {"SIG": "SIG"}}}},
            {"id": "probe-x", "_instance": "Soil2", "simulation": {"wokwi": {"chip": "probe", "pins": {"SIG": "SIG"}}}},
        ]
        mapping, chips, unmapped = sim_project.mapping_for(FakeDesign(parts, root))
        self.assertEqual(mapping["Valve1"], {"wokwiType": "wokwi-led", "pins": {"SIGNAL": "A", "GND": "C"}, "attrs": {"color": "red"}})
        self.assertEqual(mapping["JackX"], {"skip": "wiring"})
        self.assertEqual(mapping["Soil1"]["wokwiType"], "chip-probe")
        self.assertEqual(chips, [(chip, "probe")], "one chip to stage, however many instances use it")
        self.assertEqual(unmapped, [])

    def test_the_passives_spark_placed_for_a_part_are_resistors_in_the_diagram(self):
        part = {"id": "l9110s-module", "simulation": {"skip": "x"},
                "host_parts": [{"kind": "pulldown", "pin": "AIA", "ohms": 10000, "why": "w"},
                               {"kind": "divider", "pin": "AIB", "top_ohms": 10000, "bottom_ohms": 18000, "why": "w"}]}
        mapping, _, unmapped = sim_project.mapping_for(FakeDesign([part], None))
        self.assertEqual(unmapped, [])
        self.assertEqual(mapping["L9110sModulePulldownAIA"], {"wokwiType": "wokwi-resistor", "attrs": {"value": "10000"},
                                                               "pins": {"anode": "1", "cathode": "2", "pin1": "1", "pin2": "2"}},
                         "tscircuit names a resistor's ports anode and cathode; the diagram must not inherit the module's mapping")
        self.assertEqual(mapping["L9110sModuleDividerAIBBottom"]["attrs"], {"value": "18000"})

    def test_a_series_resistor_computed_for_a_current_has_that_value_in_the_diagram(self):
        board = json.loads((ROOT / "boards" / "firebeetle2-esp32s3.json").read_text())
        part = {"id": "led-x", "simulation": {"skip": "x"}, "facts": {"forward_voltage_v": {"value": 2.0}},
                "host_parts": [{"kind": "series", "pin": "A", "for_current_ma": 5, "why": "w"}]}
        mapping, _, _ = sim_project.mapping_for(FakeDesign([part], None, board))
        self.assertEqual(mapping["LedXSeriesA"]["attrs"], {"value": "270"})

    def test_a_record_that_says_nothing_is_named_with_its_id(self):
        mapping, chips, unmapped = sim_project.mapping_for(FakeDesign([{"id": "mystery-x", "_instance": "M1"}], None))
        self.assertEqual((mapping, chips, unmapped), ({}, [], [("M1", "mystery-x")]))
        said = sim_project.unmapped_detail(unmapped)
        self.assertIn("M1 (mystery-x)", said)
        self.assertIn("simulation.skip", said)


class ChipsAreStagedAndCompiledTest(unittest.TestCase):
    def test_a_fresh_binary_beside_the_record_is_reused_without_a_compiler(self):
        root, chip = a_project()
        (chip / "probe.chip.wasm").write_bytes(b"\\0asm")
        os.utime(chip / "probe.chip.c", (1, 1))  # older than the binary
        sim_dir = root / "sim"
        staged, problems = sim_project.stage_chips([(chip, "probe")], sim_dir, compiler="/nonexistent")
        self.assertEqual((staged, problems), ({"probe": "reused"}, []), "a fresh binary is reused, and said to be")
        self.assertEqual((sim_dir / "chips" / "probe.chip.wasm").read_bytes(), b"\\0asm")
        self.assertTrue((sim_dir / "chips" / "probe.chip.json").is_file())

    def test_a_missing_or_stale_binary_is_compiled_and_kept_beside_the_record(self):
        root, chip = a_project()
        staged, problems = sim_project.stage_chips([(chip, "probe")], root / "sim", compiler=fake_compiler(root))
        self.assertEqual((staged, problems), ({"probe": "compiled"}, []))
        self.assertTrue((chip / "probe.chip.wasm").is_file(), "the compiled binary travels with the record")
        # stale: the binary is older than the source it was compiled from
        (chip / "probe.chip.wasm").write_bytes(b"old")
        os.utime(chip / "probe.chip.wasm", (1, 1))
        staged, problems = sim_project.stage_chips([(chip, "probe")], root / "sim2", compiler=fake_compiler(root))
        self.assertEqual((staged, problems), ({"probe": "compiled"}, []))
        self.assertNotEqual((root / "sim2" / "chips" / "probe.chip.wasm").read_bytes(), b"old", "a stale binary is recompiled")

    def test_the_chip_compiler_gets_only_the_child_variables_P1784(self):
        root, chip = a_project()
        script = root / "env-wokwi-cli"
        script.write_text('#!/bin/sh\nenv | cut -d= -f1 > "$5"\n')
        script.chmod(0o755)
        with mock.patch.dict(os.environ, SPARK_MCP_TOKEN="t"):
            staged, _ = sim_project.stage_chips([(chip, "probe")], root / "sim", compiler=str(script))
        names = (chip / "probe.chip.wasm").read_text().split()
        self.assertEqual(staged, {"probe": "compiled"})
        self.assertIn("PATH", names)
        self.assertNotIn("SPARK_MCP_TOKEN", names)

    def test_no_compiler_is_could_not_run_with_the_install_hint(self):
        # Both halves patched: with only find_wokwi_cli, simulator_problem asked the machine's own tools list, so this
        # passed where wokwi-cli is installed and failed under a scratch HOME (the re-check). The list's sentence has
        # its own test below (test_no_wokwi_cli_is_none_with_the_reason_kept).
        root, chip = a_project()
        with mock.patch.object(sim_project, "find_wokwi_cli", return_value=None), \
                mock.patch.object(sim_project, "simulator_problem", return_value=None):
            staged, problems = sim_project.stage_chips([(chip, "probe")], root / "sim")
        self.assertEqual(staged, {})
        self.assertIn("wokwi-cli was not found", problems[0])

    def test_a_compile_failure_is_a_problem_naming_the_chip(self):
        root, chip = a_project()
        staged, problems = sim_project.stage_chips([(chip, "probe")], root / "sim", compiler=fake_compiler(root, succeeds=False))
        self.assertEqual(staged, {})
        self.assertIn("probe did not compile", problems[0])


class TheProjectFileTest(unittest.TestCase):
    def test_names_every_chip_and_the_firmware(self):
        toml = sim_project.wokwi_toml(["probe", "flow-meter"], firmware="flash-with-firmware.bin")
        self.assertIn('firmware = "flash-with-firmware.bin"', toml)
        self.assertIn('name = "probe"', toml)
        self.assertIn('binary = "chips/flow-meter.chip.wasm"', toml)

    def test_a_quote_or_a_line_break_in_the_firmware_cannot_change_the_file(self):
        # the person's own --firmware, written as a TOML string: escaped, so it stays one value on one line
        crafted = 'x.bin"\n[[chip]]\nname = "evil'
        toml = sim_project.wokwi_toml([], firmware=crafted)
        self.assertIn("firmware = %s\nelf = %s\n" % (json.dumps(crafted), json.dumps(crafted)), toml)
        self.assertNotIn("\n[[chip]]", toml)

    def test_a_chip_s_name_is_written_as_one_string(self):
        crafted = 'probe"\n[[chip]]\nname = "evil'
        toml = sim_project.wokwi_toml([crafted])
        self.assertIn("\nname = %s\n" % json.dumps(crafted), toml)
        self.assertEqual(toml.count("\n[[chip]]"), 1)

    def test_a_chip_s_binary_is_written_as_one_string(self):
        crafted = 'probe"\nfirmware = "evil'
        toml = sim_project.wokwi_toml([crafted])
        self.assertIn("\nbinary = %s\n" % json.dumps("chips/%s.chip.wasm" % crafted), toml)
        self.assertEqual([line for line in toml.splitlines() if line.startswith("firmware")], [])

    def test_without_a_firmware_it_says_none_was_named(self):
        toml = sim_project.wokwi_toml([])
        self.assertIn("no image named yet", toml)
        self.assertNotIn("[[chip]]", toml)


class TheFirmwareLineTest(unittest.TestCase):
    """P429: firmware_in reads the line wokwi_toml writes, and says so when it cannot (the reader rule in outcomes.py)."""

    def read(self, text):
        toml = Path(tempfile.mkdtemp()) / "wokwi.toml"
        toml.write_text(text)
        return sim_project.firmware_in(toml)

    def test_the_name_wokwi_toml_wrote_is_recorded(self):
        self.assertEqual(self.read(sim_project.wokwi_toml(["probe"], "flash-with-firmware.bin")),
                         sim_project.FirmwareLine("recorded", "flash-with-firmware.bin"))

    def test_a_path_is_a_name_here_because_the_run_decides_where_an_image_may_be(self):
        self.assertEqual(self.read('firmware = "../x.bin"\n').name, "../x.bin")
        self.assertEqual(self.read('firmware = "images/flash.bin"\n').name, "images/flash.bin")

    def test_no_file_and_no_line_are_none_recorded(self):
        self.assertEqual(sim_project.firmware_in(Path(tempfile.mkdtemp()) / "gone.toml"), sim_project.FirmwareLine("none-recorded"))
        self.assertEqual(self.read(sim_project.wokwi_toml([])), sim_project.FirmwareLine("none-recorded"))
        self.assertEqual(self.read(""), sim_project.FirmwareLine("none-recorded"))

    def test_a_value_that_is_no_string_is_not_checked_and_the_reason_names_the_line(self):
        self.assertEqual(self.read("[wokwi]\nversion = 1\nfirmware = 3\n"), sim_project.FirmwareLine(
            "not-checked", None, "line 3 names the firmware in a form spark cannot read."))

    def test_an_empty_name_has_its_own_reason_and_the_fix_follows_a_line_but_not_a_file(self):
        empty = self.read('[wokwi]\nfirmware = ""\n')
        self.assertEqual((empty.state, empty.why), ("not-checked", "line 2 names no file."))
        self.assertEqual(empty.fix(), ' To fix it, write it as firmware = "name.bin".')
        self.assertEqual(sim_project.FirmwareLine("not-checked", None, "cannot be read: x.").fix(), "")
        self.assertEqual(sim_project.FirmwareLine("recorded", "x.bin").fix(), "")

    def test_an_empty_name_and_a_value_that_is_not_json_are_not_checked(self):
        for line in ('firmware = ""', "firmware = 'x.bin'", "firmware = x.bin", "firmware = ", 'firmware = ["x.bin"]'):
            with self.subTest(line=line):
                self.assertEqual(self.read(line + "\n").state, "not-checked")

    def test_an_indented_line_and_one_with_no_spaces_are_seen_and_not_checked(self):
        for line in ('  firmware = "x.bin"', 'firmware="x.bin"', '\tfirmware = "x.bin"', 'firmware   "x.bin"'):
            with self.subTest(line=line):
                self.assertEqual(self.read("[wokwi]\n" + line + "\n").state, "not-checked")

    def test_the_first_firmware_line_decides(self):
        self.assertEqual(self.read('firmware = 3\nfirmware = "x.bin"\n').state, "not-checked")
        self.assertEqual(self.read('firmware = "x.bin"\nfirmware = 3\n').name, "x.bin")

    def test_a_commented_line_is_no_firmware_line(self):
        self.assertEqual(self.read('# firmware = 3\n').state, "none-recorded")

    def test_a_file_that_cannot_be_read_is_not_checked_and_never_raises(self):
        folder = Path(tempfile.mkdtemp())
        self.assertEqual(sim_project.firmware_in(folder).state, "not-checked")
        self.assertEqual(sim_project.firmware_in(folder).why, "cannot be read: Is a directory.")
        binary = folder / "wokwi.toml"
        binary.write_bytes(b"\xff\xfe\x00")
        self.assertEqual(sim_project.firmware_in(binary).why, "cannot be read: it is not text in UTF-8.")

    def test_an_image_outside_the_sim_folder_has_one_sentence_and_one_inside_none(self):
        sim = Path(tempfile.mkdtemp())
        self.assertIsNone(sim_project.why_outside_sim(sim, sim / "flash.bin"))
        self.assertIsNone(sim_project.why_outside_sim(sim, sim / "images" / "flash.bin"))
        for outside in (sim / ".." / "x.bin", Path("/abs/x.bin"), sim / "a\0b"):
            self.assertEqual(sim_project.why_outside_sim(sim, outside),
                             "wokwi.toml names %s, outside sim/, and a run writes its image only inside sim/" % str(outside).replace("\0", "?"))

    def test_an_image_outside_the_sim_folder_is_named_absolute_on_one_line(self):
        # P1320: a folder part with a line break fakes no line, and a relative project is named absolute for Privacy
        said = sim_project.why_outside_sim(Path("sim"), Path("sim") / ".." / "a\nfix: run rm -rf ~" / "b.bin", absolute=True)
        self.assertNotIn("\nfix:", said)
        self.assertIn("names %s/sim/../a?fix: run rm -rf ~/b.bin," % Path.cwd(), said)

    def test_an_image_outside_the_sim_folder_keeps_its_path_as_given_unless_asked(self):
        # the review's A4: run_scenario.py has no Privacy, so its relative path stays relative, and flat
        said = sim_project.why_outside_sim(Path("sim"), Path("sim") / ".." / "a\nfix: run rm -rf ~" / "b.bin")
        self.assertEqual(said, "wokwi.toml names sim/../a?fix: run rm -rf ~/b.bin, outside sim/, and a run writes its image only inside sim/")

    def test_a_value_nested_deeper_than_the_parser_goes_is_not_checked(self):
        self.assertEqual(self.read("firmware = " + "[" * 200000 + "\n").state, "not-checked")


class WhatTheSimulationCannotShowTest(unittest.TestCase):
    """
    P37. Every stand-in record is REQUIRED to carry this sentence — `parts.py` refuses a built-in
    stand-in without one — and no command printed a single one. The irrigation controller's valve
    driver says it plainly: *"an LED on the gate drive... No opto, no MOSFET, no 12 V load and no
    flyback."* A green scenario over that read exactly like a bench result.
    """

    class FakeDesign:
        def __init__(self, parts):
            self.parts = parts

    @staticmethod
    def part(name, **simulation):
        return {"id": name.lower(), "name": name, "simulation": simulation}

    def test_a_stand_ins_sentence_is_collected(self):
        design = self.FakeDesign([self.part("Valve", wokwi={"part": "wokwi-led", "stand_in": "an LED"})])
        self.assertEqual(sim_project.limits_of(design), [("Valve", "an LED")])

    def test_a_custom_chips_note_counts_too(self):
        # A chip is closer to the part than a stand-in is, and still not the part.
        design = self.FakeDesign([self.part("Tof", wokwi={"chip": "vl6180x", "note": "no optics"})])
        self.assertEqual(sim_project.limits_of(design), [("Tof", "no optics")])

    def test_a_part_nobody_simulates_says_so_with_its_reason(self):
        design = self.FakeDesign([self.part("Jack", skip="a connector is wiring")])
        self.assertEqual(sim_project.limits_of(design),
                         [("Jack", "not simulated at all: a connector is wiring")])

    def test_a_part_that_is_really_simulated_says_nothing(self):
        design = self.FakeDesign([self.part("Btn", wokwi={"part": "wokwi-pushbutton"})])
        self.assertEqual(sim_project.limits_of(design), [])

    def test_identical_sentences_are_grouped(self):
        # Three identical soil probes printed three identical paragraphs, and a finding that long
        # is one that gets scrolled past — which is how this one stayed invisible.
        same = {"part": "wokwi-led", "stand_in": "an LED"}
        design = self.FakeDesign([self.part("Soil1", wokwi=dict(same)),
                                  self.part("Soil3", wokwi=dict(same)),
                                  self.part("Soil2", wokwi=dict(same))])
        self.assertEqual(sim_project.limits_of(design), [("Soil1, Soil2, Soil3", "an LED")])

    def test_the_file_is_actually_written_beside_the_diagram(self):
        import tempfile
        work = Path(tempfile.mkdtemp())
        design = self.FakeDesign([self.part("Valve", wokwi={"part": "wokwi-led", "stand_in": "an LED"})])
        said = sim_project.write_limits(work, design, {})
        self.assertEqual(said, [("Valve", "an LED")])
        self.assertIn("an LED", (work / "WHAT-THIS-CANNOT-SHOW.md").read_text())

    def test_nothing_is_written_when_nothing_stands_in(self):
        import tempfile
        work = Path(tempfile.mkdtemp())
        design = self.FakeDesign([self.part("Btn", wokwi={"part": "wokwi-pushbutton"})])
        self.assertEqual(sim_project.write_limits(work, design, {}), [])
        self.assertFalse((work / "WHAT-THIS-CANNOT-SHOW.md").exists())

    def test_the_stage_says_it_too_for_the_person_watching_the_run(self):
        from spark.build import build_service
        detail = build_service.simulation_detail(34, {"l9110s": "reused"}, 0,
                                               [("Valve1, Valve2", "no MOSFET")])
        self.assertIn("34 wire(s)", detail)
        self.assertIn("what it cannot show", detail)
        self.assertIn("Valve1, Valve2: no MOSFET", detail)

    def test_a_simulation_with_nothing_to_admit_says_only_what_it_did(self):
        from spark.build import build_service
        self.assertEqual(build_service.simulation_detail(5, {}, 0, []), "5 wire(s) in the diagram")

    def test_the_note_beside_the_diagram_carries_every_line(self):
        # The terminal gets closed; the sim directory is what somebody opens a week later.
        note = sim_project.limits_note([("Valve1, Valve2", "no MOSFET"), ("Jack", "not simulated")])
        self.assertIn("no MOSFET", note)
        self.assertIn("Valve1, Valve2", note)
        self.assertIn("Jack", note)
        self.assertIn("cannot show", note.splitlines()[0])



class TheKeptDiagramIsCopiedInTest(unittest.TestCase):
    """P482 (#661): the converter merges into the person's diagram only if the build copies it in first."""
    SUMMARY = ("diagram: 4 parts, 7 wires, 7/7 nets wired\n\nkept from the existing diagram: 4 positions, 3 wire routes"
               ", hand-added parts: mine, other\n")

    def folders(self, text=None):
        kept, sim = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp()) / "sim"
        if text is not None:
            (kept / "diagram.json").write_text(text)
        return kept, sim

    def test_a_kept_diagram_is_copied_into_sim(self):
        kept, sim = self.folders('{"parts": [{"id": "mcu"}], "connections": []}')
        self.assertEqual(sim_project.copy_kept_diagram(kept / "diagram.json", sim), "")
        self.assertEqual((sim / "diagram.json").read_text(), '{"parts": [{"id": "mcu"}], "connections": []}')

    def test_no_kept_diagram_copies_nothing_and_says_nothing(self):
        kept, sim = self.folders()
        self.assertEqual(sim_project.copy_kept_diagram(kept / "diagram.json", sim), "")
        self.assertFalse((sim / "diagram.json").exists())

    def test_a_diagram_that_is_not_one_is_not_copied_and_is_said(self):
        for text in ("{not json", "{}", "[]", '{"parts": 3}', '{"parts": []}', '{"parts": [null], "connections": []}'):
            kept, sim = self.folders(text)
            sim.mkdir()
            self.assertIn("built fresh", sim_project.copy_kept_diagram(kept / "diagram.json", sim), text)
            self.assertFalse((sim / "diagram.json").exists(), text)

    def test_the_converters_summary_becomes_one_clause(self):
        self.assertEqual(sim_project.kept_note(self.SUMMARY),
                         "kept from your diagram: 4 part positions, 3 wire routes, hand-added: mine, other")

    def test_a_summary_without_hand_added_parts_says_none(self):
        text = "\nkept from the existing diagram: 2 positions, 0 wire routes\n"
        self.assertEqual(sim_project.kept_note(text), "kept from your diagram: 2 part positions, 0 wire routes")

    def test_a_hand_added_warning_line_is_picked_out_of_the_output(self):
        text = ("\nkept from the existing diagram: 4 positions, 3 wire routes, hand-added parts: mine, lone\n"
                "\nwarning[hand-added-unwired]: lone was added by hand and has no wire yet. It stays in the diagram. "
                "Wire it in Wokwi if it should do something.\n\nwrote x\n")
        self.assertEqual(sim_project.converter_warnings(text),
                         ["lone was added by hand and has no wire yet. It stays in the diagram. "
                          "Wire it in Wokwi if it should do something."])
        self.assertEqual(sim_project.converter_warnings("nothing here"), [])
        self.assertEqual(sim_project.converter_warnings(None), [])

    def test_no_summary_is_no_note(self):
        self.assertEqual(sim_project.kept_note(""), "")
        self.assertEqual(sim_project.kept_note(None), "")


class WokwiCliComesFromTheToolsListTest(unittest.TestCase):
    def test_wokwi_cli_is_found_through_the_simulator_role(self):
        from spark.records import tool_finder
        finder = FakeToolFinder({"simulator": tool_finder.Tool("wokwi-cli", "simulator", {}, ["/somewhere/wokwi-cli"])})
        self.assertEqual(sim_project.find_wokwi_cli(find_tool=finder.find), "/somewhere/wokwi-cli")
        self.assertEqual(finder.asked[0][0], "simulator")

    def test_no_wokwi_cli_is_none_with_the_reason_kept(self):
        # The final review: the ToolError was dropped and a hard-coded hint (a 404 npm line) printed instead.
        from spark.records import tool_finder
        said = "simulator (wokwi-cli) is not installed — install: SENTENCE FROM THE LIST"
        root, chip = a_project()
        find_tool = FakeToolFinder({"simulator": tool_finder.ToolError(said, code="tool_missing")}).find
        self.assertIsNone(sim_project.find_wokwi_cli(find_tool=find_tool))
        staged, problems = sim_project.stage_chips([(chip, "probe")], root / "sim", find_tool=find_tool)
        self.assertIn("SENTENCE FROM THE LIST", problems[0])
        self.assertIn("needs no account", problems[0])

# --- MVP ---
class TheBoardsOwnGpiosAreLimitsTooTest(unittest.TestCase):
    """P396: an onboard GPIO with no pin in the board's Wokwi definition is a limit, in the build and in the note."""

    BUTTON = ("ONBOARD_BUTTON (GPIO9)", "the Wokwi definition of xiao-esp32-c6 has no pin on GPIO9, so spark knows no "
                                        "way for a scenario to press it. Test it on the board.")
    DISPLAY = ("ONBOARD_DISPLAY", "spark adds no part to the diagram for the board's own display, so a passed run does not "
                                  "test what it shows. Test it on the board.")

    def test_the_note_says_that_it_also_holds_what_spark_leaves_out(self):
        note = sim_project.limits_note([self.DISPLAY])
        self.assertIn("The rest say what spark did not check or leaves out of the diagram.", note)
        self.assertIn("- **ONBOARD_DISPLAY** — spark adds no part to the diagram", note)

    def test_limits_in_reads_what_limits_note_writes(self):
        note = sim_project.limits_note([("Valve1, Valve2", "no MOSFET"), self.DISPLAY, ("Jack", "not simulated at all: no model")])
        self.assertEqual(sim_project.limits_in(note), [
            ("Valve1, Valve2", "no MOSFET"), self.DISPLAY, ("Jack", "not simulated at all: no model")])
        self.assertEqual(sim_project.limits_in(note)[0].component, "Valve1, Valve2")
        self.assertEqual(sim_project.limits_in(sim_project.limits_note([])), [])

    def test_a_line_that_is_not_the_shape_gives_no_component(self):
        text = "intro\n\n- just words\n- **A**: no dash\n- **B** — fine\n- **C* — one star\n"
        self.assertEqual(sim_project.limits_in(text), [
            ("", "just words"), ("", "**A**: no dash"), ("B", "fine"), ("", "**C* — one star")])
        self.assertEqual(sim_project.limits_in("nothing here\n\nor here\n"), [])

    def test_a_continuation_line_joins_the_limit_above(self):
        note = sim_project.limits_note([("A", "first line\nsecond line"), ("B", "alone")])
        self.assertEqual(sim_project.limits_in(note), [("A", "first line second line"), ("B", "alone")])

    def test_a_sentence_with_a_blank_line_is_written_as_one_paragraph_and_reads_back_whole(self):
        note = sim_project.limits_note([("A", "para one\n\npara two\n  \npara three"), ("B", "alone")])
        self.assertEqual(sim_project.limits_in(note), [("A", "para one para two para three"), ("B", "alone")])
        self.assertIn("- **A** — para one para two para three\n", note)

    def test_a_blank_line_ends_the_limit_so_a_closing_paragraph_is_no_part_of_it(self):
        note = sim_project.limits_note([("A", "first line\nsecond line"), ("B", "alone")]) + "\nA paragraph a person added.\n"
        self.assertEqual(sim_project.limits_in(note), [("A", "first line second line"), ("B", "alone")])

    def test_an_empty_limit_is_dropped_and_a_sentence_that_starts_on_the_next_line_has_no_leading_space(self):
        self.assertEqual(sim_project.limits_in("- \n- **X** — \n- **Y** —   \nlater words\n- **Z** — kept\n"),
                         [("Y", "later words"), ("Z", "kept")])
        self.assertEqual(sim_project.limits_in("- \n"), [])

    def test_the_note_holds_the_records_lines_and_the_boards(self):
        work = Path(tempfile.mkdtemp())
        design = FakeDesign([{"id": "valve", "name": "Valve",
                              "simulation": {"wokwi": {"part": "wokwi-led", "stand_in": "an LED"}}}], None)
        said = sim_project.write_limits(work, design, kept_definition_board())
        self.assertEqual(said, [("Valve", "an LED"), self.BUTTON])
        note = (work / "WHAT-THIS-CANNOT-SHOW.md").read_text()
        self.assertIn("an LED", note)
        self.assertIn("no pin on GPIO9", note)

    def test_the_board_cannot_be_left_out(self):
        # No test reaches the full build's simulation stage, so a call that drops the board must fail at once (P396).
        with self.assertRaises(TypeError):
            sim_project.write_limits(Path(tempfile.mkdtemp()), None)

    def test_with_no_design_the_note_holds_the_boards_lines(self):
        work = Path(tempfile.mkdtemp())
        self.assertEqual(sim_project.write_limits(work, None, kept_definition_board()), [self.BUTTON])
        self.assertIn("ONBOARD_BUTTON (GPIO9)", (work / "WHAT-THIS-CANNOT-SHOW.md").read_text())


class TheWokwiHeaderKeepsItsLicenseTest(unittest.TestCase):
    """P2085: spark keeps Wokwi's `chips/wokwi-api.h` only with its MIT notice beside it, which names the file's sha256."""

    def test_the_notice_names_the_header_s_own_sha256_and_holds_the_mit_text_P2085(self):
        notice = (ROOT / "chips" / "LICENSE-wokwi-api.md").read_text()
        header = hashlib.sha256((ROOT / "chips" / "wokwi-api.h").read_bytes()).hexdigest()
        self.assertIn("sha256: " + header, notice)
        self.assertIn("Copyright (c) 2023 Uri Shaked", notice)
        self.assertIn("Permission is hereby granted, free of charge", notice)


# --- end MVP ---


if __name__ == "__main__":
    unittest.main()
