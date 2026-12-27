#!/usr/bin/env python3
"""The test modules of a push run side by side, and the answer reads as one run's (tools/side_by_side.py)."""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import side_by_side  # noqa: E402
from suite_lines import red_tests  # noqa: E402

GREEN = "import unittest\nclass T(unittest.TestCase):\n    def test_a(self): pass\n    @unittest.skip('slow: later')\n    def test_b(self): pass\n"
RED = "import unittest\nclass T(unittest.TestCase):\n    def test_red(self): self.assertEqual(1, 2)\n"
#: Each waits until the other runs too, so one after the other they both fail.
MEET = """import pathlib, time, unittest
class T(unittest.TestCase):
    def test_meet(self):
        here = pathlib.Path(__file__).parent
        (here / "%s").touch()
        end = time.monotonic() + 20
        while not (here / "%s").exists():
            self.assertLess(time.monotonic(), end)
            time.sleep(0.02)
"""


class SideBySideTest(unittest.TestCase):
    def run_files(self, names=(), **files):
        tree = Path(tempfile.mkdtemp())
        (tree / "tests").mkdir()
        for name, text in files.items():
            (tree / "tests" / (name + ".py")).parent.mkdir(exist_ok=True)
            (tree / "tests" / (name + ".py")).write_text(text)
        return side_by_side.run(tree, list(names), dict(os.environ))

    def test_two_files_run_at_the_same_time(self):
        self.assertEqual(self.run_files(test_a=MEET % ("a", "b"), test_b=MEET % ("b", "a")).returncode, 0)

    def test_green_parts_are_one_ok_with_the_sum_of_their_tests_and_skips(self):
        done = self.run_files(test_a=GREEN, test_b=GREEN)
        self.assertEqual(done.returncode, 0)
        self.assertRegex(done.stderr, r"\nRan 4 tests in [\d.]+s\n\nOK \(skipped=2\)\n$")
        self.assertEqual(done.stderr.count("skipped 'slow: later'"), 2)

    def test_one_red_part_makes_the_run_red_and_every_skip_line_comes_before_its_block(self):
        done = self.run_files(["tests.test_a", "tests.test_b"], test_a=RED, test_b=GREEN)
        self.assertEqual(done.returncode, 1)
        self.assertRegex(done.stderr, r"Ran 3 tests in [\d.]+s\n\nFAILED \(failures=1, skipped=1\)\n$")
        self.assertLess(done.stderr.index("skipped 'slow: later'"), done.stderr.index("=" * 70))
        self.assertTrue(any("test_red" in line for line in red_tests(done.stderr)), done.stderr)

    def test_a_part_that_ends_with_no_verdict_is_red_and_named(self):
        done = self.run_files(test_a="import os\nos._exit(0)\n", test_b=GREEN)
        self.assertEqual(done.returncode, 1)
        self.assertIn("FAILED (skipped=1, stopped with no verdict: test_a.py)", done.stderr)

    def test_one_named_module_that_ends_with_no_verdict_is_red_too(self):
        done = self.run_files(["tests.test_a"], test_a="import os\nos._exit(0)\n")
        self.assertEqual(done.returncode, 1)
        self.assertIn("stopped with no verdict: tests.test_a", done.stderr)

    def test_a_test_file_in_a_package_below_runs_once(self):
        done = self.run_files(**{"test_a": GREEN, "below/__init__": "", "below/test_b": RED})
        self.assertRegex(done.stderr, r"Ran 3 tests in [\d.]+s\n\nFAILED \(failures=1, skipped=1\)\n$")

    def test_no_test_file_is_a_run_of_no_test(self):
        self.assertIn("Ran 0 tests", self.run_files().stderr)


if __name__ == "__main__":
    unittest.main()
