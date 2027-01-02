#!/usr/bin/env python3
"""
Which Operation works in which interface (P2136 #3035): each core Operation against the CLI, the MCP server on stdio and on
--http, the local web page, the viewer, the slash commands and the artifact page, and each journey step beside them. Every
cell is read from the frontends' own tables (`calls.ALLOW`, the views map of screens/src/app.ts, `commands/*.md`), never
written by hand. A cell is `works`, `partly: <why>`, `not yet` or `not derived` (the tool cannot tell). It says an interface
offers the Operation, not that a walk ran it.

    python3 tools/interface_matrix.py             # a table on the console
    python3 tools/interface_matrix.py --csv FILE  # the status page's dataset (the main session runs this)
    python3 tools/interface_matrix.py --json      # the rows, for an agent
"""

import argparse
import ast
import csv
import functools
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "servers" / "mcp"), str(ROOT / "tools")]

import bench, feedback, flow, journey, layout, parts  # noqa: E402,E401  (the scripts whose tables name their ops)
from spark.flow.run_request import STEP_OPERATIONS  # noqa: E402
from spark.operation_catalogue import AREA_OF, CATALOGUE  # noqa: E402
from spark_mcp import spark_calls as calls  # noqa: E402

COLUMNS = ("area", "operation", "summary", "core", "cli", "mcp_stdio", "mcp_http", "local_web", "viewer", "command", "artifact_page", "details")
NOT_DERIVED, NOT_YET = "not derived", "not yet"
#: The scripts whose VERBS name one Operation per verb; grant.py has none.
VERB_TABLES = {"layout.py": layout.VERBS, "flow.py": flow.VERBS, "bench.py": bench.VERBS, "feedback.py": feedback.VERBS}


def works(*what):
    return "works: " + ", ".join(what) if what else "works"


@functools.cache
def scripts_importing(cls):
    """The scripts (not parts.py) with `from <the class's module> import <the class>`, read from their syntax trees."""
    found = []
    for script in sorted((ROOT / "scripts").glob("*.py")):
        for node in ast.walk(ast.parse(script.read_text())):
            if isinstance(node, ast.ImportFrom) and node.module == cls.__module__ and cls.__name__ in [a.name for a in node.names]:
                found.append(script.name)
    return sorted(set(found) - {"parts.py"})


def cli_forms():
    """{op: (the CLI form, whether a command can name it alone)}: parts.py's flag, else a script's verb, else its one script."""
    forms = {op: ("parts.py --" + op, True) for op in parts.OPERATIONS}
    for script, verbs in VERB_TABLES.items():
        for verb, cls in verbs.items():
            forms.setdefault(cls.name, ("%s %s" % (script, verb), True))
    for op, cls in CATALOGUE.items():
        if op not in forms and (found := scripts_importing(cls)):
            alone = sum(found[0] in scripts_importing(other) for other in CATALOGUE.values()) == 1
            forms[op] = (found[0], alone)
    return forms


def served(op, dry_only, not_served, serves=(), allow=calls.ALLOW_ONE_PROJECT):
    """The cell of an interface that serves `op` as its `allow` lists it: dry run only, or without an argument it does not take."""
    if op not in allow:
        return NOT_YET
    if op in dry_only:
        return "partly: dry run only, " + dry_only[op].cost
    cut = [dest for dest in not_served.get(op, ()) if dest not in serves and not screen_only(op, dest)]
    return "partly: does not take " + ", ".join(cut) if cut else works()


def screen_only(op, dest):
    """True when `dest` is an argument that only a screen's tool presets, so no frontend's refusal of it is a limit."""
    return any(argument.dest == dest and argument.screen_only for argument in CATALOGUE[op].arguments)


def views_of():
    """The tools that screens/src/app.ts gives a view of their own: `views["x"] =` and `views.x =`, with HOME_TOOL resolved."""
    text = (ROOT / "screens" / "src" / "app.ts").read_text()
    home = re.search(r'HOME_TOOL = "([a-z-]+)"', (ROOT / "screens" / "src" / "maker_mode.ts").read_text()).group(1)
    names = [quoted or bare or tool for quoted, bare, tool in re.findall(r'views(?:\["([a-z-]+)"\]|\.(\w+)|\[(HOME_TOOL)\]) =', text)]
    return {home if name == "HOME_TOOL" else name for name in names}


