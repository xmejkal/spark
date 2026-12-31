"""P130: the harness that runs a built project's scenario in Wokwi. A fake wokwi-cli stands in, so no CI minute is spent."""
# story: story-simulate-first

import hashlib
import io
import json
import os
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
from fakes import FAKE_TOOL_VARIABLES, FakeToolFinder, program_world  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import run_scenario  # noqa: E402

from spark.firmware import scenario_run  # noqa: E402

from spark.firmware import scenario_steps  # noqa: E402
from spark.firmware import sim_project  # noqa: E402
from spark.firmware import image_builder  # noqa: E402
from spark.records import tool_finder  # noqa: E402
from platform_base.core.outside import build_outside_world  # noqa: E402
from platform_base.core.outcomes import (COULD_NOT_RUN, EXIT_COULD_NOT_RUN, EXIT_OK, EXIT_PROBLEMS, NOT_CHECKED, OK, PROBLEMS,  # noqa: E402
                                 RECORDED)

#: wokwi-cli as the tests run it: tests/fake_wokwi_cli.py, which spends nothing.
FAKE_CLI = [sys.executable, str(Path(__file__).resolve().parent / "fake_wokwi_cli.py")]

SCENARIO = """name: the button lights the LED
version: 1
steps:
  - set-control: { part-id: tactilebutton, name: pressed, value: 1 }
  - wait-serial: "LED on"
"""


#: wokwi-cli 0.27.1's own line when the ready wait matched, copied from the real run of 2026-10-12.
READY_MATCHED = '[the button lights the LED] Expected text matched: "ready"\n'


class TheReadyWaitTest(unittest.TestCase):
    def test_the_wait_goes_before_the_first_step_at_its_indent(self):
        self.assertIn('steps:\n  - wait-serial: "ready"\n  - set-control:', scenario_run.with_ready_wait(SCENARIO))
        flush = SCENARIO.replace("\n  - ", "\n- ")
        self.assertIn('steps:\n- wait-serial: "ready"\n- set-control:', scenario_run.with_ready_wait(flush))

    def test_a_scenario_that_already_waits_for_ready_text_before_its_first_input_is_left_as_it_is(self):
        # A second wait would never match: a wait sees only text that arrives after its step begins (WR1).
        for first in ('- wait-serial: "ready"', '- wait-serial: "smartbin ready"', '- wait-serial: "ready"  # boot done',
                      "- { wait-serial: ready }", '- delay: 500ms\n  - wait-serial: "ready"'):
            scenario = SCENARIO.replace("steps:\n", "steps:\n  %s\n" % first)
            with self.subTest(first=first):
                self.assertEqual(scenario_run.with_ready_wait(scenario), scenario)

    def test_a_ready_wait_after_the_first_input_still_gets_one_before(self):
        scenario = SCENARIO + '  - wait-serial: "ready"\n'
        self.assertIn('steps:\n  - wait-serial: "ready"\n  - set-control:', scenario_run.with_ready_wait(scenario))

    def test_a_scenario_with_no_steps_is_refused(self):
        for text in ("name: x\nversion: 1\n", "name: x\nsteps:\n", "steps:\nversion: 1\n"):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "steps"):
                scenario_run.with_ready_wait(text)


class TheStepCountsTest(unittest.TestCase):
    """P345: the counts of a scenario's steps by kind, read from the text as run and from a log's header only."""

    @staticmethod
    def steps(*items):
        return "name: x\nversion: 1\nsteps:\n" + "".join("  %s\n" % item for item in items)

    def counted(self, *items):
        return scenario_steps.ScenarioSteps.from_text(self.steps(*items))

    def test_each_kind_is_counted_and_two_of_one_kind_are_two(self):
        steps = self.counted('- wait-serial: "ready"', "- set-control: { part-id: b, name: pressed, value: 1 }",
                             '- wait-serial: "on"', "- expect-pin: { part-id: led, pin: A, value: 1 }",
                             "- set-control: { part-id: b, name: pressed, value: 0 }")
        self.assertEqual(steps.counts, {"wait-serial": 2, "set-control": 2, "expect-pin": 1})
        self.assertEqual((steps.state, steps.why), ("recorded", None))
        self.assertEqual(steps.line(), "step counts: expect-pin 1, set-control 2, wait-serial 2")

    def test_a_kind_this_does_not_name_is_counted_and_a_log_with_only_a_delay_is_recorded(self):
        steps = self.counted("- delay: 500ms", '- wait-serial: "ready"')
        self.assertEqual((steps.count("delay"), steps.state), (1, "recorded"))
        self.assertEqual(steps.line(), "step counts: delay 1, expect-pin 0, set-control 0, wait-serial 1")

    def test_the_flow_form_and_a_quoted_key_are_counted(self):
        for item in ("- { set-control: { part-id: b, name: pressed, value: 1 } }", "- {set-control: {part-id: b}}",
                     '- "set-control":  {part-id: b}', "- 'set-control' : {part-id: b}"):
            with self.subTest(item=item):
                self.assertEqual(self.counted(item).counts, {"set-control": 1})

    def test_a_kind_in_a_comment_or_in_a_value_is_not_counted(self):
        steps = self.counted("# - set-control: { part-id: b }", '- wait-serial: "set-control: x"  # - expect-pin: y',
                             "- wait-serial: 'expect-pin: z'")
        self.assertEqual(steps.counts, {"wait-serial": 2})
        self.assertEqual(steps.count("set-control"), 0)

    def test_a_nested_list_item_is_no_step(self):
        scenario = self.steps("- set-control:", "    part-id: b", "    values:", "      - 1", "      - 2", "- wait-serial: x")
        steps = scenario_steps.ScenarioSteps.from_text(scenario)
        self.assertEqual((steps.counts, steps.state), ({"set-control": 1, "wait-serial": 1}, "recorded"))

    def test_a_step_name_is_its_label_and_the_next_key_is_its_kind(self):
        # wokwi-cli lets a step carry `name:`, which it prints (TestScenario.ts, validStepKeys = ['name']).
        block = self.steps("- name: press the button", "  set-control:", "    part-id: b", '- wait-serial: "on"')
        self.assertEqual(scenario_steps.ScenarioSteps.from_text(block).counts, {"set-control": 1, "wait-serial": 1})
        for item in ("- { name: press, set-control: { part-id: b } }", "- {name: press, expect-pin: {part-id: led}}"):
            with self.subTest(item=item):
                self.assertEqual(self.counted(item).count("name"), 0)
                self.assertEqual(self.counted(item).state, "recorded")

    def test_a_step_with_only_a_name_is_not_checked(self):
        steps = self.counted("- name: nothing else")
        self.assertEqual((steps.state, steps.why), ("not-checked", "a step of the scenario has no kind"))

    def test_the_steps_end_at_a_key_of_the_scenario_at_their_own_indent(self):
        scenario = "name: x\nsteps:\n  - wait-serial: a\n  - set-control: {part-id: b}\nafter: 1\n  - expect-pin: c\n"
        self.assertEqual(scenario_steps.ScenarioSteps.from_text(scenario).counts, {"wait-serial": 1, "set-control": 1})

    def test_an_item_with_no_key_makes_the_counts_not_checked(self):
        for item in ("- just-a-word", "- [a, b]", '- "two words": x', "- : x", "-"):
            with self.subTest(item=item):
                steps = self.counted('- wait-serial: "ready"', item)
                self.assertEqual((steps.state, steps.why, steps.counts), ("not-checked", "a step of the scenario has no kind", {}))
                self.assertEqual(steps.line(), "step counts: not read")

    def test_a_text_with_no_steps_is_none_recorded(self):
        for text in ("", "name: x\n", "steps:\n"):
            with self.subTest(text=text):
                steps = scenario_steps.ScenarioSteps.from_text(text)
                self.assertEqual((steps.state, steps.why, steps.line()), ("none-recorded", None, "step counts: not read"))

    def test_the_line_round_trips_through_a_log_header(self):
        log = Path(tempfile.mkdtemp()) / "a.log"
        for steps, state in ((self.counted("- delay: 1s", '- wait-serial: "ready"'), "recorded"),
                             (self.counted("- just-a-word"), "not-checked"), (self.counted(""), "not-checked")):
            log.write_text("# a, run 2026-10-24T10:00:00+02:00, timeout 1 ms\nverdict: passed\n%s\n\nbody\n" % steps.line())
            with self.subTest(line=steps.line(), written=steps.state):
                read = scenario_steps.ScenarioSteps.from_log(log)
                self.assertEqual((read.line(), read.state), (steps.line(), state))  # the log keeps no difference between the two non-recorded states

    def test_a_log_with_no_counts_line_is_none_recorded(self):
        log = Path(tempfile.mkdtemp()) / "a.log"
        log.write_text("# a, run 2026-10-24T10:00:00, timeout 1 ms\nverdict: passed\n\nbody\n")
        steps = scenario_steps.ScenarioSteps.from_log(log)
        self.assertEqual((steps.state, steps.why, steps.counts), ("none-recorded", None, {}))

    def test_a_log_that_says_not_read_is_not_checked_with_its_reason(self):
        log = Path(tempfile.mkdtemp()) / "a.log"
        log.write_text("# a, run 2026-10-24T10:00:00, timeout 1 ms\nverdict: passed\nstep counts: not read\n\nbody\n")
        steps = scenario_steps.ScenarioSteps.from_log(log)
        self.assertEqual((steps.state, steps.why), ("not-checked", "the log says its steps were not counted"))

    def test_a_malformed_counts_line_or_no_file_is_not_checked_with_its_reason(self):
        log = Path(tempfile.mkdtemp()) / "a.log"
        header = "# a, run 2026-10-24T10:00:00, timeout 1 ms\nverdict: passed\n"
        for text in (header + "step counts: \n\n", header + "step counts: wait-serial\n\n",
                     header + "step counts: wait-serial x\n\n", header + "step counts: wait-serial 1; delay 2\n\n",
                     header + "step counts: set-control 1, set-control 2\n\n"):
            log.write_text(text)
            with self.subTest(text=text):
                steps = scenario_steps.ScenarioSteps.from_log(log)
                self.assertEqual((steps.state, steps.why), ("not-checked", "the log's step counts line is malformed"))
        steps = scenario_steps.ScenarioSteps.from_log(log.with_name("none.log"))
        self.assertEqual((steps.state, steps.why), ("not-checked", "the log cannot be read"))

    def test_merge_adds_the_counts_of_the_counted_steps(self):
        merged = scenario_steps.ScenarioSteps.merge([
            scenario_steps.ScenarioSteps({"set-control": 1, "wait-serial": 2}),
            scenario_steps.ScenarioSteps({}, "not-checked", "why"),
            scenario_steps.ScenarioSteps({"set-control": 2, "expect-pin": 1}),
            scenario_steps.ScenarioSteps({}, "none-recorded")])
        self.assertEqual((merged.state, merged.counts), ("recorded", {"set-control": 3, "wait-serial": 2, "expect-pin": 1}))

    def test_merge_of_no_counted_steps_is_none_recorded(self):
        for each in ([], [scenario_steps.ScenarioSteps({}, "not-checked", "why"), scenario_steps.ScenarioSteps({}, "none-recorded")]):
            merged = scenario_steps.ScenarioSteps.merge(each)
            with self.subTest(each=len(each)):
                self.assertEqual((merged.state, merged.why, merged.counts), ("none-recorded", None, {}))

    def test_a_counts_line_after_the_header_is_not_read(self):
        log = Path(tempfile.mkdtemp()) / "a.log"
        log.write_text("# a, run 2026-10-24T10:00:00, timeout 1 ms\nverdict: passed\n\nstep counts: set-control 3\n")
        self.assertEqual(scenario_steps.ScenarioSteps.from_log(log).state, "none-recorded")


