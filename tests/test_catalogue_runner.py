"""
P1402 (#2009, R2): `CatalogueRunner`, the core Service that runs one Operation of a frontend's registry from its name and
its JSON values, for a frontend that is not the CLI (the MCP server, the local server). These tests hold its refusals,
each the full envelope with one `unchecked` item, its run through `run_operation` with the frontend's Reporter and the
area's builder bound with `json` true, and its two policies with the `make_consent` seam. The toys are test_core's.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_catalogue_runner
"""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from fakes import FakeReporter  # noqa: E402
from test_core import SOMEONE, TOOL, Masked, Reporting, Toy, Writing  # noqa: E402
from spark.core import codes, outcomes  # noqa: E402
from spark.core.catalogue_runner import CatalogueRunner, EnvelopeResult, RunPolicy  # noqa: E402
from spark.core.describe_operations import DescribeOperations  # noqa: E402
from spark.core.events import BEGIN, LINE  # noqa: E402
from spark.core.operation import COMMON_ARGUMENTS, READS, Argument, Operation  # noqa: E402
from spark.core.outside import build_outside_world  # noqa: E402
from spark.core.privacy import MaskingReporter  # noqa: E402
from spark.core.renderers import full_envelope  # noqa: E402
from spark.core.result import OperationResult  # noqa: E402
from spark.core.text_guards import guard_lines  # noqa: E402

#: The keys of the full envelope, which every answer of the runner holds, a refusal too.
KEYS = sorted(full_envelope(OperationResult(), "t", "o"))


class NoProject(Operation):
    """Operation: a toy that takes no `project`, only a str positional that could name one."""

    name = "no-project"
    arguments = (Argument(("where",), "where", str, "a folder", required=True), COMMON_ARGUMENTS["json"])
    effects = (READS,)

    def run(self, where, *, outside):
        return OperationResult({"where": where})


class Preset(RunPolicy):
    """Strategy: a policy that sets the project itself and refuses nothing."""

    preset = {"project": Path("fixed")}


def never_built(op):
    """An `outside_for` that fails the test: a refusal builds no world."""
    raise AssertionError("a refusal asked for the builder of %s" % op)


def runner(registry=None, outside_for=never_built, policy=None, reporter=None):
    """A CatalogueRunner over `registry` (the toy and the writing toy when None), with tool `t`."""
    return CatalogueRunner(registry or {"toy": Toy, "writing": Writing}, outside_for, reporter or FakeReporter(), policy or RunPolicy(), "t")


def the_toy_s_builder(asked):
    """An `outside_for` whose builder keeps what it is handed and builds a world that finds the toy's flasher."""
    def builder(project, effects, reporter, values):
        asked.append((project, effects, reporter, values))
        return build_outside_world(effects, reporter, find_tool={"flasher": TOOL}.get)
    return lambda op: builder


class TheRefusalsTest(unittest.TestCase):
    """P1402 steps 1 to 3: a refusal is the full envelope with one `unchecked` item, and no world is built."""

    def refused(self, answer, code, op):
        """The one `unchecked` item of `answer`, which must be a refusal of `code` with the full envelope."""
        envelope = answer.envelope
        self.assertIsInstance(answer, EnvelopeResult)
        self.assertEqual((sorted(envelope), len(envelope), envelope["status"], envelope["tool"], envelope["op"], envelope["problems"]),
                         (KEYS, 11, outcomes.COULD_NOT_RUN, "t", op, []))
        self.assertEqual((len(envelope["unchecked"]), envelope["unchecked"][0]["code"], answer.diagnostics), (1, str(code), []))
        return envelope["unchecked"][0]

    def test_an_op_off_the_registry_is_not_served(self):
        item = self.refused(runner().run("deploy", {}), codes.NOT_SERVED, "deploy")
        self.assertEqual(item["fix"], codes.NOT_SERVED.fix)
        self.assertIn("deploy", item["sentence"])

    def test_an_op_that_is_no_str_is_not_served(self):
        for op in (["toy"], 3, None):
            with self.subTest(op=op):
                self.refused(runner().run(op, {}), codes.NOT_SERVED, str(op))

    def test_an_op_that_takes_no_preset_key_is_not_served(self):
        item = self.refused(runner({"no-project": NoProject}, policy=Preset()).run("no-project", {"where": "elsewhere"}),
                            codes.NOT_SERVED, "no-project")
        self.assertEqual(item["fix"], codes.NOT_SERVED.fix)
        self.assertIn("project", item["sentence"])

    def test_values_that_are_no_json_object_are_a_bad_argument_with_the_variant_s_fix(self):
        for values in (["--what", "ok"], "what=ok", 3):
            with self.subTest(values=values):
                item = self.refused(runner().run("toy", values), codes.BAD_ARGUMENT, "toy")
                self.assertEqual(item["fix"], codes.BAD_ARGUMENT_VALUES.fix)

    def test_a_key_no_argument_takes_is_a_bad_argument_with_the_variant_s_fix(self):
        for values in ({"colour": "red"}, {"json": True}):
            with self.subTest(values=values):
                item = self.refused(runner().run("toy", values), codes.BAD_ARGUMENT, "toy")
                self.assertEqual(item["fix"], codes.BAD_ARGUMENT_VALUES.fix)
                self.assertIn(sorted(values)[0], item["sentence"])

    def test_a_value_the_parser_refuses_is_a_bad_argument(self):
        item = self.refused(runner().run("toy", {"left": True, "right": True}), codes.BAD_ARGUMENT, "toy")
        self.assertEqual(item["fix"], codes.BAD_ARGUMENT_VALUES.fix)

    def test_values_none_are_no_values(self):
        asked = []
        answer = runner(outside_for=the_toy_s_builder(asked)).run("toy", None)
        self.assertEqual((answer.envelope["status"], answer.envelope["data"]["what"], len(asked)), (outcomes.OK, "ok", 1))


