#!/usr/bin/env python3
"""
Re-introduce each defect and prove the suite goes red.

    tools/mutate.py tests/mutations/<table>.json
    tools/mutate.py --anchors tests/mutations/*.json      # anchors and syntax only, a second
    tools/mutate.py tests/mutations/*.json --for scripts/spark/firmware/firmware_scenario.py --copy    # one file's rows, in a copy
    tools/mutate.py tests/mutations/*.json --for $changed --copy   # a branch's: changed=$(git diff --name-only origin/main...HEAD)
    tools/mutate.py tests/mutations/*.json --retarget scripts/a.py scripts/spark/a.py   # a file moved: its rows follow
    tools/mutate.py --ledger                              # the ledger's lines, counted by status
    tools/mutate.py tests/mutations/*.json --tier critical,new,proving --budget 20 --copy   # a sweep: these tiers, within 20 minutes
    tools/mutate.py tests/mutations/*.json --tier-count   # how many rows each tier holds; runs nothing
    tools/mutate.py --retire                              # the rows refused in two sweeps, for a deleting PR; runs nothing
    tools/mutate.py tests/mutations/*.json --duplicates   # the same-line groups and what the ledger says of each; runs nothing

Mutation testing is this project's acceptance bar and for two sprints it was enforced by memory.
That failed the way memory fails: ~30 mutations were run by hand in one sprint and two ESCAPED —
"the generator stops sizing traces" and "the placeholder list is never passed through" — each
surviving a green suite until somebody happened to try it. A retro action to build this tool did
not stick either, for want of a forcing function. This is the forcing function.

THE TABLE

    [{"file": "scripts/spark/design/copper.py",
      "name": "drop the width margin",
      "find": "TRACE_WIDTH_MARGIN = 1.15",
      "replace": "TRACE_WIDTH_MARGIN = 1.0"}, ...]

`find` must occur EXACTLY ONCE in `file`, or the mutation is refused before anything runs. A
substitution that silently matched nothing was scored "caught" by an earlier hand-rolled
harness, because the suite it ran was the unmutated one.

THE FOUR RULES BUILT IN (the first three learned from the hand-rolled harnesses):

  * stderr is captured. `unittest` writes its verdict there, and a harness that drops it prints
    nothing for every mutation — which reads as success.
  * the file is restored in a `finally`, whatever happens, and the tool confirms the restore by
    running the suite once more at the end and refusing to report "all caught" if it is not green.
  * a mutant that cannot load is refused, naming the file (P186). A replacement that breaks the
    file's syntax or import, or a JSON file's format, turns the suite red for a reason no test
    chose: a wrongly indented `pass` was scored caught that way. `--anchors` checks syntax and
    format without running anything; a run also imports the mutated module.
  * the bytecode cache is never consulted. Python validates a `.pyc` by the source's mtime in
    whole seconds and its size. `a + b` -> `a - b` is a same-size edit, and mutate-then-restore
    within one second is invisible to that check: the "restored" suite ran the MUTATED bytecode
    and reported red, which this tool's own tests caught on their first full run. So every suite
    run is `-B` with a fresh, empty cache prefix — pure source, every time.

A COPY (--copy) holds what a commit could hold: the files git ignores stay out, as .git and the caches do, and an
untracked file git does not ignore goes in (P807). It is deleted after the run, so the run does not run the whole suite
again to prove the files restored: that check cost 207 s on 2026-10-28 (P424), and a copy has nothing to restore. `--retarget OLD NEW` edits the text of the
tables and moves no other row; run `--anchors` after it. It exits 2 when no row names OLD, and runs alone. Both `near_tests` and the import check name a module under
`scripts/` by its dotted name when every folder on the way has an `__init__.py`, so a package module (`platform_base.core.outcomes`)
meets the tests that import it; `scripts/spark/firmware/stand_in/machine.py` stays `machine`. Rows do not run
in parallel: `--jobs 4` saved 24 s on 8 rows (rows file of P440), under the minute that would pay for the flag.

A red pre-check names its tests: the `FAIL:`, `ERROR:` and `FAILED` lines of the verdict (P787), so a red copy is never
guessed at.

THE LEDGER (P787) is `tests/mutations/ledger.jsonl`, in git: one line per row key, written after every run that plants
rows, with or without `--copy` (`--anchors` and `--retarget` write none). It says which rows were caught, when, by which
test, at which content of their file, so a sweep runs rows in tiers (THE TIERS below) instead of all 3000 at once. The run
writes it in the tree it was given, never in the copy: the copy is removed, and the real tree's ledger is merged with
the run's lines, the newer date winning, so a line a person wrote during the run is kept. In the real tree only a run whose
files are restored writes it (a verdict nothing can trust records nothing); a copy writes each row's line at once, below. `--ledger` prints the counts by status. `tools/ledger.py`
holds the words and the store.

THE TIERS (P787) put each row of the given tables under one of the plan's words, each a fact the tool reads from the row
and the ledger (`ledger.tier_of`): *critical*, the row carries `"tier": "critical"`; *retired*, refused in two sweeps at
the row's file's current blob (the ledger's `refused` count), so no sweep plants it again; *new*, no ledger line at the
current blob, or a line there that says `escaped` (a missing test, so it runs again: an escape never retires) or
`refused` once; *proving*, caught once at the current blob; *proven*, caught twice or more there. The blob rule alone
says what is stale: an edit of a file makes every row on it new again (a retired one too: its anchor may be back), and a
row with no line is new, never proven. `--tier critical,new` runs only the rows of the named tiers, in the sweep's order:
critical, new in the tables' given order (name the oldest table first), proving, proven oldest date first; the header
line says which tiers and how many rows, and the rest of the output is as without it. Without `--tier` every row but
the retired ones runs. `--tier-count` prints how many rows each of the five tiers holds and runs nothing. `--retire`
runs alone and lists the retired rows of every table beside the ledger, one line each as `table:index name`, then
`N row(s) to retire: refused in two sweeps; delete each with its reason in a PR, or re-anchor it`; the tool deletes
nothing, and the sweep's refusal is the same check `--anchors` makes (an anchor that is not there once, a mutant that
does not compile, parse or import), recorded by the run, since `--anchors` itself writes no ledger line. A critical row
refused twice stays critical (it runs every sweep) and is listed all the same, so `--retire`'s count can be above
`--tier-count`'s `retired`.

THE SAME-LINE GROUPS (P787 PR 6): the plan counted about 250 rows that are "a second replace of a line another row already
mutates". Two replaces on one line are two mutants, and dropping a mutation is dropping its test (W3), so the tool deletes
none of them: `--duplicates` reports. It takes the tables (`--for` narrows them) and runs alone, as `--tier-count` does,
and prints each group of rows on one `file` and one line with different replaces (`ledger.same_line_groups`: the line is
the find with its lines stripped of indentation and the trailing line break dropped, so two finds that differ only so are
one line) under a header `file  find` (the first row's find, its first 60 characters, a line break shown as `\\n`), one
line per row as `table:index name`, then the group's verdict from the ledger (`ledger.group_verdict`): `merge candidate:
every row caught by <module>` when every row has a line at the file's current blob, caught, with the same `by`, the test
MODULE that caught it: a candidate to read, not a proof, because two functions of one module may tell the mutants apart,
so the deleting PR opens the module and checks that one test fails for every mutant of the line before it drops a row;
`distinct: caught by <a>, <b>` when a `by` or a status differs or a `by` is `suite` (no red line named a
module; a refused row says `refused`, an escaped one `escape`), decided as soon as the known lines say so, whatever
is still to run; `not yet run` when nothing disagrees and a row has no line at the current blob. The count line is `N
same-line group(s) over M row(s): K merge candidate(s), D distinct, U not yet run; a merge candidate is dropped in a PR with
its reason, the others stay`, and when every group is not yet run it ends `; run a sweep to fill the ledger`; exit 0 (a
report is not a verdict). The deleting PR is the main thread's, after the seed nights, and each drop names its reason.

In a copy each row's ledger line is written as soon as the row is done, dated then, so a run that SIGTERM or a crash
stops keeps every line it recorded (PR 1's review, row 50: a 180-minute slice killed at minute 179 lost everything). In the
real tree the lines wait for the after-suite, which says whether anything can be trusted, and carry the run's end.

THE BUDGET (P787) `--budget MINUTES` counts from the run's start, the fixed overhead inside it: the copy and the pre-check
suite. The rows run in the tiers' order also without `--tier` (every tier is selected then), so the
budget goes to the critical and new rows first. Before each row the run asks whether the row's expected seconds would
cross what is left, and stops there: every row from that one on is left for the next sweep. The expected seconds are a
fact, never a guess (`expected_seconds`): the row's ledger line's `s` (its last duration, at whatever blob), else the
median of the caught and escaped rows of this run (a refused row ran nothing and took no time), else the pre-check
suite's measured seconds (a row with no near test costs a whole suite). A file's near set is checked on the clean tree
just before the file's first row (`NearSets`), so the first row of a file that has near tests asks for its near check
too: the largest near check this run measured, else, before the first, the pre-check suite's seconds, which bound a near
check (a near set is a part of the suite); the row's `s` leaves the check out. The run stops at the first row that does
not fit, and the rest are left in order, though a later row might fit: the tiers' order is the contract.
Checked up front, the near sets of 172 files spent the first night's 180 minutes before any row (2026-11-13, PR 7). A
near set runs the modules that caught most of the file's ledger lines first, the rest in name order (PR 8): seed night 3
ran up to 27 green modules before `test_tools`, last by name, caught 23 of the 35 `tool_finder.py` rows (2026-11-14).
A full catch names its module too, and a near set also holds the ledger's catchers of the file's rows that do not
import it (PR 9): seed night 4 sent 26 rows to the whole suite for 9656 s, 17 of them on files no test imports. The
closing line says what ran, as `budget 20 min: ran 42 of 61 selected (critical 12/12, new 30/35, proving 0/9, proven
0/5); 19 left for the next sweep`, and `--json` gains `budget` with the same facts (`minutes, ran, selected, left, by_tier`).
A left row is not a pass: it was not run, and the exit code speaks for the rows that were; a budget run that ran no row
exits 2 (could not run), because a 0 says a pass about nothing. The PO's defaults (2026-11-12):
20 minutes for a wave-end sweep a person waits for, 180 for an unattended night slice.

One run at a time rewrites a tree: `.mutate.lock` at its root (`RunLock`). A lock whose process is gone, in a tree
git shows clean, is stale: the next run takes it over, says so in one line on stderr, and `--json` gains `stale_lock`,
the gone process id (P810). A tree git shows changed keeps the lock: a killed run may have left its mutant there.

WHAT PASSING MEANS

Every mutation turned the suite red, and the suite is green again with the files restored. A
mutation that leaves the suite green is a MISSING TEST, named, and the exit code says so. That is
the whole product: not "the tests pass" but "the tests would notice".
"""

