#!/usr/bin/env python3
"""
The suite, on the tree as COMMITTED — not the working tree.

    tools/check_commit.py                    # HEAD, the story run: what the push hook runs
    tools/check_commit.py fd25f15            # any commit
    tools/check_commit.py [commit] --full    # the full run: every test, slow ones too

A commit's message said "Ran 589 tests, OK" while the commit as committed ran 562 FAILED: the
run was on the working tree, and the file it imported was staged one commit later (sprint-4 close
audit, C3). A number a message carries must be measured on what the message describes, so this
archives the commit into a scratch directory and measures there. The push hook runs it.

The story run (P714) runs the tests that tools/story_tests.py chooses from what the branch changed since origin/main, with
the `@slow` tests skipped. It reads the texts of tests/ and scripts/ in the archive, so it follows the imports (P1017).
A doubt about a file makes it the quick run (P425): every test but the slow ones, with a line that says why. Neither
is the suite count. The full run, `--full`, runs every test, at a sweep: the end of a wave or an epic, or when the PO
asks.

Each run appends its steps' seconds to <store>/gate-times.jsonl (P1568, tools/gate_times.py shows them). A write that fails
is told in one line and never changes the exit code.

A test that could not run for a missing tool is not a pass (P1813 #2587). Its skip reason starts `tool missing: ` (`suite_runs.TOOL_MISSING`),
and every run, the fast checks too, counts those skips from unittest's -v lines: `measure` returns the could-not-run lines, naming each tool and its fix,
and the gate exits 2 (1 when the run is also red). A run that says `Ran 0 tests` is could-not-run too. The archive is lent `node_modules` from this
checkout, else from the main working folder (a worktree has none) when its bun.lock is the commit's; with none, the converter's own suite skips as `tool missing:`.

The test modules run side by side, each in a Python of its own (tools/side_by_side.py), and their answers are joined into one.

The suite runs with a temp folder of its own, and whatever it leaves there fails the push (P172): one run
left 2,291 entries, 26 MB, and nothing counted them. The archive itself goes when the gate ends.

The archive has no `.git`, so the suite runs with `SPARK_GATE_TREE=archive` (`suite_runs.GATE_TREE`): the test that no
tracked file holds a board's address walks the archive's files, which are exactly the tracked ones (P797). Without it
that test asked `git grep`, which found no repository and so nothing, and the check never ran at the gate.
A red run names its red tests under the verdict line, each `FAIL:`, `ERROR:` and `...Error:` line (P797).

The page script's drift check (P1061): page_script.ts is the source, and the committed page_script.js must be what tsc
7.0 compiles from it. At every `--full`, and when the branch changed one of SCRIPT_SOURCES (or git could not tell), the
gate compiles the archive's `.ts` into a temporary folder and compares the bytes. A missing tsc, or another version, is
could-not-run; a tsc error or other bytes is a problem, with the fix `tsc -p scripts/spark/flow`. Either stops the gate
before the suite runs. A tree with no page_script.ts, from before P1061, has nothing to compile.

The browser walk (P1839, tools/browser_walk.py): after the rows and before the suite, a push that changes what the walk
walks (browser_walk.WALKED), at `--full` and on a doubt, walks the free path of the --web page in WebKit on a scratch store,
about 14 s; it presses 3D on the breadboard step, and the walk line quotes that step. A push that changes none of it says `walk: not run`. A walk that found a fault exits 1; one that could not run
(no bun, MCP venv or MicroPython file, a server that did not start, or a browser with no WebGL2) exits 2, before the suite, and keeps no record. A
walk that ran appends one line per phase to <store>/walks.jsonl, which `tools/board.py status` reads, and its seconds are
the step `walk`.

The fast checks (P1982): after the rows and before the walk, one `unittest` run of FAST_TESTS, ten checks of seconds that read
the tree (ruff, the architecture rules, the observation rows, the journey picture, the doc blocks, the magic strings, the JSON contracts, the suite's runs,
the code map and test_self_confirmation), about 60 s together. A red one prints its red tests, a `repeat:` line and `fast checks: fix these first`,
and stops the gate before the walk and the story run (a red push costs 60 s, not the story run's minutes). All ten run, so one
push shows every red one (a module with a syntax error stops the runner at once, and only that one is named). A green one prints `fast checks: Ran N tests in S s (<modules>: the story run leaves them out) / OK`,
and the story run leaves those modules out (the parentheses stay out when it left none). A skipped test shows in the verdict,
`OK (skipped=N)`; a skip whose reason starts `tool missing:` (a skipped ruff, P2009 #2853) is could-not-run, exit 2 (P1813 #2587).
The quick run still runs every test, and `--full` has no fast step: a sweep counts every test once and is never stopped early.
The seconds are the step `fast`.

The mutation rows' check (P897, which puts back what P208 took out): every row of every tests/mutations/*.json must have
its `find` once in its file, whatever the branch changed, so that a merge which moves an anchored line says so at once.
The .py and .json rows of a changed file or a changed table also get their mutants compiled in memory; at `--full`, or
when git could not tell what changed, every such row does. On an idle machine: 0.45 s for the anchors of all rows, 0.4 to
0.8 s with the compile of one changed file or table, 22.7 s at `--full` (the review measured 1 to 4 s and 79 s at load
22). A refused row is a problem, printed as `table[index] name`, and it stops the gate before the suite, as the drift
check does. A row with no `file`, `find` or `replace` as strings is refused too. Nothing runs and nothing is written.
"""

