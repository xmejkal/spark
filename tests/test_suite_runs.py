"""
Proof of the suite's two runs (P425): the quick run on the push hook skips the tests marked `@slow`, and the full run
(`tools/check_commit.py --full`) runs every test.

The suite took 109 to 127 s on the push hook; six classes and modules cost 54 to 70 s of it. A mark needs more than about 2 s
and a checkable reason. The quick run's line must not be quotable as the suite's count: it says how many tests it skipped,
and it counts only the slow skips, never a real one (a missing tool).

    python3 -m unittest discover -s tests
"""

import ast
import contextlib
import importlib.util
import io
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit
import suite_runs  # noqa: E402
from test_check_commit import own_env, repo_with  # noqa: E402

TESTS = Path(__file__).resolve().parent
ROOT = TESTS.parent
sys.path.insert(0, str(ROOT / "tools"))

import check_commit  # noqa: E402
import mutate  # noqa: E402

#: A tiny tree's test module: three plain tests, one slow, one real skip.
TINY_TESTS = (
    "import unittest\nfrom suite_runs import slow\n\n\n"
    "class T(unittest.TestCase):\n"
    "    def test_a(self): pass\n"
    "    def test_b(self): pass\n"
    "    @slow('a pretend build, 9 s on 2026-10-26')\n"
    "    def test_slow_one(self): pass\n"
    "    @unittest.skip('no tool here')\n"
    "    def test_real_skip(self): pass\n")


def tiny_tree(extra=None):
    """A committed tree whose suite is TINY_TESTS, with the real suite_runs.py and outcomes.py, archived to a folder."""
    files = {"scripts/platform_base/core/outcomes.py": (ROOT / "scripts" / "platform_base" / "core" / "outcomes.py").read_text(),
             "tests/suite_runs.py": (TESTS / "suite_runs.py").read_text(),
             "tests/test_t.py": TINY_TESTS}
    files.update(extra or {})
    scratch = Path(tempfile.mkdtemp())
    check_commit.archive(repo_with(files), "HEAD", scratch)
    return scratch


def child(tree, suite=None, verbose=False):
    """The tree's suite run as a child, with SPARK_SUITE `suite` or unset: (its stderr, its exit code)."""
    env = {name: value for name, value in own_env().items() if name != "SPARK_SUITE"}
    if suite is not None:
        env["SPARK_SUITE"] = suite
    done = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"] + (["-v"] if verbose else []),
                          cwd=str(tree), capture_output=True, text=True, env=env, timeout=120)
    return done.stderr, done.returncode


def seconds_hidden(line):
    return re.sub(r"in [\d.]+ s", "in S s", line)