import argparse
import contextlib
import json
import re
import signal
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter, namedtuple
from datetime import datetime
from pathlib import Path

#: A developer's tool, not the product: it lives in tools/ and reaches the product's modules by path.
SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import scratch  # noqa: E402  (P435) stdlib only: removes the old folders a killed run left
import ledger  # noqa: E402  (P787) stdlib only: the ledger's lines and their store
from suite_lines import RED_LINE  # noqa: E402  (P797) stdlib only: shared with check_commit
sys.path.append(str(SCRIPTS.parent / "tests"))  # after the rest, as check_commit does: only suite_runs is wanted
from suite_runs import GATE_TREE  # noqa: E402  (P797) the gate's archive marker, never passed to a mutation run

from platform_base.core.outcomes import EXIT_OK, EXIT_COULD_NOT_RUN, EXIT_PROBLEMS as EXIT_ESCAPED, COULD_NOT_RUN, OK  # noqa: E402

CAUGHT, ESCAPED, REFUSED = "caught", "escaped", "refused"
#: The names of the three kinds of folder a run makes in the temp folder; the sweep at the next start removes old ones (P435).
RUN_PREFIX, IMPORT_PREFIX, COPY_PREFIX = "mutate-run-", "mutate-import-", "mutate-copy-"
#: Which run caught a mutation (P98): the tests near the mutated file, or the whole suite.
NEAR, FULL = "near", "full"


@contextlib.contextmanager
def _from_source(prefix):
    """
    The environment for one run from source alone, in a folder of its own: an empty bytecode cache and the run's temp
    files (TMPDIR), and the folder goes with the run (P172). Without the empty cache, a same-size mutation restored
    within a second is judged by stale `.pyc`.
    """
    import os
    import shutil
    run = None
    try:
        with sigterm_held():  # made and bound together: a SIGTERM between the two would leave the folder (P805)
            run = Path(tempfile.mkdtemp(prefix=prefix))
        (run / "tmp").mkdir()  # it must exist: a TMPDIR that does not is skipped, and the temp files go elsewhere
        # A mutation run never runs the quick run (P425): a defect only a slow test catches would escape it. Nor is its
        # tree the gate's archive (P797): a copy holds untracked files, which no address check may walk.
        environment = dict({name: value for name, value in os.environ.items() if name not in ("SPARK_SUITE", GATE_TREE)},
                           PYTHONDONTWRITEBYTECODE="1", PYTHONPYCACHEPREFIX=str(run / "pycache"), TMPDIR=str(run / "tmp"),
                           SPARK_MUTATION="1")  # the hash test of the platform copies skips: every mutation of a copy would fail it
        yield environment
    finally:
        if run is not None:
            with sigterm_held():  # a SIGTERM waits for the whole removal, as for the copy's
                shutil.rmtree(run, ignore_errors=True)


class SuiteResult(namedtuple("SuiteResult", "green red_lines")):
    """
    Result: one suite run, true when green. `red_lines` are the lines of unittest's verdict that say what went red: each
    `FAIL:` and `ERROR:` line, each traceback's last `...Error:` line, the `Ran N tests` line and the `FAILED (...)` line
    (`RED_LINE`), so a red run names its tests (P787: a red pre-check that said only "not green" was read as a bug of
    `--copy`, which it was not shown to be). Empty when green.
    """
    __slots__ = ()

    def __bool__(self):
        return self.green


#: The test module in a `FAIL:` or `ERROR:` line: `FAIL: test_add (test_m.T)` names `test_m` (3.11+: `(test_m.T.test_add)`).
RED_TEST = re.compile(r"^(?:FAIL|ERROR): (\S+) \((\w+)")


def catch_counts(entries):
    """The ledger lines `entries` as each file's `Counter` of the `by` that caught its rows (`NearSets` puts those first)."""
    counts = {}
    for entry in entries:
        if entry["by"]:  # a refused row's line names no catcher
            counts.setdefault(entry["file"], Counter())[entry["by"]] += 1
    return counts


def caught_by(result):
    """
    The ledger's `by` for a run that went red, near or full: the module of the first test the verdict names (the first
    red one in the run's order), or `suite` when no line names one (a crash before any test). A plain `False` (a test's
    stand-in for the run) names none either.
    """
    for red in getattr(result, "red_lines", ()):
        found = RED_TEST.match(red)
        if found:  # a test module that did not import is `test_c (unittest.loader._FailedTest)`: its name is the module
            return found.group(1) if found.group(2) == "unittest" else found.group(2)
    return ledger.SUITE


