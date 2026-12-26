"""
P852: the build's stages come from one table, `stages.BUILD_STAGES`. Each ending's code is one build_codes knows, each
message is filled with % (council D5), a definition makes only the Stages of its own endings, and `check_spine.py --help`
lists the table.
"""

import ast
import contextlib
import io
import re
import sys
import textwrap
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import check_spine  # noqa: E402
from spark.build import build_codes, stages as stage_table  # noqa: E402
from spark.build.build_board import BuildBoard  # noqa: E402
from spark.build.stage_help_table import StageHelpTable, StageMarkdownTable  # noqa: E402
from spark.build.stages import (BOARD, BUILD_STAGES, DESIGN_ERROR, DESIGN_PROBLEM, FOOTPRINT, NO_PARTS_ENDING, PARTS, SCHEMATIC,  # noqa: E402
                                STAGE_NAMED, StageDefinition, StageEnding)
from platform_base.core.events import Event  # noqa: E402
from platform_base.core.operation import names_that_begin  # noqa: E402
from platform_base.core.outcomes import COULD_NOT_RUN, OK, PROBLEMS, SKIPPED  # noqa: E402
from spark.design import board_emitter  # noqa: E402
from platform_base.core.renderers import PlainPainter  # noqa: E402
from platform_base.core.view_reporter import TextViewReporter  # noqa: E402
from spark.design.loader import DesignError  # noqa: E402

#: Every ending of the table, once, with a stage that has it.
ENDINGS = {ending: definition for definition in BUILD_STAGES for ending in definition.endings}


#: Each ending of each stage by the ending's name in stages.py, with its code and status. A literal, so a code or a status
#: swapped in the table fails here.
ENDS_AS = {
    ("requirements", "DESIGN_ERROR"): (None, "could-not-run"),
    ("board", "BOARD_UNUSABLE_ENDING"): ("board_unusable", "could-not-run"),
    ("parts", "BOARD_ONLY_WITH_PARTS_ENDING"): ("board_only_with_parts", "could-not-run"),
    ("parts", "NO_PARTS_ENDING"): ("no_parts", "could-not-run"),
    ("parts", "DESIGN_ERROR"): (None, "could-not-run"),
    ("parts", "BOARD_ONLY_ENDING"): ("board_only", "skipped"),
    ("schematic", "DESIGN_ERROR"): (None, "could-not-run"),
    ("schematic", "DESIGN_PROBLEM"): (None, "problems"),  # P671: a design that asks the impossible of the pins
    ("schematic", "BOARD_EMITTER_CRASHED_ENDING"): ("stage_crashed", "could-not-run"),
    ("schematic", "SCHEMATIC_REFUSED_ENDING"): ("schematic_refused", "could-not-run"),
    ("schematic", "BOARD_ONLY_ENDING"): ("board_only", "skipped"),
    ("schematic-notes", "SCHEMATIC_NOTED_ENDING"): ("schematic_noted", "problems"),
    ("footprint", "DESIGN_ERROR"): (None, "could-not-run"),
    ("footprint", "FOOTPRINT_EMITTER_CRASHED_ENDING"): ("stage_crashed", "could-not-run"),
    ("footprint", "BOARD_ONLY_ENDING"): ("board_only", "skipped"),
    ("build", "ENGINE_MISSING_ENDING"): ("tool_missing", "could-not-run"),
    # P1058: a tools file the engine lookup cannot read, or one that is no tools list, keeps its own code
    ("build", "TOOLS_FILE_REFUSED_ENDING"): ("file_refused", "could-not-run"),
    ("build", "TOOLS_LIST_BROKEN_ENDING"): ("tools_list_broken", "could-not-run"),
    ("build", "TIMED_OUT_ENDING"): ("stage_timed_out", "could-not-run"),
    ("build", "TOOL_CANNOT_BUILD_ENDING"): ("tool_cannot_build", "could-not-run"),
    ("build", "NO_CIRCUIT_ENDING"): ("design_not_built", "problems"),
    ("build", "PART_STRANDED_ENDING"): ("part_stranded", "problems"),
    ("build", "CIRCUIT_ERRORS_ENDING"): ("design_not_built", "problems"),
    ("build", "NOT_ROUTED_ENDING"): ("not_routed", "problems"),
    ("build", "BOARD_ONLY_ENDING"): ("board_only", "skipped"),
    ("simulation", "CONVERTER_MISSING_ENDING"): ("tool_missing", "could-not-run"),
    ("simulation", "FACT_MISSING_ENDING"): ("simulation_fact_missing", "could-not-run"),
    # P977: a board Wokwi has no model of has its own code, so the flow's guide can pass that build and no other.
    # P1207 (D11): the stage is skipped with that code, never could-not-run, so the build exits 0
    ("simulation", "NO_WOKWI_PART_TYPE_ENDING"): ("board_not_in_wokwi", "skipped"),
    # P999: a pin the board's kept Wokwi definition lacks is skipped the same way, with its own code
    ("simulation", "PIN_NOT_IN_WOKWI_PART_ENDING"): ("pin_not_in_wokwi_part", "skipped"),
    # P744: a stand-in whose record cites no kept Wokwi definition is skipped the same way, with its own code
    ("simulation", "STAND_IN_DEFINITION_MISSING_ENDING"): ("stand_in_definition_missing", "skipped"),
    ("simulation", "CHIP_NOT_COMPILED_ENDING"): ("chip_not_compiled", "could-not-run"),
    ("simulation", "TIMED_OUT_ENDING"): ("stage_timed_out", "could-not-run"),
    ("simulation", "CONVERTER_LACKS_PART_ENDING"): ("converter_lacks_part", "could-not-run"),
    ("simulation", "NO_DIAGRAM_ENDING"): ("no_diagram", "problems"),
    ("simulation", "DIAGRAM_UNWIRED_ENDING"): ("diagram_unwired", "problems"),
    ("simulation", "EVERY_PART_SKIPPED_ENDING"): ("every_part_skipped", "skipped"),
    ("check_spine", "CHECK_SPINE_CRASHED_ENDING"): ("stage_crashed", "could-not-run"),
}