class TheSlowMarkTest(unittest.TestCase):
    def test_a_marked_test_runs_in_a_plain_run(self):
        said, code = child(tiny_tree())
        self.assertEqual(code, 0, said)
        self.assertIn("Ran 4 tests", said)
        self.assertIn("OK (skipped=1)", said, "only the real skip is skipped")

    def test_a_marked_test_is_skipped_when_the_suite_is_quick_with_a_reason_that_starts_slow(self):
        said, code = child(tiny_tree(), suite="quick", verbose=True)
        self.assertEqual(code, 0, said)
        self.assertIn("Ran 4 tests", said)
        self.assertIn("test_slow_one (test_t.T) ... skipped 'slow: a pretend build, 9 s on 2026-10-26'", said)
        self.assertIn("test_real_skip (test_t.T) ... skipped 'no tool here'", said)
        self.assertIn("OK (skipped=2)", said)

    def test_any_other_value_of_the_variable_is_a_plain_run(self):
        said, code = child(tiny_tree(), suite="full")
        self.assertEqual(code, 0, said)
        self.assertIn("OK (skipped=1)", said)

    def test_a_marked_class_skips_its_set_up_class_too(self):
        tree = tiny_tree({"tests/test_c.py": (
            "import unittest\nfrom suite_runs import slow\n\n\n"
            "@slow('a pretend class, 9 s on 2026-10-26')\n"
            "class C(unittest.TestCase):\n"
            "    @classmethod\n    def setUpClass(cls): raise RuntimeError('built')\n"
            "    def test_x(self): pass\n")})
        said, code = child(tree, suite="quick")
        self.assertEqual(code, 0, said)
        self.assertIn("Ran 5 tests", said)
        self.assertIn("OK (skipped=3)", said)

    def test_a_mark_with_no_reason_is_refused(self):
        for empty in ("", "   "):
            with self.assertRaises(ValueError):
                suite_runs.slow(empty)

    def test_every_mark_in_the_suite_names_its_seconds_and_its_date(self):
        marks = []
        for path in sorted(TESTS.glob("test_*.py")):
            for node in ast.walk(ast.parse(path.read_text())):
                if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                    marks += [(path.name, node.name, ast.literal_eval(mark.args[0]))
                              for mark in node.decorator_list
                              if isinstance(mark, ast.Call) and getattr(mark.func, "id", "") == "slow"]
        self.assertEqual(sorted((file, name) for file, name, _ in marks), [
            ("test_browser_walk.py", "test_a_renamed_pin_name_fails_the_firmware_step_with_the_pages_words"),
            ("test_check_spine.py", "AnSpiOrI2cPartBuildsOnEveryShippedBoardTest"),
            ("test_check_spine.py", "TheWalksC6BoardBuildsForRealTest"),
            ("test_clean_install.py", "test_the_walk_passes_on_this_tree_and_its_last_line_says_where_the_build_stopped"),
            ("test_clean_install.py", "test_the_walk_passes_with_the_systems_python_3_9"),
            ("test_journey_basic.py", "TheBasicJourneyTest"),
            ("test_json_contracts.py", "test_every_reason_raised_is_in_the_table"),
            ("test_mutate.py", "AMutantThatCannotLoadIsRefusedTest"),
            ("test_mutate.py", "AStaleLockTest"),
            ("test_mutate.py", "AnEscapedMutationTest"),
            ("test_mutate.py", "NearTestsFirstTest"),
            ("test_mutate.py", "StaleBytecodeTest"),
            ("test_mutate.py", "TheBudgetTest"),
            ("test_mutate.py", "TheCatchersRunFirstTest"),
            ("test_mutate.py", "TheLedgerCatchersJoinTheSetTest"),
            ("test_mutate.py", "TheLedgerTest"),
            ("test_mutate.py", "TheTiersTest"),
            ("test_needs.py", "test_a_catalog_pick_whose_name_would_end_the_board_s_comment_is_built_with_it_inert"),
            ("test_tabbed_page.py", "test_the_real_tsci_exports_a_circuit"),
            ("test_wire_routing.py", "test_a_layout_with_nothing_undrawn_routes_once"),
            ("test_wire_routing.py", "test_the_e_paper_on_the_c6_draws_every_jumper"),
            ("test_wire_routing.py", "test_the_e_paper_s_retry_takes_three_routings_and_these_states"),
            ("test_xiao_record.py", "TheLibraryXiaoBuildsAButtonAndAnLedTest"),
        ])
        for file, name, reason in marks:
            self.assertRegex(reason, r"\d+(\.\d+)?( to \d+)? s on \d{4}-\d{2}-\d{2}$", "%s %s" % (file, name))