def suite_is_green(root, tests, only=(), failfast=False):
    """
    Run the suite once — or `only` those test modules — from source alone; the verdict is on stderr,
    which is why it is captured. `failfast` stops at the first failure: one is all a catch needs. The answer is a
    `SuiteResult`: true when green, and when red it carries the lines that say which tests.

    `-B` writes no bytecode and `_from_source`'s fresh `PYTHONPYCACHEPREFIX` means none pre-existing is read (P172:
    one run of the suite left 87 caches behind, and a sweep left its tests' folders).
    """
    stop = ["-f"] if failfast else []
    command, where = (([sys.executable, "-B", "-m", "unittest"] + stop + list(only), Path(root) / tests) if only else
                      ([sys.executable, "-B", "-m", "unittest", "discover", "-s", tests] + stop, Path(root)))
    with _from_source(RUN_PREFIX) as environment:
        result = subprocess.run(command, cwd=str(where), capture_output=True, text=True, env=environment)
    verdict = (result.stderr or "") + (result.stdout or "")
    green = result.returncode == 0 and "\nOK" in verdict
    return SuiteResult(green, () if green else tuple(RED_LINE.findall(verdict)) or (verdict.strip().splitlines() or ["no output"])[-1:])


# --- MVP ---
def import_spec(root, file):
    """
    Where to import the module at `file` from and by what name, as (folder for sys.path, dotted name) (P440). A path under
    `scripts/` is imported by its path below it (`scripts/platform_base/core/outcomes.py` is `platform_base.core.outcomes`, an `__init__.py`
    is its package) only when every folder between `scripts/` and the file has an `__init__.py`. Any other path, such as
    `scripts/spark/firmware/stand_in/machine.py`, is imported by its stem from its own folder.
    """
    parts = Path(file).parts
    if parts[:1] == ("scripts",) and all((Path(root).joinpath(*parts[:i + 1]) / "__init__.py").is_file() for i in range(1, len(parts) - 1)):
        dotted = list(Path(file).with_suffix("").parts[1:])
        if dotted and dotted[-1] == "__init__":
            dotted.pop()
        if dotted:
            return Path(root) / "scripts", ".".join(dotted)
    return (Path(root) / file).parent, Path(file).stem


def near_tests(root, tests, mutated_file):
    """
    The test modules near a mutated file (P98): for a `.py` file the ones that import its module, for any
    other file the ones that name it. Each mutation meets these first — a defect a nearby test catches
    costs a second, not the whole suite — and only what they miss goes to the whole suite, so an escape is
    never reported on their word. Empty: the whole suite decides alone.

    A module in a package is imported by its dotted name (P440): `import platform_base.core.outcomes`, `from platform_base.core.outcomes
    import X` and `from platform_base.core import outcomes` all name it.
    """
    target = Path(mutated_file)
    if target.suffix != ".py":
        said = re.compile(re.escape(target.name))
    else:
        dotted = import_spec(root, mutated_file)[1]
        package, _, module = dotted.rpartition(".")
        said = re.compile(r"^\s*(?:import|from)\s+%s\b" % re.escape(dotted)
                          + (r"|^\s*from\s+%s\s+import\s+[^\n]*\b%s\b" % (re.escape(package), re.escape(module)) if package else ""), re.M)
    return sorted(path.stem for path in sorted((Path(root) / tests).glob("test_*.py"))
                  if said.search(path.read_text(errors="replace")))


class NearSets:
    """
    No role of the names table fits: a memo, for one run, of the near-set checks it runs itself. Each mutated file's near
    tests, kept only where they pass on the clean tree on their own: a set that fails alone (a test leaning on another
    module's import) would make every mutation near it look caught. A file's set is checked the first time a row of the
    file runs, on the clean tree, and kept for its next rows (P787 PR 7): checked up front for every file, the 172 near
    sets of a night's tables spent the whole 180-minute budget before the first row. `seconds` are the checks' measured
    durations, which `check_seconds` reads.

    A set runs the modules that caught most of the file's rows first (`catch_counts`, from the ledger), the rest in name
    order (P787 PR 8): the run stops at the first red module, and seed night 3 ran up to 27 green modules before
    `test_tools`, last by name, caught 23 of the 35 `tool_finder.py` rows. The order is fixed before the clean check,
    which runs the same tuple as the rows. A set also holds the ledger's catchers of the file's rows that do not import
    it, each a test module of this tree (PR 9): seed night 4 sent 17 rows of files no test imports to the whole suite,
    9656 s with the 9 the near tests missed. A catcher red alone on the clean tree leaves the importers alone.
    """

    def __init__(self, root, tests, catch_counts=None):
        self.root, self.tests, self.found, self.checked, self.seconds = root, tests, {}, {}, []
        self.imported = {}  # each file's modules that import or name it, in the set's order: the set a red catcher leaves
        self.catch_counts = catch_counts or {}

    def pending(self, file):
        """The near tests of `file` still to be run on the clean tree: none once its set is checked, or when it has none."""
        if file in self.checked:
            return ()
        if file not in self.found:
            counts = self.catch_counts.get(file, Counter())  # a file with no ledger line keeps name order
            imported = near_tests(self.root, self.tests, file)
            tests = Path(self.root) / self.tests
            caught = [module for module in counts if module not in imported and (tests / ("%s.py" % module)).is_file()]
            self.found[file], self.imported[file] = (tuple(sorted(sorted(modules), key=lambda module: -counts[module]))
                                                     for modules in (imported + caught, imported))
        return self.found[file]

    def check_seconds(self, file, suite_seconds):
        """
        The seconds `file`'s near check is expected to take, a fact: none once its set is checked or when it has no near
        test; else the largest near check this run measured, a ceiling from the run's own facts; else, before the first,
        `suite_seconds`, the pre-check suite's measured seconds, which bound a near set (a part of the suite).
        """
        if not self.pending(file):
            return 0
        return max(self.seconds) if self.seconds else suite_seconds

    def of(self, file):
        """`file`'s near set, checked on the clean tree the first time it is asked, so ask while the tree is clean."""
        if file not in self.checked:
            near, began = self.pending(file), time.monotonic()
            green = bool(near) and suite_is_green(self.root, self.tests, only=near)
            if not green and self.imported[file] and near != self.imported[file]:  # a catcher red alone: the importers alone
                near = self.imported[file]
                green = suite_is_green(self.root, self.tests, only=near)
            if near:  # one entry for one file's checks, both when it took two
                self.seconds.append(time.monotonic() - began)
            self.checked[file] = near if green else ()
        return self.checked[file]


def apply(root, mutation):
    """
    Substitute, or refuse. Returns the original text so the caller can restore it.

    Refusal is a result, not an error: a `find` that matches zero or two places means the table
    is wrong, and running the suite against an unmutated file would score a phantom "caught".
    """
    path = root / mutation["file"]
    if not path.is_file():
        # `anchors` refused this; `apply` read it and the tool died with a traceback (audit C8).
        return None, "%s does not exist" % mutation["file"]
    original = path.read_text()
    count = original.count(mutation["find"])
    if count != 1:
        return None, "`find` occurs %d time(s) in %s; it must occur exactly once" % (
            count, mutation["file"])
    path.write_text(original.replace(mutation["find"], mutation["replace"]))
    return original, None


def _loads(file, text):
    """Why `text`, as `file`, cannot load, or None: a .py that does not compile, a .json that does not parse."""
    if file.endswith(".json"):
        try:
            json.loads(text)
        except ValueError as broken:
            return "the mutant of %s is not JSON: %s" % (file, broken)
    elif file.endswith(".py"):
        try:
            compile(text, file, "exec")
        except SyntaxError as broken:
            return "the mutant of %s does not compile: line %s, %s" % (file, broken.lineno, broken.msg)
    return None