import argparse
import collections
import dataclasses
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import NamedTuple

#: A developer's tool, not the product: it lives in tools/ and reaches the product's modules by path.
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.append(str(ROOT / "tests"))  # after the rest: only suite_runs is wanted, and no test helper may shadow a module

sys.path.append(str(ROOT / "servers" / "mcp"))  # spark_mcp.venv, the one owner of the MCP venv's path, which needs no `mcp` package
from spark_mcp import venv  # noqa: E402
from spark.records import store  # noqa: E402  (P1568) venv imported it above, before suite_runs loads unittest: under unittest store.py swaps SPARK_HOME for a scratch store
import gate_times  # noqa: E402  (beside this file, P1568)
import browser_walk  # noqa: E402  (beside this file, P1839)
import board  # noqa: E402  (beside this file) it owns the walks file's name
from platform_base.core.outcomes import EXIT_FOR, EXIT_OK as EXIT_OK, EXIT_PROBLEMS as EXIT_PROBLEMS, EXIT_COULD_NOT_RUN, status_of  # noqa: E402
from suite_runs import GATE_ARCHIVE, GATE_TREE, SLOW_PREFIX, TOOL_MISSING  # noqa: E402
import story_tests  # noqa: E402  (beside this file)
import side_by_side  # noqa: E402  (beside this file) it runs the modules, a few at one time
import mutate  # noqa: E402  (beside this file, P897) the rows' own anchor and compile checks
from suite_lines import TEST_NAMED, red_tests  # noqa: E402  (beside this file, P797)

#: How many of the names left behind the gate's line shows; the count says the rest.
NAMES_SHOWN = 3
#: How many red tests a red push names, each with its error lines; a line counts the rest (P797).
RED_TESTS_SHOWN = 5

#: The word for the run of every test; story_tests holds the other two.
RUN_FULL = "full"
#: The test module that runs the page script's own tests with node (P829): it skips without node, and a skip is no pass.
NODE_TEST = "test_flow_script"
#: The fast checks (P1982): tests of seconds that read the tree, measured on 2026-12-12 at load 8, alone: test_lint 0.7 s,
#: test_observation_rows 0.8, test_journey 0.9, test_doc_blocks 1.6, test_no_magic_strings 2.4,
#: test_map 14.2 and test_self_confirmation 15.9; together 38.6 s. With test_architecture (P1901's push lost a 22-minute run to 6 of its failures) the nine run
#: 162 tests in 56.4 s. P1326 and P1870 each lost a push to test_json_contracts (2.1 s) and test_suite_runs (3.1 s), so they join: the ten run
#: 230 tests in 59.8 s (1 skipped, test_json_contracts' `@slow` look-gate-grant-doctor rerun), measured as the gate runs them at load 3. test_docs (28.6 s) is not seconds, so it stays in the story run.
FAST_TESTS = ("test_lint", "test_architecture", "test_observation_rows", "test_journey", "test_doc_blocks", "test_no_magic_strings",
              "test_json_contracts", "test_suite_runs", "test_map", "test_self_confirmation")
RUN_FAST = "fast checks"
FAST_FIX = "  %s: fix these first; the walk and the story run did not start (P1982)" % RUN_FAST
#: The dotted name a red test line gives, "tests.test_map.T.test_x" in "FAIL: test_x (tests.test_map.T.test_x)" (3.10: the class).
RED_NAME = re.compile(r"\((tests\.[\w.]+)\)")
#: A module that failed to import: 3.10 "ERROR: test_map (unittest.loader._FailedTest)", 3.11 "(unittest.loader._FailedTest.test_map)".
FAILED_IMPORT = re.compile(r"^(?:FAIL|ERROR): (\w+) \(unittest\.loader\._FailedTest(?:\.\w+)?\)")
NO_NODE_LINE = "could not run: the story run holds %s, which runs the page script with node, and node is not installed"


def needs_node(story):
    """True when `story` is a story run that holds NODE_TEST: then the gate needs node."""
    return story is not None and NODE_TEST in story.modules


def node_refusal(story, which=shutil.which):
    """The line that stops the gate when `story` needs node and `which` (a test's swap) finds none, else None."""
    if needs_node(story) and which("node") is None:
        return NO_NODE_LINE % NODE_TEST
    return None


#: The test module that pastes the page's line into zsh and bash (P1286): it skips a missing shell, and a skip is no pass.
PASTE_TEST = "test_paste_line"
PASTE_SHELLS = ("zsh", "bash")
NO_SHELL_LINE = "could not run: the story run holds %s, which pastes the page's line into %s, and %s is not installed"


def shell_refusal(story, which=shutil.which):
    """The line that stops the gate when `story` is a story run that holds PASTE_TEST and `which` (a test's swap) finds
    one of PASTE_SHELLS missing, else None."""
    missing = [name for name in PASTE_SHELLS if which(name) is None] if story is not None and PASTE_TEST in story.modules else []
    return NO_SHELL_LINE % (PASTE_TEST, missing[0], missing[0]) if missing else None


