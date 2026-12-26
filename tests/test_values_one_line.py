"""
P1673 (#2386): every sentence that reaches a Finding holds its values on one line, since `findings_block` keeps a
sentence's own line breaks (P1293). A catalogue-wide run plants a line break in each value of every reading Operation and
finds no extra line in the text report, and the sentences that other areas build as plain strings are pinned one by one.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_values_one_line
"""

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark import operation_catalogue  # noqa: E402
from spark.bench.deploy_gate import GateClosedError  # noqa: E402
from platform_base.core.cli import HelpText, run_cli  # noqa: E402
from platform_base.core.argument_tokens import argv_of  # noqa: E402
from platform_base.core.operation import JSON_DEST, READS  # noqa: E402
from platform_base.core.result import Refusal  # noqa: E402
from platform_base.core.text_guards import ValueMessageError  # noqa: E402
from spark.firmware import import_probe  # noqa: E402

#: What a planted value ends in: after a line break it would be a line of its own, which a flat value never has.
FAKE = "FAKELINE"
BREAKS = ("\n", "\r", "\r\n")


def planted_value(argument, folder):
    """A value of `argument` that holds a line break, or the argument's own first choice or default when it is no text."""
    if argument.choices:
        return next(iter(argument.choices))
    if argument.kind is bool:
        return False
    word = "x%s" + FAKE
    one = {str: word, Path: Path(folder) / word, int: 2}[argument.kind]
    if argument.repeats:
        return [one]
    if argument.nargs not in (None, "?"):
        return [one] * (argument.nargs if isinstance(argument.nargs, int) else 2)
    return one


def fake_lines(text):
    """The lines of `text` that start with the planted word: none when each value stayed on its line."""
    return [line for line in text.replace("\r", "\n").split("\n") if line.strip().startswith(FAKE)]


class TheCatalogueTest(unittest.TestCase):
    """A `\\n`, a `\\r` and a `\\r\\n` planted in each value of every Operation that only reads makes no line of the text report."""

    def test_a_line_break_in_one_value_makes_no_line_in_any_reading_operation_s_text_report(self):
        reads = [op for op, entry in operation_catalogue.CATALOGUE.items() if set(entry.effects) == {READS}]
        for op in reads:
            for target in [argument.dest for argument in operation_catalogue.CATALOGUE[op]().arguments if argument.dest != JSON_DEST]:
                for brk in BREAKS:
                    operation = operation_catalogue.CATALOGUE[op]()
                    with tempfile.TemporaryDirectory() as folder:
                        values = self._with_break(operation, folder, "", brk, target)
                        out, err = io.StringIO(), io.StringIO()
                        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                            try:
                                run_cli(HelpText(op), operation, argv_of(operation, values), outside_builder=operation_catalogue.outside_builder_for(op))
                            except SystemExit:
                                pass
                    with self.subTest(op=op, argument=target, brk=repr(brk)):
                        self.assertEqual(fake_lines(out.getvalue() + err.getvalue()), [])
        self.assertGreaterEqual(len(reads), 19)

    @staticmethod
    def _with_break(operation, folder, plain, brk, target):
        """The values of every argument of `operation` as `planted_value` makes them, each `%s` of a text filled with `plain`
        (no break), except those of the argument `target`, which get `brk`, and the arguments that are not required, which keep their default: one planted value at a time, so no earlier refusal hides a leak."""
        def filled(value, fill):
            if isinstance(value, list):
                return [filled(item, fill) for item in value]
            return Path(str(value).replace("%s", fill)) if isinstance(value, Path) else value.replace("%s", fill) if isinstance(value, str) else value
        return {argument.dest: filled(planted_value(argument, folder), brk) if argument.dest == target
                else filled(planted_value(argument, folder), plain) if argument.required else argument.default
                for argument in operation.arguments if argument.dest != JSON_DEST}


class TheSentencesTest(unittest.TestCase):
    """The plain-string sentences of the areas that the inventory of P1293 named: each value stays on its line."""

    def test_the_gate_s_error_is_a_value_message_error(self):
        self.assertTrue(issubclass(GateClosedError, ValueMessageError))
        self.assertEqual(str(GateClosedError("no token: %s", "a\nb", reason="x")), "no token: a?b")

    def test_an_import_that_died_with_a_line_break_in_its_last_line_is_one_line(self):
        # the last line of stderr is cut at every break `splitlines` knows, so no break is left in the Refusal (pinned here)
        class Done:
            timed_out, returncode, stderr = False, 1, "Traceback\nValueError: a\rb\x0bFAKELINE\u2028c"

        class Probe:
            def call(self, *args):
                return Done()

        original = import_probe.IsolatedPython
        import_probe.IsolatedPython = lambda run: Probe()
        try:
            _, refusal = import_probe.import_one("m", Path("f"), 5, None)
        finally:
            import_probe.IsolatedPython = original
        self.assertIsInstance(refusal, Refusal)
        self.assertEqual(str(refusal).splitlines(), [str(refusal)])


if __name__ == "__main__":
    unittest.main()