class TheQuickRunAndTheFullRunSayWhatTheyRanTest(unittest.TestCase):
    def test_the_quick_line_counts_the_slow_skip_and_not_the_real_one(self):
        line, ok, left, _, _ = check_commit.measure(tiny_tree())
        self.assertTrue(ok, line)
        self.assertEqual(left, [])
        self.assertEqual(seconds_hidden(line), "quick run: Ran 3 of 4 tests in S s "
                         "(1 slow test skipped; the full run is check_commit.py --full) / OK (skipped=2)")

    def test_the_full_line_names_every_test_it_ran(self):
        line, ok, left, _, _ = check_commit.measure(tiny_tree(), full=True)
        self.assertTrue(ok, line)
        self.assertEqual(seconds_hidden(line), "full run: Ran 4 tests in S s / OK (skipped=1)")

    def test_the_full_run_runs_the_slow_tests_even_when_the_gate_s_own_environment_says_quick(self):
        with mock.patch.dict(os.environ, {"SPARK_SUITE": "quick"}):
            line, ok, left, _, _ = check_commit.measure(tiny_tree(), full=True)
        self.assertEqual(seconds_hidden(line), "full run: Ran 4 tests in S s / OK (skipped=1)")

    def test_two_slow_tests_are_said_in_the_plural(self):
        tree = tiny_tree({"tests/test_u.py": (
            "import unittest\nfrom suite_runs import slow\n\n\n"
            "class U(unittest.TestCase):\n"
            "    @slow('another pretend build, 3 s on 2026-10-26')\n"
            "    def test_slow_two(self): pass\n")})
        line, ok, left, _, _ = check_commit.measure(tree)
        self.assertEqual(seconds_hidden(line), "quick run: Ran 3 of 5 tests in S s "
                         "(2 slow tests skipped; the full run is check_commit.py --full) / OK (skipped=3)")

    def test_a_failure_is_said_after_the_counts(self):
        tree = tiny_tree({"tests/test_f.py": "import unittest\n\n\nclass F(unittest.TestCase):\n    def test_f(self): self.fail('x')\n"})
        line, ok, left, _, _ = check_commit.measure(tree)
        self.assertFalse(ok)
        self.assertTrue(line.startswith("quick run: Ran 4 of 5 tests in "), line)
        self.assertTrue(line.endswith("/ FAILED (failures=1, skipped=2)"), line)

    def test_a_red_run_names_each_red_test_and_its_error_and_a_green_one_names_none(self):
        # P797: a red push said only "FAILED (failures=1)", and the red test had to be found by hand.
        tree = tiny_tree({"tests/test_f.py": ("import unittest\n\n\nclass F(unittest.TestCase):\n"
                                              "    def test_f(self): self.fail('x')\n"
                                              "    def test_e(self): raise KeyError('k')\n")})
        line, ok, left, red, _ = check_commit.measure(tree)
        self.assertFalse(ok)
        named = sorted(each.split(" (")[0] for each in red)  # 3.11+ adds the method to the brackets
        self.assertEqual(named, ["AssertionError: x", "ERROR: test_e", "FAIL: test_f", "KeyError: 'k'"], red)
        self.assertEqual(check_commit.measure(tiny_tree())[3], [], "a green run names nothing")

    def test_the_suite_runs_with_the_gate_s_archive_marker(self):
        # P797: without it the address test finds no repository in the archive and skips at every push.
        tree = tiny_tree({"tests/test_g.py": ("import os, unittest\nfrom suite_runs import GATE_ARCHIVE, GATE_TREE\n\n\n"
                                              "class G(unittest.TestCase):\n"
                                              "    def test_g(self): self.assertEqual(os.environ.get(GATE_TREE), GATE_ARCHIVE)\n")})
        line, ok, left, red, _ = check_commit.measure(tree)
        self.assertTrue(ok, red)

    def test_a_red_push_names_the_first_red_tests_and_counts_the_rest(self):
        red = [line for number in range(7) for line in ("FAIL: test_%d (m.T)" % number, "AssertionError: %d" % number)]
        shown = check_commit.red_shown(red)
        self.assertEqual(shown, red[:2 * check_commit.RED_TESTS_SHOWN] + ["… and 2 more red tests"])
        self.assertEqual(check_commit.red_shown(red[:2 * check_commit.RED_TESTS_SHOWN]), red[:2 * check_commit.RED_TESTS_SHOWN])
        self.assertEqual(check_commit.red_shown(red[:12])[-1], "… and 1 more red test")

    def test_two_red_files_are_both_named_and_the_skips_of_a_file_that_reports_after_them_still_count(self):
        # Each file runs in a Python of its own, so the answers are put together: one verdict, and no red test or skip lost.
        red = "import unittest\n\n\nclass %s(unittest.TestCase):\n    def test_%s(self): self.fail('%s')\n"
        tree = tiny_tree({"tests/test_%s.py" % name: red % (name.upper(), name, name) for name in "fg"})
        line, ok, left, named, _ = check_commit.measure(tree)
        self.assertFalse(ok)
        self.assertEqual(seconds_hidden(line), "quick run: Ran 5 of 6 tests in S s "
                         "(1 slow test skipped; the full run is check_commit.py --full) / FAILED (failures=2, skipped=2)")
        self.assertEqual(sorted(each.split(" (")[0] for each in named), ["AssertionError: f", "AssertionError: g", "FAIL: test_f", "FAIL: test_g"])

    def test_a_file_whose_python_dies_is_red_and_named(self):
        tree = tiny_tree({"tests/test_d.py": "import os, unittest\n\n\nclass D(unittest.TestCase):\n    def test_d(self): os._exit(0)\n"})
        line, ok, left, named, _ = check_commit.measure(tree)
        self.assertFalse(ok, line)
        self.assertIn("FAILED (errors=1", line)
        self.assertEqual(named, ["ERROR: test_d.py (it stopped before it said how many tests ran)"])

    def test_a_file_that_says_ok_and_then_stops_red_is_named(self):
        tree = tiny_tree({"tests/test_x.py": "import atexit, os, unittest\n\natexit.register(os._exit, 3)\n\n\nclass X(unittest.TestCase):\n    def test_x(self): pass\n"})
        line, ok, left, named, _ = check_commit.measure(tree)
        self.assertFalse(ok, line)
        self.assertEqual(named, ["ERROR: test_x.py (its tests passed, and its Python then stopped with code 3)"])

    def test_a_failure_that_quotes_a_slow_skip_does_not_raise_the_count(self):
        # A traceback can hold a child run's -v lines. The verdict's own skipped=N says there was no skip at all.
        tree = tiny_tree({"tests/test_t.py": (
            "import unittest\n\n\nclass T(unittest.TestCase):\n"
            "    def test_a(self): pass\n"
            "    def test_quotes(self): self.fail(\"a child said ... skipped 'slow: a pretend build\")\n")})
        line, ok, left, _, _ = check_commit.measure(tree)
        self.assertFalse(ok)
        self.assertEqual(seconds_hidden(line), "quick run: Ran 2 of 2 tests in S s "
                         "(0 slow tests skipped; the full run is check_commit.py --full) / FAILED (failures=1)")