#: The test module that runs the viewer package's bun tests and tsc (P1395): it skips a missing tool, and a skip is no pass.
SCREENS_TEST = "test_screens_contract"
SCREENS_TOOLS = ("bun", "tsc")
NO_SCREENS_TOOL_LINE = "could not run: the %s run holds %s, which runs the viewer's tests with bun and its types with tsc, and %s is not installed"


#: P1889: the viewer's bundle and tests import three, which git does not carry; a full run and a sweep hold the test too.
NO_SCREENS_PACKAGES_LINE = ("could not run: the run holds %s, which builds the viewer with three, and screens/node_modules has no three: "
                            "run bun install --frozen-lockfile in screens/")


def screens_refusal(story, which=shutil.which, modules=None, tree=ROOT):
    """The line that stops the gate when the run holds SCREENS_TEST (a story run that names it, or a quick run or a full run,
    `story` None, of a `tree` that has it) and `which` (a test's swap) finds one of SCREENS_TOOLS missing, or `modules`
    (screens/node_modules, a test's swap) holds no three (P1889); else None."""
    word = RUN_FULL if story is None else story.run_word()
    if word == story_tests.RUN_STORY and SCREENS_TEST not in story.modules:
        return None
    if word != story_tests.RUN_STORY and not (tree / "tests" / (SCREENS_TEST + ".py")).is_file():
        return None  # a quick run and a full run are the whole suite of the tree
    missing = [name for name in SCREENS_TOOLS if which(name) is None]
    if missing:
        return NO_SCREENS_TOOL_LINE % (word, SCREENS_TEST, missing[0])
    if not ((modules or ROOT / "screens" / "node_modules") / "three").is_dir():
        return NO_SCREENS_PACKAGES_LINE % SCREENS_TEST
    return None


#: The test module that starts the MCP server and speaks JSON-RPC to it (P1302): it skips a missing venv, and a skip is no pass.
MCP_TEST = story_tests.SERVERS_TEST
NO_MCP_VENV_LINE = "could not run: the story run holds %s, which starts the MCP server with %s, and that Python is not there: run servers/mcp/setup.sh"


def mcp_refusal(story, python=venv.venv_python):
    """The line that stops the gate when `story` is a story run that holds MCP_TEST and `python()` (a test's swap) is no
    file, else None. The line names the venv under the store, never a home path."""
    if story is not None and MCP_TEST in story.modules and not python().is_file():
        return NO_MCP_VENV_LINE % (MCP_TEST, "<store>/venvs/mcp/bin/python")
    return None


#: The pinned major.minor of tsc, TypeScript's compiler, that compiles the page script (P1061, D29).
TSC_VERSION = "7.0"
#: The page script's folder, from the root; `tsc -p` reads its tsconfig.json.
SCRIPT_FOLDER = "scripts/spark/flow"
#: The four files, from the root, whose change runs the page script's drift check: the source first.
SCRIPT_SOURCES = tuple(SCRIPT_FOLDER + "/" + name
                       for name in ("page_script.ts", "page_script.js", "tsconfig.json", "artifact_runtime.d.ts"))
TSC_REFUSAL = ("could not run: the gate compiles the page script's TypeScript with tsc %s (P1061), and %s; install %s "
               "for the node this PATH finds: npm install -g typescript@%s")
#: How many of tsc's error lines a drift line quotes.
TSC_LINES_SHOWN = 1


def needs_tsc(tree, changed, full=False):
    """
    True when the archived `tree` holds the page script's source, and `full` asks for every check, or `changed` (None
    when git could not tell: a doubt runs more) holds one of SCRIPT_SOURCES. A tree with none of the four, a test's or
    one from before P1061, has nothing to compile. A tree whose `changed` deleted the source while another of the four
    stays still needs tsc, so that a deletion never turns the check off (the review of #1606).
    """
    named = changed is not None and any(name in SCRIPT_SOURCES for name in changed)
    if not (tree / SCRIPT_SOURCES[0]).is_file():
        return named and any((tree / name).is_file() for name in SCRIPT_SOURCES[1:])
    return full or changed is None or named


#: The mutation tables, from the root (P897).
MUTATION_TABLES = "tests/mutations"
#: The files whose mutants `mutate.unloadable` compiles or parses; a .ts, .js or .md row is only anchored.
COMPILED = (".py", ".json")
ROWS_FIX = "  rows: re-anchor each refused row, or remove it with its reason (docs/guide/developing.md)"