class TheTableTest(unittest.TestCase):
    def test_each_stage_ends_each_way_with_the_code_and_status_it_always_had(self):
        named = {value: name for name, value in vars(stage_table).items() if isinstance(value, StageEnding)}
        self.assertEqual({(definition.name, named[ending]): (ending.code, ending.status)
                          for definition in BUILD_STAGES for ending in definition.endings}, ENDS_AS)

    def test_each_ending_names_a_code_build_codes_knows_or_is_the_design_error(self):
        # P936, the PO 2026-11-20: a skip has its code too, so only the design error, whose code is its own, has none
        for ending in ENDINGS:
            if ending.code is None:
                self.assertIn(ending, (DESIGN_ERROR, DESIGN_PROBLEM))
            else:
                # P935 PR 5: by identity, so an ending holds the table's Code, never a plain word of the same letters
                self.assertTrue(any(ending.code is held for held in build_codes.CODES), ending)
            self.assertNotEqual(ending.status, OK, ending)

    def test_each_ending_is_named_and_a_call_site_ends_a_stage_with_it(self):
        """An ending no call site uses would still show in --help: each is a constant of stages.py that a call in scripts/
        hands to `ended`, the design error's to `stopped_by`."""
        named = {value: name for name, value in vars(stage_table).items() if isinstance(value, StageEnding)}
        self.assertLessEqual(set(ENDINGS), set(named))
        calls = [node for path in (ROOT / "scripts").rglob("*.py") if path.name != "stages.py"
                 for node in ast.walk(ast.parse(path.read_text())) if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)]
        used = {node.args[0].id for node in calls if node.func.attr == "ended" and isinstance(node.args[0], ast.Name)}
        stops = [node for node in calls if node.func.attr == "stopped_by"]
        used |= {"DESIGN_ERROR"} if stops else set()
        # DESIGN_PROBLEM (P671): only the call that hands a stage a RefusedInputError, which carries the error's own status
        used |= {"DESIGN_PROBLEM"} if any(isinstance(node.args[0], ast.Name) and node.args[0].id == "refused" for node in stops) else set()
        self.assertEqual(sorted(named[ending] for ending in ENDINGS if named[ending] not in used), [])

    def test_each_name_is_one_stage_s_and_the_emitter_names_the_table_s(self):
        self.assertEqual(len(STAGE_NAMED), len(BUILD_STAGES))
        self.assertIs(STAGE_NAMED["schematic"], SCHEMATIC)
        # a refused input names its stage with these, so STAGE_NAMED[refused.stage] finds it
        self.assertEqual([STAGE_NAMED[board_emitter.SCHEMATIC_STAGE], STAGE_NAMED[board_emitter.FOOTPRINT_STAGE]], [SCHEMATIC, FOOTPRINT])