#: Three tests that could not run for a missing tool (two for node, one for pdftotext), and one that ran.
TOOL_SKIPS = ("import os, sys, unittest\nsys.path.insert(0, os.path.dirname(__file__))\nfrom suite_runs import needs_tool\n\n\n"
              "class N(unittest.TestCase):\n"
              "    @needs_tool(None, 'node', '/spark:setup add node')\n    def test_n1(self): pass\n"
              "    @needs_tool(None, 'node', '/spark:setup add node')\n    def test_n2(self): pass\n"
              "    @needs_tool(None, 'pdftotext', '/spark:setup add pdftotext')\n    def test_p(self): pass\n"
              "    def test_ran(self): pass\n")


class ATestThatCouldNotRunForAMissingToolIsNotAPassTest(unittest.TestCase):
    """P1813 #2587: `measure` counts the skips whose reason starts with TOOL_MISSING and says could-not-run for them, in every run."""

    NODE_AND_PDFTOTEXT = ["  node (2 tests): /spark:setup add node", "  pdftotext (1 test): /spark:setup add pdftotext"]

    def said(self, run):
        return ["could not run: the %s skipped 3 tests because a tool is missing, and a skip is no pass (P1813):" % run] + self.NODE_AND_PDFTOTEXT

    def test_a_quick_run_names_each_missing_tool_and_its_fix(self):
        line, ok, left, red, unchecked = check_commit.measure(tiny_tree({"tests/test_n.py": TOOL_SKIPS}))
        self.assertTrue(ok, line)
        self.assertEqual(unchecked, self.said("quick run"))

    def test_a_full_run_counts_them_too(self):
        unchecked = check_commit.measure(tiny_tree({"tests/test_n.py": TOOL_SKIPS}), full=True)[4]
        self.assertEqual(unchecked, self.said("full run"))

    def test_a_story_run_and_the_fast_checks_count_them_too(self):
        tree = tiny_tree({"tests/test_n.py": TOOL_SKIPS})
        story = check_commit.story_tests.StoryTests(("test_n",), check_commit.story_tests.CHOSEN, None, 10)
        self.assertEqual(check_commit.measure(tree, story=story).could_not_run, self.said("story run"))
        self.assertEqual(check_commit.measure(tree, story=story, tests=("test_n",))[4], self.said("fast checks"))

    def test_a_plain_skip_and_a_slow_skip_are_not_tool_skips(self):
        self.assertEqual(check_commit.measure(tiny_tree())[4], [], "tiny_tree has one slow skip and one plain skip")

    def test_a_failure_that_quotes_a_tool_skip_line_counts_none(self):
        # A traceback can hold a child run's -v lines; the verdict's own skipped=N (none here) caps the count.
        tree = tiny_tree({"tests/test_t.py": (
            "import unittest\n\n\nclass T(unittest.TestCase):\n"
            "    @unittest.skip('a plain skip')\n    def test_plain(self): pass\n"
            "    def test_quotes(self): self.fail(\"a child said ... skipped 'tool missing: node; /spark:setup add node'\")\n")})
        line, ok, left, red, unchecked = check_commit.measure(tree)
        self.assertFalse(ok)
        self.assertEqual(unchecked, [], "the run has a skip of its own, so the verdict's skipped=1 does not cap it: the failure block is cut")

    def test_a_green_test_that_prints_a_skip_line_is_not_a_skip(self):
        # no failure block cuts it off: the verdict's skipped=N, here none, is the cap
        tree = tiny_tree({"tests/test_t.py": (
            "import sys, unittest\n\n\nclass T(unittest.TestCase):\n"
            "    def test_a(self): sys.stderr.write(\"\\na child said ... skipped 'tool missing: node; /spark:setup add node'\\n\")\n")})
        self.assertEqual(check_commit.measure(tree).could_not_run, [])

    def test_a_green_test_that_prints_a_ran_line_does_not_make_the_run_one_of_no_test(self):
        tree = tiny_tree({"tests/test_t.py": (
            "import sys, unittest\n\n\nclass T(unittest.TestCase):\n"
            "    def test_a(self): sys.stderr.write('\\nRan 0 tests in 0.000s\\nOK\\n')\n")})
        line, ok, left, red, unchecked = check_commit.measure(tree)
        self.assertTrue(ok, line)
        self.assertEqual(unchecked, [])
        self.assertIn("Ran 1 of 1 tests", line)

    def test_a_skip_in_set_up_class_and_in_set_up_module_is_counted(self):
        tree = tiny_tree({"tests/test_t.py": (
            "import os, sys, unittest\nsys.path.insert(0, os.path.dirname(__file__))\nfrom suite_runs import tool_missing\n\n\n"
            "class C(unittest.TestCase):\n"
            "    @classmethod\n    def setUpClass(cls): raise unittest.SkipTest(tool_missing('bun', '/spark:setup add bun'))\n"
            "    def test_x(self): pass\n\n\n"
            "class Plain(unittest.TestCase):\n    def test_ran(self): pass\n"),
            "tests/test_m.py": (
            "import os, sys, unittest\nsys.path.insert(0, os.path.dirname(__file__))\nfrom suite_runs import tool_missing\n\n\n"
            "def setUpModule(): raise unittest.SkipTest(tool_missing('bun', '/spark:setup add bun'))\n\n\n"
            "class M(unittest.TestCase):\n    def test_y(self): pass\n")})
        unchecked = check_commit.measure(tree)[4]
        self.assertEqual(unchecked[1:], ["  bun (2 tests): /spark:setup add bun"], unchecked)

    def test_a_reason_that_holds_an_apostrophe_is_counted_in_its_double_quotes(self):
        tree = tiny_tree({"tests/test_t.py": (
            "import os, sys, unittest\nsys.path.insert(0, os.path.dirname(__file__))\nfrom suite_runs import needs_tool\n\n\n"
            "class T(unittest.TestCase):\n    @needs_tool(None, \"the converter's packages\", 'bun install')\n    def test_x(self): pass\n")})
        self.assertEqual(check_commit.measure(tree)[4][1:], ["  the converter's packages (1 test): bun install"])

    def test_a_slow_skip_with_an_apostrophe_is_counted_as_slow(self):
        tree = tiny_tree({"tests/test_t.py": (
            "import os, sys, unittest\nsys.path.insert(0, os.path.dirname(__file__))\nfrom suite_runs import slow\n\n\n"
            "class T(unittest.TestCase):\n    @slow(\"it's a pretend build, 9 s on 2026-12-13\")\n    def test_x(self): pass\n"
            "    def test_y(self): pass\n")})
        self.assertIn("(1 slow test skipped;", check_commit.measure(tree)[0])

    def test_a_run_of_no_test_is_could_not_run_in_every_run(self):
        empty = {"tests/test_t.py": "import unittest\n"}
        for word, options in (("quick run", {}), ("full run", {"full": True})):
            with self.subTest(run=word):
                line, ok, left, red, unchecked = check_commit.measure(tiny_tree(empty), **options)
                self.assertTrue(ok, line)
                self.assertEqual(unchecked, ["could not run: the %s ran no test, and a run of none is no pass (P1813)" % word])
        self.assertEqual(check_commit.measure(tiny_tree())[4], [])