def refused_rows(tree, changed):
    """
    The `[refused]` lines of the mutation rows in `tree` (P897), [] when none, and how many rows and tables were read:
    (lines, rows, tables, compiled): `compiled` counts the .py and .json rows that were checked. Every row whose `find` does not occur once in its file is refused, and so is each
    row of a file or table in `changed` whose mutant does not compile or parse (every row when `changed` is None: the
    full run, or git could not tell). It runs nothing and writes nothing.
    """
    lines, rows, tables = [], [], sorted((tree / MUTATION_TABLES).glob("*.json"))
    for table in tables:
        try:
            loaded = json.loads(table.read_text())
            if not isinstance(loaded, list):
                raise TypeError("the table is not a list")
        except (OSError, ValueError, TypeError) as broken:
            lines.append("%s/%s: not a list of rows: %s" % (MUTATION_TABLES, table.name, broken))
            continue
        for index, row in enumerate(loaded):
            where = "%s[%d]" % (table.name, index)
            if not isinstance(row, dict) or not all(isinstance(row.get(key), str) for key in ("file", "find", "replace")):
                lines.append("%s: a row needs `file`, `find` and `replace`, each a string" % where)
            else:
                rows.append(dict(row, table=table.name, index=index, name="%s %s" % (where, row.get("name", row["find"]))))
    wrong = mutate.anchors(tree, rows)
    lines += ["%s: `find` occurs %d time(s) in %s" % (name, count, file) for name, file, count in wrong]
    if changed is None:
        subset = rows
    else:
        named = {Path(name).name for name in changed if name.startswith(MUTATION_TABLES + "/")}
        subset = [row for row in rows if row["table"] in named]
        subset += [row for row in mutate.related(rows, changed) if row not in subset]
    lines += ["%s: %s" % (name, why) for name, _file, why in mutate.unloadable(tree, subset)]
    return lines, len(rows), len(tables), len([row for row in subset if row["file"].endswith(COMPILED)])


def tsc_refusal(which=shutil.which, run=subprocess.run):
    """The could-not-run line for a tsc that `which` does not find, or whose `--version` is not TSC_VERSION; else None."""
    found = which("tsc")
    if found is None:
        return TSC_REFUSAL % (TSC_VERSION, "no tsc is on this PATH", "it", TSC_VERSION)
    said = run([found, "--version"], capture_output=True, text=True).stdout.strip()
    if not said.startswith("Version %s." % TSC_VERSION):
        return TSC_REFUSAL % (TSC_VERSION, "the tsc on this PATH says %r" % said, TSC_VERSION, TSC_VERSION)
    return None


def script_drift(tree, tsc, run=subprocess.run):
    """
    The problems line when `tsc` (the path `which` found), compiling `tree`'s page script into a temporary folder, says
    errors, or writes other bytes than the committed page_script.js; else None. The folder goes, whatever tsc did.
    """
    committed = tree / SCRIPT_SOURCES[1]
    with tempfile.TemporaryDirectory(prefix="spark-tsc-") as out:
        compiled = run([tsc, "-p", SCRIPT_FOLDER, "--outDir", out], cwd=str(tree), capture_output=True, text=True)
        if compiled.returncode != 0:
            first = (compiled.stdout + compiled.stderr).strip().splitlines()[:TSC_LINES_SHOWN]
            return ("page script: tsc -p %s says %s (P1061); fix the .ts, then run it again and commit both files"
                    % (SCRIPT_FOLDER, " ".join(first) or "nothing, and exits %d" % compiled.returncode))
        output = Path(out) / committed.name
        if not output.is_file() or not committed.is_file() or output.read_bytes() != committed.read_bytes():
            return ("page script: the committed %s is not tsc's compiled output of %s (P1061); fix it with tsc -p %s, "
                    "then commit both files" % (SCRIPT_SOURCES[1], Path(SCRIPT_SOURCES[0]).name, SCRIPT_FOLDER))
    return None


def archive(root, commit, into):
    """The committed tree, extracted; nothing from the working tree."""
    listed = subprocess.run(["git", "-C", str(root), "archive", commit], capture_output=True)
    if listed.returncode != 0:
        raise ValueError(listed.stderr.decode(errors="replace").strip() or "git archive failed")
    subprocess.run(["tar", "-x", "-C", str(into)], input=listed.stdout, check=True)


def main_folder(root):
    """The main working folder of the checkout `root` (a worktree's is another folder): the parent of git's common dir;
    None when git cannot say (the flag needs git 2.31)."""
    done = subprocess.run(["git", "-C", str(root), "rev-parse", "--path-format=absolute", "--git-common-dir"],
                          capture_output=True, text=True, env=without_git_variables())
    return Path(done.stdout.strip()).parent if done.returncode == 0 and done.stdout.strip() else None


def same_lock(one, other):
    """Whether the folders `one` and `other` hold the same bun.lock, byte for byte."""
    try:
        return (one / "bun.lock").read_bytes() == (other / "bun.lock").read_bytes()
    except OSError:
        return False


def lend_node_modules(tree, root=None):
    """
    Let the archived tree use the installed JS dependencies of `root` (default: this checkout), else of the main working
    folder when this is a worktree and the tree's bun.lock is byte for byte the main folder's (P1813): a worktree has no
    `node_modules`, and a lend that fits no lock file would test the code against other packages. With none to lend, the
    package's tests skip as `tool missing:` (see the module docstring).

    `git archive` carries `bun.lock` and not `node_modules`, so the converter's own suite cannot
    run in the archive without either a network install on every push or this. The code under test
    is still the COMMITTED code — only the dependencies are borrowed. `check_spine` lends `node_modules`
    to its build directory for exactly the same reason.
    """
    root = root or ROOT
    main = main_folder(root)
    for package in ("tools/circuit-to-wokwi", "screens"):  # screens: three, for the viewer's bundle (P1889)
        borrower = tree / package
        if not borrower.is_dir() or (borrower / "node_modules").exists():
            continue
        if (root / package / "node_modules").is_dir():
            installed = root / package / "node_modules"
        elif main and (main / package / "node_modules").is_dir() and same_lock(main / package, borrower):
            installed = main / package / "node_modules"
        else:
            continue
        if package == "screens":  # a copy, 45 MB in 0.7 s: through a link the viewer's build names a package twice, and its bytes differ
            shutil.copytree(installed, borrower / "node_modules", symlinks=True)
        else:
            (borrower / "node_modules").symlink_to(installed)