def unloadable(root, mutations):
    """Every mutation whose mutant does not compile or parse, as (name, file, why), checked in memory: nothing runs."""
    said = []
    for mutation in mutations:
        path = root / mutation["file"]
        try:
            text = path.read_text() if path.is_file() else ""
        except UnicodeDecodeError:
            text = ""
        if text.count(mutation["find"]) == 1:
            why = _loads(mutation["file"], text.replace(mutation["find"], mutation["replace"]))
            if why:
                said.append((mutation.get("name", mutation["find"]), mutation["file"], why))
    return said


def _import_error(root, file):
    """
    The last line of what importing `file` says, from source alone, or None when it imports. A module of a package is
    imported by its dotted name with `scripts/` on the path, so it finds its package (P440); see `import_spec`.
    """
    folder, dotted = import_spec(root, file)
    with _from_source(IMPORT_PREFIX) as environment:
        done = subprocess.run([sys.executable, "-B", "-c", "import sys; sys.path.insert(0, sys.argv[1]); __import__(sys.argv[2])",
                               str(folder), dotted], cwd=str(root), capture_output=True, text=True, env=environment)
    return None if done.returncode == 0 else (done.stderr.strip().splitlines() or ["exit %d" % done.returncode])[-1]


def anchors(root, mutations):
    """
    Every mutation whose `find` does not occur exactly once — checked without running anything.

    A table is written against the code of its day and a later change moves the code under it:
    the mutation for the R6 escape was REFUSED for four days after P11 moved its anchor and
    nothing noticed until an audit ran the table (B8); the R9 table was refused three commits
    after it was written, when P20 re-indented the loop it anchored to. A refused mutation
    guards nothing. Anchors take a second to check; the suite takes minutes per table, so this is
    what runs at every commit and the full run is what runs per item and when an epic is done.
    """
    wrong = []
    for mutation in mutations:
        path = root / mutation["file"]
        try:
            count = path.read_text().count(mutation["find"]) if path.is_file() else 0
        except UnicodeDecodeError:  # a file that is not text holds no anchor
            count = 0
        if count != 1:
            wrong.append((mutation.get("name", mutation["find"]), mutation["file"], count))
    return wrong


#: Two runs at once rewrite and restore the same files under each other, and both then report
#: verdicts neither earned — which happened, on 2026-09-29, when an R9 run and a P11 run
#: overlapped in the background. The lock is the tool refusing to produce a verdict it cannot
#: trust; it is removed in a `finally`, and a stale one left by a killed run says how to clear it.
LOCK_NAME = ".mutate.lock"


def related(mutations, paths):
    """
    The mutations of the files under `paths` (P208): a file's own rows, or a folder's and everything under it. An
    argument may hold several names, one per line: zsh passes `$(git diff --name-only …)` in a variable as one.
    """
    wanted = [str(Path(part)) for path in paths for part in path.split()]
    return [mutation for mutation in mutations
            if any(mutation["file"] == path or mutation["file"].startswith(path + "/") for path in wanted)]


# --- MVP ---
def retarget(text, old, new):
    """
    A table's text with the `file` of every row that names `old` changed to `new`, and how many rows that was (P440).

    It edits the text, never `json.dumps` of the rows: no table prints back as it is written, because they are hand-aligned,
    and 48 rows write `"file":"` with no space. It proves the edit by parsing both texts: the rows after must be the rows
    before with `old` replaced and nothing else. It raises ValueError when either text is not JSON or the proof fails.
    """
    changed, count = re.subn(r'("file"\s*:\s*)"%s"' % re.escape(old), lambda match: match.group(1) + json.dumps(new), text)
    before = json.loads(text)
    if json.loads(changed) != [dict(row, file=new) if isinstance(row, dict) and row.get("file") == old else row for row in before]:
        raise ValueError("the text edit of %s changed more or less than the rows that name it" % old)
    return changed, count


def retarget_tables(tables, old, new):
    """Move every row of `old` to `new` in the table files `tables`, all or none; the exit code, with the line it printed."""
    moved = {}
    for table in tables:
        try:
            changed, count = retarget(Path(table).read_text(), old, new)
        except (OSError, ValueError) as broken:
            print("could not retarget %s: %s" % (table, broken), file=sys.stderr)
            return EXIT_COULD_NOT_RUN
        if count:
            moved[table] = (changed, count)
    if not moved:
        print("no row of %s has %s as its file; nothing moved" % (", ".join(map(str, tables)), old), file=sys.stderr)
        return EXIT_COULD_NOT_RUN
    for table, (changed, _) in moved.items():
        Path(table).write_text(changed)
    print("  moved %d row(s) from %s to %s in %d of %d table(s); run --anchors to prove them" % (
        sum(count for _, count in moved.values()), old, new, len(moved), len(tables)))
    return EXIT_OK


# --- MVP --- (P807)
def git_environment(root):
    """The environment of a git call that only a repository AT `root` answers: no GIT_* variable of a hook (P105)."""
    import os
    return dict({name: value for name, value in os.environ.items() if not name.startswith("GIT_")},
                GIT_CEILING_DIRECTORIES=str(Path(root).resolve().parent))


def ignored_by_git(root):
    """
    The paths under `root`, relative and with "/", that git ignores, a wholly ignored folder as one path (P807). Only a
    repository AT `root` decides: the search stops at its parent, and no GIT_* variable of a hook leads it elsewhere (P105).
    No git, no repository or a failed listing: an empty set, and the copy holds every file, as before P807.
    """
    try:
        listed = subprocess.run(["git", "ls-files", "-z", "--others", "--ignored", "--exclude-standard", "--directory"],
                                cwd=root, env=git_environment(root), capture_output=True, text=True)
    except OSError:
        return set()
    if listed.returncode != 0:
        return set()
    return {entry.rstrip("/") for entry in listed.stdout.split("\0") if entry}


# --- MVP ---
def copy_of(root):
    """
    The tree at `root` in a temporary folder, holding what a commit could hold: no .git, worktrees, caches or file git
    ignores (P208, P807); an untracked file that git does not ignore is copied. A run that mutates the copy never
    rewrites a file that a person or another agent has open: two council agents once mutated inside one worktree. The
    JavaScript dependencies are borrowed, not copied, as the push gate does.
    """
    import shutil
    ignored = ignored_by_git(root)
    skipped = shutil.ignore_patterns(".git", ".worktrees", "node_modules", "__pycache__", LOCK_NAME)

    def left_out(folder, names):
        here = Path(folder).relative_to(root)
        return skipped(folder, names) | {name for name in names if (here / name).as_posix() in ignored}

    made = Path(tempfile.mkdtemp(prefix=COPY_PREFIX))
    copy = made / root.name
    try:
        shutil.copytree(root, copy, symlinks=True, ignore=left_out)
        for folder in (Path("."), Path("tools") / "circuit-to-wokwi"):
            if (root / folder / "node_modules").is_dir() and (copy / folder).is_dir():
                (copy / folder / "node_modules").symlink_to(root / folder / "node_modules")
    except BaseException:  # a file it cannot read, a read-only root, or a stop: no half-made folder stays
        scratch.remove_tree(made)
        raise
    return copy


# --- MVP ---
def remove_old_scratch():
    """
    Remove the folders of the three prefixes that a stopped run left in the temp folder, older than a day (P435). Every
    mutation run does it at its start, with or without --copy (--anchors and --retarget do not).
    """
    for prefix in (RUN_PREFIX, IMPORT_PREFIX, COPY_PREFIX):
        scratch.remove_old_folders(tempfile.gettempdir(), prefix, time.time())


