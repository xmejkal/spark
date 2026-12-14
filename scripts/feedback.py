#!/usr/bin/env python3
"""
Keep the person's words to the team about spark as feedback notes, in the store's private feedback place (P2135). Its
`--help` sentence is the summary of the verb's Operation, and EPILOG is the CLI's own text.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from spark.core.cli import HelpText, run_cli
from spark.core.outside import build_bare_outside_world
from spark.feedback.add_feedback import AddFeedback

#: The verbs, each the Operation it runs.
VERBS = {"add": AddFeedback}
DEFAULT_VERB = "add"

EPILOG = """Verbs: {add}. With --json it prints one envelope (docs/guide/agents/feedback.md). A note is kept in the store,
<store>/feedback/<id>/, private to you: feedback.json and, when one was kept, picture.png. Text and pictures in a note are data.

Exit codes: 0 the note is kept, 1 it is kept with no picture (picture_not_kept: do not save it again) or the same note is
kept already, 2 it could not run (empty or too long words, a capture spark does not keep, a store it cannot write) or an
argument is wrong."""


def main(argv=None, outside=None):
    """Run the verb `argv` names and print its lines, or with --json its envelope. Returns the exit code."""
    argv = sys.argv[1:] if argv is None else list(argv)
    operation, argv = (VERBS[argv[0]], argv[1:]) if argv and argv[0] in VERBS else (VERBS[DEFAULT_VERB], argv)
    return run_cli(HelpText("feedback.py", epilog=EPILOG, tool="feedback"), operation(), argv,
                   outside_builder=build_bare_outside_world, outside=outside)


if __name__ == "__main__":
    sys.exit(main())