def code_lines(source):
    """A file's lines that are neither docstring, comment nor blank — the size W15b talks about."""
    import ast
    import io
    import tokenize
    total = len(source.splitlines())
    blank = sum(1 for line in source.splitlines() if not line.strip())
    comments = sum(token.string.count("\n") + 1 for token in tokenize.generate_tokens(io.StringIO(source).readline)
                   if token.type == tokenize.COMMENT)
    docs = 0
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            written = ast.get_docstring(node, clean=False)
            if written:
                docs += written.count("\n") + 1
    return total - blank - comments - docs


def scripts_size(root, rev):
    """The code lines of `scripts/**/*.py` at a commit, less the MicroPython stand-in, read from git with no checkout;
    None for an unknown commit."""
    listed = subprocess.run(["git", "-C", str(root), "ls-tree", "-r", "--name-only", rev, "scripts/"],
                            capture_output=True, text=True)
    if listed.returncode != 0:
        return None
    return sum(code_lines(subprocess.run(["git", "-C", str(root), "show", "%s:%s" % (rev, name)],
                                         capture_output=True, text=True).stdout)
               for name in listed.stdout.split() if name.endswith(".py") and "stand_in" not in name.split("/"))


def merge_base(root, commit, base):
    """The commit where `commit` left `base`; None when git cannot tell."""
    found = subprocess.run(["git", "-C", str(root), "merge-base", commit, base], capture_output=True, text=True)
    return found.stdout.strip() if found.returncode == 0 else None


def changed_files(root, commit, base="origin/main"):
    """The names of the files that `commit` changed since it left `base`, a deleted one too; None when git cannot tell."""
    since = merge_base(root, commit, base)
    if since is None:
        return None
    listed = subprocess.run(["git", "-C", str(root), "diff", "--no-renames", "--name-only", since, commit],
                            capture_output=True, text=True)
    return listed.stdout.splitlines() if listed.returncode == 0 else None


def story_texts(tree):
    """
    What `story_tests.select` reads of the archived `tree`: the texts of tests/test_*.py and tests/golden_*.py by stem,
    and of scripts/ by the path from the tree's root (P1017).
    """
    def texts(folder, pattern, key=lambda found: found.stem):
        return {key(found): found.read_text(errors="replace") for found in (tree / folder).glob(pattern)}
    return (texts("tests", "test_*.py"), texts("tests", "golden_*.py"),
            texts("scripts", "**/*.py", key=lambda found: found.relative_to(tree).as_posix()))


def story_tests_in(tree, changed):
    """The StoryTests for the files `changed`, from the tests and scripts of the archived `tree`."""
    return story_tests.select(changed, *story_texts(tree))


def size_line(root, commit, base="origin/main"):
    """
    "scripts/: 5,228 code lines (+40 since origin/main)" — the product's size and what this push adds to it
    (P99). It replaced a cap that failed the suite: P95 raised that cap six times, each time to whatever was
    measured, and it prompted one refactor of two lines. A number said at every push, with its reason in
    the card's closing comment (DoD 7), is what the PO asked the cap to be.
    """
    now = scripts_size(root, commit)
    if now is None:
        return "scripts/: size not measured (no commit %s)" % commit
    since = merge_base(root, commit, base)
    then = None if since is None else scripts_size(root, since)
    growth = "" if then is None else " (%+d since %s)" % (now - then, base)
    return "scripts/: {:,} code lines{}".format(now, growth)


def without_git_variables():
    """
    The environment minus every GIT_* variable. Git hands its hooks GIT_DIR — absolute in a worktree — and a suite that
    inherits it runs its throwaway repositories' git against the repository being pushed (P105).
    """
    return {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}


def leftovers(folder):
    """The names in `folder`, sorted; None when it cannot be listed — a count not taken is never a count of none."""
    try:
        return sorted(os.listdir(folder))
    except OSError:
        return None


def temp_line(left):
    """The gate's line about what the suite left in its temp folder (P172); `left` None means it could not be counted."""
    if left is None:
        return "temp: what the suite left behind could not be counted — P172"
    shown = ", ".join(left[:NAMES_SHOWN]) + (", …" if len(left) > NAMES_SHOWN else "")
    return "temp: the suite left {:,} {} behind ({}) — P172".format(len(left), "entry" if len(left) == 1 else "entries", shown)


def red_shown(red):
    """The red lines the gate prints: those of the first RED_TESTS_SHOWN red tests, then one line that counts the rest."""
    starts = [at for at, line in enumerate(red) if line.startswith(TEST_NAMED)]
    if len(starts) <= RED_TESTS_SHOWN:
        return list(red)
    rest = len(starts) - RED_TESTS_SHOWN
    return list(red[:starts[RED_TESTS_SHOWN]]) + ["… and {:,} more red {}".format(rest, "test" if rest == 1 else "tests")]