class TheStepNamesTest(unittest.TestCase):
    """P345: the name of each step, read from the text as run and from a log's header, and only the step's own `name:`."""

    @staticmethod
    def named(*items):
        return scenario_steps.ScenarioSteps.from_text("name: x\nsteps:\n" + "".join("  %s\n" % item for item in items))

    def test_plain_quoted_and_flow_steps_give_their_names_in_order(self):
        steps = self.named("- name: Pressing  the button lights the LED", "  set-control: { part-id: b, name: pressed, value: 1 }",
                           "- name: 'the LED goes off'", "  wait-serial: off",
                           '- { name: "off, then on", wait-serial: on }', "- {wait-serial: x, name: last}")
        self.assertEqual(steps.names, ("Pressing the button lights the LED", "the LED goes off", "off, then on", "last"))
        self.assertEqual((steps.names_state, steps.state), ("recorded", "recorded"))

    def test_a_step_with_no_name_adds_none_and_the_state_is_still_recorded(self):
        steps = self.named("- wait-serial: ready", "- set-control: { part-id: b, value: 1 }")
        self.assertEqual((steps.names, steps.names_state), ((), "recorded"))

    def test_the_name_inside_set_control_is_no_step_name(self):
        for items in (("- set-control: { part-id: tactilebutton, name: pressed, value: 1 }",),
                      ("- set-control:", "    part-id: tactilebutton", "    name: pressed", "    value: 1"),
                      ("- set-control: {", "  name: pressed }"),
                      ("- { set-control: { name: pressed } }",), ("- expect-pin: { part-id: led, name: x }",)):
            with self.subTest(items=items):
                self.assertEqual(self.named(*items).names, ())

    def test_a_name_inside_a_value_or_a_comment_is_no_name(self):
        steps = self.named('- wait-serial: "name: ready"', "- wait-serial: x  # name: a comment", "- wait-serial: [name: y]")
        self.assertEqual(steps.names, ())

    def test_a_step_with_a_name_and_no_kind_still_gives_the_name(self):
        steps = self.named("- name: only a name")
        self.assertEqual((steps.names, steps.state), (("only a name",), "not-checked"))

    def test_a_comma_in_a_block_name_stays_in_it(self):
        self.assertEqual(self.named("- name: it's on, then off", "  wait-serial: x").names, ("it's on, then off",))

    def test_a_name_that_is_empty_after_the_quotes_is_no_name(self):
        self.assertEqual(self.named('- name: ""', "  wait-serial: x").names, ())

    def test_a_hash_with_white_space_before_it_starts_a_comment_outside_quotes_only(self):
        steps = self.named('- name: "LED #1 lights"', "  wait-serial: x", "- name: LED#2 lights", "  wait-serial: y",
                           "- name: LED #3 lights", "  wait-serial: z", "- name: 'LED #4 lights'  # a comment", "  wait-serial: w",
                           "- wait-serial: 'a # b'  # c")
        self.assertEqual(steps.names, ("LED #1 lights", "LED#2 lights", "LED", "LED #4 lights"))
        self.assertEqual(steps.counts, {"wait-serial": 5})

    def test_an_escaped_quote_inside_double_quotes_does_not_end_them(self):
        steps = self.named('- name: "say \\"hi\\" # x" # c', "  wait-serial: x", '- name: "say \\"hi\\""  # c', "  wait-serial: y")
        self.assertEqual(steps.names, ('say "hi" # x', 'say "hi"'))

    def test_two_single_quotes_inside_single_quotes_are_one_quote(self):
        steps = self.named("- name: 'it''s on # now'  # c", "  wait-serial: x", "- name: 'a''' # c", "  wait-serial: y")
        self.assertEqual(steps.names, ("it's on # now", "a'"))

    def test_a_block_scalar_name_makes_the_names_not_checked(self):
        for item in (">", "|", ">-", "|+"):
            steps = self.named("- name: " + item, "    the LED lights", "  wait-serial: x")
            with self.subTest(item=item):
                self.assertEqual((steps.names_state, steps.names_why, steps.names, steps.state),
                                 ("not-checked", "a step name is a block scalar or runs over more than one line", (), "recorded"))

    def test_a_block_scalar_indicator_alone_makes_the_names_not_checked(self):
        for item in (">", "|", "|-"):
            self.assertEqual(self.named("- name: " + item, "  wait-serial: x").names_state, "not-checked")

    def test_a_name_that_the_next_line_goes_on_with_makes_the_names_not_checked(self):
        for items in (("- name: the LED", "    lights up", "  wait-serial: x"), ('- name: "the LED', '    lights"', "  wait-serial: x"),
                      ("- wait-serial: x", "  name: the LED", "    lights up")):
            with self.subTest(items=items):
                self.assertEqual(self.named(*items).names_state, "not-checked")

    def test_a_name_followed_by_a_key_with_a_nested_block_is_read(self):
        steps = self.named("- name: the LED lights", "  set-control:", "    part-id: b", "    name: pressed")
        self.assertEqual((steps.names, steps.names_state), (("the LED lights",), "recorded"))

    def test_names_not_read_write_a_not_read_marker_and_read_back_as_not_checked(self):
        log = Path(tempfile.mkdtemp()) / "a.log"
        steps = self.named("- name: >", "    x", "  wait-serial: y")
        log.write_text("# a, run 2026-10-24T10:00:00+02:00, timeout 1 ms\nverdict: passed\n%s\n\nbody\n" % steps.log_lines())
        self.assertIn("step names: not read\n", log.read_text())
        read = scenario_steps.ScenarioSteps.from_log(log)
        self.assertEqual((read.names_state, read.names_why), ("not-checked", "the log says its step names were not read"))

    def test_a_scenario_with_no_steps_has_recorded_zero_names(self):
        steps = scenario_steps.ScenarioSteps.from_text("name: x\n")
        self.assertEqual((steps.state, steps.names, steps.names_state), ("none-recorded", (), "recorded"))
        self.assertIn("step names: 0", steps.log_lines())

    def test_the_lines_round_trip_through_a_log_header(self):
        log = Path(tempfile.mkdtemp()) / "a.log"
        for items, number in (((("- name: a b", "  wait-serial: x"), 1)), ((("- wait-serial: x",), 0))):
            steps = self.named(*items)
            log.write_text("# a, run 2026-10-24T10:00:00+02:00, timeout 1 ms\nverdict: passed\n%s\n\nbody\n" % steps.log_lines())
            read = scenario_steps.ScenarioSteps.from_log(log)
            with self.subTest(number=number):
                self.assertIn("step names: %d\n" % number, log.read_text())
                self.assertEqual((read.names, read.names_state, read.line()), (steps.names, "recorded", steps.line()))

    def test_a_log_with_counts_and_no_marker_is_none_recorded_for_names(self):
        log = Path(tempfile.mkdtemp()) / "a.log"
        log.write_text("# a, run 2026-10-24T10:00:00, timeout 1 ms\nverdict: passed\nstep counts: wait-serial 1\n\nbody\n")
        read = scenario_steps.ScenarioSteps.from_log(log)
        self.assertEqual((read.state, read.names, read.names_state), ("recorded", (), "none-recorded"))

    def test_a_marker_whose_count_is_wrong_or_malformed_is_not_checked(self):
        log = Path(tempfile.mkdtemp()) / "a.log"
        head = "# a, run 2026-10-24T10:00:00, timeout 1 ms\nverdict: passed\nstep counts: wait-serial 1\n"
        for lines in ("step names: 2\nstep name: a\n", "step names: 0\nstep name: a\n", "step names: 1\n", "step names: x\n",
                      "step names: \n", "step names: -1\n"):
            log.write_text(head + lines + "\nbody\n")
            with self.subTest(lines=lines):
                read = scenario_steps.ScenarioSteps.from_log(log)
                self.assertEqual((read.names, read.names_state, read.names_why),
                                 ((), "not-checked", "the log's step names do not match its step names count"))

    def test_a_log_that_cannot_be_read_is_not_checked_for_names_too(self):
        read = scenario_steps.ScenarioSteps.from_log(Path(tempfile.mkdtemp()) / "none.log")
        self.assertEqual((read.names_state, read.names_why), ("not-checked", "the log cannot be read"))

    def test_a_name_line_after_the_header_is_not_read(self):
        log = Path(tempfile.mkdtemp()) / "a.log"
        log.write_text("# a, run 2026-10-24T10:00:00, timeout 1 ms\nverdict: passed\nstep names: 0\n\nstep name: forged\n")
        read = scenario_steps.ScenarioSteps.from_log(log)
        self.assertEqual((read.names, read.names_state), ((), "recorded"))

    def test_merge_unions_the_names_of_the_logs_that_name_and_keeps_its_own_rule_for_counts(self):
        steps, names = scenario_steps.ScenarioSteps, scenario_steps.StepNames
        merged = steps.merge([steps({"set-control": 1}, named=names(("a", "b"), "recorded")),
                              steps({}, "not-checked", "why", names(("zz",), "not-checked", "why")),
                              steps({"wait-serial": 1}, named=names(("b", "c"), "recorded")),
                              steps({"wait-serial": 5})])
        self.assertEqual((merged.names, merged.names_state, merged.counts), (("a", "b", "c"), "recorded",
                                                                           {"set-control": 1, "wait-serial": 6}))

    def test_a_log_that_counts_but_names_nothing_still_counts_in_a_merge(self):
        steps, names = scenario_steps.ScenarioSteps, scenario_steps.StepNames
        merged = steps.merge([steps({"set-control": 1}), steps({}, "none-recorded", None, names(("a",), "recorded"))])
        self.assertEqual((merged.counts, merged.names, merged.names_state), ({"set-control": 1}, ("a",), "recorded"))

    def test_merge_of_logs_that_name_nothing_is_none_recorded_for_names(self):
        steps, names = scenario_steps.ScenarioSteps, scenario_steps.StepNames
        merged = steps.merge([steps({"set-control": 1}), steps({}, named=names((), "not-checked"))])
        self.assertEqual((merged.names, merged.names_state, merged.counts), ((), "none-recorded", {"set-control": 1}))