class EachMessageIsFilledWithPercentTest(unittest.TestCase):
    """Council D5: every message is filled with %, so a value too few, one too many and a lone % all raise."""

    def test_each_ending_fills_with_one_value_per_placeholder_and_no_other_count(self):
        for ending, definition in ENDINGS.items():
            if ending in (DESIGN_ERROR, DESIGN_PROBLEM):
                continue
            placeholders = re.findall(r"%(.)", ending.message.replace("%%", ""))
            self.assertLessEqual(set(placeholders), {"s", "d"}, ending)  # a literal % is written %%
            values = [7 if placeholder == "d" else "<value>" for placeholder in placeholders]
            stage = definition.ended(ending, *values)
            self.assertEqual((stage.name, stage.status, stage.code), (definition.name, ending.status, ending.code))
            self.assertEqual(stage.detail.count("<value>"), placeholders.count("s"), ending)
            with self.assertRaises(TypeError):
                definition.ended(ending, *values, "one too many")
            if values:
                with self.assertRaises(TypeError):
                    definition.ended(ending, *values[1:])

    def test_a_lone_percent_raises(self):
        lone = StageEnding("no_parts", COULD_NOT_RUN, "100% of it")
        with self.assertRaises((TypeError, ValueError)):
            PARTS._replace(endings=(lone,)).ended(lone)


class ADefinitionMakesOnlyItsOwnStagesTest(unittest.TestCase):
    def test_an_ending_of_another_stage_raises(self):
        with self.assertRaises(ValueError):
            BOARD.ended(NO_PARTS_ENDING, "board_only")

    def test_a_skip_with_no_code_raises(self):
        # P936: every ending but the design error names its code, a skip too
        uncoded = StageEnding(None, SKIPPED, "nothing to do")
        with self.assertRaises(ValueError):
            PARTS._replace(endings=(uncoded,)).ended(uncoded)

    def test_the_design_error_is_made_by_stopped_by_alone_and_only_where_one_can_stop(self):
        with self.assertRaises(ValueError):
            PARTS.ended(DESIGN_ERROR, "a sentence")
        with self.assertRaises(ValueError):
            BOARD.stopped_by(DesignError("no part called %r", "x", code="part_unusable"))

    def test_stopped_by_gives_the_error_s_sentence_and_code_and_then_the_hint(self):
        stage = FOOTPRINT.stopped_by(DesignError("no footprint for %s", "x", code="board_unusable"), "\nhint")
        self.assertEqual((stage.name, stage.status, stage.detail, stage.code),
                         ("footprint", COULD_NOT_RUN, "no footprint for x\nhint", "board_unusable"))

    def test_stopped_by_an_error_of_status_problems_is_a_problems_stage_and_only_where_the_table_says(self):
        # P671: the status is the error's own, picked through the table's DESIGN_PROBLEM, which only the schematic stage has
        found = DesignError("X asks for teleport", code="unknown_need")
        found.status = PROBLEMS
        stage = SCHEMATIC.stopped_by(found, "\nhint")
        self.assertEqual((stage.name, stage.status, stage.detail, stage.code), ("schematic", PROBLEMS, "X asks for teleport\nhint", "unknown_need"))
        self.assertEqual(SCHEMATIC.stopped_by(DesignError("no", code="board_unusable")).status, COULD_NOT_RUN)
        with self.assertRaises(ValueError):
            FOOTPRINT.stopped_by(found)


