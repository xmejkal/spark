#!/usr/bin/env python3
"""
Show the layout the next build draws on a project's breadboard, as data, and keep a part where the person puts it
(P1237). Its `--help` sentence is the summary of the verb's Operation, and EPILOG is the CLI's own text.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from platform_base.core.cli import run_cli
from spark.records.spark_app import HelpText
from platform_base.core.outside import build_bare_outside_world
from spark.layout.add_surface import AddSurface
from spark.layout.edit_layout import EditLayout
from spark.layout.undo_redo import RedoLayoutEdit, UndoLayoutEdit
from spark.layout.show_layout import ShowLayout

#: The verbs, each the Operation it runs. With no verb word, layout.py shows.
VERBS = {"show": ShowLayout, "edit": EditLayout, "add": AddSurface, "undo": UndoLayoutEdit, "redo": RedoLayoutEdit}

EPILOG = """Verbs: {show,edit,add,undo,redo}, show by default. With --json it prints one envelope (docs/guide/agents/layout.md). show
reads the project and writes nothing; its text view gives each breadboard part's 3D body, or why it lies flat. edit, add, undo and redo write one file, .spark/layout-edits.json, the layout record: run
them with --dry-run first, which writes nothing, and its next is the exact write. edit moves a part (--part, --pin, --hole, --turn) or a join (--join one or two ends, --holes two holes: a jumper on a breadboard, which a perfboard does not keep yet) and --clear puts one or every one back. undo puts the surface back as it was before its newest kept edit, and redo puts an undone edit forward again (20 kept edits deep for each surface; a new edit drops what was undone). add puts a board of holes in the
record as a surface (a perfboard, from its part record's id), and show --surface ID then draws it. show, edit, undo and redo take --trail-spacing
(close, one-free-pad or strict) for a perfboard surface: how far its solder trails keep from another net's, for this run only; a breadboard refuses it. They take --track-routing
(rail-crossing, the default, one-pass or bus-together) for a breadboard surface: whether a wire to a rail may pass straight over the other rail's hole, and whether the signal wires between two parts run side by side, for this run's picture only (the sheet follows the default); a perfboard refuses it.

Exit codes: 0 the layout is planned and joins the points as the steps do (edit, undo, redo: the step stands; add: the surface is kept), 1 it holds problems
(the board has no room, the drawing joins an end differently, the place check refuses the edit or the undo or the redo, undo or redo finds nothing to step through, or add finds the surface id taken), 2 it could not run
(no build, a part spark cannot draw, an unknown --surface, a file or the layout record that cannot be read, a --record that is no board spark can add or lacks its hole facts) or an
argument is wrong."""


def main(argv=None, outside=None):
    """Run the verb `argv` names (show, the default) and print its lines, or with --json its envelope. Returns the exit
    code."""
    argv = sys.argv[1:] if argv is None else list(argv)
    operation, argv = (VERBS[argv[0]], argv[1:]) if argv and argv[0] in VERBS else (ShowLayout, argv)
    return run_cli(HelpText("layout.py", epilog=EPILOG, tool="layout"), operation(), argv,
                   outside_builder=build_bare_outside_world, outside=outside)


if __name__ == "__main__":
    sys.exit(main())