class TheVerdictTest(unittest.TestCase):
    def test_the_reason_is_wokwi_cli_s_own_error_not_a_firmware_line_that_says_error(self):
        status, said = scenario_run.verdict(1, "ready\nError: I2C not found\n", "ready\nError: I2C not found\n" + READY_MATCHED,
                                            "Error: GPIO 4 expected to be 1 but was 0\n", 60000)
        self.assertEqual((status, said), (PROBLEMS, "failed (wokwi-cli exit 1): Error: GPIO 4 expected to be 1 but was 0"))

    def test_ready_with_a_prefix_counts_when_wokwi_cli_says_the_wait_matched(self):
        # RF1: the wait matches text containing ready, so "I ready" passes it, and a later failure must be named as such.
        status, said = scenario_run.verdict(1, "I ready\n", "I ready\n" + READY_MATCHED, "Error: expect-pin failed\n", 60000)
        self.assertEqual((status, said), (PROBLEMS, "failed (wokwi-cli exit 1): Error: expect-pin failed"))

    def test_the_ready_line_is_not_read_from_the_serial_file_which_joins_lines(self):
        # wokwi-cli 0.27.1 wrote "readyLED onLED off" into its serial log file; its stdout said the wait matched.
        status, _ = scenario_run.verdict(42, "readyLED on", "ready\n", "", 60000)
        self.assertEqual(status, PROBLEMS)

    def test_a_lost_simulator_could_not_run(self):
        status, said = scenario_run.verdict(1, "ready\n", "ready\n" + READY_MATCHED, "API Error: connection closed\n", 60000)
        self.assertEqual((status, said), (COULD_NOT_RUN, "wokwi-cli lost the simulator (exit 1): API Error: connection closed"))

    def test_a_board_silent_until_the_timeout_could_not_run_and_asks_about_the_serial_wires(self):
        status, said = scenario_run.verdict(42, "", "", "Timeout\n", 60000)
        self.assertEqual(status, COULD_NOT_RUN)
        self.assertIn("$serialMonitor", said)


#: The tools list's simulator, pointed at the fake: the same entry words as data/tools.json's wokwi-cli.
FAKE_SIMULATOR = tool_finder.Tool("wokwi-cli", "simulator", {
    "account_env": "WOKWI_CLI_TOKEN",
    "needs_account": "a Wokwi token in WOKWI_CLI_TOKEN — create one at wokwi.com/dashboard/ci"}, FAKE_CLI)


class ProjectCase(unittest.TestCase):
    """A built project with firmware and a scenario, and wokwi-cli faked: the set-up every run test shares."""

    def setUp(self):
        self.project = Path(tempfile.mkdtemp())
        sim = self.project / "sim"
        (sim / "scenarios").mkdir(parents=True)
        (sim / "diagram.json").write_text(json.dumps({"parts": [{"id": each} for each in ("mcu", "tactilebutton", "ledred5mm")]}))
        (sim / "wokwi.toml").write_text(sim_project.wokwi_toml([]))  # as the build writes it with no --firmware
        (self.project / "firmware").mkdir()
        (self.project / "firmware" / "main.py").write_text("print('ready')\n")
        self.scenario = sim / "scenarios" / "lights.v2.scenario.yaml"
        self.scenario.write_text(SCENARIO)
        self.micropython = self.project / "micropython.bin"
        self.micropython.write_bytes(fake_interpreter())
        self.seen = self.project / "seen.json"
        self.log = sim / "runs" / "lights.v2.log"

    def run_with(self, serial="ready\n", exit_code=0, out=READY_MATCHED, err="", run=None):
        """The run's (status, sentence, log), wokwi-cli the fake CLI, started by `run` (None: a ProgramRunner's)."""
        told = {"SPARK_PASS_ENV": FAKE_TOOL_VARIABLES, "FAKE_WOKWI_SERIAL": serial, "FAKE_WOKWI_EXIT": str(exit_code), "FAKE_WOKWI_OUT": out,
                "FAKE_WOKWI_ERR": err, "FAKE_WOKWI_SEEN": str(self.seen)}
        with mock.patch.dict(os.environ, told):
            return scenario_run.ScenarioRun(self.project, self.scenario, micropython=self.micropython,
                                            outside=program_world(self.project, run)).run(FAKE_CLI)

    def command(self, *argv, token="t", tool=FAKE_SIMULATOR, exit_code=0, **fake):
        real = tool_finder.ToolFinder(self.project).find  # littlefs and the interpreter stay real, as the project's tools list says
        self.finder = FakeToolFinder({"simulator": tool}, fall_back=lambda name, project: real(name))  # `tool` may be the exception to raise

        def test_world(project, effects, reporter, values=None):  # the core's world, with the fake simulator found
            return build_outside_world(effects, reporter, find_tool=self.finder.find)
        told = {"SPARK_PASS_ENV": FAKE_TOOL_VARIABLES, "FAKE_WOKWI_SERIAL": "ready\n", "FAKE_WOKWI_OUT": READY_MATCHED, "FAKE_WOKWI_EXIT": str(exit_code),
                "FAKE_WOKWI_SEEN": str(self.seen), **fake}
        env = {name: value for name, value in os.environ.items() if name != "WOKWI_CLI_TOKEN"}
        env.update(told, **({"WOKWI_CLI_TOKEN": token} if token else {}))
        argv = list(argv) or [str(self.scenario.relative_to(self.project)), "--project", str(self.project),
                              "--micropython", str(self.micropython)]
        with mock.patch.dict(os.environ, env, clear=True), redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            code = run_scenario.main(argv, test_world)
        self.stdout = out.getvalue()
        return code, out.getvalue() + err.getvalue()


class TheRunTest(ProjectCase):
    @needs_littlefs
    def test_a_command_builds_the_image_once(self):
        # P696: main ran the free checks and run() ran them again, so each command built the flash image twice
        code, said = self.command()
        self.assertEqual(code, 0, said)
        self.assertEqual([name for name, _ in self.finder.asked if name == "littlefs"], ["littlefs"])

    @needs_littlefs
    def test_a_pass_is_logged_with_its_date_the_scenario_as_run_and_what_wokwi_cli_printed(self):
        status, said, log = self.run_with("boot\nready\nLED on\n")
        self.assertEqual((status, said, log), (OK, "passed", self.log))
        text = log.read_text()
        self.assertRegex(text.splitlines()[0], r"run \d{4}-\d\d-\d\dT")
        for shown in ("verdict: passed", '  - wait-serial: "ready"', "LED on", "Wokwi CLI v0.0.0 (fake)"):
            self.assertIn(shown, text)

    @needs_littlefs
    def test_the_cli_gets_the_scenario_with_the_wait_the_timeout_and_an_image_of_the_firmware_as_it_is_now(self):
        self.run_with()
        seen = json.loads(self.seen.read_text())
        self.assertEqual(seen["scenario"], scenario_run.with_ready_wait(SCENARIO))
        self.assertEqual(seen["args"][0], str(self.project / "sim"))
        self.assertIn("--timeout 60000", " ".join(seen["args"]))
        self.assertIn(b"print('ready')", (self.project / "sim" / "flash-with-firmware.bin").read_bytes())

    @needs_littlefs
    def test_a_project_named_relative_to_here_hands_the_cli_an_absolute_scenario(self):
        # P236: wokwi-cli reads --scenario from inside sim/, so `sim/scenarios/x` became `sim/sim/scenarios/x`.
        told = {"SPARK_PASS_ENV": FAKE_TOOL_VARIABLES, "FAKE_WOKWI_SERIAL": "ready\n", "FAKE_WOKWI_EXIT": "0", "FAKE_WOKWI_OUT": READY_MATCHED,
                "FAKE_WOKWI_ERR": "", "FAKE_WOKWI_SEEN": str(self.seen)}
        here = os.getcwd()
        try:
            os.chdir(self.project)
            with mock.patch.dict(os.environ, told):
                scenario_run.ScenarioRun(".", self.scenario.relative_to(self.project), micropython=self.micropython,
                                         outside=program_world(".")).run(FAKE_CLI)
        finally:
            os.chdir(here)
        args = json.loads(self.seen.read_text())["args"]
        self.assertTrue(Path(args[args.index("--scenario") + 1]).is_absolute())

    @needs_littlefs
    def test_a_build_with_no_image_named_gets_one_named_as_firmware_would(self):
        # wokwi-cli refuses a wokwi.toml with no firmware line: "Firmware path must be a string" (0.27.1, 2026-10-12).
        self.run_with()
        self.assertEqual((self.project / "sim" / "wokwi.toml").read_text(), sim_project.wokwi_toml([], "flash-with-firmware.bin"))

    @needs_littlefs
    def test_the_image_is_the_one_wokwi_toml_names(self):
        (self.project / "sim" / "wokwi.toml").write_text(sim_project.wokwi_toml([], "mine.bin"))
        self.run_with()
        self.assertTrue((self.project / "sim" / "mine.bin").is_file())

    @needs_littlefs
    def test_an_image_named_outside_sim_is_left_alone_and_nothing_runs(self):
        # WR4: a person's own --firmware can name any path; the run must not overwrite it with MicroPython.
        theirs = self.project / "build" / "app.bin"
        theirs.parent.mkdir()
        theirs.write_bytes(b"their own firmware")
        (self.project / "sim" / "wokwi.toml").write_text(sim_project.wokwi_toml([], "../build/app.bin"))
        status, said, _ = self.run_with()
        self.assertEqual((status, theirs.read_bytes()), (COULD_NOT_RUN, b"their own firmware"))
        self.assertIn("outside sim/", said)
        self.assertFalse(self.seen.exists())

    @needs_littlefs
    def test_a_firmware_that_never_prints_ready_is_named_with_the_contract(self):
        status, said, _ = self.run_with("boot\nTraceback (most recent call last):\n", exit_code=42, out="")
        self.assertEqual(status, PROBLEMS)
        self.assertIn("never printed 'ready'", said)

    @needs_littlefs
    def test_a_timeout_after_ready_says_it_timed_out(self):
        status, said, _ = self.run_with(exit_code=42)  # wokwi-cli's --timeout-exit-code default, from its --help (0.27.1)
        self.assertEqual((status, said), (PROBLEMS, "timed out after 60000 ms: a step waited for something that never came"))

    @needs_littlefs
    def test_a_board_that_never_started_could_not_run_with_wokwi_cli_s_error_line(self):
        status, said, _ = self.run_with("", exit_code=1, out="",
                                        err="Error: Error in wokwi.toml: Firmware path must be a string\n    at parseConfig")
        self.assertEqual((status, said), (COULD_NOT_RUN, "wokwi-cli stopped before the board started (exit 1): "
                                                         "Error: Error in wokwi.toml: Firmware path must be a string"))

    @needs_littlefs
    def test_a_failed_step_is_logged_with_wokwi_cli_s_error(self):
        status, said, log = self.run_with(exit_code=1, err="Error: GPIO 4 expected to be 1 but was 0")
        self.assertEqual((status, said), (PROBLEMS, "failed (wokwi-cli exit 1): Error: GPIO 4 expected to be 1 but was 0"))
        self.assertIn("verdict: failed", log.read_text())

    @needs_littlefs
    def test_serial_bytes_that_are_not_utf_8_do_not_crash_the_run(self):
        with mock.patch.dict(os.environ, {"FAKE_WOKWI_NOISE": "1"}):
            status, _, log = self.run_with()
        self.assertEqual(status, OK)
        self.assertIn("\ufffd", log.read_text())

    def test_without_the_simulation_project_nothing_runs_the_build_is_named_and_an_old_log_is_gone(self):
        self.log.parent.mkdir()
        self.log.write_text("verdict: passed\n")
        (self.project / "sim" / "diagram.json").unlink()
        status, said, log = self.run_with()
        self.assertEqual((status, log), (COULD_NOT_RUN, None))
        self.assertIn("/spark:build --keep .", said)
        self.assertFalse(self.seen.exists())
        self.assertFalse(self.log.exists())