class TheHelpListsTheTableTest(unittest.TestCase):
    def test_check_spine_help_names_each_stage_its_summary_and_each_code_with_its_meaning(self):
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed), self.assertRaises(SystemExit):
            check_spine.main(["--help"])
        self.assertIn(textwrap.indent(StageHelpTable.render(BUILD_STAGES), "  "), printed.getvalue())
        said = " ".join(printed.getvalue().split())  # argparse wraps nothing here, the table wraps at 120
        for definition in BUILD_STAGES:
            self.assertIn("%s %s" % (definition.name, definition.summary), said)
        for code in {ending.code for ending in ENDINGS if ending.code}:
            self.assertIn("%s: %s" % (code, " ".join(build_codes.CODES[code].split())), said)
        # P936: a skip says its code and meaning, board_only once for each of its four stages
        for code, times in (("board_only", 4), ("every_part_skipped", 1)):
            self.assertEqual(said.count("skipped %s: %s" % (code, " ".join(build_codes.CODES[code].split()))), times, code)
        self.assertNotIn("…", said)
        self.assertEqual(said.count("design_not_built:"), 1)  # two endings of the build stage, one status and one code


class TheMarkdownTableTest(unittest.TestCase):
    """P936: how-it-works.md's stage table is StageMarkdownTable's text, from the same endings as the help."""

    def test_a_row_per_stage_its_summary_escaped_and_its_codes_grouped_by_status_once(self):
        definitions = (StageDefinition("one", "the first | stage", (DESIGN_ERROR, NO_PARTS_ENDING, stage_table.BOARD_ONLY_ENDING)),
                       StageDefinition("two", "the second", (stage_table.CIRCUIT_ERRORS_ENDING, stage_table.NO_CIRCUIT_ENDING,
                                                             stage_table.NOT_ROUTED_ENDING, stage_table.TIMED_OUT_ENDING)))
        self.assertEqual(StageMarkdownTable.render(definitions).splitlines(), [
            "| stage | what it is | how it ends when not ok |", "|---|---|---|",
            "| one | the first \\| stage | could-not-run: a design error, with its own code (design_codes), `no_parts`; "
            "skipped: `board_only` |",
            "| two | the second | problems: `design_not_built`, `not_routed`; could-not-run: `stage_timed_out` |"])

    def test_the_design_problem_ending_says_pins_that_cannot_be_placed_in_the_help_and_the_page(self):
        # P671: its own line, not the design error's
        definition = StageDefinition("one", "the first", (DESIGN_ERROR, DESIGN_PROBLEM))
        self.assertIn("problems: pins that cannot be placed, with the design's own code (design_codes)",
                      StageMarkdownTable.render((definition,)))
        self.assertIn("pins that cannot be placed, with the design's own code", StageHelpTable.render((definition,)))

    def test_the_build_operation_holds_the_table_as_data(self):
        # P936: --describe and MCP read BuildBoard.stages, never the rendered help
        self.assertIs(BuildBoard.stages, BUILD_STAGES)
        self.assertEqual(BuildBoard.details, StageHelpTable.render(BUILD_STAGES))


class TheStagesThatBeginTest(unittest.TestCase):
    """P1700: the table's `begins` marks are the numbering that the text view and the live rows read."""

    def test_the_seven_stages_that_begin_in_order(self):
        self.assertEqual(["requirements", "board", "parts", "schematic", "footprint", "build", "simulation"],
                         names_that_begin(BUILD_STAGES))

    def test_only_the_stages_that_begin_are_numbered(self):
        reporter = TextViewReporter(io.StringIO(), PlainPainter, BUILD_STAGES)
        reporter.report(Event.begin("footprint"))
        self.assertEqual(reporter.stream.getvalue(), "[5/7] footprint\n")


if __name__ == "__main__":
    unittest.main()
