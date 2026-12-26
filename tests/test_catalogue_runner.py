"""
P1402 (#2009, R2): `CatalogueRunner`, the core Service that runs one Operation of a frontend's registry from its name and
its JSON values, for a frontend that is not the CLI (the MCP server, the local server). These tests hold its refusals,
each the full envelope with one `unchecked` item, its run through `run_operation` with the frontend's Reporter and the
area's builder bound with `json` true, and its two policies with the `make_consent` seam. P1430 (#2047) adds the policy's
`privacy_for` and what `describe()` hides. The toys are test_core's, and this file's own.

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
from test_core import Toy, Writing  # noqa: E402
from platform_base.core import outcomes  # noqa: E402
from platform_base.core.catalogue_runner import CatalogueRunner, EnvelopeResult, RunPolicy  # noqa: E402
from platform_base.core.renderers import full_envelope  # noqa: E402
from platform_base.core.result import OperationResult  # noqa: E402

#: The keys of the full envelope, which every answer of the runner holds, a refusal too.
KEYS = sorted(full_envelope(OperationResult(), "t", "o"))
#: The words and the fixes of the refusals, as an agent reads them: literals, so a test never takes the code's own text.
NOT_SERVED, NEEDS_YES, BAD_ARGUMENT = "not_served", "needs_yes", "bad_argument"
def never_built(op):
    """An `outside_for` that fails the test: a refusal builds no world."""
    raise AssertionError("a refusal asked for the builder of %s" % op)


def runner(registry=None, outside_for=never_built, policy=None, reporter=None):
    """A CatalogueRunner over `registry` (the toy and the writing toy when None), with tool `t`."""
    return CatalogueRunner(registry or {"toy": Toy, "writing": Writing}, outside_for, reporter or FakeReporter(), policy or RunPolicy(), "t")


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

    def test_every_operation_s_own_argument_left_out_is_a_bad_argument_never_a_crash_is_P1822(self):
        from platform_base.core.operation import own_argument
        from spark.operation_catalogue import CATALOGUE
        everything = runner(CATALOGUE)
        by_argparse = []
        for op, entry in CATALOGUE.items():
            own = own_argument(entry)
            if own is None or own.kind is bool or own.nargs == "?":
                continue
            with self.subTest(op=op):
                item = self.refused(everything.run(op, {}), BAD_ARGUMENT, op)
                if "are required" in item["sentence"]:  # argparse's own sentence for a flag that is required comes first
                    by_argparse.append(op)
                else:
                    self.assertIn("needs `%s`" % own.dest, item["sentence"])
        self.assertEqual(by_argparse, ["keep-picture", "features-set"])  # the two whose other flag is required: a third must be looked at


def relayed(line):
    """The consent a frontend relays to the person."""
    return "relayed"


#: P1430: the places of the policy's mask, and an account token that only the policy knows.
HERE, STORE, HOME, TOKEN = Path("/opt/someone/p"), Path("/opt/someone/store"), Path("/opt/someone"), "tok-1430-secret"


if __name__ == "__main__":
    unittest.main()