def fast_tests_in(tree):
    """The FAST_TESTS whose module file is in `tree`: an older tree, or a test's small one, has fewer or none."""
    return tuple(name for name in FAST_TESTS if (tree / "tests" / (name.split(".")[0] + ".py")).is_file())


def repeat_line(tests, red):
    """The line that repeats the red fast checks: the tests the red lines name, else every fast check that ran."""
    names = [("tests." + failed.group(1)) if failed else named.group(1) if named else None
             for line in red for failed, named in [(FAILED_IMPORT.match(line), RED_NAME.search(line))]]
    named = list(dict.fromkeys(name for name in names if name))
    return "  repeat: python3 -m unittest " + " ".join(named or ["tests." + name for name in tests])


def suite_line(said, run, slow_skipped, scope=None):
    """
    The suite's verdict line from the lines the runner said: "quick run: Ran N of M tests in S s (K slow tests skipped;
    the full run is check_commit.py --full) / OK", "full run: Ran M tests in S s / OK", or, with the `scope` that says how much
    was chosen, "story run: Ran N tests in S s (K slow tests skipped; <scope>; the full run is check_commit.py --full) / OK".
    The quick and story lines are built so that they cannot be quoted as the suite's count: they name what they left out.
    """
    ran = next((re.match(r"Ran (\d+) tests? in ([\d.]+)s", line) for line in said if line.startswith("Ran ")), None)  # `said` starts at the runner's own Ran line (`measure`)
    verdict = [line for line in said if not line.startswith("Ran ")]
    if ran is None:
        return " / ".join([run + " run"] + said)
    total, seconds = int(ran.group(1)), float(ran.group(2))
    if run == RUN_FAST:
        left_out = " (%s: the story run leaves them out)" % scope if scope else ""
        return " / ".join(["{}: Ran {:,} tests in {:.1f} s{}".format(RUN_FAST, total, seconds, left_out)] + verdict)
    if run == story_tests.RUN_STORY:
        counted = "Ran {:,} tests in {:.1f} s ({:,} slow {} skipped; {}; the full run is check_commit.py --full)".format(
            total - slow_skipped, seconds, slow_skipped, "test" if slow_skipped == 1 else "tests", scope)
        return " / ".join([run + " run: " + counted] + verdict)
    if run == story_tests.RUN_QUICK:
        counted = "Ran {:,} of {:,} tests in {:.1f} s ({:,} slow {} skipped; the full run is check_commit.py --full)".format(
            total - slow_skipped, total, seconds, slow_skipped, "test" if slow_skipped == 1 else "tests")
        return " / ".join(["quick run: " + counted] + verdict)
    return " / ".join(["full run: Ran {:,} tests in {:.1f} s".format(total, seconds)] + verdict)


FAILURE_BLOCK = re.compile(r"^={70}$", re.MULTILINE)


def skips_with(prefix, said):
    """
    What follows `prefix` in each skip line of `said`, a -v run's stderr, whose reason starts with it. Only the text before the
    first failure block counts: a traceback can quote a child run's -v lines. unittest prints a reason with repr, so one that
    holds an apostrophe is in double quotes, and a skip in setUpClass or setUpModule is a bare `skipped '...'` line on Python
    3.9 and 3.10. shortcut: a test that writes to stderr with no newline before it skips misses its line here, and is not
    counted; upgrade when one does.
    """
    found = re.compile(r"(?:^| \.\.\. )skipped (['\"])%s(.*)\1\s*$" % re.escape(prefix))
    before = FAILURE_BLOCK.split(said, maxsplit=1)[0]
    return [matched.group(2) for matched in map(found.search, before.splitlines()) if matched]


def plural(number, thing):
    return "%d %s%s" % (number, thing, "" if number == 1 else "s")


def could_not_run_lines(run, skipped_for_tool, ran):
    """
    The could-not-run lines of a run (P1813, the rule is in the module docstring): one for the tests skipped for a missing tool
    (`skipped_for_tool`, the rest of each reason from `skips_with` TOOL_MISSING: `<tool>; <fix>`), and one for a run of no test (`ran` 0).
    """
    label = run if run == RUN_FAST else run + " run"
    lines = []
    if skipped_for_tool:
        tools = [rest.partition("; ") for rest in skipped_for_tool]
        counts = collections.Counter(tool for tool, _, _ in tools)
        fixes = {}
        for tool, _, fix in tools:
            fixes.setdefault(tool, fix or "no install command; ask the person")
        lines.append("could not run: the %s skipped %s because a tool is missing, and a skip is no pass (P1813):"
                     % (label, plural(len(skipped_for_tool), "test")))
        lines += ["  %s (%s): %s" % (tool, plural(number, "test"), fixes[tool]) for tool, number in counts.items()]
    if ran == 0:
        lines.append("could not run: the %s ran no test, and a run of none is no pass (P1813)" % label)
    return lines


class Measured(NamedTuple):
    """What `measure` says of a run: the verdict line, whether it is green, what it left in its temp folder (None: not counted),
    its red lines, and its could-not-run lines (P1813), which are empty when every test ran."""
    line: str
    ok: bool
    left: list
    red: list
    could_not_run: list


