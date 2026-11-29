#!/usr/bin/env python3
"""
Show the layout the next build draws on a project's breadboard, as data (P1237). Its `--help` sentence is the summary
of ShowLayout, and EPILOG is the CLI's own text.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from spark.core.cli import HelpText, run_cli
from spark.core.outside import build_bare_outside_world
from spark.layout.show_layout import ShowLayout

#: The verbs, each the Operation it runs. With no verb word, layout.py shows.
VERBS = {"show": ShowLayout}

EPILOG = """With --json it prints one envelope; data is the scene (docs/guide/agents/layout.md). It reads the project
and writes nothing.

Exit codes: 0 the layout is planned and joins the points as the steps do, 1 it holds problems (the board has no room,
or the drawing joins an end differently from the points), 2 it could not run (no build, a part spark cannot draw, an
unknown --surface, a file that cannot be read) or an argument is wrong."""


def main(argv=None, outside=None):
    """Run the verb `argv` names (show, the default) and print its lines, or with --json its envelope. Returns the exit
    code."""
    argv = sys.argv[1:] if argv is None else list(argv)
    operation, argv = (VERBS[argv[0]], argv[1:]) if argv and argv[0] in VERBS else (ShowLayout, argv)
    return run_cli(HelpText("layout.py", epilog=EPILOG, tool="layout"), operation(), argv,
                   outside_builder=build_bare_outside_world, outside=outside)


if __name__ == "__main__":
    sys.exit(main())
