#!/usr/bin/env python3
"""
Draw the map of spark's needs, docs/guide/need-map.md: each need of `notes/` with its stories, and for each story its spec, its code, its
screens, its tests, what an AI in a chat reaches of it, and what is missing, in the order of the releases.

    python3 tools/need_map.py    # writes the page; tests/test_need_map.py fails while it is stale

Every link is read, never typed here: `serves` of an Operation, a line `story: <id>` in a comment of a screen or a test, and the note's own fields
`spec` (a file), `command` (a command's file that does the story), `screen: none, <why>` (no screen on purpose) and `left` (what is still missing, in words).
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "servers" / "mcp")]

from spark.operation_catalogue import CATALOGUE  # noqa: E402
from spark_mcp import spark_calls  # noqa: E402

PAGE = "docs/guide/need-map.md"
UP = "../../"
MARK = re.compile(r"^\s*(?:#|//|\*)\s*story: *(story-[\w-]+)", re.M)
SCREENS, TESTS = ("screens/src/*.ts",), ("tests/test_*.py", "screens/tests/*.test.ts")
REPOSITORY = "https://github.com/xmejkal/spark/issues/"


def note_of(path):
    """One note's fields, with `says` for its first sentence and each link as the bare id."""
    head, _, body = path.read_text(encoding="utf-8").partition("---\n")[2].partition("---\n")
    fields = dict(line.split(": ", 1) for line in head.splitlines() if ": " in line)
    return dict({key: value.strip().strip('"').removeprefix("[[").removesuffix("]]") for key, value in fields.items()}, says=body.strip().split("\n")[0])


def notes_in(root):
    return [note_of(path) for path in sorted((root / "notes").glob("*.md"))]


def marked(root, patterns):
    """{story: [file]} of each file that says `story: <id>` in a comment."""
    found = {}
    for path in sorted(path for pattern in patterns for path in root.glob(pattern)):
        for story in dict.fromkeys(MARK.findall(path.read_text(encoding="utf-8"))):
            found.setdefault(story, []).append(path.relative_to(root).as_posix())
    return found


def story_of(note, operations, in_chat, screens, tests):
    """What one story has, and `missing`: the words for what it does not have. `operations` are its own, `in_chat` all that the MCP server runs for real."""
    at = note["id"]
    row = {"id": at, "says": note["says"], "serves": note["serves"], "release": note["release"], "card": note.get("card", ""), "spec": note.get("spec", ""),
           "command": note.get("command", ""), "left": note.get("left", ""), "no_screen": note.get("screen", "").partition("none, ")[2],
           "operations": operations, "terminal_only": [name for name in operations if name not in in_chat], "screens": screens.get(at, []), "tests": tests.get(at, [])}
    row["built"] = bool(operations or row["screens"] or row["command"])
    row["missing"] = [word for word, absent in (("code", not row["built"]), ("screen", not row["screens"] and not row["no_screen"]), ("test", not row["tests"]),
                                                ("spec", not row["spec"])) if absent]
    return row


def stories_of(root=ROOT, catalogue=CATALOGUE, in_chat=frozenset(spark_calls.ALLOW) - set(spark_calls.DRY_ONLY)):
    screens, tests = marked(root, SCREENS), marked(root, TESTS)
    return [story_of(note, [name for name, operation in catalogue.items() if note["id"] in operation.serves], in_chat, screens, tests)
            for note in notes_in(root) if note["kind"] == "story"]


def link(path):
    return "[%s](%s%s)" % (path.rsplit("/", 1)[-1], UP, path)


def named(row):
    return "[%s](%snotes/%s.md)" % (row["id"].removeprefix("story-").replace("-", " "), UP, row["id"])


def chat(row):
    """What an AI in a chat runs of the story: the Operations that the MCP server serves for more than a dry run."""
    if not row["operations"]:
        return "nothing"
    every, served = len(row["operations"]), len(row["operations"]) - len(row["terminal_only"])
    if served in (0, every):
        return "all %d" % every if served else "none of %d" % every
    return "%d of %d, not %s" % (served, every, ", ".join("`%s`" % name for name in row["terminal_only"]))


def table(head, rows):
    return ["| %s |" % " | ".join(head), "|%s" % (" --- |" * len(head))] + ["| %s |" % " | ".join(cells) for cells in rows] + [""]


def page(notes, rows):
    """The page's text: what is missing by release, then every need with what each story has."""
    releases = sorted((note for note in notes if note["kind"] == "release"), key=lambda note: int(note["rank"]))
    count = lambda word: sum(word in row["missing"] for row in rows)  # noqa: E731
    out = ["<!-- made by tools/need_map.py; change the notes or the marks in the code, then run it -->", "# The map of needs", "",
           "Each need of spark with its stories, and for each story the spec, the code, the screens and the tests that are there. %d needs, %d stories. "
           "%d stories have no code, %d no screen, %d no test and %d no spec." % (sum(note["kind"] == "need" for note in notes), len(rows), count("code"), count("screen"), count("test"), count("spec")), "",
           "A link says that a file is about the story. It does not say that the story works to its end: that is in "
           "[What works today](../../README.md#what-works-today), and the column \"Still missing\" says what is known to lack.", "",
           "## What is missing, in the order of the releases", "",
           "Inside a release, what has no code comes first. A story with nothing missing is not here. \"In a chat\" is what an AI runs for real through the MCP server. In a terminal it reaches every Operation. "
           "One Operation can run others: `check-design` runs the checks, and `build-board` runs each stage of the build.", ""]
    for release in releases:
        lacking = sorted((row for row in rows if row["release"] == release["id"] and (row["missing"] or row["left"] or row["terminal_only"] == row["operations"])), key=lambda row: (row["built"], not row["left"]))
        if lacking:
            out += ["### %s" % release["says"], ""] + table(("story", "still missing", "has no", "in a chat"), [
                (named(row), row["left"] or "", ", ".join(row["missing"]), chat(row)) for row in lacking])
    out += ["## Every need", ""]
    for need in (note for note in notes if note["kind"] == "need"):
        out += ["### %s" % need["says"], ""] + table(("story", "spec", "code", "screens", "tests"), [
            ("%s: %s%s" % (named(row), row["says"], " ([%s](%s%s))" % (row["card"], REPOSITORY, row["card"][1:]) if row["card"] else ""),
             link(row["spec"]) if row["spec"] else "none",
             ", ".join(["`%s`" % name for name in row["operations"]] + [link(row["command"])] * bool(row["command"])) or ("only the screen" if row["screens"] else "none"),
             ", ".join(map(link, row["screens"])) or ("none on purpose: " + row["no_screen"] if row["no_screen"] else "none"),
             ", ".join(map(link, row["tests"])) or "none") for row in rows if row["serves"] == need["id"]])
    return "\n".join(out).rstrip() + "\n"


def main():
    (ROOT / PAGE).write_text(page(notes_in(ROOT), stories_of()), encoding="utf-8")
    print("wrote %s" % PAGE)


if __name__ == "__main__":
    main()