def gate_said(argv, left=()):
    """`main` with everything but the measure stubbed: (what measure was asked, what the gate printed)."""
    said, asked = io.StringIO(), []

    def measured(tree, full=False, story=None):
        asked.append(full and story is None)  # a full run is given no story (P714)
        return "quick run: Ran 1 of 2 tests in 1.0 s (1 slow test skipped) / OK", True, list(left), [], []

    archived = []
    with mock.patch.object(check_commit, "archive", side_effect=lambda root, commit, into: archived.append(commit)), \
            mock.patch.object(check_commit, "measure", side_effect=measured), \
            mock.patch.object(check_commit, "size_line", return_value="size"), \
            mock.patch.dict(sys.modules, {"check_backlog": mock.Mock(main=mock.Mock(return_value=0))}), \
            contextlib.redirect_stdout(said):
        code = check_commit.main(argv)
    return code, asked, archived, said.getvalue()


class TheFullRunIsAskedForTest(unittest.TestCase):
    def test_no_flag_is_not_the_full_run_and_measures_head(self):
        code, asked, archived, said = gate_said([])
        self.assertEqual((code, asked, archived), (check_commit.EXIT_OK, [False], ["HEAD"]))

    def test_full_after_a_commit_or_before_it_is_the_full_run_of_that_commit(self):
        for argv in (["abc1234", "--full"], ["--full", "abc1234"]):
            code, asked, archived, said = gate_said(argv)
            self.assertEqual((code, asked, archived), (check_commit.EXIT_OK, [True], ["abc1234"]), argv)

    def test_full_alone_is_the_full_run_of_head(self):
        self.assertEqual(gate_said(["--full"])[1:3], ([True], ["HEAD"]))

    def test_the_quick_gate_says_the_board_check_and_the_size_line_come_on_top_and_the_full_gate_does_not(self):
        quick = gate_said([])[3]
        self.assertRegex(quick, r"\n  quick run: the seconds above are the tests alone; the board check and the size line come on top, \d+ s for the whole gate\n")
        self.assertIn(" as committed, quick run: Ran 1 of 2 tests in 1.0 s (1 slow test skipped) / OK\n", quick)
        self.assertNotIn("the seconds above", gate_said(["--full"])[3])

    def test_an_unknown_flag_is_refused_by_the_parser(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as stopped:
            check_commit.main(["--every-test"])
        self.assertEqual(stopped.exception.code, 2)


class AMutationRunNeverRunsTheQuickRunTest(unittest.TestCase):
    def test_the_environment_of_a_mutation_run_has_no_suite_variable(self):
        with mock.patch.dict(os.environ, {"SPARK_SUITE": "quick", "SPARK_KEPT": "kept", suite_runs.GATE_TREE: suite_runs.GATE_ARCHIVE}):
            with mutate._from_source("mutate-test-") as environment:
                self.assertNotIn("SPARK_SUITE", environment)
                self.assertNotIn(suite_runs.GATE_TREE, environment, "a mutation copy is never the gate's archive (P797)")
                self.assertEqual(environment["SPARK_KEPT"], "kept", "only those two variables go")
                self.assertEqual(environment["PYTHONDONTWRITEBYTECODE"], "1")


class NeedsLittlefsTest(unittest.TestCase):
    def test_it_skips_exactly_where_the_littlefs_package_is_missing(self):
        # P452: a mark that always skips would hide 24 tests on the Python that has the package
        marked = suite_runs.needs_littlefs(lambda: None)
        self.assertEqual(getattr(marked, "__unittest_skip__", False), importlib.util.find_spec("littlefs") is None)
        if hasattr(marked, "__unittest_skip_why__"):
            self.assertFalse(marked.__unittest_skip_why__.startswith(suite_runs.SLOW_PREFIX), "the gate counts it as a real skip")
            self.assertTrue(marked.__unittest_skip_why__.startswith(suite_runs.TOOL_MISSING), "and as a tool skip")


class TheToolSkipHasOneFormTest(unittest.TestCase):
    """P1813 #2587: a skip for a missing tool says `tool missing: <tool>; <fix>`, so the gate can count it as could-not-run."""

    def test_the_reason_names_the_tool_and_one_fix(self):
        self.assertEqual(suite_runs.tool_missing("node", "/spark:setup add node"), "tool missing: node; /spark:setup add node")
        self.assertEqual(suite_runs.tool_missing("ruff", "uv tool install ruff==0.17.1"), "tool missing: ruff; uv tool install ruff==0.17.1")

    def test_the_mark_skips_where_the_tool_is_not_found_and_says_the_reason(self):
        for found in (None, ""):
            marked = suite_runs.needs_tool(found, "bun", "/spark:setup add bun")(lambda: None)
            self.assertEqual((marked.__unittest_skip__, marked.__unittest_skip_why__), (True, "tool missing: bun; /spark:setup add bun"))
        self.assertFalse(getattr(suite_runs.needs_tool("/usr/bin/bun", "bun", "/spark:setup add bun")(lambda: None), "__unittest_skip__", False))

    WORDS = re.compile(r"not installed|not found|is not there|not available|missing|\bno (tsci|ruff|node|bun|tsc|curl|git|zsh|bash|pdftotext|littlefs|rich|mpremote|esptool)\b",
                       re.IGNORECASE)
    MAKERS = {"tool_missing", "needs_tool"}

    def test_a_skip_that_says_a_tool_is_missing_starts_with_the_prefix(self):
        # The guard: a new "x is not installed" skip that the gate would pass as a green skip fails here. Only a call of a
        # maker (or a name that suite_runs holds as a tool_missing reason) is safe; any other reason is read for its words.
        skippers = {"skipTest", "skipUnless", "skipIf", "skip", "SkipTest"}
        said = []
        for path in sorted(TESTS.glob("test_*.py")):
            for node in ast.walk(ast.parse(path.read_text())):
                if not (isinstance(node, ast.Call) and getattr(node.func, "attr", getattr(node.func, "id", "")) in skippers):
                    continue
                for reason in [each.value for each in node.keywords if each.arg == "reason"] or node.args[-1:]:  # skipUnless(found, reason), skipTest(reason)
                    made = {getattr(each.func, "attr", getattr(each.func, "id", "")) for each in ast.walk(reason) if isinstance(each, ast.Call)}
                    held = isinstance(reason, ast.Name) and str(getattr(suite_runs, reason.id, "")).startswith(suite_runs.TOOL_MISSING)
                    pieces = [each.value for each in ast.walk(reason) if isinstance(each, ast.Constant) and isinstance(each.value, str)]
                    if made & self.MAKERS or held or (pieces and pieces[0].startswith(suite_runs.TOOL_MISSING)):
                        continue
                    if self.WORDS.search(" ".join(pieces)):
                        said.append("%s:%d %s" % (path.name, node.lineno, " ".join(pieces)[:80]))
        self.assertEqual(said, [], "start the reason with suite_runs.TOOL_MISSING: use suite_runs.tool_missing or needs_tool")


if __name__ == "__main__":
    unittest.main()