#: P1402 step 3b: a child Python that runs a toy whose own child prints, through a runner with the frontend's Reporter on
#: stderr, and says the run's status on stderr: its stdout is an MCP server's channel, so it must stay empty.
CHILD = """
import sys
sys.path.insert(0, %r)
from spark.core.catalogue_runner import CatalogueRunner, RunPolicy
from spark.core.events import TerminalReporter
from spark.core.operation import READS, RUNS, Operation
from spark.core.outside import build_bare_outside_world
from spark.core.result import OperationResult

class Printing(Operation):
    name, effects = "printing", (READS, RUNS)

    def run(self, *, outside):
        outside.run([sys.executable, "-c", "print('the child said this')"], check=True)
        return OperationResult({"ran": True})

answer = CatalogueRunner({"printing": Printing}, lambda op: build_bare_outside_world, TerminalReporter(sys.stderr), RunPolicy(), "t")
print(answer.run("printing", {}).envelope["status"], file=sys.stderr)
""" % str(ROOT / "scripts")


class TheRunTest(unittest.TestCase):
    """P1402 step 3b: a run goes through `run_operation` with the frontend's Reporter and the area's builder."""

    def test_a_child_s_output_goes_beside_the_events_and_never_on_stdout(self):
        import subprocess
        ran = subprocess.run([sys.executable, "-c", CHILD], capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
        self.assertEqual((ran.returncode, ran.stdout, ran.stderr.split()), (0, "", ["the", "child", "said", "this", outcomes.OK]))

    def test_an_ok_run_and_a_crash_answer_with_the_eleven_keys(self):
        for what, status in (("ok", outcomes.OK), ("problems", outcomes.PROBLEMS), ("crash", outcomes.COULD_NOT_RUN)):
            with self.subTest(what=what):
                envelope = runner(outside_for=the_toy_s_builder([])).run("toy", {"what": what}).envelope
                self.assertEqual((sorted(envelope), envelope["status"], envelope["tool"], envelope["op"]), (KEYS, status, "t", "toy"))

    def test_the_answer_and_the_events_of_an_operation_with_a_privacy_for_are_masked(self):
        reporter = FakeReporter()
        answer = runner({"masked": Masked}, the_toy_s_builder([]), reporter=reporter).run("masked", {"project": str(SOMEONE)})
        self.assertEqual((answer.envelope["data"], answer.envelope["problems"][0]["subject"]), ({"project": "<project>"}, "<project>"))
        self.assertEqual([event.text for event in reporter.events], ["reading <project>"])
        self.assertNotIn(str(SOMEONE), json.dumps(answer.envelope))

    def test_the_events_reach_the_frontend_s_reporter(self):
        reporter = FakeReporter()
        runner({"reporting": Reporting}, the_toy_s_builder([]), reporter=reporter).run("reporting", {})
        self.assertEqual([(event.kind, event.text) for event in reporter.events], [(BEGIN, None), (LINE, "said now")])

    def test_the_builder_gets_the_project_the_masked_reporter_and_json_true(self):
        asked, reporter = [], FakeReporter()
        runner({"masked": Masked}, the_toy_s_builder(asked), reporter=reporter).run("masked", {"project": str(SOMEONE)})
        project, effects, handed, values = asked[0]
        self.assertEqual((len(asked), project, effects, values), (1, SOMEONE, (READS,), {"project": SOMEONE, "json": True}))
        self.assertEqual((type(handed), handed.inner), (MaskingReporter, reporter))

    def test_a_crash_s_traceback_is_in_the_diagnostics_guarded_and_never_in_the_envelope(self):
        answer = runner(outside_for=the_toy_s_builder([])).run("toy", {"what": "crash"})
        self.assertEqual(answer.envelope["unchecked"][0]["code"], codes.CRASH)
        self.assertEqual(answer.diagnostics[:2], ["toy: crashed, RuntimeError", codes.CRASH.fix])
        self.assertIn("RuntimeError: boom at /opt/someone/project", answer.diagnostics)
        self.assertEqual(answer.diagnostics, guard_lines("\n".join(answer.diagnostics)).split("\n"))
        self.assertNotIn("boom", json.dumps(answer.envelope))

    def test_a_crash_s_lines_go_through_the_guard(self):
        class Raw(Toy):
            def run(self, project, what, left, right, *, outside):
                return OperationResult(diagnostics=["a \x1b[31mred\x1b[0m line"])
        answer = runner({"toy": Raw}, the_toy_s_builder([])).run("toy", {})
        self.assertEqual(answer.diagnostics, guard_lines("a \x1b[31mred\x1b[0m line").split("\n"))
        self.assertNotIn("\x1b", "".join(answer.diagnostics))

    def test_describe_is_describe_operations_data_over_the_registry(self):
        registry = {"toy": Toy, "writing": Writing, "masked": Masked}
        self.assertEqual(runner(registry).describe(), DescribeOperations(registry).run(outside=None).data)
        self.assertEqual([one["op"] for one in runner(registry).describe()["operations"]], ["toy", "writing", "masked"])


if __name__ == "__main__":
    unittest.main()