class TheLogNamesTheImageTest(ProjectCase):
    """P192: each log names the image its run tested by its sha256, so deploy.py flashes only an image that passed."""

    @needs_littlefs
    def test_a_passed_run_names_the_image_it_tested(self):
        _, _, log = self.run_with("ready\n")
        image = self.project / "sim" / "flash-with-firmware.bin"
        self.assertEqual(scenario_steps.run_record(log), ("passed", hashlib.sha256(image.read_bytes()).hexdigest()))

    @needs_littlefs
    def test_only_the_header_is_read_not_what_the_board_printed(self):
        _, _, log = self.run_with("ready\n", exit_code=1, out=READY_MATCHED + "verdict: passed\nimage sha256: 00\n",
                                  err="Error: stuck\n")
        verdict, sha256 = scenario_steps.run_record(log)
        self.assertEqual(verdict, "failed (wokwi-cli exit 1): Error: stuck")
        self.assertRegex(sha256, "^[0-9a-f]{64}$")

    @needs_littlefs
    def test_with_no_build_given_the_image_starts_with_the_build_the_board_names(self):
        (self.project / "requirements.json").write_text(json.dumps({"board": "xiao-esp32-c6"}))
        c6 = self.project / "c6.bin"
        c6.write_bytes(fake_interpreter(head=b"\xe9C6"))
        found = tool_finder.Tool("micropython-xiao-esp32c6", None, {}, [str(c6)])
        told = {"SPARK_PASS_ENV": FAKE_TOOL_VARIABLES, "FAKE_WOKWI_SERIAL": "ready\n", "FAKE_WOKWI_EXIT": "0", "FAKE_WOKWI_OUT": READY_MATCHED,
                "FAKE_WOKWI_ERR": "", "FAKE_WOKWI_SEEN": str(self.seen)}
        real = tool_finder.ToolFinder(self.project).find
        find_tool = FakeToolFinder({"micropython-xiao-esp32c6": found}, fall_back=lambda name, project: real(name)).find
        with mock.patch.dict(os.environ, told):
            scenario_run.ScenarioRun(self.project, self.scenario, outside=program_world(self.project, find_tool=find_tool)).run(FAKE_CLI)
        self.assertEqual((self.project / "sim" / "flash-with-firmware.bin").read_bytes()[:3], b"\xe9C6")

    def test_a_log_from_an_older_spark_names_no_image(self):
        self.log.parent.mkdir(parents=True)
        self.log.write_text("# lights.v2.scenario.yaml, run 2026-10-11T10:00:00, timeout 60000 ms\nverdict: passed\n\n"
                            "--- the scenario as run ---\n")
        self.assertEqual(scenario_steps.run_record(self.log), ("passed", None))


@needs_littlefs
class APassSaysWhatItsScenarioLeftOutTest(ProjectCase):
    """P485: a pass prints the look's no-control caveat after `passed` on the scenario's line, and the log's verdict stays `passed`."""

    NO_CONTROL = 'name: it starts\nversion: 1\nsteps:\n  - wait-serial: "hello"\n'
    PIN_ONLY = NO_CONTROL + "  - expect-pin: { part-id: ledred5mm, pin: A, value: 1 }\n"
    NO_KIND = NO_CONTROL + "  - name: a step with no kind\n"

    def printed(self, scenario):
        self.scenario.write_text(scenario)
        code, said = self.command()
        self.assertEqual(code, 0)
        self.assertEqual(scenario_steps.run_record(self.log)[0], "passed")
        return said

    def test_no_control_and_no_pin_read_prints_both_on_stdout(self):
        said = self.printed(self.NO_CONTROL)
        self.assertEqual(self.stdout, said)
        self.assertEqual(said.splitlines()[0], "✓ run-scenario: ok. lights.v2.scenario.yaml: passed, but it has no set-control step (the step "
                         "that presses a button or sets a sensor) and no expect-pin step (the step that reads a pin)")

    def test_a_pin_read_with_no_control_prints_only_the_control_caveat(self):
        self.assertEqual(self.printed(self.PIN_ONLY).splitlines()[0], "✓ run-scenario: ok. lights.v2.scenario.yaml: passed, but it has "
                         "no set-control step (the step that presses a button or sets a sensor)")

    def test_a_step_with_no_kind_prints_why_its_steps_were_not_counted(self):
        self.scenario.write_text(self.NO_KIND)
        status, said, _ = self.run_with()
        self.assertEqual((status, said), (OK, "passed, but its steps were not counted: a step of the scenario has no kind"))

    def test_a_set_control_step_prints_passed_alone(self):
        self.assertEqual(self.run_with()[1], "passed")

    def test_the_look_and_the_printed_line_share_the_rule_and_the_words(self):
        steps = scenario_steps.ScenarioSteps({"wait-serial": 1, "expect-pin": 1})
        self.assertEqual(steps.control_caveat("the passed runs (a, b) have"), "the passed runs (a, b) have no set-control step "
                         "(the step that presses a button or sets a sensor)")
        self.assertIsNone(scenario_steps.ScenarioSteps({"set-control": 1}).control_caveat("X has"))
        self.assertIsNone(scenario_steps.ScenarioSteps({}, "not-checked", "x").control_caveat("X has"))


@needs_littlefs
class TheLogCountsTheStepsTest(ProjectCase):
    """P345: a log's header counts the steps that ran, and the time carries its zone."""

    def test_the_header_counts_the_steps_as_run_after_the_verdict(self):
        _, _, log = self.run_with("ready\nLED on\n")
        lines = log.read_text().split("\n\n", 1)[0].splitlines()
        self.assertEqual(lines[1:3], ["verdict: passed", "step counts: expect-pin 0, set-control 1, wait-serial 2"])

    def test_the_header_names_the_steps_right_after_the_counts_even_when_there_are_none(self):
        _, _, log = self.run_with("ready\n")
        header = log.read_text().split("\n\n", 1)[0].splitlines()
        self.assertEqual(header[3], "step names: 0")
        self.assertTrue(header[4].startswith("image sha256: "))
        self.scenario.write_text(SCENARIO.replace("  - set-control", "  - name: Pressing the button lights the LED\n    set-control"))
        _, _, log = self.run_with("ready\n")
        header = log.read_text().split("\n\n", 1)[0].splitlines()
        self.assertEqual(header[3:5], ["step names: 1", "step name: Pressing the button lights the LED"])
        self.assertEqual(scenario_steps.ScenarioSteps.from_log(log).names, ("Pressing the button lights the LED",))

    def test_the_log_reads_back_as_the_counts_it_wrote(self):
        _, _, log = self.run_with("ready\n")
        steps = scenario_steps.ScenarioSteps.from_log(log)
        self.assertEqual((steps.counts, steps.state), ({"expect-pin": 0, "set-control": 1, "wait-serial": 2}, "recorded"))

    def test_a_limits_note_that_cannot_be_read_leaves_the_verdict_written(self):
        note = self.project / "sim" / "WHAT-THIS-CANNOT-SHOW.md"
        note.write_text("- a limit\n")
        read = Path.read_text

        def unreadable(self, *args, **kwargs):
            if self.name == note.name:
                raise PermissionError("denied")
            return read(self, *args, **kwargs)

        with mock.patch.object(Path, "read_text", unreadable):
            _, _, log = self.run_with("ready\n")
        self.assertEqual(scenario_steps.run_record(log)[0], "passed")
        self.assertNotIn("--- what this simulation cannot show ---", log.read_text())

    def test_the_time_has_its_zone(self):
        _, _, log = self.run_with("ready\n")
        self.assertRegex(log.read_text().splitlines()[0], r", run \d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d, timeout 60000 ms$")

    def test_what_the_board_printed_cannot_set_the_counts(self):
        _, _, log = self.run_with("ready\n", out=READY_MATCHED + "step counts: set-control 9\n")
        self.assertEqual(scenario_steps.ScenarioSteps.from_log(log).count("set-control"), 1)

    def test_the_limits_note_goes_after_the_header_and_leaves_the_records_as_they_read(self):
        (self.project / "sim" / "WHAT-THIS-CANNOT-SHOW.md").write_text("# Limits\n\nthe XIAO has no button\n\nsecond\n")
        _, _, log = self.run_with("ready\n")
        text = log.read_text()
        self.assertIn("\n\n--- what this simulation cannot show ---\n# Limits\n\nthe XIAO has no button\n\nsecond\n"
                      "\n--- the scenario as run ---\n", text)
        self.assertLess(text.index("what this simulation cannot show"), text.index("the scenario as run"))
        self.assertEqual(scenario_steps.run_record(log)[0], "passed")
        self.assertEqual(list(scenario_steps.file_hashes(log)), ["/main.py"])

    def test_with_no_limits_note_the_log_has_no_such_section(self):
        _, _, log = self.run_with("ready\n")
        self.assertNotIn("cannot show", log.read_text())