# --- MVP ---
@contextlib.contextmanager
def sigterm_as_exit():
    """
    Inside, SIGTERM raises SystemExit, so a `finally` runs (P435). Installed only in the main thread and only over the
    default handler, and restored on the way out. SIGKILL cannot be caught: the sweep at the next start covers it.
    """
    def stop(number, frame):
        raise SystemExit(128 + number)

    # Only the default handler is replaced: a handler somebody else set (a runner, a test harness) is theirs and stays.
    installed = threading.current_thread() is threading.main_thread() and signal.getsignal(signal.SIGTERM) == signal.SIG_DFL
    if installed:
        signal.signal(signal.SIGTERM, stop)
    try:
        yield
    finally:
        if installed:
            signal.signal(signal.SIGTERM, signal.SIG_DFL)


# --- MVP ---
@contextlib.contextmanager
def sigterm_held():
    """
    Inside, a SIGTERM waits (main thread only), and arrives after, to the handler of sigterm_as_exit, which exits 143.
    Held: a scratch folder's removal, which the handler's SystemExit would stop half way; a folder made and its name
    stored, so the `finally` finds it (the copy, each run's and import check's folder); the lock's removal (P805). A child
    started inside (copy_of's `git ls-files`, during a copy of well under a second) inherits the blocked SIGTERM for its few ms.
    """
    if threading.current_thread() is not threading.main_thread():
        yield
        return
    held = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGTERM})
    try:
        yield
    finally:
        signal.pthread_sigmask(signal.SIG_SETMASK, held)


class Budget:
    """
    Value: the minutes a run may take, counted from `started` (a monotonic second taken at the run's start, so the copy
    and the pre-check suite count inside, and each file's near check in its first row's ask), as `--budget` gives them
    (P787). `left(now)` is what remains; `allows(now, seconds)` says whether a row expected to take `seconds` ends
    within it. Not a clock: the run reads `time.monotonic` as the rest of this tool does, and a test fakes the durations
    through the ledger's `s` and through `started`.
    """

    def __init__(self, minutes, started):
        self.minutes, self.started = minutes, started

    def left(self, now):
        """The seconds left at `now`, negative once the budget is crossed."""
        return self.minutes * 60 - (now - self.started)

    def allows(self, now, seconds):
        """A row that takes `seconds` fits when it ends within the budget; one that would cross it does not."""
        return seconds <= self.left(now)


def expected_seconds(row, known, lines, suite_seconds):
    """
    The seconds `row` is expected to take, a fact and never a guess (P787): its ledger line's `s` (`known`, by key: the
    row's last duration, at whatever blob), else the median `s` of this run's `lines` that ran, the caught and escaped
    ones (a refused row ran nothing and took no time, so it would call the next row free), else `suite_seconds`, the
    pre-check suite's measured time, which a row with no near test costs.
    """
    key = ledger.row_key(row)
    if key in known:
        return known[key]
    durations = [entry["s"] for entry in lines if entry["status"] != REFUSED]
    if durations:
        return statistics.median(durations)
    return suite_seconds


class AnotherRunIsActive(Exception):
    """A lock is held: some other mutate run is rewriting these files right now."""


def git_changes(root):
    """
    The paths git shows changed or new (not ignored) in the repository AT `root` (P810), or None when git gives no answer
    (no git, no repository there, a failed call): a stale lock is taken over only in a tree git shows clean.
    """
    try:
        listed = subprocess.run(["git", "status", "--porcelain", "--untracked-files=normal"], cwd=root,
                                env=git_environment(root), capture_output=True, text=True)
    except OSError:
        return None
    if listed.returncode != 0:
        return None
    paths = [line[3:] for line in listed.stdout.splitlines() if line.strip()]
    return [path for path in paths if path != LOCK_NAME and not path.startswith(LOCK_NAME + ".")]  # the lock is no change


def lock_holder(path):
    """The process id a lock holds, or None when it holds no integer or cannot be read."""
    try:
        return int(Path(path).read_text().strip())
    except (OSError, ValueError):
        return None


def holder_gone(pid):
    """True only for a process id above 0 whose process no longer runs; a live, foreign or impossible one is not gone."""
    import os
    if pid is None or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    except (PermissionError, OverflowError):
        return False
    return False


