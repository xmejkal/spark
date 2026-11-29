"""
P1402 (#2009, R2): `CatalogueRunner`, the core Service that runs one Operation of a frontend's registry from its name and
its JSON values, for a frontend that is not the CLI (the MCP server, the local server). These tests hold its refusals,
each the full envelope with one `unchecked` item, its run through `run_operation` with the frontend's Reporter and the
area's builder bound with `json` true, and its two policies with the `make_consent` seam. The toys are test_core's.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_catalogue_runner
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from fakes import FakeReporter  # noqa: E402
from test_core import TOOL, Toy, Writing  # noqa: E402
from spark.core import codes, outcomes  # noqa: E402
from spark.core.catalogue_runner import CatalogueRunner, EnvelopeResult, RunPolicy  # noqa: E402
from spark.core.operation import COMMON_ARGUMENTS, READS, Argument, Operation  # noqa: E402
from spark.core.outside import build_outside_world  # noqa: E402
from spark.core.renderers import full_envelope  # noqa: E402
from spark.core.result import OperationResult  # noqa: E402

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


if __name__ == "__main__":
    unittest.main()