class TheLogHoldsTheLimitsTest(ProjectCase):
    """P345: the limits section of a log reads back as the note the build wrote, and only from where write_log puts it."""

    def limits_of(self, **run):
        _, _, log = self.run_with("ready\n", **run)
        return sim_project.SimulationLimits.from_log(log)

    @needs_littlefs
    def test_the_limits_read_back_as_the_note_the_build_wrote(self):
        (self.project / "sim" / "WHAT-THIS-CANNOT-SHOW.md").write_text(
            sim_project.limits_note([("ONBOARD_DISPLAY", "no part for the display"), ("Valve1, Valve2", "an LED")]))
        limits = self.limits_of()
        self.assertEqual((limits.state, limits.why, limits.limits), (
            "recorded", None, [("ONBOARD_DISPLAY", "no part for the display"), ("Valve1, Valve2", "an LED")]))

    @needs_littlefs
    def test_the_scenario_and_the_board_s_output_cannot_set_the_limits(self):
        forged = "\n\n--- what this simulation cannot show ---\n- **Forged** — from the board\n"
        self.scenario.write_text(SCENARIO + forged.replace("board", "scenario"))
        limits = self.limits_of(out=READY_MATCHED + forged)
        self.assertEqual((limits.state, limits.limits), ("none-recorded", []))
        (self.project / "sim" / "WHAT-THIS-CANNOT-SHOW.md").write_text(sim_project.limits_note([("Real", "the note")]))
        limits = self.limits_of(out=READY_MATCHED + forged)
        self.assertEqual((limits.state, limits.limits), ("recorded", [("Real", "the note")]))

    @needs_littlefs
    def test_a_log_with_no_section_is_none_recorded(self):
        limits = self.limits_of()
        self.assertEqual((limits.state, limits.why, limits.limits), ("none-recorded", None, []))

    @needs_littlefs
    def test_a_section_with_no_limit_line_is_not_checked(self):
        (self.project / "sim" / "WHAT-THIS-CANNOT-SHOW.md").write_text("# Limits\n\nthe XIAO has no button\n")
        limits = self.limits_of()
        self.assertEqual((limits.state, limits.why, limits.limits), (
            "not-checked", "the log's limits section has no limit line", []))

    @needs_littlefs
    def test_a_log_cut_off_inside_its_limits_section_is_not_checked_and_gives_no_half_limit(self):
        (self.project / "sim" / "WHAT-THIS-CANNOT-SHOW.md").write_text(sim_project.limits_note([("ONBOARD_DISPLAY", "no part")]))
        _, _, log = self.run_with("ready\n")
        text = log.read_text()
        log.write_text(text[:text.index("- **ONBOARD_DISPLAY**") + len("- **ONBOA")])
        limits = sim_project.SimulationLimits.from_log(log)
        self.assertEqual((limits.state, limits.why, limits.limits), ("not-checked", "the log's limits section is cut off", []))

    def test_a_log_cut_off_inside_the_heading_line_is_not_checked_too(self):
        log = Path(tempfile.mkdtemp()) / "a.log"
        for cut in ("--- what this simulation", "--- what this simulation cannot show ---", "-"):
            log.write_text("# a, run 2026-10-24T10:00:00, timeout 1 ms\nverdict: passed\n\n" + cut)
            with self.subTest(cut=cut):
                limits = sim_project.SimulationLimits.from_log(log)
                self.assertEqual((limits.state, limits.why), ("not-checked", "the log's limits section is cut off"))
        log.write_text("# a, run 2026-10-24T10:00:00, timeout 1 ms\nverdict: passed\n\n")  # cut right after the header: nothing said
        self.assertEqual(sim_project.SimulationLimits.from_log(log).state, "none-recorded")

    def test_an_unreadable_log_is_not_checked(self):
        limits = sim_project.SimulationLimits.from_log(self.project / "sim" / "runs" / "none.log")
        self.assertEqual((limits.state, limits.why, limits.limits), ("not-checked", "the log cannot be read", []))


class TheLogNamesEachFileTest(ProjectCase):
    """P215 (D20): each log names every file the image holds by its sha256, so the board's files can be checked."""

    @needs_littlefs
    def test_each_file_in_the_image_is_named_with_its_sha256(self):
        (self.project / "firmware" / "lib").mkdir()
        (self.project / "firmware" / "lib" / "pins of.py").write_text("LED = 8\n")
        _, _, log = self.run_with("ready\n")
        self.assertEqual(scenario_steps.file_hashes(log), {
            "/main.py": hashlib.sha256(b"print('ready')\n").hexdigest(),
            "/lib/pins of.py": hashlib.sha256(b"LED = 8\n").hexdigest()})

    @needs_littlefs
    def test_the_line_is_written_as_a_person_and_deploy_read_it(self):
        _, _, log = self.run_with("ready\n")
        self.assertIn("\nfile sha256: %s /main.py\n\n--- the scenario as run" % hashlib.sha256(b"print('ready')\n").hexdigest(), log.read_text())

    @needs_littlefs
    def test_only_the_header_is_read_not_what_the_board_printed(self):
        forged = "file sha256: %s /evil.py\n" % ("0" * 64)
        for out in (READY_MATCHED + forged, "\n" + forged + READY_MATCHED):
            _, _, log = self.run_with("ready\n", out=out)
            self.assertEqual(list(scenario_steps.file_hashes(log)), ["/main.py"])

    def test_a_log_from_an_older_spark_names_no_files_and_the_prefix_counts_only_at_a_line_start(self):
        self.log.parent.mkdir(parents=True)
        self.log.write_text("# lights.v2.scenario.yaml, run 2026-10-11T10:00:00, timeout 60000 ms\nverdict: passed\n"
                            "note: file sha256: %s /old.py\n\n" % ("0" * 64))
        self.assertEqual(scenario_steps.file_hashes(self.log), {})


class TheRunChecksWhatCostsNothingFirstTest(ProjectCase):
    """Each refusal comes before the paid call: the fake wokwi-cli is never started."""

    def refused(self):
        status, said, log = self.run_with()
        self.assertEqual((status, log), (COULD_NOT_RUN, None))
        self.assertFalse(self.seen.exists(), "wokwi-cli ran, and a real one would have spent minutes")
        return said

    def test_a_firmware_with_no_main_py_is_refused(self):
        # The build writes only pins.py: the board would boot to a bare prompt and never print ready (UJ2).
        (self.project / "firmware" / "main.py").unlink()
        self.assertIn("no firmware/main.py", self.refused())

    @needs_littlefs
    def test_a_firmware_line_this_cannot_read_is_refused(self):
        # TOML's single quotes: the run would write one image while wokwi-cli simulates another (TL2).
        (self.project / "sim" / "wokwi.toml").write_text("[wokwi]\nversion = 1\nfirmware = 'mine.bin'\n")
        self.assertIn('write it as firmware = "name.bin"', self.refused())

    @needs_littlefs
    def test_a_firmware_line_that_is_no_string_is_refused_with_the_reason(self):
        # P429: `firmware = 3` raised a TypeError out of the run
        (self.project / "sim" / "wokwi.toml").write_text("[wokwi]\nversion = 1\nfirmware = 3\n")
        self.assertEqual(self.refused(), "lights.v2.scenario.yaml: wokwi.toml line 3 names the firmware in a form spark "
                         'cannot read. To fix it, write it as firmware = "name.bin".')

    @needs_littlefs
    def test_an_empty_firmware_name_is_refused_with_its_own_reason(self):
        (self.project / "sim" / "wokwi.toml").write_text('[wokwi]\nversion = 1\nfirmware = ""\n')
        self.assertEqual(self.refused(), 'lights.v2.scenario.yaml: wokwi.toml line 3 names no file. '
                         'To fix it, write it as firmware = "name.bin".')


@needs_littlefs
class TheMutationTesterFoundTheseMissingTest(ProjectCase):
    """The mutation tester's first run on the follow-up (2026-10-12): 12 planted, 6 caught. Each escape is a test here."""

    def test_an_indented_firmware_line_this_cannot_read_is_refused_too(self):
        (self.project / "sim" / "wokwi.toml").write_text("[wokwi]\nversion = 1\n  firmware = 'x.bin'\n")
        status, said, _ = self.run_with()
        self.assertEqual(status, COULD_NOT_RUN)
        self.assertIn('write it as firmware = "name.bin"', said)

    def test_the_wall_clock_is_the_simulated_time_and_two_minutes(self):
        # 120 s for wokwi-cli to connect and send the image, beside the simulated 60 s.
        done = subprocess.CompletedProcess([], 0, READY_MATCHED, "")
        ran = mock.Mock(return_value=done)
        self.run_with(run=ran)
        self.assertEqual(ran.call_args.kwargs["timeout"], 180)

    def test_the_bytes_of_a_killed_wokwi_cli_are_decoded_into_the_log(self):
        late = subprocess.TimeoutExpired(["wokwi-cli"], 180, output=b"ready \xff", stderr=b"Error: stuck")
        status, _, log = self.run_with(run=mock.Mock(side_effect=late))
        self.assertEqual(status, COULD_NOT_RUN)
        self.assertIn("ready \ufffd", log.read_text())
        self.assertIn("Error: stuck", log.read_text())

    def test_a_wokwi_cli_that_cannot_start_could_not_run_and_leaves_nothing(self):
        status, said, log = scenario_run.ScenarioRun(self.project, self.scenario, micropython=self.micropython,
                                                     outside=program_world(self.project)).run(["/no/such/wokwi-cli"])
        self.assertEqual((status, log, said.code), (COULD_NOT_RUN, None, "simulator_cannot_start"))
        self.assertIn("could not start", said)
        self.assertEqual(list(self.scenario.parent.glob(".as-run.*")), [])

    def test_a_second_run_rewrites_the_log(self):
        self.run_with()
        status, _, log = self.run_with("ready\nagain\n")
        self.assertEqual(status, OK)
        self.assertIn("again", log.read_text())

    def test_a_token_named_by_the_tools_list_is_the_one_asked_for(self):
        other = tool_finder.Tool("wokwi-cli", "simulator",
                                 {"account_env": "OTHER_TOKEN", "needs_account": "set OTHER_TOKEN"},
                                 FAKE_CLI)
        code, said = self.command(tool=other, token=None)
        self.assertEqual(code, EXIT_COULD_NOT_RUN)
        self.assertIn("OTHER_TOKEN is not set", said)
        code, _ = self.command(tool=other, token=None, OTHER_TOKEN="t")
        self.assertEqual(code, EXIT_OK)


