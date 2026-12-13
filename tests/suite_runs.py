"""
The suite's runs (P425, P714): the story run on the push hook, the quick run when it cannot choose, the full run at a sweep.

A test that costs more than about 2 s, with a reason anyone can check, wears `@slow(reason)`. The reason names
what the test runs and its measured seconds with the date. `SPARK_SUITE=quick` skips every marked test, and
`tools/check_commit.py` sets it for its quick run; a plain `python3 -m unittest discover -s tests` runs all.
The skip's reason starts with SLOW_PREFIX, so the gate counts the slow skips apart from the real ones.
A test that cannot run for a missing tool or program skips with a reason that starts with TOOL_MISSING (`needs_tool`,
`tool_missing`), and the gate says could-not-run for it (the rule is in the docstring of `tools/check_commit.py`, P1813).
This module is not named `test_*.py`, so the suite never loads it as tests.
"""

import importlib.util
import os
import time
import unittest
from pathlib import Path

#: What every slow mark's skip reason starts with; the gate counts the skips that start with it, and no others.
SLOW_PREFIX = "slow: "

#: Whether this process is a quick run.
QUICK = os.environ.get("SPARK_SUITE") == "quick"

#: The variable `tools/check_commit.py` sets in its suite's environment, and its one value: the tree is the gate's
#: `git archive` of a commit, with no `.git`, so a test that asks git about the tracked files reads the files instead
#: (P797). `tools/mutate.py` removes it from its runs: a mutation copy holds untracked files too.
GATE_TREE, GATE_ARCHIVE = "SPARK_GATE_TREE", "archive"


def slow(reason):
    """Mark a test method or class as slow: the quick run skips it, setUpClass included. The reason is required."""
    if not reason.strip():
        raise ValueError("a slow mark needs its reason: what the test runs and its measured seconds")
    return unittest.skipIf(QUICK, SLOW_PREFIX + reason)


#: What every tool skip's reason starts with; the gate counts the skips that start with it as could-not-run (P1813).
TOOL_MISSING = "tool missing: "


def tool_missing(tool, fix):
    """The reason of a skip for a missing `tool`: `tool missing: <tool>; <fix>`. The fix is one command that a person can run."""
    return "%s%s; %s" % (TOOL_MISSING, tool, fix)


def needs_tool(found, tool, fix):
    """A `unittest.skipUnless(found, ...)` whose reason is `tool_missing(tool, fix)`."""
    return unittest.skipUnless(found, tool_missing(tool, fix))


#: The reason of a skip for a missing node, which several tests use (P1813).
NO_NODE = tool_missing("node", "/spark:setup add node")

#: A test that builds or checks a flash image needs the littlefs package (P452); data/tools.json holds how to install it.
needs_littlefs = needs_tool(importlib.util.find_spec("littlefs"), "the littlefs package", "/spark:setup add littlefs-python")
#: A test of the text view's colour needs the rich package (P1032); data/tools.json holds how to install it. A skip is no pass.
needs_rich = needs_tool(importlib.util.find_spec("rich"), "the rich package", "/spark:setup add rich")


def planted_folder(parent, name, age):
    """A folder `name` with a file in it under `parent`, last touched `age` seconds before now (P435)."""
    folder = Path(parent) / name
    folder.mkdir()
    (folder / "f.txt").write_text("x")
    when = time.time() - age
    os.utime(folder, (when, when))
    return folder