def viewer_cell(op, views):
    app = op in {tool.removesuffix(calls.PREVIEW_SUFFIX) for tool in calls.APP_FOR} | set(calls.APP_WRITES)
    page = op in views
    if app or page:
        return works(" + ".join(name for name, on in (("App", app), ("page", page)) if on))
    return "partly: no view of its own" if op in calls.ALLOW else NOT_YET


def commands_text():
    """{"/spark:build": text of commands/build.md, "skill spark-design": text of its SKILL.md}."""
    texts = {"/spark:" + p.stem: p.read_text() for p in sorted((ROOT / "commands").glob("*.md"))}
    return texts | {"skill " + p.parent.name: p.read_text() for p in sorted((ROOT / "skills").glob("*/SKILL.md"))}


def naming(form, texts):
    """The commands whose text holds `form`, with no letter, digit or `-` after it (`--need` is not `--needs`)."""
    pattern = re.compile(re.escape(form) + r"(?![\w-])")
    return [name for name, text in texts.items() if pattern.search(text)]


def command_cell(form, alone, texts):
    if form is None or not alone:
        return NOT_DERIVED
    return works(*naming(form, texts)) if naming(form, texts) else NOT_YET


def operation_rows():
    forms, views, texts = cli_forms(), views_of(), commands_text()
    rows = []
    for op, cls in CATALOGUE.items():
        form, alone = forms.get(op, (None, False))
        rows.append(dict(
            area=AREA_OF[op], operation=op, summary=cls.summary or "", core=works(),
            cli=works(form) if form else NOT_DERIVED,
            mcp_stdio=served(op, calls.DRY_ONLY, calls.NOT_SERVED, allow=calls.ALLOW),
            mcp_http=served(op, calls.HTTP_DRY_ONLY, calls.NOT_SERVED),
            local_web=served(op, calls.HTTP_DRY_ONLY, calls.NOT_SERVED, calls.WEB_SERVES),
            viewer=viewer_cell(op, views), command=command_cell(form, alone, texts),
            artifact_page=works() if op in STEP_OPERATIONS else NOT_YET, details=cls.details or ""))
    return rows


def step_rows():
    """One row per journey step: its README status in `core`, its own command or script, and `not derived` for the interfaces
    the step does not name."""
    status = journey.statuses((ROOT / "README.md").read_text())
    rows = []
    for name, command, _do, get, note, _was in journey.STEPS:
        state = status.get(name, NOT_DERIVED)
        rows.append(dict(
            area="journey", operation=name.lower(), summary=get,
            core=state if state != "partly" else "partly: " + note.split(". ")[0].rstrip("."),
            cli=works(command) if command.endswith(".py") else NOT_DERIVED,
            mcp_stdio=NOT_DERIVED, mcp_http=NOT_DERIVED, local_web=NOT_DERIVED, viewer=NOT_DERIVED,
            command=works(command) if command.startswith("/spark:") else NOT_DERIVED, artifact_page=NOT_DERIVED, details=note))
    return rows


def tidy(rows):
    """Each cell with `SPARK_HOME=<path> ` dropped, the checkout as `<spark>`, the home folder as `~` and its whitespace as single
    spaces (the checkout first, as it lies under the home): the page shows no path."""
    def tidy_cell(value):
        value = re.sub(r"SPARK_HOME=\S+ ", "", str(value)).replace(str(ROOT), "<spark>").replace(str(Path.home()), "~")
        return " ".join(value.split())
    return [{key: tidy_cell(value) for key, value in row.items()} for row in rows]


def matrix():
    """Every row, steps first."""
    return tidy(step_rows() + operation_rows())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--csv", metavar="FILE", help="write the status page's dataset here")
    output.add_argument("--json", action="store_true", help="print the rows as JSON")
    args = parser.parse_args(argv)
    rows = matrix()
    if args.csv:
        with open(args.csv, "w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=COLUMNS)
            writer.writeheader()
            writer.writerows(rows)
        print("%d rows written to %s" % (len(rows), args.csv))
    elif args.json:
        print(json.dumps(rows, indent=1))
    else:
        for row in rows:
            print(" | ".join([row["area"], row["operation"]] + [row[key].split(":")[0] for key in COLUMNS[3:11]]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