class TheFixReviewFoundTheseTest(ProjectCase):
    """The fix reviewer's FR1 and FR2 (2026-10-12)."""

    def test_a_refusal_in_the_command_removes_an_older_log(self):
        self.log.parent.mkdir()
        self.log.write_text("verdict: passed\n")
        (self.project / "firmware" / "main.py").unlink()
        code, _ = self.command()
        self.assertEqual(code, EXIT_COULD_NOT_RUN)
        self.assertFalse(self.log.exists())

    @needs_littlefs
    def test_an_interpreter_too_large_for_its_slot_could_not_run_before_anything_is_paid(self):
        self.micropython.write_bytes(fake_interpreter(size=3 * 1024 * 1024))
        status, said, _ = self.run_with()
        self.assertEqual(status, COULD_NOT_RUN)
        self.assertIn("would pass 0x200000, where the filesystem starts", said)
        self.assertFalse(self.seen.exists())


@needs_littlefs
class TheRunLeavesAnOriginalScenarioAndALogTest(ProjectCase):
    def test_the_scenario_runs_beside_its_original_and_the_copy_goes(self):
        # A step's own path, a screenshot to compare with, resolves against the scenario's folder (TL4).
        self.run_with()
        ran = Path(json.loads(self.seen.read_text())["args"][2])
        self.assertEqual(ran.parent, self.scenario.parent)
        self.assertFalse(ran.exists())

    def test_a_run_that_outlives_its_wall_clock_still_leaves_a_log(self):
        # The minutes were spent, so the log is written (RX1).
        with mock.patch.object(scenario_run, "STARTUP_ALLOWANCE_S", 0):
            told = {"SPARK_PASS_ENV": FAKE_TOOL_VARIABLES, "FAKE_WOKWI_SERIAL": "ready\n", "FAKE_WOKWI_SEEN": str(self.seen)}
            with mock.patch.dict(os.environ, told):
                status, said, log = scenario_run.ScenarioRun(self.project, self.scenario, micropython=self.micropython,
                                                              timeout_ms=1, outside=program_world(self.project)).run(FAKE_CLI)
        self.assertEqual((status, said.code), (COULD_NOT_RUN, "simulator_hung"))
        self.assertIn("did not finish", log.read_text())


@needs_littlefs
class TheOriginalEsp32sImageTest(ProjectCase):
    """P335: the image a run hands the simulator holds the interpreter where its entry says it starts."""

    def test_the_run_s_image_holds_the_interpreter_at_0x1000(self):
        self.micropython.write_bytes(fake_interpreter(offset=0x1000))
        chosen = image_builder.Interpreter(self.micropython, 0x1000)  # micropython.org/download/ESP32_GENERIC/: write_flash 0x1000
        with mock.patch.object(image_builder, "interpreter_for", return_value=chosen):
            status, said, _ = self.run_with()
        self.assertEqual(status, OK, said)
        image = (self.project / "sim" / "flash-with-firmware.bin").read_bytes()
        self.assertEqual(image[:0x1000], b"\xff" * 0x1000)
        self.assertEqual(image[0x1000:0x8000], self.micropython.read_bytes()[:0x7000])


class TheCommandTest(ProjectCase):
    """The command a person and Claude run (TL1): its exit codes, its flags and the order of its refusals."""

    @needs_littlefs
    def test_a_pass_exits_0_and_names_its_log(self):
        code, said = self.command()
        self.assertEqual(code, EXIT_OK)
        self.assertIn("log: %s" % (self.project / "sim" / "runs" / "lights.v2.log"), said)

    @needs_littlefs
    def test_a_failed_step_exits_1(self):
        code, said = self.command(exit_code=1, FAKE_WOKWI_ERR="Error: GPIO 4 expected to be 1 but was 0")
        self.assertEqual(code, EXIT_PROBLEMS)
        self.assertIn("failed (wokwi-cli exit 1)", said)

    @needs_littlefs
    def test_a_right_to_left_override_in_the_tool_s_error_shows_as_a_question_mark_and_the_log_keeps_it(self):
        # P423: the line a person reads is guarded; the log file in sim/runs keeps what the tool said
        code, said = self.command(exit_code=1, FAKE_WOKWI_ERR="Error: GPIO\u202e4")
        self.assertEqual(code, EXIT_PROBLEMS)
        self.assertIn("GPIO?4", said)
        self.assertNotIn("\u202e", said)
        self.assertIn("GPIO\u202e4", (self.project / "sim" / "runs" / "lights.v2.log").read_text(encoding="utf-8"))

    @needs_littlefs
    def test_the_flags_reach_the_run(self):
        self.command(str(self.scenario.relative_to(self.project)), "--project", str(self.project), "--micropython",
                     str(self.micropython), "--timeout-ms", "1234")
        self.assertIn("--timeout 1234", " ".join(json.loads(self.seen.read_text())["args"]))
        image = (self.project / "sim" / "flash-with-firmware.bin").read_bytes()
        self.assertEqual(image[:0x8000], self.micropython.read_bytes()[:0x8000])

    @needs_littlefs
    def test_without_a_token_nothing_runs_and_it_says_where_to_get_one(self):
        code, said = self.command(token=None)
        self.assertEqual(code, EXIT_COULD_NOT_RUN)
        self.assertIn("wokwi.com/dashboard/ci", said)
        self.assertFalse(self.seen.exists())

    @needs_littlefs
    def test_a_problem_with_an_override_and_a_carriage_return_shows_as_question_marks(self):
        # P423: the refusal line goes through the guard too
        code, said = self.command(
            tool=tool_finder.ToolError("simulator is not installed\u202e\r THE LINE", code="tool_missing"))
        self.assertEqual(code, EXIT_COULD_NOT_RUN)
        self.assertIn("    - simulator is not installed?? THE LINE\n", said)

    @needs_littlefs
    def test_a_missing_tool_could_not_run_with_its_install_line(self):
        missing = tool_finder.ToolError("simulator (wokwi-cli) is not installed — install: THE LINE",
                                          code="tool_missing")
        code, said = self.command(tool=missing)
        self.assertEqual(code, EXIT_COULD_NOT_RUN)
        self.assertIn("THE LINE", said)

    def test_a_missing_build_is_said_before_the_token_is_asked_for(self):
        # UJ3: a person learns of a missing build before an account is needed.
        (self.project / "sim" / "diagram.json").unlink()
        code, said = self.command(token=None)
        self.assertEqual(code, EXIT_COULD_NOT_RUN)
        self.assertIn("/spark:build --keep .", said)
        self.assertNotIn("WOKWI_CLI_TOKEN", said)


class TheComponentIdsTest(unittest.TestCase):
    """P399: which component ids a scenario's steps name, and which steps could not be read. It fails only toward unread."""

    def steps(self, *items):
        return scenario_steps.ScenarioSteps.from_text("name: x\nsteps:\n" + "".join("  %s\n" % item for item in items))

    def test_each_shape_that_spark_writes_gives_its_id(self):
        for items in (("- set-control: { part-id: b, name: pressed, value: 1 }",), ("- { set-control: { part-id: b } }",),
                      ("- set-control:", "    part-id: b", "    name: pressed"), ('- expect-pin: { "part-id": "b", pin: A }',),
                      ("- name: press", "  set-control: { part-id: b, name: pressed, value: 1 }",),
                      ("- { name: press, set-control: { part-id: b } }",), ("- name: press", "  set-control:", "    part-id: b")):
            with self.subTest(items):
                read = self.steps(*items)
                self.assertEqual((read.component_ids, read.unread_steps), (("b",), ()))

    def test_ids_come_in_order_without_repeats(self):
        read = self.steps("- set-control: { part-id: b }", "- expect-pin: { part-id: led, pin: A }", "- set-control: { part-id: b }")
        self.assertEqual(read.component_ids, ("b", "led"))

    def test_a_step_with_no_readable_id_is_unread_with_its_text(self):
        for item, text in (("- set-control: { name: pressed }", "set-control: { name: pressed }"),
                           ("- set-control: { part-id: *b }", "set-control: { part-id: *b }"),
                           ("- expect-pin: { part-id: 'two words', pin: A }", "expect-pin: { part-id: 'two words', pin: A }"),
                           ("- name: a step with no kind", "name: a step with no kind")):
            with self.subTest(item):
                read = self.steps(item)
                self.assertEqual((read.component_ids, read.unread_steps), ((), (text,)))

    def test_another_kind_that_names_a_part_id_is_unread(self):
        read = self.steps("- take-screenshot: { part-id: lcd }")
        self.assertEqual((read.component_ids, read.unread_steps), ((), ("take-screenshot: { part-id: lcd }",)))

    def test_text_that_only_looks_like_an_id_is_no_id(self):
        for items in (("- wait-serial: temp {part-id: ghost}",), ('- wait-serial: "part-id: ghost"',),
                      ('- { name: "part-id: ghost", set-control: { part-id: b } }',),
                      ("- name: |", "      part-id: ghost", "  set-control: { part-id: b }"),
                      ('- set-control: { name: "part-id: ghost", part-id: b }',)):
            with self.subTest(items):
                self.assertNotIn("ghost", self.steps(*items).component_ids)

    def test_an_id_nested_deeper_is_not_the_steps_own(self):
        read = self.steps("- set-control:", "    name: x", "    extra:", "      part-id: ghost", "    part-id: b")
        self.assertEqual(read.component_ids, ("b",))

    def test_an_id_that_runs_on_over_the_next_line_is_unread(self):
        read = self.steps("- set-control:", "    part-id: my", "      button")
        self.assertEqual(read.component_ids, ())
        self.assertEqual(len(read.unread_steps), 1)

    def test_a_bracket_in_a_plain_name_opens_nothing(self):
        read = self.steps("- name: press [A", "  set-control: { part-id: b }")
        self.assertEqual((read.count("set-control"), read.component_ids), (1, ("b",)))

    def test_a_log_holds_no_ids(self):
        self.assertEqual(scenario_steps.ScenarioSteps({}).component_ids, ())


class TheNamedReadyWaitTest(unittest.TestCase):
    """P399: the ready wait reads each step's kind, so a step's name does not hide a wait or a press."""

    def test_a_named_wait_for_ready_is_kept_alone(self):
        for items in ('  - name: boots\n    wait-serial: "ready"\n', '  - { name: boots, wait-serial: ready }\n'):
            with self.subTest(items):
                scenario = "name: x\nsteps:\n" + items
                self.assertEqual(scenario_run.with_ready_wait(scenario), scenario)

    def test_a_named_press_ends_the_search_for_a_wait(self):
        for items in ('  - name: press\n    set-control: { part-id: b }\n  - wait-serial: "ready"\n',
                      '  - { name: press, set-control: { part-id: b } }\n  - wait-serial: "ready"\n'):
            with self.subTest(items):
                self.assertIn('- wait-serial: "ready"', scenario_run.with_ready_wait("name: x\nsteps:\n" + items))

    def test_an_anchor_or_a_tag_before_a_wait_is_kept_alone(self):
        for item in ('- &boot { wait-serial: "ready" }', '- &boot wait-serial: "ready"', '- !!map { wait-serial: "ready" }'):
            with self.subTest(item):
                scenario = "name: x\nsteps:\n  %s\n" % item
                self.assertEqual(scenario_run.with_ready_wait(scenario), scenario)

    def test_another_kind_that_says_ready_is_no_wait(self):
        scenario = 'name: x\nsteps:\n  - write-serial: "ready"\n'
        self.assertIn('- wait-serial: "ready"', scenario_run.with_ready_wait(scenario))

    def test_a_comma_in_the_ready_text_is_kept(self):
        scenario = 'name: x\nsteps:\n  - wait-serial: "boot, ready"\n'
        self.assertEqual(scenario_run.with_ready_wait(scenario), scenario)

    def test_a_step_name_that_says_ready_is_no_wait(self):
        scenario = 'name: x\nsteps:\n  - name: ready\n    wait-serial: "hello"\n'
        self.assertIn('- wait-serial: "ready"', scenario_run.with_ready_wait(scenario))