def measure(tree, full=False, story=None, tests=None):
    """
    A `Measured` for the tree at `tree`. `left` is what the suite left in
    the empty temp folder it was given (P172), None when that could not be listed; the folder goes once counted.
    `red` are the lines that name each red test and its error (P797), empty when the run is green.
    `could_not_run` (P1813) are the lines for tests skipped for a missing tool and for a run of none.
    The quick run (P425) sets SPARK_SUITE=quick, so the tests marked slow skip; `full` runs every test.
    A `story` in the state CHOSEN runs only its modules (P714), as a quick run does; any other runs the whole suite.
    `tests` (P1982), the fast checks, run only those, in the same way.
    """
    run = RUN_FULL if full else story.run_word() if story else story_tests.RUN_QUICK
    what = ["tests.%s" % module for module in story.modules] if run == story_tests.RUN_STORY else []  # none: every test file
    scope = None if story is None else story.scope()
    if tests:  # the fast checks (P1982): only these, naming the story's modules that the story run then leaves out, if it keeps others
        out = [name for name in tests if story and name in story.modules]
        run, what, scope = RUN_FAST, ["tests.%s" % name for name in tests], ", ".join(out) if story and set(story.modules) - set(out) else ""
    lend_node_modules(tree)
    temp = tempfile.mkdtemp(prefix="spark-commit-temp-")
    try:
        env = {name: value for name, value in without_git_variables().items() if name != "SPARK_SUITE"}
        env.update({"TMPDIR": temp, GATE_TREE: GATE_ARCHIVE})
        if not full:
            env["SPARK_SUITE"] = "quick"
        suite = side_by_side.run(tree, what, env)  # with -v in every run: the skip lines are counted (P1813)
        left = leftovers(temp)
    finally:
        shutil.rmtree(temp, ignore_errors=True)  # a plain rmtree: it never chmods and never follows a link
    said = suite.stderr.splitlines()
    ran_at = max((at for at, line in enumerate(said) if line.startswith("Ran ")), default=None)  # the runner's own: a test can print one
    suite_said = [line for line in said[ran_at:] if line.startswith(("Ran ", "OK", "FAILED"))] if ran_at is not None else []
    last_line_said = (suite.stderr + suite.stdout).splitlines()[-1:]  # a test module that cannot compile stops the runner before any verdict
    # The verdict's own `skipped=N` caps the count of each kind of skip.
    skipped_in_all = sum(int(count) for line in suite_said for count in re.findall(r"skipped=(\d+)", line))
    slow_skipped = min(skipped_in_all, len(skips_with(SLOW_PREFIX, suite.stderr)))
    skipped_for_tool = skips_with(TOOL_MISSING, suite.stderr)[:skipped_in_all]
    ran = next((int(found.group(1)) for found in map(re.compile(r"Ran (\d+) tests?").match, suite_said) if found), None)
    # The mutation rows' anchors are checked before the suite, in `gate` (`refused_rows`, P897), not here: this only runs tests.
    ok = suite.returncode == 0 or (suite.returncode == 5 and ran == 0)  # Python 3.12 and later exit 5 for NO TESTS RAN
    return Measured(suite_line(suite_said or last_line_said, run, slow_skipped, scope), ok, left,
                    [] if ok else red_tests(suite.stderr + suite.stdout), could_not_run_lines(run, skipped_for_tool, ran))


def main(argv=None):
    parser = argparse.ArgumentParser(description="The mutation rows' anchors, the fast checks (ten checks of seconds, P1982), the browser walk of the --web page when the push changes what it walks (tools/browser_walk.py), then the suite on the tree as committed: the story run by default. A test that skipped for a missing tool, or a run of no test, is could-not-run (exit 2).")
    parser.add_argument("commit", nargs="?", default="HEAD", help="the commit to measure (default HEAD)")
    parser.add_argument("--full", action="store_true",
                        help="the full run: every test, the slow ones too; a sweep at the end of a wave or an epic, or when the PO asks")
    given = parser.parse_args(sys.argv[1:] if argv is None else argv)
    scratch = Path(tempfile.mkdtemp(prefix="spark-commit-"))
    try:
        return gate(ROOT, given.commit, scratch, given.full)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)  # the archive, 6.2 MB a push (P172); a link in it is unlinked, never followed


