"""
Run test files side by side, each in a Python of its own, and give one answer in the words of one `unittest` run. `tools/check_commit.py` reads it.

One Python for all files took about 20 minutes on the PO's Mac, and four at a time took 9 (2026-12-26, 10,621 tests). A file of its own also shows a test that
passes only after another file ran.
"""

import collections
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import NamedTuple

#: How many at once. Other sessions work on the same computer.
AT_ONCE = min(4, os.cpu_count() or 1)
#: Where a run's verdict starts, and the counts in its last line, as in "FAILED (failures=1, skipped=2)".
RAN = re.compile(r"^Ran (\d+) tests? in ", re.M)
COUNT = re.compile(r"([a-z]+(?: [a-z]+)?)=(\d+)")
#: The line above the first failure of a run. What stands before it are the -v lines, with the skips.
FIRST_FAILURE = re.compile(r"^={70}$", re.M)
RED_FILE = "%s\nERROR: %%s.py (%%s)\n%s\n%%s\n" % ("=" * 70, "-" * 70)


# --- MVP ---
class Part(NamedTuple):
    """The answer of one file: how many tests ran (None: it died first), its counts, its -v lines, its failures, what it printed and its exit code."""
    ran: object
    counts: dict
    lines: str
    failures: str
    printed: str
    code: int


def part_of(name, done):
    """The Part that the finished process of the test file `name` says."""
    last = "\n".join(done.stderr.splitlines()[-5:])
    verdict = None
    for verdict in RAN.finditer(done.stderr):
        pass  # the last one: a test can print a run of its own
    if verdict is None:
        return Part(None, {"errors": 1}, "", RED_FILE % (name, "it stopped before it said how many tests ran", last), done.stdout, done.returncode or 1)
    said, counts = done.stderr[:verdict.start()], {word: int(number) for word, number in COUNT.findall(done.stderr[verdict.start():])}
    ran = int(verdict[1])
    if done.returncode and ran and not {"failures", "errors", "unexpected successes"} & set(counts):
        return Part(ran, {**counts, "errors": 1}, said, RED_FILE % (name, "its tests passed, and its Python then stopped with code %d" % done.returncode, last), done.stdout, done.returncode)
    first = FIRST_FAILURE.search(said)
    cut = first.start() if first else len(said)
    return Part(ran, counts, said[:cut], said[cut:], done.stdout, done.returncode)


def joined(parts, seconds):
    """One CompletedProcess of all parts: every -v line, then every failure, then one verdict with the sums. The seconds are the clock's, not a sum."""
    ran, counts = sum(part.ran or 0 for part in parts), collections.Counter()
    for part in parts:
        counts.update(part.counts)
    red = any(part.code and not (part.code == 5 and part.ran == 0) for part in parts)  # Python 3.12 and later exit 5 for a file with no test
    said = "".join("%s=%d, " % (word, counts[word]) for word in ("failures", "errors", "skipped", "expected failures", "unexpected successes") if counts[word])
    verdict = "Ran %d test%s in %.3fs\n\n%s%s\n" % (ran, "" if ran == 1 else "s", seconds, "FAILED" if red else "OK", " (%s)" % said[:-2] if said else "")
    stderr = "".join(part.lines.rstrip("\n") + "\n" for part in parts) + "".join(part.failures for part in parts) + verdict
    return subprocess.CompletedProcess([], 1 if red else 0 if ran else 5, "".join(part.printed for part in parts), stderr)


def run(tree, env, modules=None):
    """The tests of `modules` ("test_map"), or of every test file of the tree's tests/, as one CompletedProcess of `unittest -v`."""
    # the largest files first, so that no long one is left alone at the end
    names = [path.stem for path in sorted((Path(tree) / "tests").glob("test*.py"), key=lambda path: -path.stat().st_size)]
    if modules is not None:
        names = sorted(modules, key=lambda name: names.index(name) if name in names else -1)

    def one(name):
        what = ["discover", "-s", "tests", "-p", name + ".py"] if modules is None else ["tests." + name]
        return part_of(name, subprocess.run([sys.executable, "-m", "unittest", *what, "-v"], cwd=str(tree), capture_output=True, text=True, errors="replace", env=env))

    began = time.monotonic()
    with ThreadPoolExecutor(AT_ONCE) as pool:
        parts = list(pool.map(one, names))
    return joined(parts, time.monotonic() - began)
# --- end MVP ---