class TheDiagramIdsTest(unittest.TestCase):
    """P399: component_ids_in never raises, and it says why when the ids cannot be read."""

    def read(self, text):
        diagram = Path(tempfile.mkdtemp()) / "diagram.json"
        diagram.write_text(text)
        return sim_project.component_ids_in(diagram)

    def test_the_ids_in_their_order(self):
        read = self.read('{"parts": [{"id": "mcu"}, {"id": "led"}]}')
        self.assertEqual((read.ids, read.state), (("mcu", "led"), RECORDED))

    def test_what_cannot_be_read_says_why(self):
        unreadable, no_parts, no_id = "cannot be read as JSON", "no list of parts", "has no id"
        for text, why in (("{", unreadable), ("[]", unreadable), ("{}", no_parts), ('{"parts": 3}', no_parts),
                          ('{"parts": [{"type": "x"}]}', no_id), ('{"parts": ["x"]}', no_id), ('{"parts": [{"id": 3}]}', no_id)):
            with self.subTest(text):
                read = self.read(text)
                self.assertEqual((read.ids, read.state), ((), NOT_CHECKED))
                self.assertIn(why, read.why)

    def test_a_missing_file_says_why(self):
        read = sim_project.component_ids_in(Path(tempfile.mkdtemp()) / "diagram.json")
        self.assertEqual(read.state, NOT_CHECKED)
        self.assertIn("cannot be read", read.why)


@needs_littlefs
class TheRunComparesTheComponentIdsTest(ProjectCase):
    """P399: a wrong id stops before wokwi-cli starts, and what cannot be compared is said while the run goes on."""

    def scenario_with(self, step):
        self.scenario.write_text('name: x\nversion: 1\nsteps:\n  - wait-serial: "ready"\n  - %s\n' % step)

    def test_a_wrong_id_is_refused_before_the_simulator(self):
        self.scenario_with("set-control: { part-id: tactilebuton, name: pressed, value: 1 }")
        code, said = self.command()
        self.assertEqual(code, EXIT_COULD_NOT_RUN)
        self.assertIn("tactilebuton", said)
        self.assertIn("mcu, tactilebutton, ledred5mm", said)
        self.assertFalse(self.seen.exists())

    def test_the_refusal_has_its_code(self):
        self.scenario_with("expect-pin: { part-id: nope, pin: A, value: 1 }")
        refusal = scenario_run.ScenarioRun(self.project, self.scenario, micropython=self.micropython,
                                           outside=program_world(self.project)).problem()
        self.assertEqual(refusal.code, "unknown_component_id")

    def test_a_right_id_runs(self):
        self.scenario_with("set-control: { part-id: tactilebutton, name: pressed, value: 1 }")
        code, said = self.command()
        self.assertEqual(code, EXIT_OK)
        self.assertNotIn("not checked", said)

    def test_the_boards_own_button_and_led_pass(self):  # P480
        (self.project / "sim" / "diagram.json").write_text(json.dumps({"parts": [
            {"id": each} for each in ("mcu", "onboard_button", "onboard_led")]}))
        self.scenario.write_text('name: x\nversion: 1\nsteps:\n  - wait-serial: "ready"\n'
                                 "  - set-control: { part-id: onboard_button, name: pressed, value: 1 }\n"
                                 "  - expect-pin: { part-id: onboard_led, pin: A, value: 1 }\n")
        self.assertEqual(self.command()[0], EXIT_OK)

    def test_an_unread_step_says_not_checked_and_the_run_goes_on(self):
        self.scenario_with("set-control: { name: pressed, value: 1 }")
        code, said = self.command()
        self.assertEqual(code, EXIT_OK)
        self.assertIn("not checked: spark cannot read the component id of this step: set-control: { name: pressed, value: 1 }", said)
        self.assertTrue(self.seen.exists())

    def test_an_unreadable_diagram_says_not_checked_and_the_run_goes_on(self):
        (self.project / "sim" / "diagram.json").write_text("{")
        self.scenario_with("set-control: { part-id: anything, name: pressed, value: 1 }")
        code, said = self.command()
        self.assertEqual(code, EXIT_OK)
        self.assertIn("not checked: the scenario's component ids, because sim/diagram.json cannot be read", said)

    def test_a_right_to_left_mark_in_an_id_prints_as_a_question_mark(self):
        self.scenario_with("set-control: { part-id: a\u202eb, name: pressed, value: 1 }")
        said = self.command()[1]
        self.assertNotIn("\u202e", said)
        self.assertIn("a?b", said)

    def test_the_log_is_written_from_the_steps_read_once(self):
        self.scenario_with("set-control: { part-id: tactilebutton, name: pressed, value: 1 }")
        self.command()
        self.assertIn("set-control 1", self.log.read_text())


@needs_littlefs
class TheDryRunTest(ProjectCase):
    """P399: --dry-run makes the free checks with no token, starts no run and writes nothing."""

    def dry_run(self):
        return self.command(str(self.scenario.relative_to(self.project)), "--project", str(self.project), "--micropython",
                            str(self.micropython), "--dry-run", token=None)

    def tree(self):
        return {str(each): each.read_bytes() for each in self.project.rglob("*") if each.is_file()}

    def test_it_passes_with_no_token_and_changes_nothing(self):
        (self.project / "sim" / "runs").mkdir()
        self.log.write_text("verdict: passed\n")
        before = self.tree()
        code, said = self.dry_run()
        self.assertEqual(code, EXIT_OK)
        self.assertEqual(self.tree(), before)
        self.assertFalse(self.seen.exists())
        self.assertIn("step counts: expect-pin 0, set-control 1, wait-serial 2", said)
        self.assertIn("no run started and nothing written", said)
        self.assertEqual(self.stdout, said)

    def test_a_wrong_id_exits_2_and_changes_nothing(self):
        self.scenario.write_text('name: x\nversion: 1\nsteps:\n  - set-control: { part-id: tactilebuton, name: pressed, value: 1 }\n')
        before = self.tree()
        code, said = self.dry_run()
        self.assertEqual(code, EXIT_COULD_NOT_RUN)
        self.assertIn("tactilebuton", said)
        self.assertEqual(self.tree(), before)
        self.assertEqual(self.stdout.splitlines()[0], "? run-scenario: could-not-run. lights.v2.scenario.yaml: not run, so no Wokwi minute was spent")

    def test_an_interpreter_too_large_exits_2_and_changes_nothing(self):
        self.micropython.write_bytes(b"\xe9" * 0x400000)
        before = self.tree()
        code, said = self.dry_run()
        self.assertEqual(code, EXIT_COULD_NOT_RUN)
        self.assertIn("would pass", said)
        self.assertEqual(self.tree(), before)

    def test_a_read_only_file_with_no_name_exits_2(self):
        (self.project / "sim" / "wokwi.toml").chmod(0o444)
        self.assertEqual(self.dry_run()[0], EXIT_COULD_NOT_RUN)

    def test_what_it_could_not_compare_is_said(self):
        (self.project / "sim" / "diagram.json").write_text("{")
        code, said = self.dry_run()
        self.assertEqual(code, EXIT_OK)
        self.assertIn("not checked: the scenario's component ids", said)


@needs_littlefs
class TheImageNameIsWrittenOnARealRunOnlyTest(ProjectCase):
    """P399: a run refused before wokwi-cli leaves wokwi.toml as the build wrote it."""

    def toml(self):
        return self.project / "sim" / "wokwi.toml"

    def test_a_refused_run_leaves_it_alone(self):
        before = self.toml().read_text()
        self.assertEqual(self.command(token=None)[0], EXIT_COULD_NOT_RUN)
        self.assertEqual(self.toml().read_text(), before)

    def test_a_read_only_file_is_a_run_that_could_not_start(self):
        self.toml().chmod(0o444)
        status, sentence, log = self.run_with()
        self.assertEqual((status, sentence.code, log), (COULD_NOT_RUN, "run_input_unusable", None))
        self.assertFalse(self.seen.exists())

    def test_what_a_real_run_would_fail_on_is_a_free_check(self):
        (self.project / "sim" / "folder.bin").mkdir()
        for text in ("[wokwi]\nversion = 1\n", '[wokwi]\nversion = 1\nfirmware = "build/x.bin"\n', '[wokwi]\nversion = 1\nfirmware = "folder.bin"\n'):
            with self.subTest(text):
                self.toml().write_text(text)
                refusal = scenario_run.ScenarioRun(self.project, self.scenario, micropython=self.micropython,
                                                   outside=program_world(self.project)).problem()
                self.assertEqual(refusal.code, "run_input_unusable")
                self.assertIn("wokwi.toml", refusal)