class RunLock:
    """
    The lock of a run that rewrites files in a tree, `LOCK_NAME` at its root: taken by creating it, never by writing over
    it (O_EXCL), and released only by the run that holds it (P810). A lock whose process is gone, in a tree git shows
    clean, is stale: `take` renames it to a name of its own, checks that it still holds the gone process, and takes the
    lock (`took_over` keeps that process id). A lock killed with its run (SIGKILL, P805's refuter) blocked every later
    run in the tree until a person removed it. A killed run may also leave its mutant in a file, so a tree git shows
    changed, or no git answer, keeps the lock.
    """

    def __init__(self, root):
        self.path, self.held, self.took_over = Path(root) / LOCK_NAME, False, None

    def take(self):
        if self._create():
            return
        pid = lock_holder(self.path)
        if not holder_gone(pid):
            raise AnotherRunIsActive("%s exists: another run is rewriting these files (pid %s), or a killed one left its "
                                     "lock. Wait for it, or remove the lock once you are sure and check `git status` "
                                     "for a mutated file" % (self.path, pid))
        changed = git_changes(self.path.parent)
        if changed != []:
            raise AnotherRunIsActive("%s was left by pid %d, which is gone, but %s: a killed run may have left its mutant "
                                     "there. Check `git diff`, restore a file that holds a mutant, then remove the lock"
                                     % (self.path, pid, "git gives no answer here" if changed is None
                                        else "git shows changes in " + ", ".join(changed[:3])))
        self._take_over(pid)

    def _take_over(self, pid):
        """Take the stale lock of the gone `pid`, unless another run took it first; a live run's lock is put back."""
        import os
        moved = self.path.with_name("%s.%d" % (LOCK_NAME, os.getpid()))
        try:
            os.rename(self.path, moved)
        except FileNotFoundError:
            raise AnotherRunIsActive("%s: another run took the stale lock first" % self.path) from None
        if lock_holder(moved) != pid:  # a live run's lock, taken between the read and the rename
            with contextlib.suppress(FileExistsError):
                os.link(moved, self.path)
            moved.unlink()
            raise AnotherRunIsActive("%s: another run took the stale lock first" % self.path)
        moved.unlink()
        if not self._create():
            raise AnotherRunIsActive("%s: another run took the stale lock first" % self.path)
        self.took_over = pid

    def _create(self):
        """Create the lock with this process's id; False when it exists."""
        import os
        try:
            os.close(os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
        except FileExistsError:
            return False
        self.held = True  # before the pid is written: a SIGTERM in between still removes it (P805)
        self.path.write_text(str(os.getpid()))  # an empty lock meanwhile reads as no process id: kept, never stale
        return True

    def release(self):
        """Remove the lock, only when this run holds it and it still holds this run's id (or none yet)."""
        import os
        if self.held and lock_holder(self.path) in (os.getpid(), None):
            self.path.unlink(missing_ok=True)
            self.held = False


class RedBeforeMutation(Exception):
    """The suite is not green before any mutation: a red suite catches nothing. The message names the red tests."""


def run(root, tests, mutations, copied=False, ledger_store=None, budget=None, lock=None):
    """
    Every mutation, each restored before the next, and the suite confirmed green at the end.

    `copied` says `root` is a copy that is deleted after the run, so there is nothing to restore and the end check is
    skipped (P424: it cost a whole suite, 207 s on 2026-10-28). `ledger_store`, a `ledger.LedgerStore`, gets one line per
    row when the run's files are restored (P787); None records nothing. `budget`, a `Budget`, stops the run before the
    row that would cross it; None runs every row. `lock`, a `RunLock` of `root` (one is made when None), says after the
    run whether it took over a stale lock (P810).
    """
    lock = lock or RunLock(root)
    try:
        with sigterm_held():  # inside the try, and whole: a SIGTERM waits until the lock is made, or taken over (P805, P810)
            lock.take()  # a refusal removes nothing: `release` removes only a lock this run holds
        # The pre-check ran BEFORE the lock was taken, so two runs started within its six
        # seconds both passed the lock test and both took the lock (audit C8). Under it now.
        checked = time.monotonic()
        before = suite_is_green(root, tests)
        if not before:
            raise RedBeforeMutation("the suite is not green BEFORE any mutation; a red suite catches nothing"
                                    + "".join("\n  " + line for line in getattr(before, "red_lines", ())))
        suite_seconds = time.monotonic() - checked  # what a row with no near test costs: the budget's last fact
        return _run(root, tests, mutations, copied, ledger_store, budget, suite_seconds)
    finally:
        with sigterm_held():  # a SIGTERM here would leave a lock that refuses every later run
            lock.release()


def _run(root, tests, mutations, copied, ledger_store=None, budget=None, suite_seconds=None):
    if budget is not None and suite_seconds is None:
        raise ValueError("a budget needs the pre-check suite's measured seconds, its last fact for a row and a near check")
    entries = ledger_store.read() if ledger_store is not None else []  # read once: `record` below writes the store
    results, imports_before, lines, near = [], {}, [], NearSets(root, tests, catch_counts(entries))
    known = {entry["key"]: entry["s"] for entry in entries} if budget is not None else {}
    for mutation in mutations:
        file = mutation["file"]
        near_check = near.check_seconds(file, suite_seconds)  # a file's first row asks for its near check too
        if budget is not None and not budget.allows(time.monotonic(), expected_seconds(mutation, known, lines, suite_seconds) + near_check):
            break  # the run stops at the first row that does not fit: the rest are left in order (the tiers' order is the contract)
        near_set = near.of(file)  # the tree is clean here: the row before restored its file in its `finally`
        started = time.monotonic()  # the row's `s` leaves its file's near check out: the next sweep asks for that apart
        path = root / file
        blob = ledger.blob_of(path.read_bytes()) if path.is_file() else None  # the file as the run read it, before the row

        def noted(status, which_run=None, who=None, detail=""):
            """The row's result for the report, and its ledger line: `which_run` is near or full, `who` the ledger's `by`."""
            results.append({"name": mutation.get("name", mutation["find"]), "status": status, "by": which_run, "detail": detail})
            lines.append(ledger.line(mutation, blob, _stamp(), status, who, round(time.monotonic() - started)))
            if ledger_store is not None and copied:  # a copy has no after-suite to distrust the row later: written now (row 50)
                ledger_store.record(lines[-1:])

        if file.endswith(".py") and file not in imports_before:  # a file that never imported alone cannot be judged so
            imports_before[file] = path.is_file() and _import_error(root, file) is None
        original, refusal = apply(root, mutation)
        if refusal:
            noted(REFUSED, detail=refusal)
            continue
        try:
            refusal = _loads(file, path.read_text())
            if not refusal and imports_before.get(file):
                failed = _import_error(root, file)
                refusal = failed and "the mutant of %s does not import: %s" % (file, failed)
            if refusal:
                noted(REFUSED, detail=refusal)
                continue
            near_run = suite_is_green(root, tests, only=near_set, failfast=True) if near_set else None
            caught_near = bool(near_set) and not near_run
            green = False if caught_near else suite_is_green(root, tests, failfast=True)
        finally:
            path.write_text(original)
        if green:
            noted(ESCAPED, who=ledger.ESCAPE, detail="the suite stayed green — no test notices this defect")
        else:
            noted(CAUGHT, NEAR if caught_near else FULL, caught_by(near_run if caught_near else green))  # `green` is the red full run here

    restored = copied or bool(suite_is_green(root, tests))
    if ledger_store is not None and restored and not copied:  # a verdict nothing can trust records nothing
        ended = _stamp()  # the run's end, when the facts are known (the review of PR 1), on every line at once
        ledger_store.record([dict(entry, date=ended) for entry in lines])
    return results, restored


def _stamp():
    """Now, with the machine's zone, in whole seconds: the ledger's `date`."""
    return datetime.now().astimezone().isoformat(timespec="seconds")


def verdict(results, restored):
    if not restored:
        return EXIT_COULD_NOT_RUN
    if any(r["status"] in (ESCAPED, REFUSED) for r in results):
        return EXIT_ESCAPED
    return EXIT_OK


def render(results, restored, code):
    lines = [""]
    for r in results:
        mark = {CAUGHT: "caught %s" % r.get("by", FULL), ESCAPED: "ESCAPED", REFUSED: "refused"}[r["status"]]
        lines.append("  [%s] %s%s" % (mark, r["name"], ("  — " + r["detail"]) if r["detail"] else ""))
    lines.append("")
    if not restored:
        lines.append("  THE SUITE IS NOT GREEN WITH THE FILES RESTORED. Nothing above can be "
                     "trusted; something is left mutated or was already broken.")
    elif code == EXIT_OK:
        lines.append("  every mutation was caught, and the suite is green with the files restored")
    else:
        escaped = sum(1 for r in results if r["status"] == ESCAPED)
        refused = sum(1 for r in results if r["status"] == REFUSED)
        lines.append("  %d escaped, %d refused: each ESCAPED line is a missing test"
                     % (escaped, refused))
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("table", nargs="*", help="JSON lists of {file, find, replace, name?}")
    parser.add_argument("--anchors", action="store_true",
                        help="only check that every `find` occurs exactly once and that each mutant compiles (.py) "
                             "or parses (.json); run nothing. A run also imports each mutated module")
    parser.add_argument("--root", default=".", help="the project root the files are under")
    parser.add_argument("--tests", default="tests", help="the test directory, relative to root")
    parser.add_argument("--for", dest="paths", nargs="+", metavar="PATH",
                        help="only the rows for these files, or for everything under these folders")
    parser.add_argument("--copy", action="store_true",
                        help="mutate a temporary copy of the tree, never the files you or an agent have open; "
                             "the copy and every scratch folder are removed also when SIGTERM stops the run")
    parser.add_argument("--retarget", nargs=2, metavar=("OLD", "NEW"),
                        help="instead of a run: in these tables, move every row whose `file` is OLD to NEW (the text is "
                             "edited, so the tables keep their alignment); then prove them with --anchors")
    parser.add_argument("--ledger", action="store_true",
                        help="instead of a run: count the lines of the ledger (tests/mutations/ledger.jsonl under --root) "
                             "by status; every run that plants rows writes the ledger, --anchors and --retarget do not")
    parser.add_argument("--tier", metavar="TIERS",
                        help="only the rows of these tiers, a comma list of %s, in that order (the ledger decides each "
                             "row's tier: critical is the row's own `\"tier\"` key; new has no line at its file's current "
                             "blob, or an escaped or once-refused one; proving was caught once there, proven twice or more; "
                             "a row refused twice there is retired and runs in no tier: --retire lists them)" % ",".join(ledger.TIERS))
    parser.add_argument("--tier-count", action="store_true",
                        help="instead of a run: how many rows of the given tables each tier holds, the retired ones too; runs nothing")
    parser.add_argument("--retire", action="store_true",
                        help="instead of a run: list the rows of every table beside the ledger (tests/mutations/*.json under --root) "
                             "that the ledger shows refused in two sweeps or more at their file's current content, one line each as "
                             "table:index name, for a deleting PR; a critical row refused twice is listed too, though it stays "
                             "critical and runs every sweep; deletes nothing, runs nothing, exits 0")
    parser.add_argument("--duplicates", action="store_true",
                        help="instead of a run: list the same-line groups of the given tables (two rows or more on one file and one "
                             "line, their finds the same once stripped of indentation and a trailing line break, with different replaces, "
                             "each listed as table:index name) and what the ledger says of each: `merge candidate` when every row was "
                             "caught at the file's current content by the same test module (`by`; a candidate to read, not a proof: the "
                             "deleting PR checks that one test fails for every mutant before it drops a row), `distinct` when a module or "
                             "a status differs or a catch named no module, `not yet run` when nothing disagrees and a row has no line "
                             "there; deletes nothing, runs nothing, exits 0. A merge candidate is dropped in a PR with its reason; --for narrows the tables")
    parser.add_argument("--budget", type=int, metavar="MINUTES",
                        help="stop before the row that would cross this many minutes, counted from the run's start (the copy "
                             "and the pre-check suite inside); a row's expected seconds are its ledger line's `s`, else the "
                             "median of this run's caught and escaped rows, else the pre-check suite's, and a file's first row adds "
                             "its near check, run just before it (the largest near check this run measured, else the pre-check suite's "
                             "seconds); the run stops at the first row that does not fit, and the rest are left in order; the rows run in the tiers' order "
                             "also without --tier; the closing line says how many rows ran and how many are left, per tier. A left "
                             "row is not a pass, and a run that ran no row exits 2. The PO's defaults: 20 for a sweep, 180 for a night")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    ledger_store = ledger.LedgerStore(root / args.tests / "mutations" / ledger.LEDGER_NAME)
    if (args.ledger or args.retire) and (args.table or args.anchors or args.paths or args.copy or args.retarget or args.tier is not None
                                         or args.tier_count or args.budget is not None or args.duplicates or (args.ledger and args.retire)):
        parser.error("%s runs alone: it takes no table and no flag but --root, --tests and --json" % ("--ledger" if args.ledger else "--retire"))
    if args.ledger:
        return print_ledger(ledger_store, root, args.json)
    if args.retire:
        return print_retired(ledger_store, root, args.json)
    if not args.table:
        parser.error("the following arguments are required: table")
    if args.retarget:
        if args.anchors or args.paths or args.copy or args.tier is not None or args.tier_count or args.budget is not None or args.duplicates:
            parser.error("--retarget runs alone: it takes no --anchors, --for, --copy, --tier, --tier-count, --duplicates or --budget")
        return retarget_tables(args.table, *args.retarget)
    if args.tier_count and (args.anchors or args.copy or args.tier is not None or args.budget is not None or args.duplicates):
        parser.error("--tier-count runs alone: it takes the tables and --for, no --anchors, --copy, --tier, --duplicates or --budget")
    if args.duplicates and (args.anchors or args.copy or args.tier is not None or args.budget is not None):
        parser.error("--duplicates runs alone: it takes the tables and --for, no --anchors, --copy, --tier or --budget")
    if args.budget is not None and args.budget <= 0:
        parser.error("--budget takes a whole number of minutes above 0, not %d" % args.budget)
    if args.budget is not None and args.anchors:
        parser.error("--anchors runs no row: it takes no --budget")
    wanted = list(dict.fromkeys(args.tier.split(","))) if args.tier is not None else []  # `--tier ""` is an error; `new,new` is new
    if args.tier is not None and any(tier not in ledger.TIERS for tier in wanted):
        parser.error("--tier takes a comma list of %s, not %s" % (",".join(ledger.TIERS), args.tier))
    mutations = []
    for table in args.table:
        try:
            mutations += [dict(row, table=Path(table).name, index=index) for index, row in enumerate(json.loads(Path(table).read_text()))]
        except (OSError, ValueError) as broken:
            print("could not read the table %s: %s" % (table, broken), file=sys.stderr)
            return EXIT_COULD_NOT_RUN
    if args.paths:
        mutations = related(mutations, args.paths)
        if not mutations:
            print("  no mutation is about %s: nothing to run" % " ".join(args.paths), file=sys.stderr)
            return EXIT_OK
    if args.duplicates:
        return print_duplicates(same_line_report(ledger_store, root, mutations), args.json)
    if args.tier_count:
        return print_tier_counts(ledger.tiers_of(root, mutations, ledger_store.read()), len(args.table), args.json)
    header = tiers = None
    if wanted or args.budget is not None:  # before the run: the run's own lines would move rows to proving
        tiers = ledger.tiers_of(root, mutations, ledger_store.read())
        mutations = tiers.selected(wanted or ledger.TIERS)  # under a budget the tiers' order, --tier or not
    if wanted:
        header = {"selected": wanted, "rows": len(mutations), "counts": tiers.counts()}
        if not mutations:
            print("  no row is in the tier(s) %s: nothing to run" % args.tier, file=sys.stderr)
            return EXIT_OK
        if not args.json:
            print(tier_header(header))

    if args.anchors:
        wrong = anchors(root, mutations)
        for name, file, count in wrong:
            print("  [refused] %s — `find` occurs %d time(s) in %s" % (name, count, file))
        broken = unloadable(root, mutations)
        for name, file, why in broken:
            print("  [refused] %s — %s" % (name, why))
        wrong += broken
        print("  %d mutation(s) in %d table(s): %s" % (
            len(mutations), len(args.table),
            "every anchor present, once" if not wrong else "%d would be refused" % len(wrong)))
        return EXIT_ESCAPED if wrong else EXIT_OK

    started = time.monotonic()
    budget = Budget(args.budget, started) if args.budget is not None else None  # the overhead below counts inside it
    remove_old_scratch()
    where = None
    with sigterm_as_exit():  # also around the copy's removal: no window back at the default handler
        try:
            with sigterm_held():  # the copy made and `where` stored together, so the `finally` finds it (P805)
                where = copy_of(root) if args.copy else root
            lock = RunLock(where)
            results, restored = run(where, args.tests, mutations, copied=where is not root, ledger_store=ledger_store,
                                    budget=budget, lock=lock)
            if lock.took_over:
                print("a stale lock of pid %d (no such process) was taken over; git shows no change in the tree"
                      % lock.took_over, file=sys.stderr)
        except (AnotherRunIsActive, RedBeforeMutation) as stopped:
            print(str(stopped), file=sys.stderr)
            return EXIT_COULD_NOT_RUN
        finally:
            if where is not None and where is not root:
                with sigterm_held():
                    scratch.remove_tree(where.parent)
    code = verdict(results, restored)
    recorded = {"path": str(ledger_store.path.relative_to(root)), "recorded": len(results) if restored else 0,
                "rows": len(ledger_store.read())}
    spent = budget_report(budget, tiers, wanted or ledger.TIERS, mutations[:len(results)]) if budget is not None else None
    if spent and spent["ran"] == 0:
        code = EXIT_COULD_NOT_RUN  # a 0 would say a pass about nothing; the budget line says what is left
    if args.json:
        print(json.dumps({"tool": "mutate", "restored": restored,
                          "status": {EXIT_OK: OK, EXIT_ESCAPED: "escaped",
                                     EXIT_COULD_NOT_RUN: COULD_NOT_RUN}[code],
                          "seconds": round(time.monotonic() - started), "mutations": results, "ledger": recorded,
                          **({"tiers": header} if header else {}), **({"budget": spent} if spent else {}),
                          **({"stale_lock": lock.took_over} if lock.took_over else {})}, indent=2))
    else:
        sys.stdout.write(render(results, restored, code))
        print("  %d mutation(s) in %.0f s" % (len(results), time.monotonic() - started))
        print("  %d row(s) recorded in %s (%d in all)" % (recorded["recorded"], recorded["path"], recorded["rows"]))
        if spent:
            print(budget_line(spent))
    return code


def budget_report(budget, tiers, wanted, ran):
    """
    `--budget`'s facts, for the JSON and the closing line: the minutes, how many rows `ran` of the selected, how many are
    left (selected and not run: not a pass), and the same per tier. `wanted` names the selected tiers (all four without
    `--tier`); a tier not wanted selected nothing. A row is counted under its tier by its key.
    """
    by_tier = {}
    for tier in ledger.TIERS:
        rows = tiers.rows[tier] if tier in wanted else []
        keys = {ledger.row_key(row) for row in rows}
        by_tier[tier] = {"ran": sum(1 for row in ran if ledger.row_key(row) in keys), "selected": len(rows)}
    selected = sum(counts["selected"] for counts in by_tier.values())
    return {"minutes": budget.minutes, "ran": len(ran), "selected": selected, "left": selected - len(ran), "by_tier": by_tier}


def budget_line(report):
    """`budget 20 min: ran 42 of 61 selected (critical 12/12, new 30/35, proving 0/9, proven 0/5); 19 left for the next sweep`."""
    return "  budget %d min: ran %d of %d selected (%s); %d left for the next sweep" % (
        report["minutes"], report["ran"], report["selected"],
        ", ".join("%s %d/%d" % (tier, counts["ran"], counts["selected"]) for tier, counts in report["by_tier"].items()), report["left"])


def tier_header(header):
    """The header line of a `--tier` run: which tiers it selected, how many rows that is, and every tier's count."""
    return "  tiers %s: %d row(s) selected (%s)" % (",".join(header["selected"]), header["rows"], tier_counts(header["counts"]))


def tier_counts(counts):
    """`critical 12, new 30, proving 9, proven 10, retired 0`: every tier's count, in the tiers' order, the retired last."""
    return ", ".join("%s %d" % (tier, counts[tier]) for tier in ledger.TIER_WORDS)


def print_tier_counts(tiers, tables, as_json):
    """`--tier-count`: how many rows of the tables each tier holds, as one line or as JSON; exit 0, nothing runs."""
    counts = tiers.counts()
    if as_json:
        print(json.dumps({"tool": "mutate", "tables": tables, "rows": sum(counts.values()), "tiers": counts}, indent=2))
    else:
        print("  tiers of %d row(s) in %d table(s): %s" % (sum(counts.values()), tables, tier_counts(counts)))
    return EXIT_OK


def retired_rows(ledger_store, root):
    """
    `--retire`'s list: every row of the tables beside the ledger (`*.json` in its folder, by name) that the ledger shows
    refused in two sweeps or more at its file's current content (`ledger.is_retired`), as `{table, index, name, key, file}`
    in the tables' order. The tool reads; the deleting PR deletes each with its reason, or re-anchors it.
    """
    by_key = {entry["key"]: entry for entry in ledger_store.read()}
    found = []
    for table in sorted(ledger_store.path.parent.glob("*.json")):
        rows = json.loads(table.read_text())
        blobs = ledger.blobs_now(root, rows)
        for index, row in enumerate(rows):
            key = ledger.row_key(row)
            if ledger.is_retired(by_key.get(key), blobs[row["file"]]):
                found.append({"table": table.name, "index": index, "name": row.get("name", row["find"]), "key": key, "file": row["file"]})
    return found


def print_retired(ledger_store, root, as_json):
    """`--retire`: one line per retired row as `table:index name`, then the count line; or the JSON; exit 0, nothing runs."""
    found = retired_rows(ledger_store, root)
    if as_json:
        print(json.dumps({"tool": "mutate", "retired": found, "rows": len(found)}, indent=2))
    else:
        for row in found:
            print("  %s:%d %s" % (row["table"], row["index"], row["name"]))
        print("  %d row(s) to retire: refused in two sweeps; delete each with its reason in a PR, or re-anchor it" % len(found))
    return EXIT_OK


#: The characters of a group's `find` the header shows.
FIND_SHOWN = 60


def same_line_report(ledger_store, root, mutations):
    """
    `--duplicates`' facts: each same-line group of `mutations` (rows read with their `table` and `index`) as `{file, find,
    rows, verdict}` (`find` the first row's, as written), each row as `{table, index, name, key, by, status}` with `by` and
    `status` from its ledger line at the file's current blob and None when it has none, and `counts`: the groups, their
    rows and how many hold each verdict.
    """
    by_key = {entry["key"]: entry for entry in ledger_store.read()}
    blobs = ledger.blobs_now(root, mutations)
    groups = []
    for group in ledger.same_line_groups(mutations):
        current = ledger.lines_now([by_key.get(ledger.row_key(row)) for row in group], blobs[group[0]["file"]])
        groups.append({"file": group[0]["file"], "find": group[0]["find"], "verdict": ledger.group_verdict(current),
                       "rows": [{"table": row["table"], "index": row["index"], "name": row.get("name", row["find"]), "key": ledger.row_key(row),
                                 "by": entry["by"] if entry else None, "status": entry["status"] if entry else None}
                                for row, entry in zip(group, current)]})
    counts = {"groups": len(groups), "rows": sum(len(group["rows"]) for group in groups)}
    counts.update({verdict: sum(1 for group in groups if group["verdict"] == verdict) for verdict in ledger.VERDICTS})
    return {"groups": groups, "counts": counts}


def verdict_line(group):
    """A group's verdict as `--duplicates` prints it: the test for a merge candidate, each row's word for a distinct group."""
    if group["verdict"] == ledger.MERGE_CANDIDATE:
        return "%s: every row caught by %s" % (group["verdict"], group["rows"][0]["by"])
    if group["verdict"] == ledger.DISTINCT:
        return "%s: caught by %s" % (group["verdict"], ", ".join(row["by"] or row["status"] for row in group["rows"]))
    return group["verdict"]


def print_duplicates(report, as_json):
    """`--duplicates`: each group under its `file  find` header, its rows, its verdict, then the count line; or the JSON; exit 0."""
    counts = report["counts"]
    if as_json:
        print(json.dumps({"tool": "mutate", **report}, indent=2))
        return EXIT_OK
    for group in report["groups"]:
        print("  %s  %s" % (group["file"], group["find"][:FIND_SHOWN].replace("\n", "\\n")))
        for row in group["rows"]:
            print("    %s:%d %s" % (row["table"], row["index"], row["name"]))
        print("    " + verdict_line(group))
    print("  %d same-line group(s) over %d row(s): %d merge candidate(s), %d distinct, %d not yet run; "
          "a merge candidate is dropped in a PR with its reason, the others stay%s"
          % (counts["groups"], counts["rows"], counts[ledger.MERGE_CANDIDATE], counts[ledger.DISTINCT], counts[ledger.NOT_YET_RUN],
             "; run a sweep to fill the ledger" if counts["groups"] and counts[ledger.NOT_YET_RUN] == counts["groups"] else ""))
    return EXIT_OK


def print_ledger(ledger_store, root, as_json):
    """`--ledger`: the ledger's lines counted by status, as one line or as JSON; exit 0 (an empty ledger is empty)."""
    counts = ledger_store.counts()
    path = str(ledger_store.path.relative_to(root))
    if as_json:
        print(json.dumps({"tool": "mutate", "ledger": path, "rows": sum(counts.values()), "statuses": counts}, indent=2))
    else:
        said = ", ".join("%d %s" % (count, status) for status, count in counts.items())
        print("  ledger %s: %d row(s)%s" % (path, sum(counts.values()), ": " + said if said else ""))
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