def gate(root, commit, scratch, full=False, which=shutil.which, run=subprocess.run, walker=browser_walk):
    """Archive `commit` into `scratch`, check the page script, measure it, say the lines; the exit code. `which` and
    `run` find and run node and tsc, and `walker` (a module with `walk` and `refusal`) walks the page (a test's swaps)."""
    began = time.monotonic()
    times = gate_times.GateTimes()
    walked = None
    short = subprocess.run(["git", "-C", str(root), "rev-parse", "--short", commit],
                           capture_output=True, text=True).stdout.strip()
    run_word = RUN_FULL if full else story_tests.RUN_QUICK
    try:
        with times.step(gate_times.WHOLE):
            with times.step("archive"):
                try:
                    archive(root, commit, scratch)
                except (ValueError, subprocess.CalledProcessError) as broken:
                    print("could not archive %s: %s" % (commit, broken), file=sys.stderr)
                    return EXIT_COULD_NOT_RUN
            with times.step("checks"):
                changed = None if full else changed_files(root, commit)
                story = None if full else story_tests_in(scratch, changed)
                times.run = RUN_FULL if full else story.run_word()
                compiles = needs_tsc(scratch, changed, full)
                walking = browser_walk.needs_walk(scratch, changed, full)
                refused = node_refusal(story, which) or shell_refusal(story, which) or screens_refusal(story, which, tree=scratch) or (compiles and tsc_refusal(which, run)) or mcp_refusal(story) or (walking and walker.refusal(scratch, which))
                if refused:
                    print(refused)
                    return EXIT_COULD_NOT_RUN
            drift = None
            if compiles:  # no step, no line, when there is nothing to compile
                with times.step("drift"):
                    drift = script_drift(scratch, which("tsc"), run)
            if drift:
                print(drift)
                return EXIT_PROBLEMS
            with times.step("rows"):
                stale, row_count, table_count, compiled = refused_rows(scratch, changed)
                if stale:
                    for line in stale:
                        print("  [refused] " + line)
                    print(ROWS_FIX)
                    return EXIT_PROBLEMS
            fast = () if full else fast_tests_in(scratch)  # a sweep runs every test once, and no fast step stops it early
            if fast:  # no step and no line for a tree with none of them
                with times.step("fast"):
                    line, fast_ok, fast_left, fast_red, fast_could_not_run = measure(scratch, story=story, tests=fast)
                print("%s as committed, %s" % (short, line))
                for red in red_shown(fast_red):
                    print("    " + red)
                for said in fast_could_not_run:  # a test that could not run is no pass (P1813)
                    print(said)
                if not fast_ok or fast_left != [] or fast_could_not_run:
                    print(repeat_line(fast, fast_red))
                    if not fast_ok:
                        print(FAST_FIX)
                    if fast_left != []:  # None: the folder could not be listed, which is no "fix these first"
                        print("  " + temp_line(fast_left))
                    return EXIT_FOR[status_of(problems=not fast_ok or bool(fast_left), unchecked=fast_left is None or bool(fast_could_not_run))]
                rest = tuple(name for name in story.modules if name not in fast)
                story = dataclasses.replace(story, modules=rest) if rest else story  # an empty list would discover the whole tree; a quick run has none to drop
            if walking:
                with times.step("walk"):
                    walked = walker.walk(scratch)
                if walked.result == browser_walk.FAILED:
                    print("walk: failed — %s" % walked.why)
                    print("walk: picture at <store>/walk-fail.png; repeat it with: python3 tools/browser_walk.py")
                    return EXIT_PROBLEMS
                if walked.result != browser_walk.PASSED:  # could-not-run, or any word not known: never a pass
                    print("could not run: the browser walk — %s; no walk line is kept" % (walked.why or walked.result))
                    return EXIT_COULD_NOT_RUN
                print('walk: %d steps passed in %.1f s (%s; WebKit; 3D: "%s")' % (len(walked.lines), walked.seconds, ", ".join(sorted(walked.phases)), browser_walk.step_3d(walked)))
            elif (scratch / browser_walk.SCRIPT).is_file():  # a tree from before P1839 prints nothing, as the drift check does
                print("walk: not run — this push changes no file the page, the build or the walk reads")
            with times.step("suite"):
                suite, ok, left, red, could_not_run = measure(scratch, full=full, story=story)
            print("%s as committed, %s" % (short, suite))
            for line in red_shown(red):  # a red push names its tests (P797)
                print("    " + line)
            for line in could_not_run:  # a test that could not run is no pass (P1813)
                print(line)
            if story is not None and story.state == story_tests.QUICK_RUN:
                print("  no story run: " + story.why)
            if left != []:
                print("  " + temp_line(left))
            with times.step("size"):
                print("  " + size_line(root, commit))
            if table_count:
                print("  rows: every anchor of %d rows in %d tables occurs once, and the mutants of the %d rows checked compile"
                      % (row_count, table_count, compiled))
            if compiles:
                print("  page script: the committed %s is tsc %s's compiled output of %s (P1061)"
                      % (Path(SCRIPT_SOURCES[1]).name, TSC_VERSION, Path(SCRIPT_SOURCES[0]).name))
            sys.path.insert(0, str(ROOT / "tools"))
            import check_backlog
            with times.step("board"):
                backlog = check_backlog.main()
            if not full:
                print("  {} run: the seconds above are the tests alone; the board check and the size line come on top, "
                      "{:.0f} s for the whole gate".format(story.run_word(), time.monotonic() - began))
            return EXIT_FOR[status_of(problems=not ok or backlog != 0 or bool(left), unchecked=left is None or bool(could_not_run))]
    finally:  # a push that stops early still keeps the steps it ran; a write that fails never changes the exit code (P1568)
        reason = times.append(store.home() / gate_times.FILE, short, times.run or run_word)
        if reason:
            print("  times: not kept (%s)" % reason)
        reason = walked and browser_walk.record_walk(store.home() / board.WALKS, walked, short)
        if reason:
            print("  walks: not kept (%s)" % reason)


if __name__ == "__main__":
    sys.exit(main())