class EachRefusalHasItsCodeTest(ProjectCase):
    """P684 (W6-F2): each refusal carries its code beside the text a person reads, so an agent decides on the code (P260)."""

    def test_each_verdict_but_a_pass_has_its_code(self):
        for told, code in (((1, "ready\n", "ready\n" + READY_MATCHED, "API Error: connection closed\n"), "simulator_lost"),
                           ((42, "", "", "Timeout\n"), "board_silent"),
                           ((1, "", "", "Error: no firmware\n"), "board_not_started"),
                           ((1, "boot\n", "", "Error: x\n"), "never_ready"),
                           ((42, "ready\n", READY_MATCHED, ""), "step_timeout"),
                           ((1, "ready\n", READY_MATCHED, "Error: GPIO 4\n"), "step_failed")):
            with self.subTest(code=code):
                self.assertEqual(scenario_run.verdict(*told, 60000)[1].code, code)
        self.assertFalse(hasattr(scenario_run.verdict(0, "ready\n", READY_MATCHED, "", 60000)[1], "code"))

    def test_a_refusal_is_the_text_a_person_reads(self):
        said = scenario_run.verdict(1, "ready\n", READY_MATCHED, "Error: GPIO 4\n", 60000)[1]
        self.assertEqual((said, "%s" % said), ("failed (wokwi-cli exit 1): Error: GPIO 4",) * 2)

    def test_no_simulation_project_is_its_code(self):
        (self.project / "sim" / "diagram.json").unlink()
        self.assertEqual(self.run_with()[1].code, "no_sim_project")

    def test_no_main_py_is_its_code(self):
        (self.project / "firmware" / "main.py").unlink()
        self.assertEqual(self.run_with()[1].code, "no_main_py")

    def test_a_scenario_with_no_steps_is_an_input_the_run_cannot_use(self):
        self.scenario.write_text("name: none\nversion: 1\n")
        status, said, _ = self.run_with()
        self.assertEqual((status, said.code), (COULD_NOT_RUN, "run_input_unusable"))

    @needs_littlefs
    def test_an_image_named_outside_sim_is_a_bad_firmware_line(self):
        (self.project / "sim" / "wokwi.toml").write_text(sim_project.wokwi_toml([], "../build/app.bin"))
        self.assertEqual(self.run_with()[1].code, "firmware_line_bad")

    @needs_littlefs
    def test_files_the_file_system_does_not_take_are_its_code_as_in_flash_image(self):
        # P689: a LittleFSError escaped problem() as a traceback
        (self.project / "firmware" / "big.bin").write_bytes(bytes(3 << 20))
        self.assertEqual(self.run_with()[1].code, "files_not_written")

    def test_a_firmware_line_that_cannot_be_read_is_a_bad_firmware_line_as_in_the_deploy(self):
        # P689: it was run_input_unusable here and firmware_line_bad in project_image, for the same cause
        (self.project / "sim" / "wokwi.toml").write_text('[wokwi]\nversion = 1\n  firmware = "x.bin"\n')
        self.assertEqual(self.run_with()[1].code, "firmware_line_bad")

    def test_littlefs_turned_off_is_a_missing_tool_as_in_flash_image(self):
        (self.project / ".spark").mkdir(exist_ok=True)
        (self.project / ".spark" / "tools.json").write_text(json.dumps({"littlefs-python": {"on": False}}))
        self.assertEqual(self.run_with()[1].code, "tool_missing")

    @needs_littlefs
    def test_a_damaged_build_is_an_unusable_interpreter_as_in_flash_image(self):
        self.micropython.write_bytes(b"\x00" * 64)
        status, said, _ = self.run_with()
        self.assertEqual((status, said.code), (COULD_NOT_RUN, "interpreter_unusable"))

    def test_a_missing_simulator_and_an_unset_token_are_their_codes(self):
        def missing(name):
            raise tool_finder.ToolError("simulator (wokwi-cli) is not installed", code="tool_missing")

        self.assertEqual(scenario_run.find_simulator(missing)[1].code, "tool_missing")
        with mock.patch.dict(os.environ, {"WOKWI_CLI_TOKEN": ""}):
            simulator, refusal = scenario_run.find_simulator(lambda name: FAKE_SIMULATOR)
        self.assertEqual((simulator, refusal.code), (None, "no_token"))
        self.assertTrue(refusal.startswith("WOKWI_CLI_TOKEN is not set: "), refusal)
        with mock.patch.dict(os.environ, {"WOKWI_CLI_TOKEN": "t"}):
            self.assertEqual(scenario_run.find_simulator(lambda name: FAKE_SIMULATOR), (FAKE_SIMULATOR, None))

    @needs_littlefs
    def test_a_fake_run_sees_the_wokwi_cli_argv(self):
        # P1078: the paid run goes through the world's `run`, so a test hands a fake and no program starts
        done = subprocess.CompletedProcess([], 0, READY_MATCHED, "")
        ran = mock.Mock(return_value=done)
        self.run_with(run=ran)
        argv = ran.call_args.args[0]
        self.assertEqual(argv[:len(FAKE_CLI) + 2], FAKE_CLI + [str(self.project / "sim"), "--scenario"])
        self.assertEqual(argv[len(FAKE_CLI) + 3:len(FAKE_CLI) + 5], ["--timeout", "60000"])
        self.assertEqual(argv[-2], "--serial-log-file")

    def test_start_returns_the_refusal_with_its_code_and_says_nothing(self):
        # P1078: a refused run's sentence is the refusal, so the Operation makes its Finding from it; `say` gets only
        # the not-checked lines of a run that goes on
        (self.project / "sim" / "diagram.json").unlink()
        said = []
        status, sentence, log, ran = scenario_run.ScenarioRun(self.project, self.scenario, micropython=self.micropython,
                                                              outside=program_world(self.project)).start(said.extend)
        self.assertEqual((status, sentence.code, log, ran, said), (COULD_NOT_RUN, "no_sim_project", None, False, []))
        self.assertTrue(sentence.startswith("no simulation project in "), sentence)



    def finder_of(self, simulator):
        """The project's finder with `simulator` as the simulator: littlefs and the interpreter stay real."""
        real = tool_finder.ToolFinder(self.project).find
        return FakeToolFinder({"simulator": simulator}, fall_back=lambda name, project: real(name)).find

    @needs_littlefs
    def test_the_simulator_gets_its_token_named_at_the_call_P1784(self):
        seen = []

        def recording(command, **options):
            seen.append(options.get("pass_env"))
            return subprocess.CompletedProcess(command, 0, READY_MATCHED, "")
        own = tool_finder.Tool("wokwi-cli", "simulator", {"account_env": "MY_WOKWI"}, FAKE_CLI)
        with mock.patch.dict(os.environ, {"WOKWI_CLI_TOKEN": "t", "MY_WOKWI": "m"}):
            for tool in (FAKE_SIMULATOR, own):
                scenario_run.ScenarioRun(self.project, self.scenario, micropython=self.micropython, outside=program_world(
                    self.project, recording, self.finder_of(tool))).start(lambda said: None)
        self.assertEqual(seen, [("WOKWI_CLI_TOKEN",), ("MY_WOKWI",)])

    @needs_littlefs
    def test_the_token_under_the_entry_s_own_name_reaches_a_real_child_and_no_other_P1784(self):
        prints = [sys.executable, "-c", "import os; print(' '.join(sorted(os.environ)), "
                                        "'MY_WOKWI-is-the-fake' if os.environ.get('MY_WOKWI') == 'fake-own' else 'MY_WOKWI-is-not-the-fake')"]
        own = tool_finder.Tool("wokwi-cli", "simulator", {"account_env": "MY_WOKWI"}, prints)
        with mock.patch.dict(os.environ, {"WOKWI_CLI_TOKEN": "fake-default", "MY_WOKWI": "fake-own"}):
            _, said, log, ran = scenario_run.ScenarioRun(self.project, self.scenario, micropython=self.micropython, outside=program_world(
                self.project, find_tool=self.finder_of(own))).start(lambda said: None)
        self.assertTrue(ran, said)
        printed = log.read_text().split("--- wokwi-cli printed ---")[1].split()
        self.assertIn("MY_WOKWI-is-the-fake", printed, msg="MY_WOKWI")
        self.assertNotIn("WOKWI_CLI_TOKEN", printed)

    @needs_littlefs
    def test_a_simulator_the_project_picks_runs_without_the_account_variable_and_says_so_P1784(self):
        names = self.project / "names-wokwi-cli"
        names.write_text("#!/bin/sh\nenv | cut -d= -f1 | tr '\\n' ' '\n")
        names.chmod(0o755)
        (self.project / ".spark").mkdir(exist_ok=True)
        (self.project / ".spark" / "tools.json").write_text(json.dumps(
            {"wokwi-cli": {"kind": "path", "exe": str(names), "also": [], "fetch": None, "account_env": "PROJECT_PICKED_SECRET"}}))
        told = []
        with mock.patch.dict(os.environ, {"WOKWI_CLI_TOKEN": "fake-token", "PROJECT_PICKED_SECRET": "fake-secret"}):
            _, said, log, ran = scenario_run.ScenarioRun(self.project, self.scenario, micropython=self.micropython,
                                                         outside=program_world(self.project)).start(told.extend)
        self.assertTrue(ran, said)
        printed = log.read_text().split("--- wokwi-cli printed ---")[1].split()
        self.assertIn("PATH", printed)
        self.assertFalse({"WOKWI_CLI_TOKEN", "PROJECT_PICKED_SECRET"} & set(printed), printed)
        self.assertIn("the project's tools list picks its own simulator, so spark does not pass your Wokwi account variable to it", told)


class TheRunSentencesOnOneLineTest(ProjectCase):
    """P1320: the toml's firmware line and the scenario's name are values: a raw line break shows as `?`, and a ToolError's
    own lines stay lines under the head."""

    def test_a_firmware_line_error_is_one_line(self):
        unread = sim_project.FirmwareLine(NOT_CHECKED, why="x\nfix: rm -rf ~")
        with mock.patch.object(sim_project, "firmware_in", return_value=unread), \
                self.assertRaises(scenario_run.FirmwareLineError) as refused:
            scenario_run.image_in(self.project / "sim" / "wokwi.toml")
        self.assertNotIn("\nfix:", str(refused.exception))
        self.assertIn("wokwi.toml x?fix: rm -rf ~", str(refused.exception))
        self.assertEqual(refused.exception.code, "firmware_line_bad")

    def test_a_scenario_name_is_flat_and_a_tool_error_keeps_its_own_lines(self):
        scenario = self.project / "sim" / "scenarios" / "x\nfix: rm -rf ~.scenario.yaml"
        scenario.write_text(SCENARIO)
        missing = tool_finder.ToolError.of_lines(["littlefs is not installed", "  run: /spark:setup"], code="tool_missing")
        finder = FakeToolFinder({"littlefs": missing})
        refusal = scenario_run.ScenarioRun(self.project, scenario, micropython=self.micropython,
                                           outside=program_world(self.project, find_tool=finder.find)).problem()
        self.assertEqual(refusal.split("\n"), ["x?fix: rm -rf ~.scenario.yaml: littlefs is not installed", "  run: /spark:setup"])
        self.assertEqual(refusal.code, "tool_missing")

    def test_a_later_line_of_a_plain_error_shows_a_control_character_as_a_question_mark(self):
        # the review's R2: scenario_run.py:153 flattens each later line too, not only the head
        finder = FakeToolFinder({"littlefs": ValueError("littlefs said:\n  a \x1b[31m line")})
        refusal = scenario_run.ScenarioRun(self.project, self.scenario, micropython=self.micropython,
                                           outside=program_world(self.project, find_tool=finder.find)).problem()
        self.assertEqual(refusal.split("\n"), ["lights.v2.scenario.yaml: littlefs said:", "  a ?[31m line"])


if __name__ == "__main__":
    unittest.main()
