"""
Proof that the numbers a commit carries are measured on the tree the commit holds.

A commit said "Ran 589 tests, OK" and ran 562 FAILED as committed: the run was on the working
tree, and the file it imported was staged one commit later (sprint-4 close audit, C3).

    python3 -m unittest discover -s tests
"""

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import check_commit  # noqa: E402
import browser_walk  # noqa: E402
from test_browser_walk import GREEN, STOPPED_AT_THE_FIRMWARE  # noqa: E402


def own_env():
    """The environment with no GIT_* variable, so a throwaway repository's git never reaches another (P105)."""
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def repo_with(files):
    """A throwaway git repository holding `files`, committed once."""
    root = Path(tempfile.mkdtemp())
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)
    for command in (["git", "init", "-q"], ["git", "add", "-A"],
                    ["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "one"]):
        subprocess.run(command, cwd=str(root), check=True, capture_output=True, env=own_env())
    return root


class TheCommittedTreeIsMeasuredTest(unittest.TestCase):
    OUTCOMES = (ROOT / "scripts" / "platform_base" / "core" / "outcomes.py").read_text()

    def test_a_tree_whose_suite_passes_is_ok(self):
        root = repo_with({"scripts/platform_base/core/outcomes.py": self.OUTCOMES,
                          "m.py": "def add(a, b):\n    return a + b\n",
                          "tests/test_m.py": "import sys, unittest\nsys.path.insert(0, '.')\nimport m\n"
                                             "class T(unittest.TestCase):\n    def test_add(self): self.assertEqual(m.add(1, 2), 3)\n"})
        scratch = Path(tempfile.mkdtemp())
        check_commit.archive(root, "HEAD", scratch)
        suite, ok, left, _, _ = check_commit.measure(scratch)
        self.assertTrue(ok, suite)
        self.assertIn("OK", suite)
        self.assertEqual(left, [], "a suite that leaves nothing behind leaves nothing to name")

    def test_a_file_left_uncommitted_makes_the_committed_tree_fail(self):
        # The C3 shape: the working tree has the module, the commit does not.
        root = repo_with({"scripts/platform_base/core/outcomes.py": self.OUTCOMES,
                          "m.py": "import helper\ndef add(a, b):\n    return helper.plus(a, b)\n",
                          "tests/test_m.py": "import sys, unittest\nsys.path.insert(0, '.')\nimport m\n"
                                             "class T(unittest.TestCase):\n    def test_add(self): self.assertEqual(m.add(1, 2), 3)\n"})
        (root / "helper.py").write_text("def plus(a, b):\n    return a + b\n")   # never committed
        working = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"],
                                 cwd=str(root), capture_output=True, text=True)
        self.assertEqual(working.returncode, 0, "the working tree passes — that is the trap")
        scratch = Path(tempfile.mkdtemp())
        check_commit.archive(root, "HEAD", scratch)
        suite, ok, left, _, _ = check_commit.measure(scratch)
        self.assertFalse(ok, suite)

    def test_a_commit_that_does_not_exist_is_could_not_run(self):
        self.assertEqual(check_commit.main(["no-such-commit-xyz"]), check_commit.EXIT_COULD_NOT_RUN)


class TheSizeIsSaidTest(unittest.TestCase):
    """P99: the gate says how big scripts/ is and what a push adds to it — a number at every push, not a cap."""

    def test_code_lines_counts_code_not_prose(self):
        source = '"""A module."""\n\n# a comment\ndef f():\n    """What f does,\n    on two lines."""\n    return 1\n'
        self.assertEqual(check_commit.code_lines(source), 2)

    def test_the_size_line_says_the_growth_since_a_base(self):
        root = repo_with({"scripts/a.py": "x = 1\n", "scripts/README.md": "not code, not counted\n"})
        (root / "scripts" / "a.py").write_text("x = 1\ny = 2\n# free\n")
        (root / "scripts" / "b.py").write_text('"""free"""\nz = 3\n')
        for command in (["git", "add", "-A"], ["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "two"]):
            subprocess.run(command, cwd=str(root), check=True, capture_output=True, env=own_env())
        self.assertEqual(check_commit.size_line(root, "HEAD", "HEAD~1"), "scripts/: 3 code lines (+2 since HEAD~1)")
        self.assertEqual(check_commit.size_line(root, "HEAD", "no-such-base"), "scripts/: 3 code lines")

    def test_the_size_counts_a_package_under_scripts_but_not_the_micropython_stand_in(self):
        root = repo_with({"scripts/a.py": "x = 1\n", "scripts/platform_base/core/b.py": "y = 2\nz = 3\n",
                          "scripts/spark/firmware/stand_in/machine.py": "q = 1\n"})
        self.assertEqual(check_commit.size_line(root, "HEAD", "no-such-base"), "scripts/: 3 code lines")



def head_and_config(root):
    """A repository's HEAD commit and its config, read with no GIT_* variable steering git elsewhere."""
    head = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True, env=own_env()).stdout
    return head, (root / ".git" / "config").read_text()


class TheHooksGitIsNotTheSuitesTest(unittest.TestCase):
    """
    P105: git hands its hooks GIT_DIR, and in a worktree it is absolute. A suite that inherits it runs every throwaway
    repository's git against the repository being pushed: on 2026-10-05 four test commits landed on the real branch, the
    first deleting every file, and `core.bare = true` was written into its config.
    """

    def test_the_measured_suite_never_sees_the_hook_s_git_variables(self):
        root = repo_with({"scripts/platform_base/core/outcomes.py": TheCommittedTreeIsMeasuredTest.OUTCOMES,
                          "m.py": "def add(a, b):\n    return a + b\n",
                          "tests/test_m.py": "import sys, unittest\nsys.path.insert(0, '.')\nimport m\n"
                                             "class T(unittest.TestCase):\n    def test_add(self): self.assertEqual(m.add(1, 2), 3)\n",
                          "tests/test_env.py": "import os, unittest\nclass E(unittest.TestCase):\n"
                                               "    def test_no_git_variable(self):\n"
                                               "        self.assertEqual([k for k in os.environ if k.startswith('GIT_')], [])\n"})
        scratch = Path(tempfile.mkdtemp())
        check_commit.archive(root, "HEAD", scratch)
        with mock.patch.dict(os.environ, {"GIT_DIR": str(root / ".git"), "GIT_INDEX_FILE": str(root / ".git" / "index")}):
            suite, ok, left, _, _ = check_commit.measure(scratch)
        self.assertTrue(ok, suite)

    def test_a_throwaway_repository_leaves_the_hook_s_repository_alone(self):
        victim = repo_with({"kept.txt": "the branch being pushed\n"})
        before = head_and_config(victim)
        with mock.patch.dict(os.environ, {"GIT_DIR": str(victim / ".git")}):
            repo_with({"junk.txt": "a test's file\n"})
        self.assertEqual(head_and_config(victim), before)


class TheGateEnforcesTheBoardTest(unittest.TestCase):
    """P102a: a board that breaks its limits fails the gate even when the suite is green."""

    def test_a_board_problem_fails_the_gate(self):
        board = mock.Mock(main=mock.Mock(return_value=1))
        with mock.patch.object(check_commit, "archive"), \
                mock.patch.object(check_commit, "measure", return_value=("OK", True, [], [], [])), \
                mock.patch.object(check_commit, "size_line", return_value="size"), \
                mock.patch.dict(sys.modules, {"check_backlog": board}), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(check_commit.main(["HEAD"]), check_commit.EXIT_PROBLEMS)


class ThePrePushHookChecksAPushedReleaseTagTest(unittest.TestCase):
    """
    P2069 #2933: tools/pre-push runs `check_backlog.py --tag` for each pushed refs/tags/v* and then check_commit.py. A fake
    python3 first on PATH reads its stdin, as gh would, writes its arguments to a file and exits as the case says.
    """

    ZEROS = "0" * 40
    SHA = "a" * 40

    def push(self, lines, tag_exit=0):
        with tempfile.TemporaryDirectory() as scratch:
            fake = Path(scratch) / "python3"
            log = Path(scratch) / "calls"
            fake.write_text('#!/bin/sh\ncat >/dev/null\necho "$@" >>"%s"\ncase "$1" in *check_backlog.py) exit %d ;; esac\n' % (log, tag_exit))
            fake.chmod(0o755)
            done = subprocess.run(["sh", str(ROOT / "tools" / "pre-push")], input="".join(line + "\n" for line in lines), cwd=ROOT,
                                  capture_output=True, text=True, timeout=30,
                                  env=dict(os.environ, PATH=scratch + os.pathsep + os.environ["PATH"]))
            calls = [call.split("tools/")[-1] for call in log.read_text().splitlines()] if log.exists() else []
        return done.returncode, calls

    def ref(self, name, local=None):
        return "%s %s %s %s" % (name, local or self.SHA, name, self.ZEROS)

    def test_a_refused_tag_stops_the_push_before_the_suite_runs(self):
        code, calls = self.push([self.ref("refs/tags/v0.11.1")], tag_exit=1)
        self.assertEqual((code, calls), (1, ["check_backlog.py --tag v0.11.1"]))

    def test_a_passed_tag_goes_on_to_the_suite_and_a_branch_push_asks_no_tag(self):
        self.assertEqual(self.push([self.ref("refs/tags/v0.11.1")]), (0, ["check_backlog.py --tag v0.11.1", "check_commit.py"]))
        self.assertEqual(self.push([self.ref("refs/heads/main"), self.ref("refs/tags/nightly")], tag_exit=1), (0, ["check_commit.py"]))

    def test_two_pushed_tags_are_both_asked(self):
        # the guard's gh reads stdin; the hook keeps it off the loop's, so the second line is not eaten
        code, calls = self.push([self.ref("refs/tags/v0.11.1"), self.ref("refs/tags/v0.11.2")])
        self.assertEqual(calls, ["check_backlog.py --tag v0.11.1", "check_backlog.py --tag v0.11.2", "check_commit.py"])

    def test_a_deleted_tag_is_not_asked(self):
        code, calls = self.push(["(delete) %s refs/tags/v0.11.1 %s" % (self.ZEROS, self.SHA)], tag_exit=1)
        self.assertEqual((code, calls), (0, ["check_commit.py"]))


class TheGateNeedsNodeForThePageScriptTest(unittest.TestCase):
    """P829 PR 3: test_flow_script skips without node, and a skip is no pass, so a story run that holds it stops."""

    @staticmethod
    def story(*modules):
        return check_commit.story_tests.StoryTests(modules, check_commit.story_tests.CHOSEN, None, 10)

    def test_without_node_a_story_run_that_holds_the_page_script_could_not_run(self):
        self.assertEqual(check_commit.node_refusal(self.story("test_flow_page", "test_flow_script"), lambda _name: None),
                         "could not run: the story run holds test_flow_script, which runs the page script with node, "
                         "and node is not installed")

    def test_with_node_or_without_the_page_script_the_story_runs(self):
        self.assertIsNone(check_commit.node_refusal(self.story("test_flow_script"), lambda _name: "/usr/bin/node"))
        self.assertIsNone(check_commit.node_refusal(self.story("test_flow_page"), lambda _name: None))
        self.assertIsNone(check_commit.node_refusal(None, lambda _name: None), "the full run")


class TheGateNeedsTheShellsForThePasteTest(unittest.TestCase):
    """P1286: test_paste_line skips a shell that is missing, and a skip is no pass, so a story run that holds it stops."""

    story = staticmethod(TheGateNeedsNodeForThePageScriptTest.story)

    def test_without_zsh_a_story_run_that_holds_the_paste_test_could_not_run(self):
        self.assertEqual(check_commit.shell_refusal(self.story("test_core", "test_paste_line"),
                                                    lambda name: None if name == "zsh" else "/bin/" + name),
                         "could not run: the story run holds test_paste_line, which pastes the page's line into zsh, "
                         "and zsh is not installed")

    def test_without_bash_it_names_bash(self):
        self.assertIn("bash is not installed", check_commit.shell_refusal(self.story("test_paste_line"),
                                                                          lambda name: None if name == "bash" else "/bin/" + name))

    def test_with_both_shells_or_without_the_paste_test_the_story_runs(self):
        self.assertIsNone(check_commit.shell_refusal(self.story("test_paste_line"), lambda name: "/bin/" + name))
        self.assertIsNone(check_commit.shell_refusal(self.story("test_core"), lambda _name: None))
        self.assertIsNone(check_commit.shell_refusal(None, lambda _name: None), "the full run")


class TheGateNeedsBunAndTscForTheViewerTest(unittest.TestCase):
    """P1395: test_screens_contract skips a missing bun or tsc, and a skip is no pass, so a story run that holds it stops."""

    story = staticmethod(TheGateNeedsNodeForThePageScriptTest.story)

    def test_without_bun_a_story_run_that_holds_the_contract_test_could_not_run(self):
        self.assertEqual(check_commit.screens_refusal(self.story("test_core", "test_screens_contract"),
                                                      lambda name: None if name == "bun" else "/bin/" + name),
                         "could not run: the story run holds test_screens_contract, which runs the viewer's tests with "
                         "bun and its types with tsc, and bun is not installed")

    def test_without_tsc_it_names_tsc(self):
        self.assertIn("tsc is not installed", check_commit.screens_refusal(self.story("test_screens_contract"),
                                                                           lambda name: None if name == "tsc" else "/bin/" + name))

    def test_with_both_tools_or_without_the_contract_test_the_story_runs(self):
        self.assertIsNone(check_commit.screens_refusal(self.story("test_screens_contract"), lambda name: "/bin/" + name))
        self.assertIsNone(check_commit.screens_refusal(self.story("test_core"), lambda _name: None))

    def test_without_bun_a_full_or_quick_run_could_not_run_either(self):
        """P1889: a full run and a quick run hold the contract test, which skips a missing bun, and a skip is no pass."""
        quick = check_commit.story_tests.StoryTests(("test_core",), check_commit.story_tests.QUICK_RUN, "no story", 10)
        for story, word in ((None, "full"), (quick, "quick")):
            with self.subTest(run=word):
                self.assertEqual(check_commit.screens_refusal(story, lambda name: None if name == "bun" else "/bin/" + name),
                                 "could not run: the %s run holds test_screens_contract, which runs the viewer's tests with "
                                 "bun and its types with tsc, and bun is not installed" % word)
                self.assertIsNone(check_commit.screens_refusal(story, lambda _name: None, tree=Path(tempfile.mkdtemp())),
                                  "a tree with no contract test: its run does not hold it")

    def test_without_three_installed_every_run_that_holds_the_contract_test_could_not_run(self):
        """P1889: the bundle's rebuild and the viewer's tests import three from screens/node_modules, which git does not carry."""
        empty = Path(tempfile.mkdtemp())
        found = lambda name: "/bin/" + name  # noqa: E731
        for story in (self.story("test_screens_contract"), None):
            with self.subTest(full_run=story is None):
                self.assertEqual(check_commit.screens_refusal(story, found, empty),
                                 "could not run: the run holds test_screens_contract, which builds the viewer with three, and "
                                 "screens/node_modules has no three: run bun install --frozen-lockfile in screens/")
        (empty / "three").mkdir()
        self.assertIsNone(check_commit.screens_refusal(None, found, empty))
        self.assertIsNone(check_commit.screens_refusal(self.story("test_core"), found, Path(tempfile.mkdtemp())))


class TheGateNeedsTheMcpVenvForTheServerTest(unittest.TestCase):
    """P1302: test_mcp_server skips a missing venv, and a skip is no pass, so a story run that holds it stops."""

    story = staticmethod(TheGateNeedsNodeForThePageScriptTest.story)

    class Python:
        def __init__(self, there):
            self.there = there

        def is_file(self):
            return self.there

    def test_without_the_venv_a_story_run_that_holds_the_server_test_could_not_run(self):
        line = check_commit.mcp_refusal(self.story("test_core", "test_mcp_server"), lambda: self.Python(False))
        self.assertEqual(line, "could not run: the story run holds test_mcp_server, which starts the MCP server with "
                               "<store>/venvs/mcp/bin/python, and that Python is not there: run servers/mcp/setup.sh")
        self.assertNotIn("/Users/", line)

    def test_with_the_venv_or_without_the_server_test_the_story_runs(self):
        self.assertIsNone(check_commit.mcp_refusal(self.story("test_mcp_server"), lambda: self.Python(True)))
        self.assertIsNone(check_commit.mcp_refusal(self.story("test_core"), lambda: self.Python(False)))
        self.assertIsNone(check_commit.mcp_refusal(None, lambda: self.Python(False)), "the full run")

    def test_the_venv_is_under_the_default_store_and_never_a_scratch_one(self):
        with mock.patch.dict(os.environ, {"XDG_DATA_HOME": "/scratch/data", "SPARK_HOME": "/scratch/suite"}):
            self.assertEqual(check_commit.venv.venv_python(), Path("/scratch/data/spark/venvs/mcp/bin/python"))


#: The page script's four files (P1061), each from the root, and what a tree holds of them in the tests below.
FLOW = "scripts/spark/flow/"
PAGE_TS = {FLOW + "page_script.ts": "const a: number = 1;\n", FLOW + "page_script.js": "const a = 1;\n"}


#: Where the swapped `which` finds tsc.
TSC = "/usr/local/bin/tsc"


def tsc_7_0(writes="const a = 1;\n", exit_code=0, said=""):
    """
    A swapped `subprocess.run` for tsc 7.0.2: `--version` says so, and a compile writes `writes` into its --outDir. Its
    `compilers` lists the program each compile ran.
    """
    def run(argv, **_kwargs):
        if "--version" in argv:
            return subprocess.CompletedProcess(argv, 0, "Version 7.0.2\n", "")
        run.compilers.append(argv[0])
        if writes is not None:
            (Path(argv[argv.index("--outDir") + 1]) / "page_script.js").write_text(writes)
        return subprocess.CompletedProcess(argv, exit_code, said, "")
    run.compilers = []
    return run


def tsc_on_path(_name):
    return TSC


class TheGateCompilesThePageScriptTest(unittest.TestCase):
    """
    P1061: page_script.ts is the source, and the committed page_script.js must be tsc 7.0's compiled output of it. A
    missing tsc, or another version, is a refusal (could not run); a compiled output that differs, or a tsc that says
    errors, is a drift (problems). Every tool is swapped: no real tsc runs.
    """

    @staticmethod
    def tree(files):
        tree = Path(tempfile.mkdtemp())
        for name, text in files.items():
            (tree / name).parent.mkdir(parents=True, exist_ok=True)
            (tree / name).write_text(text)
        return tree

    def test_a_missing_tsc_refuses_and_names_the_install(self):
        self.assertEqual(check_commit.tsc_refusal(lambda _name: None, tsc_7_0()),
                         "could not run: the gate compiles the page script's TypeScript with tsc 7.0 (P1061), and no tsc "
                         "is on this PATH; install it for the node this PATH finds: npm install -g typescript@7.0")

    def test_another_version_refuses_and_names_the_one_found(self):
        for found in ("Version 6.0.3", "Version 7.1.0", ""):
            def run(argv, **_kwargs):
                return subprocess.CompletedProcess(argv, 0, found + "\n", "")
            self.assertEqual(check_commit.tsc_refusal(tsc_on_path, run),
                             "could not run: the gate compiles the page script's TypeScript with tsc 7.0 (P1061), and the "
                             "tsc on this PATH says %r; install 7.0 for the node this PATH finds: npm install -g "
                             "typescript@7.0" % found, found)

    def test_tsc_7_0_with_any_patch_is_no_refusal(self):
        self.assertIsNone(check_commit.tsc_refusal(tsc_on_path, tsc_7_0()))

        def run(argv, **_kwargs):
            return subprocess.CompletedProcess(argv, 0, "Version 7.0.9\n", "")
        self.assertIsNone(check_commit.tsc_refusal(tsc_on_path, run))

    def test_the_same_bytes_are_no_drift(self):
        run = tsc_7_0()
        self.assertIsNone(check_commit.script_drift(self.tree(PAGE_TS), TSC, run))
        self.assertEqual(run.compilers, [TSC], "the compile runs the tsc whose version was read")

    def test_other_bytes_are_a_drift_that_names_the_fix(self):
        self.assertEqual(check_commit.script_drift(self.tree(PAGE_TS), TSC, tsc_7_0(writes="const a = 2;\n")),
                         "page script: the committed scripts/spark/flow/page_script.js is not tsc's compiled output of "
                         "page_script.ts (P1061); fix it with tsc -p scripts/spark/flow, then commit both files")

    def test_a_tsc_that_says_errors_is_a_drift_with_its_first_error_line(self):
        for exit_code in (1, 2):  # tsc's own exit 1 or 2 is a drift, never a refusal (C14)
            said = "page_script.ts(3,5): error TS2339: Property 'x' does not exist on type 'Y'.\nmore\n"
            self.assertEqual(check_commit.script_drift(self.tree(PAGE_TS), TSC, tsc_7_0(writes=None, exit_code=exit_code,
                                                                                             said=said)),
                             "page script: tsc -p scripts/spark/flow says page_script.ts(3,5): error TS2339: Property 'x' "
                             "does not exist on type 'Y'. (P1061); fix the .ts, then run it again and commit both files",
                             exit_code)

    def test_a_change_of_one_of_the_four_files_a_doubt_or_the_full_run_needs_tsc(self):
        tree = self.tree(PAGE_TS)
        self.assertTrue(check_commit.needs_tsc(tree, ["scripts/spark/flow/tsconfig.json"]))
        self.assertTrue(check_commit.needs_tsc(tree, ["docs/x.md", "scripts/spark/flow/artifact_runtime.d.ts"]))
        self.assertTrue(check_commit.needs_tsc(tree, None), "git could not tell what changed: a doubt runs more")
        self.assertTrue(check_commit.needs_tsc(tree, [], full=True))
        self.assertFalse(check_commit.needs_tsc(tree, ["scripts/spark/flow/flow_page.py"]))
        self.assertFalse(check_commit.needs_tsc(tree, []))

    def test_a_tree_without_the_page_script_s_source_needs_no_tsc(self):
        # a commit before P1061, or a test's tree: there is nothing to compile
        tree = self.tree({FLOW + "page_script.js": "const a = 1;\n"})
        self.assertFalse(check_commit.needs_tsc(tree, None))
        self.assertFalse(check_commit.needs_tsc(tree, [], full=True))

    def test_a_branch_that_deleted_the_source_still_needs_tsc(self):
        # the review of #1606: a deleted page_script.ts beside an edited page_script.js must not turn the check off
        deleted = FLOW + "page_script.ts"
        self.assertTrue(check_commit.needs_tsc(self.tree({FLOW + "page_script.js": "const a = 2;\n"}), [deleted]))
        self.assertFalse(check_commit.needs_tsc(self.tree({}), [deleted]), "a test's empty archive holds none of the four")
        root = repo_with(PAGE_TS)
        subprocess.run(["git", "update-ref", "refs/remotes/origin/main", "HEAD"], cwd=str(root), check=True, env=own_env())
        for command in (["git", "rm", "-q", deleted], ["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "two"]):
            subprocess.run(command, cwd=str(root), check=True, capture_output=True, env=own_env())
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            code = check_commit.gate(root, "HEAD", Path(tempfile.mkdtemp()), which=lambda _name: None, run=tsc_7_0())
        self.assertEqual(code, check_commit.EXIT_COULD_NOT_RUN, said.getvalue())
        self.assertIn("and no tsc is on this PATH", said.getvalue())

    def full_gate(self, which, run):
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            code = check_commit.gate(repo_with(PAGE_TS), "HEAD", Path(tempfile.mkdtemp()), full=True, which=which, run=run)
        return code, said.getvalue()

    def test_the_full_run_refuses_without_tsc_and_runs_no_suite(self):
        code, said = self.full_gate(lambda _name: None, tsc_7_0())
        self.assertEqual(code, check_commit.EXIT_COULD_NOT_RUN, said)
        self.assertIn("and no tsc is on this PATH", said)
        self.assertNotIn("as committed", said, "a refusal runs no suite")

    def test_the_full_run_compiles_the_script_and_a_drift_runs_no_suite(self):
        run = tsc_7_0(writes="const a = 2;\n")
        code, said = self.full_gate(tsc_on_path, run)
        self.assertEqual(code, check_commit.EXIT_PROBLEMS, said)
        self.assertEqual(run.compilers, [TSC], "the gate compiles with the tsc that `which` found")
        self.assertIn("page script: the committed scripts/spark/flow/page_script.js is not tsc's compiled output", said)
        self.assertNotIn("as committed", said, "a drift runs no suite")


class TheGateChecksTheMutationRowsTest(unittest.TestCase):
    """P897: every row's anchor at every push, and the mutants of the changed files' and tables' rows."""
    GOOD = {"file": "m.py", "name": "add becomes sub", "find": "return a + b", "replace": "return a - b"}
    TABLE = "tests/mutations/t.json"

    def tree(self, rows, text="def add(a, b):\n    return a + b\n", table=None):
        files = {"m.py": text, "other.py": "x = 1\n", self.TABLE: table if table is not None else json.dumps(rows)}
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        for name, body in files.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(body)
        return root

    def test_a_row_whose_find_is_gone_stops_the_gate_before_the_suite(self):
        root = repo_with({"m.py": "def add(a, b):\n    return a * b\n", self.TABLE: json.dumps([self.GOOD])})
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            code = check_commit.gate(root, "HEAD", Path(tempfile.mkdtemp()), which=lambda _name: None)
        self.assertEqual(code, check_commit.EXIT_PROBLEMS, said.getvalue())
        self.assertIn("t.json[0] add becomes sub", said.getvalue())
        self.assertIn("re-anchor each refused row", said.getvalue())
        self.assertNotIn("as committed", said.getvalue(), "a refused row runs no suite")

    def test_a_find_that_occurs_twice_is_refused_too(self):
        lines = check_commit.refused_rows(self.tree([self.GOOD], "return a + b\nreturn a + b\n"), [])[0]
        self.assertEqual(len(lines), 1, lines)
        self.assertIn("occurs 2 time(s)", lines[0])

    def test_a_stale_row_on_a_file_the_branch_did_not_change_is_still_refused(self):
        lines = check_commit.refused_rows(self.tree([self.GOOD], "def add(a, b):\n    return a * b\n"), ["other.py"])[0]
        self.assertEqual(len(lines), 1, "the anchor half covers every row, changed or not")
        self.assertIn("t.json[0]", lines[0])

    def test_a_mutant_that_does_not_compile_is_refused_only_when_its_file_or_table_changed(self):
        broken = dict(self.GOOD, replace="return (a")
        root = self.tree([broken])
        for changed, count in ((["m.py"], 1), ([self.TABLE], 1), (["x.py"], 0), ([], 0), (None, 1)):
            lines = check_commit.refused_rows(root, changed)[0]
            self.assertEqual(len(lines), count, (changed, lines))
        self.assertIn("does not compile", check_commit.refused_rows(root, None)[0][0])

    def test_a_clean_run_says_the_rows_line_and_runs_the_suite(self):
        root = repo_with({"scripts/platform_base/core/outcomes.py": TheCommittedTreeIsMeasuredTest.OUTCOMES,
                          "m.py": "def add(a, b):\n    return a + b\n", "notes.md": "x\n",
                          "tests/test_m.py": "import sys, unittest\nsys.path.insert(0, '.')\nimport m\n"
                                             "class T(unittest.TestCase):\n    def test_add(self): self.assertEqual(m.add(1, 2), 3)\n",
                          self.TABLE: json.dumps([self.GOOD, dict(self.GOOD, file="notes.md", find="x", replace="y")])})
        said = io.StringIO()
        with a_good_board(), contextlib.redirect_stdout(said):
            code = check_commit.gate(root, "HEAD", Path(tempfile.mkdtemp()), which=lambda _name: None)
        self.assertEqual(code, check_commit.EXIT_OK, said.getvalue())
        self.assertIn("as committed", said.getvalue())
        self.assertIn("rows: every anchor of 2 rows in 1 tables occurs once, and the mutants of the 1 rows checked compile", said.getvalue())

    def test_a_row_with_a_missing_or_not_string_key_is_a_refusal_line_not_a_crash(self):
        rows = [{"find": "a", "replace": "b"}, dict(self.GOOD, file=None), dict(self.GOOD, replace=3), "text", self.GOOD]
        lines = check_commit.refused_rows(self.tree(rows), None)[0]
        self.assertEqual(len(lines), 4, lines)
        self.assertIn("t.json[0]", lines[0])

    def test_a_file_that_is_not_text_is_a_refusal_not_a_crash(self):
        root = self.tree([self.GOOD])
        (root / "m.py").write_bytes(b"\xff\xfe\x00")
        lines = check_commit.refused_rows(root, None)[0]
        self.assertEqual(len(lines), 1, lines)
        self.assertIn("occurs 0 time(s)", lines[0])

    def test_a_table_that_is_not_json_is_a_refusal_line(self):
        lines = check_commit.refused_rows(self.tree(None, table="[{"), [])[0]
        self.assertEqual(len(lines), 1, lines)
        self.assertIn("t.json", lines[0])

    def test_a_tree_with_no_tables_refuses_nothing(self):
        self.assertEqual(check_commit.refused_rows(Path(tempfile.mkdtemp()), None), ([], 0, 0, 0))


#: A test that passes and leaves a folder in the temp folder behind it — the shape of 1,888 of the 2,291 entries.
LEAKING_TEST = ("import tempfile, unittest\nclass L(unittest.TestCase):\n"
                "    def test_leaves_a_folder(self): tempfile.mkdtemp(prefix='left-behind-')\n")


def a_good_board():
    """The gate's board check, stubbed to say the board is fine."""
    return mock.patch.dict(sys.modules, {"check_backlog": mock.Mock(main=mock.Mock(return_value=0))})


def gate(left, ok=True, board=0, unchecked=(), argv=("HEAD",)):
    """`main` with everything but the temp verdict stubbed: (exit code, what it printed)."""
    said = io.StringIO()
    with mock.patch.object(check_commit, "archive"), \
            mock.patch.object(check_commit, "measure", return_value=("Ran 1 test / OK", ok, left, [], list(unchecked))), \
            mock.patch.object(check_commit, "size_line", return_value="size"), \
            mock.patch.dict(sys.modules, {"check_backlog": mock.Mock(main=mock.Mock(return_value=board))}), \
            contextlib.redirect_stdout(said):
        code = check_commit.main(list(argv))
    return code, said.getvalue()


class ATestThatCouldNotRunStopsTheGateTest(unittest.TestCase):
    """P1813 #2587: the lines that `measure` says for a skip for a missing tool or a run of no test print, and exit 2; red stays 1."""
    SAID = ["could not run: the quick run skipped 1 test because a tool is missing, and a skip is no pass (P1813):",
            "  node (1 test): /spark:setup add node"]

    def test_the_quick_and_the_story_run_print_the_lines_and_exit_2(self):
        code, said = gate([], unchecked=self.SAID)
        self.assertEqual(code, check_commit.EXIT_COULD_NOT_RUN, said)
        self.assertIn("\n".join(self.SAID) + "\n", said)

    def test_the_full_run_exits_2_too(self):
        code, said = gate([], unchecked=self.SAID, argv=("HEAD", "--full"))
        self.assertEqual(code, check_commit.EXIT_COULD_NOT_RUN, said)
        self.assertIn(self.SAID[1], said)

    def test_a_red_run_stays_red_and_still_says_the_lines(self):
        code, said = gate([], ok=False, unchecked=self.SAID)
        self.assertEqual(code, check_commit.EXIT_PROBLEMS, said)
        self.assertIn(self.SAID[1], said)

    def test_a_run_that_said_none_exits_0(self):
        self.assertEqual(gate([])[0], check_commit.EXIT_OK)


class TheGateWalksTheJourneyTest(unittest.TestCase):
    """P1839: a push that changes what the browser walk walks runs it after the rows and before the suite, with the walk
    swapped for a result; a failed walk stops before the suite, a walk that cannot run exits 2, and the record is written."""
    BASE = {"scripts/a.py": "A = 1\n", "docs/n.md": "x\n", "tools/browser_walk.ts": "",
            "tests/test_a.py": "import unittest\nclass T(unittest.TestCase):\n    def test_one(self): self.assertEqual(1, 1)\n"}
    PASSED = browser_walk.parse(GREEN, 0)._replace(seconds=11.8)

    @staticmethod
    def walker(result):
        """The gate's swap for the walk: nothing is refused beyond a missing bun, and the walk gives `result`."""
        refusal = lambda tree, which: browser_walk.refusal(tree, which, python=lambda: Path(__file__), interpreter=lambda _tree: Path(__file__))  # noqa: E731
        return types.SimpleNamespace(walk=lambda _tree: result, refusal=refusal)

    def run_gate(self, changes, walked=None, bun="/bin/bun", home=None):
        """(exit code, what it printed, the steps kept, the walks written) for a branch that changes `changes`."""
        root = repo_with(self.BASE)
        subprocess.run(["git", "update-ref", "refs/remotes/origin/main", "HEAD"], cwd=str(root), check=True, env=own_env())
        for name, text in changes.items():
            (root / name).write_text(text)
        for command in (["git", "add", "-A"], ["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "two"]):
            subprocess.run(command, cwd=str(root), check=True, capture_output=True, env=own_env())
        store_dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, store_dir, True)
        said = io.StringIO()
        with mock.patch.dict(os.environ, {"SPARK_HOME": str(home or store_dir)}), a_good_board(), contextlib.redirect_stdout(said):
            code = check_commit.gate(root, "HEAD", Path(tempfile.mkdtemp()), which=lambda _name: bun, walker=self.walker(walked or self.PASSED))
        steps, walks = store_dir / "gate-times.jsonl", store_dir / "walks.jsonl"
        return (code, said.getvalue(), [json.loads(line)["step"] for line in steps.read_text().splitlines()] if steps.is_file() else [],
                [json.loads(line) for line in walks.read_text().splitlines()] if walks.is_file() else [])

    def test_a_scripts_change_with_a_passed_walk_has_the_walk_step_before_the_suite_and_writes_three_lines(self):
        code, said, steps, walks = self.run_gate({"scripts/a.py": "A = 2\n"})
        self.assertEqual(code, check_commit.EXIT_OK, said)
        self.assertEqual(steps, ["archive", "checks", "rows", "walk", "suite", "size", "board", "gate"])
        self.assertIn("walk: 10 steps passed in 11.8 s (breadboard, build, firmware; WebKit; 3D: \"the 3D view draws, picks a part, follows the step line and gives 2D back\")", said)
        self.assertEqual([line["step"] for line in walks], ["build", "firmware", "breadboard"])
        self.assertTrue(all(line["commit"] and line["note"].startswith(line["commit"]) for line in walks))

    def test_a_failed_walk_exits_1_runs_no_suite_and_writes_failed(self):
        failed = browser_walk.parse(STOPPED_AT_THE_FIRMWARE, 1)
        code, said, steps, walks = self.run_gate({"scripts/a.py": "A = 2\n"}, walked=failed)
        self.assertEqual(code, check_commit.EXIT_PROBLEMS, said)
        self.assertEqual(steps, ["archive", "checks", "rows", "walk", "gate"])
        self.assertIn('walk: failed — at "check the firmware" (firmware)', said)
        self.assertIn("walk: picture at <store>/walk-fail.png; repeat it with: python3 tools/browser_walk.py", said)
        self.assertNotIn("as committed", said)
        self.assertEqual({line["step"]: line["result"] for line in walks}, {"build": "passed", "firmware": "failed"})

    def test_a_walk_that_could_not_run_exits_2_and_keeps_no_line(self):
        cannot = browser_walk.WalkResult("could-not-run", {}, [], "the server did not start: port taken", 1.0)
        code, said, steps, walks = self.run_gate({"scripts/a.py": "A = 2\n"}, walked=cannot)
        self.assertEqual(code, check_commit.EXIT_COULD_NOT_RUN, said)
        self.assertIn("could not run: the browser walk — the server did not start: port taken; no walk line is kept", said)
        self.assertEqual((steps, walks), (["archive", "checks", "rows", "walk", "gate"], []))

    def test_a_result_that_is_not_passed_is_never_a_pass(self):
        odd = browser_walk.WalkResult("maybe", {}, [], "", 1.0)
        code, said, steps, walks = self.run_gate({"scripts/a.py": "A = 2\n"}, walked=odd)
        self.assertEqual(code, check_commit.EXIT_COULD_NOT_RUN, said)
        self.assertEqual((steps, walks), (["archive", "checks", "rows", "walk", "gate"], []))

    def test_a_missing_bun_exits_2_before_the_walk_and_the_suite(self):
        code, said, steps, walks = self.run_gate({"scripts/a.py": "A = 2\n"}, bun=None)
        self.assertEqual(code, check_commit.EXIT_COULD_NOT_RUN, said)
        self.assertIn("could not run: the browser walk needs bun", said)
        self.assertEqual((steps, walks), (["archive", "checks", "gate"], []))

    def test_a_docs_only_change_says_walk_not_run_and_has_no_walk_step(self):
        code, said, steps, walks = self.run_gate({"docs/n.md": "y\n"})
        self.assertEqual(code, check_commit.EXIT_OK, said)
        self.assertIn("walk: not run — this push changes no file the page, the build or the walk reads", said)
        self.assertNotIn("walk", steps)
        self.assertEqual(walks, [])

    def test_a_store_that_cannot_be_written_tells_it_and_keeps_the_exit_code(self):
        blocker = Path(tempfile.mkdtemp()) / "file"
        blocker.write_text("x")
        self.addCleanup(shutil.rmtree, blocker.parent, True)
        code, said, _steps, _walks = self.run_gate({"scripts/a.py": "A = 2\n"}, home=blocker)
        self.assertEqual(code, check_commit.EXIT_OK, said)
        self.assertIn("walks: not kept (", said)


class TheGateKeepsItsStepTimesTest(unittest.TestCase):
    """P1568: each gate run appends its steps' seconds to <store>/gate-times.jsonl, and a write that fails never fails the push."""
    OUTCOMES = TheCommittedTreeIsMeasuredTest.OUTCOMES
    ROW = TheGateChecksTheMutationRowsTest.GOOD
    TABLE = TheGateChecksTheMutationRowsTest.TABLE
    TEST = ("import sys, unittest\nsys.path.insert(0, '.')\nimport m\n"
            "class T(unittest.TestCase):\n    def test_add(self): self.assertEqual(m.add(1, 2), 3)\n")

    def run_gate(self, text, home=None):
        """(exit code, what it printed, the steps kept) with a store of this test's own."""
        root = repo_with({"scripts/platform_base/core/outcomes.py": self.OUTCOMES, "m.py": text, "tests/test_m.py": self.TEST,
                          self.TABLE: json.dumps([self.ROW])})
        store_dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, store_dir, True)
        said = io.StringIO()
        with mock.patch.dict(os.environ, {"SPARK_HOME": str(home or store_dir)}), a_good_board(), contextlib.redirect_stdout(said):
            code = check_commit.gate(root, "HEAD", Path(tempfile.mkdtemp()), which=lambda _name: None)
        kept = store_dir / "gate-times.jsonl"
        return code, said.getvalue(), [json.loads(line)["step"] for line in kept.read_text().splitlines()] if kept.is_file() else []

    def test_a_clean_gate_keeps_its_steps(self):
        code, said, steps = self.run_gate("def add(a, b):\n    return a + b\n")
        self.assertEqual(code, check_commit.EXIT_OK, said)
        self.assertEqual(steps, ["archive", "checks", "rows", "suite", "size", "board", "gate"])

    def test_a_gate_that_stops_on_a_refused_row_still_keeps_the_steps_it_ran(self):
        code, said, steps = self.run_gate("def add(a, b):\n    return a * b\n")
        self.assertEqual(code, check_commit.EXIT_PROBLEMS, said)
        self.assertEqual(steps, ["archive", "checks", "rows", "gate"])

    def test_a_store_that_cannot_be_written_tells_it_and_keeps_the_exit_code(self):
        blocker = Path(tempfile.mkdtemp()) / "file"
        blocker.write_text("x")
        self.addCleanup(shutil.rmtree, blocker.parent, True)
        good = "def add(a, b):\n    return a + b\n"
        code, said, _ = self.run_gate(good, home=blocker)
        self.assertEqual(code, self.run_gate(good)[0])
        self.assertIn("times: not kept (", said)

    def test_the_store_is_imported_before_the_suite_runs_so_the_gate_writes_the_real_one(self):
        """The hook's process loads unittest (suite_runs); store.py swaps SPARK_HOME at import when unittest is there."""
        home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, home, True)
        code = "import sys; sys.path.insert(0, 'tools'); import check_commit; from spark.records import store; print(store.home())"
        answer = subprocess.run([sys.executable, "-c", code], cwd=str(Path(__file__).resolve().parent.parent), capture_output=True,
                                text=True, env=dict(os.environ, SPARK_HOME=home))
        self.assertEqual(answer.stdout.strip(), home, answer.stderr)


class TheSuiteLeavesNoTempBehindTest(unittest.TestCase):
    """
    P172: one run of the suite on main c49a17e left 2,291 entries (26 MB) in an empty temp folder, and the
    pre-push hook runs it at every push. The gate gives the suite a temp folder of its own, and anything left
    in it fails the push — the leak could only grow while nothing counted it.
    """

    def tree(self, *tests):
        files = {"scripts/platform_base/core/outcomes.py": TheCommittedTreeIsMeasuredTest.OUTCOMES,
                 "m.py": "def add(a, b):\n    return a + b\n",
                 "tests/test_m.py": "import sys, unittest\nsys.path.insert(0, '.')\nimport m\n"
                                    "class T(unittest.TestCase):\n    def test_add(self): self.assertEqual(m.add(1, 2), 3)\n"}
        files.update(tests)
        scratch = Path(tempfile.mkdtemp())
        check_commit.archive(repo_with(files), "HEAD", scratch)
        return scratch

    def test_what_a_passing_suite_leaves_is_counted_and_named(self):
        suite, ok, left, _, _ = check_commit.measure(self.tree(("tests/test_l.py", LEAKING_TEST)))
        self.assertTrue(ok, suite)
        self.assertEqual(len(left), 1, left)
        self.assertTrue(left[0].startswith("left-behind-"), left)

    def test_the_gate_s_temp_folder_for_the_suite_goes_when_it_is_counted(self):
        scratch, fresh = self.tree(("tests/test_l.py", LEAKING_TEST)), tempfile.mkdtemp()
        with mock.patch.object(tempfile, "tempdir", fresh):
            check_commit.measure(scratch)
        self.assertEqual(os.listdir(fresh), [])

    def test_a_folder_that_is_gone_cannot_be_counted(self):
        self.assertIsNone(check_commit.leftovers(Path(tempfile.mkdtemp()) / "gone"))
        folder = Path(tempfile.mkdtemp())
        (folder / "b").write_text("")
        (folder / ".a").mkdir()
        self.assertEqual(check_commit.leftovers(folder), [".a", "b"])

    def test_anything_left_fails_the_gate_with_one_line_naming_it(self):
        code, said = gate(["spark-suite-x", "tmpab12", "tmpcd34", "tmpef56"])
        self.assertEqual(code, check_commit.EXIT_PROBLEMS)
        self.assertIn("  temp: the suite left 4 entries behind (spark-suite-x, tmpab12, tmpcd34, …) — P172\n", said)
        self.assertIn("1,234 entries", check_commit.temp_line(["x"] * 1234))
        self.assertIn("left 1 entry behind (tmpab12) — P172", check_commit.temp_line(["tmpab12"]))

    def test_nothing_left_passes_and_says_nothing(self):
        code, said = gate([])
        self.assertEqual(code, check_commit.EXIT_OK)
        self.assertNotIn("temp:", said)

    def test_a_count_that_could_not_be_taken_is_could_not_run_never_ok(self):
        code, said = gate(None)
        self.assertEqual(code, check_commit.EXIT_COULD_NOT_RUN)
        self.assertIn("temp: what the suite left behind could not be counted", said)
        self.assertEqual(gate(None, ok=False)[0], check_commit.EXIT_PROBLEMS, "a problem found outranks a look not taken")


class TheConverterLendsItsPackagesFromTheMainFolderTest(unittest.TestCase):
    """P1813 #2587: a worktree has no node_modules of its own, so the archive is lent the main working folder's, if its lock file is the commit's."""
    PACKAGE = "tools/circuit-to-wokwi"

    def setUp(self):
        self.main = repo_with({self.PACKAGE + "/bun.lock": "lock one\n"}).resolve()
        self.worktree = Path(tempfile.mkdtemp()).resolve() / "wt"
        subprocess.run(["git", "-C", str(self.main), "worktree", "add", "-q", "-b", "side", str(self.worktree)],
                       check=True, capture_output=True, env=own_env())
        self.addCleanup(shutil.rmtree, self.worktree.parent, True)
        self.addCleanup(shutil.rmtree, self.main, True)

    def archived(self, lock="lock one\n"):
        tree = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tree, True)
        (tree / self.PACKAGE).mkdir(parents=True)
        (tree / self.PACKAGE / "bun.lock").write_text(lock)
        return tree

    def install(self, folder):
        (folder / self.PACKAGE / "node_modules").mkdir()
        return folder / self.PACKAGE / "node_modules"

    def test_the_main_folder_of_a_worktree_and_of_a_plain_checkout(self):
        self.assertEqual(check_commit.main_folder(self.worktree), self.main)
        self.assertEqual(check_commit.main_folder(self.main), self.main)
        self.assertIsNone(check_commit.main_folder(Path(tempfile.mkdtemp())), "no repository, no main folder")

    def test_a_worktree_with_none_of_its_own_is_lent_the_main_folders(self):
        installed = self.install(self.main)
        tree = self.archived()
        check_commit.lend_node_modules(tree, self.worktree)
        self.assertEqual((tree / self.PACKAGE / "node_modules").resolve(), installed)

    def test_the_checkout_s_own_packages_come_before_the_main_folder_s(self):
        self.install(self.main)
        own = self.install(self.worktree)
        tree = self.archived()
        check_commit.lend_node_modules(tree, self.worktree)
        self.assertEqual((tree / self.PACKAGE / "node_modules").resolve(), own)

    def test_with_none_anywhere_nothing_is_lent(self):
        tree = self.archived()
        check_commit.lend_node_modules(tree, self.worktree)
        self.assertFalse((tree / self.PACKAGE / "node_modules").exists())

    def test_the_main_folder_s_packages_are_not_lent_to_a_commit_with_another_lock_file(self):
        self.install(self.main)
        tree = self.archived(lock="lock two\n")
        check_commit.lend_node_modules(tree, self.worktree)
        self.assertFalse((tree / self.PACKAGE / "node_modules").exists())


class TheGateRemovesItsOwnArchiveTest(unittest.TestCase):
    """P172: the gate's archive of the commit, 6.2 MB, stayed in the temp folder after every push."""

    def test_the_archive_goes_when_the_gate_ends(self):
        fresh = tempfile.mkdtemp()
        with mock.patch.object(tempfile, "tempdir", fresh):
            gate([])
        self.assertEqual(os.listdir(fresh), [])

    def test_the_archive_goes_when_the_commit_could_not_be_archived(self):
        fresh = tempfile.mkdtemp()
        with mock.patch.object(tempfile, "tempdir", fresh):
            self.assertEqual(check_commit.main(["no-such-commit-xyz"]), check_commit.EXIT_COULD_NOT_RUN)
        self.assertEqual(os.listdir(fresh), [])

    def test_the_cleanup_never_reaches_the_node_modules_it_lent(self):
        # The archive holds a link to this checkout's installed dependencies; removing the archive removes the link only.
        checkout = Path(tempfile.mkdtemp())
        installed = checkout / "tools" / "circuit-to-wokwi" / "node_modules"
        installed.mkdir(parents=True)
        (installed / "kept").write_text("the checkout's own\n")

        def archived(root, commit, into):
            (into / "tools" / "circuit-to-wokwi").mkdir(parents=True)

        def measured(tree, full=False, story=None):
            check_commit.lend_node_modules(tree)
            self.assertTrue((tree / "tools" / "circuit-to-wokwi" / "node_modules").is_symlink())
            return "OK", True, [], [], []

        with mock.patch.object(check_commit, "ROOT", checkout), \
                mock.patch.object(check_commit, "archive", side_effect=archived), \
                mock.patch.object(check_commit, "measure", side_effect=measured), \
                mock.patch.object(check_commit, "size_line", return_value="size"), \
                a_good_board(), \
                contextlib.redirect_stdout(io.StringIO()):
            check_commit.main(["HEAD"])
        self.assertEqual((installed / "kept").read_text(), "the checkout's own\n")


class TheStoryRunTest(unittest.TestCase):
    """P714: the gate runs the tests of what the branch changed, and says so; a doubt is the quick run, and says why."""

    MAIN = {"a.py": "def one(): return 1\n", "b.py": "def two(): return 2\n",
            "tests/test_a.py": "import unittest\nimport a\nclass T(unittest.TestCase):\n    def test_one(self): self.assertEqual(a.one(), 1)\n",
            "tests/test_b.py": "import unittest\nimport b\nclass T(unittest.TestCase):\n    def test_two(self): self.assertEqual(b.two(), 22)\n"}

    def branch_changes(self, files, *, origin=True):
        root = repo_with(self.MAIN)
        if origin:
            subprocess.run(["git", "update-ref", "refs/remotes/origin/main", "HEAD"], cwd=str(root), check=True, env=own_env())
        for name, text in files.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(text)
        for command in (["git", "add", "-A"], ["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "two"]):
            subprocess.run(command, cwd=str(root), check=True, capture_output=True, env=own_env())
        said = io.StringIO()
        with a_good_board(), contextlib.redirect_stdout(said):
            code = check_commit.gate(root, "HEAD", Path(tempfile.mkdtemp()))
        return code, said.getvalue()

    def test_a_failing_test_of_a_file_the_branch_left_alone_does_not_run(self):
        code, said = self.branch_changes({"a.py": "def one(): return 1  # a comment\n"})
        self.assertEqual(code, check_commit.EXIT_OK, said)
        self.assertRegex(said, r"story run: Ran 1 tests in [\d.]+ s \(0 slow tests skipped; 1 of 2 test files; "
                               r"the full run is check_commit.py --full\) / OK\n")
        self.assertRegex(said, r"story run: the seconds above")
        self.assertNotIn("FAIL:", said, "a green push names no red test")

    def test_a_failing_test_of_the_changed_file_fails_the_gate_and_the_line_says_so(self):
        code, said = self.branch_changes({"a.py": "def one(): return 11\n"})
        self.assertEqual(code, check_commit.EXIT_PROBLEMS, said)
        self.assertRegex(said, r"story run: Ran 1 tests .* / FAILED \(failures=1\)\n")
        self.assertRegex(said, r"/ FAILED \(failures=1\)\n    FAIL: test_one \([\w.]+\)\n    AssertionError: 11 != 1\n")

    def test_no_origin_main_is_the_quick_run_and_says_why(self):
        code, said = self.branch_changes({"a.py": "def one(): return 1  # a comment\n"}, origin=False)
        self.assertEqual(code, check_commit.EXIT_PROBLEMS, said)  # the quick run reaches tests/test_b.py and its failure
        self.assertIn("quick run: Ran 2 of 2 tests", said)
        self.assertIn("  no story run: the changes since origin/main could not be read\n", said)

    def test_a_file_no_test_names_is_the_quick_run_and_the_line_names_it(self):
        code, said = self.branch_changes({"tools/new_thing.py": "x = 1\n"})
        self.assertEqual(code, check_commit.EXIT_PROBLEMS, said)
        self.assertIn("  no story run: no test names tools/new_thing.py\n", said)

    def test_a_selected_test_that_cannot_compile_fails_the_gate_and_the_line_says_why(self):
        code, said = self.branch_changes({"tests/test_a.py": "def broken(:\n"})
        self.assertEqual(code, check_commit.EXIT_PROBLEMS, said)
        self.assertIn("SyntaxError", said)

    def test_a_deleted_file_and_both_names_of_a_renamed_file_count_as_changed(self):
        root = repo_with(self.MAIN)
        subprocess.run(["git", "update-ref", "refs/remotes/origin/main", "HEAD"], cwd=str(root), check=True, env=own_env())
        for command in (["git", "rm", "-q", "b.py"], ["git", "mv", "a.py", "c.py"],
                        ["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "two"]):
            subprocess.run(command, cwd=str(root), check=True, capture_output=True, env=own_env())
        self.assertEqual(check_commit.changed_files(root, "HEAD"), ["a.py", "b.py", "c.py"])

    def test_the_story_reads_the_imports_of_the_archived_scripts(self):
        # P1017: test_x imports top, top imports low, and only test_names_it names low
        tree = Path(tempfile.mkdtemp())
        for name, text in {"tests/test_x.py": "import spark.a.top\n", "scripts/spark/a/top.py": "from spark.a import low as below\n",
                           "scripts/spark/a/low.py": "", "tests/test_apart.py": "import json\n",
                           "tests/test_names_it.py": "# low\n"}.items():
            (tree / name).parent.mkdir(parents=True, exist_ok=True)
            (tree / name).write_text(text)
        story = check_commit.story_tests_in(tree, ["scripts/spark/a/low.py"])
        self.assertEqual((story.state, story.modules), ("chosen", ("test_names_it", "test_x")), story.why)


class TheFastChecksComeFirstTest(unittest.TestCase):
    """P1982: ten checks of seconds run first, a red one stops the gate before the walk and the story run, and the story run leaves them out."""
    GREEN = "import unittest\nclass T(unittest.TestCase):\n    def test_lint(self): pass\n"
    RED = "import unittest\nclass T(unittest.TestCase):\n    def test_lint(self): self.fail('ruff found one')\n"
    LEFT = ("import tempfile, unittest\nclass T(unittest.TestCase):\n"
            "    def test_lint(self): tempfile.mkstemp(prefix='left-')\n")
    SKIPPED = "import unittest\nclass T(unittest.TestCase):\n    @unittest.skip('no symlinks here')\n    def test_lint(self): pass\n"

    def gate(self, files, *, full=False, measuring=None):
        """(exit code, what it printed, the steps kept) for a branch that adds `files` to TheStoryRunTest.MAIN."""
        root = repo_with(TheStoryRunTest.MAIN)
        subprocess.run(["git", "update-ref", "refs/remotes/origin/main", "HEAD"], cwd=str(root), check=True, env=own_env())
        for name, text in files.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(text)
        for command in (["git", "add", "-A"], ["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "two"]):
            subprocess.run(command, cwd=str(root), check=True, capture_output=True, env=own_env())
        store_dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, store_dir, True)
        said = io.StringIO()
        with mock.patch.dict(os.environ, {"SPARK_HOME": str(store_dir)}), a_good_board(), contextlib.redirect_stdout(said):
            if measuring:  # a plain swap, restored at the end: T2 allows no new mock.patch
                self.addCleanup(setattr, check_commit, "measure", check_commit.measure)
                check_commit.measure = measuring
            code = check_commit.gate(root, "HEAD", Path(tempfile.mkdtemp()), full=full)
        kept = store_dir / "gate-times.jsonl"
        return code, said.getvalue(), [json.loads(line)["step"] for line in kept.read_text().splitlines()] if kept.is_file() else []

    def test_a_red_fast_check_stops_the_gate_before_the_walk_and_the_story_run(self):
        code, said, steps = self.gate({"tests/test_lint.py": self.RED, "a.py": "def one(): return 1  # a comment\n"})
        self.assertEqual(code, check_commit.EXIT_PROBLEMS, said)
        self.assertRegex(said, r"fast checks: Ran 1 tests in [\d.]+ s \(test_lint: the story run leaves them out\) / FAILED \(failures=1\)\n")
        self.assertRegex(said, r"    FAIL: test_lint \(tests\.test_lint\.T\)\n")
        self.assertRegex(said, r"  repeat: python3 -m unittest tests\.test_lint\.T(\.test_lint)?\n")  # 3.10 names the class, 3.11 the test
        self.assertIn("  fast checks: fix these first; the walk and the story run did not start (P1982)\n", said)
        self.assertNotIn("story run:", said)
        self.assertEqual(steps, ["archive", "checks", "rows", "fast", "gate"])

    def test_a_red_architecture_test_stops_the_gate_in_the_fast_step(self):
        red = "import unittest\nclass T(unittest.TestCase):\n    def test_rule(self): self.fail('a rule broke')\n"
        code, said, steps = self.gate({"tests/test_architecture.py": red, "a.py": "def one(): return 1  # a comment\n"})
        self.assertEqual(code, check_commit.EXIT_PROBLEMS, said)
        self.assertRegex(said, r"fast checks: Ran 1 tests in [\d.]+ s \(test_architecture: the story run leaves them out\) / FAILED")
        self.assertRegex(said, r"  repeat: python3 -m unittest tests\.test_architecture\.T")
        self.assertNotIn("story run:", said)
        self.assertEqual(steps, ["archive", "checks", "rows", "fast", "gate"])

    def test_a_red_json_contracts_test_stops_the_gate_in_the_fast_step(self):
        red = "import unittest\nclass T(unittest.TestCase):\n    def test_code(self): self.fail('a code has no fix')\n"
        code, said, steps = self.gate({"tests/test_json_contracts.py": red, "a.py": "def one(): return 1  # a comment\n"})
        self.assertEqual(code, check_commit.EXIT_PROBLEMS, said)
        self.assertRegex(said, r"fast checks: Ran 1 tests in [\d.]+ s \(test_json_contracts: the story run leaves them out\) / FAILED")
        self.assertRegex(said, r"  repeat: python3 -m unittest tests\.test_json_contracts\.T")
        self.assertNotIn("story run:", said)
        self.assertEqual(steps, ["archive", "checks", "rows", "fast", "gate"])

    def test_a_green_fast_check_runs_its_module_once_and_the_story_run_leaves_it_out(self):
        code, said, steps = self.gate({"tests/test_lint.py": self.GREEN, "a.py": "def one(): return 1  # a comment\n"})
        self.assertEqual(code, check_commit.EXIT_OK, said)
        self.assertRegex(said, r"fast checks: Ran 1 tests in [\d.]+ s \(test_lint: the story run leaves them out\) / OK\n")
        self.assertRegex(said, r"story run: Ran 1 tests in [\d.]+ s \(0 slow tests skipped; 1 of 3 test files; ")
        self.assertEqual(steps, ["archive", "checks", "rows", "fast", "suite", "size", "board", "gate"])

    def test_a_story_made_only_of_fast_modules_keeps_them_and_does_not_run_the_whole_tree(self):
        code, said, _ = self.gate({"tests/test_lint.py": self.GREEN, "docs/note.md": "x\n"})
        self.assertEqual(code, check_commit.EXIT_OK, said)  # test_b would fail if the whole tree ran
        self.assertRegex(said, r"story run: Ran 1 tests in [\d.]+ s \(0 slow tests skipped; 1 of 3 test files; ")
        self.assertRegex(said, r"fast checks: Ran 1 tests in [\d.]+ s / OK\n")  # nothing was left out of the story run, and the line does not say so

    def test_a_quick_run_keeps_its_modules_and_runs_the_fast_check_first(self):
        code, said, steps = self.gate({"tests/test_lint.py": self.GREEN, "tools/new_thing.py": "x = 1\n"})
        self.assertEqual(code, check_commit.EXIT_PROBLEMS, said)  # the quick run reaches test_b's failure
        self.assertRegex(said, r"fast checks: Ran 1 tests in [\d.]+ s / OK\n")
        self.assertIn("quick run: Ran 3 of 3 tests", said)
        self.assertEqual(steps[:5], ["archive", "checks", "rows", "fast", "suite"])

    def test_what_a_fast_check_leaves_in_the_temp_folder_stops_the_gate_without_a_fix_line(self):
        code, said, steps = self.gate({"tests/test_lint.py": self.LEFT, "a.py": "def one(): return 1  # a comment\n"})
        self.assertEqual(code, check_commit.EXIT_PROBLEMS, said)
        self.assertRegex(said, r"fast checks: Ran 1 tests .* / OK\n")
        self.assertIn("  temp: the suite left 1 entry behind (left-", said)
        self.assertIn("  repeat: python3 -m unittest tests.test_lint\n", said)
        self.assertNotIn("fix these first", said)
        self.assertEqual(steps, ["archive", "checks", "rows", "fast", "gate"])

    def test_a_skipped_fast_check_shows_its_skip_in_the_line(self):
        code, said, _ = self.gate({"tests/test_lint.py": self.SKIPPED, "a.py": "def one(): return 1  # a comment\n"})
        self.assertEqual(code, check_commit.EXIT_OK, said)
        self.assertRegex(said, r"fast checks: Ran 1 tests .* / OK \(skipped=1\)\n")

    def test_the_full_run_has_no_fast_step(self):
        code, said, steps = self.gate({"tests/test_lint.py": self.RED}, full=True)
        self.assertEqual(code, check_commit.EXIT_PROBLEMS, said)
        self.assertIn("full run: Ran 3 tests", said)  # the sweep counts every test once, the red one too
        self.assertNotIn("fast checks", said)
        self.assertEqual(steps[:4], ["archive", "checks", "rows", "suite"])

    def test_a_temp_folder_that_cannot_be_listed_is_could_not_run_and_no_fix_line(self):
        def measuring(tree, **options):
            if options.get("tests"):
                return "fast checks: Ran 1 tests in 0.0 s / OK", True, None, [], []
            raise AssertionError("the gate went on after a fast check it could not count")
        code, said, steps = self.gate({"tests/test_lint.py": self.GREEN, "a.py": "def one(): return 1  # a comment\n"}, measuring=measuring)
        self.assertEqual(code, check_commit.EXIT_COULD_NOT_RUN, said)
        self.assertIn("could not be counted", said)
        self.assertNotIn("fix these first", said)
        self.assertEqual(steps, ["archive", "checks", "rows", "fast", "gate"])

    def test_a_fast_check_that_could_not_run_stops_the_gate_before_the_story_run(self):
        said = ["could not run: the fast checks skipped 1 test because a tool is missing, and a skip is no pass (P1813):",
                "  ruff (1 test): uv tool install ruff==0.17.1"]

        def measuring(tree, **options):
            if options.get("tests"):
                return "fast checks: Ran 1 tests in 0.0 s / OK (skipped=1)", True, [], [], said
            raise AssertionError("the gate went on after a fast check that could not run")
        code, out, steps = self.gate({"tests/test_lint.py": self.GREEN, "a.py": "def one(): return 1  # a comment\n"}, measuring=measuring)
        self.assertEqual(code, check_commit.EXIT_COULD_NOT_RUN, out)
        self.assertIn("\n".join(said) + "\n", out)
        self.assertIn("  repeat: python3 -m unittest tests.test_lint\n", out)
        self.assertNotIn("fix these first", out)
        self.assertEqual(steps, ["archive", "checks", "rows", "fast", "gate"])

    def test_a_red_fast_check_that_also_could_not_run_a_test_exits_1(self):
        def measuring(tree, **options):
            return "fast checks: Ran 1 tests in 0.0 s / FAILED (failures=1)", False, [], ["FAIL: test_lint (tests.test_lint.T)"], ["could not run: x"]
        code, out, _ = self.gate({"tests/test_lint.py": self.RED, "a.py": "def one(): return 1  # a comment\n"}, measuring=measuring)
        self.assertEqual(code, check_commit.EXIT_PROBLEMS, out)
        self.assertIn("could not run: x\n", out)

    def test_the_repeat_line_falls_back_to_the_fast_checks_when_no_red_line_names_a_test(self):
        self.assertEqual(check_commit.repeat_line(("test_lint", "test_map"), ["AssertionError: x"]),
                         "  repeat: python3 -m unittest tests.test_lint tests.test_map")

    def test_the_repeat_line_names_the_whole_dotted_name_of_a_red_test_once(self):
        red = ["FAIL: a (tests.test_suite_runs.TheSlowMarkTest.test_a)", "AssertionError: 1 != 2",
               "FAIL: b (tests.test_map.T.b)", "ERROR: c (tests.test_map.T.b)"]
        self.assertEqual(check_commit.repeat_line(("test_map",), red),
                         "  repeat: python3 -m unittest tests.test_suite_runs.TheSlowMarkTest.test_a tests.test_map.T.b")

    def test_the_repeat_line_names_a_module_that_did_not_import_in_both_forms(self):
        self.assertEqual(check_commit.repeat_line(("test_lint", "test_journey"), ["ERROR: test_map (unittest.loader._FailedTest)"]),
                         "  repeat: python3 -m unittest tests.test_map")  # Python 3.10
        self.assertEqual(check_commit.repeat_line(("test_lint", "test_journey"), ["ERROR: test_lint (unittest.loader._FailedTest.test_lint)"]),
                         "  repeat: python3 -m unittest tests.test_lint")  # Python 3.11

    def test_the_fast_checks_that_a_tree_has_are_the_ones_it_runs(self):
        tree = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tree, True)
        (tree / "tests").mkdir()
        self.assertEqual(check_commit.fast_tests_in(tree), ())
        for name in ("test_map.py", "test_suite_runs.py", "test_other.py"):
            (tree / "tests" / name).write_text("")
        self.assertEqual(check_commit.fast_tests_in(tree), ("test_suite_runs", "test_map"))


if __name__ == "__main__":
    unittest.main()
