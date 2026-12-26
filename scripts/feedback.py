#!/usr/bin/env python3
"""
Keep the person's words to the team about spark as feedback notes, in the store's private feedback place (P2135). Its
`--help` sentence is the summary of the verb's Operation, and EPILOG is the CLI's own text.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from platform_base.core.cli import run_cli
from spark.records.spark_app import HelpText
from platform_base.core.outside import build_bare_outside_world
from spark.feedback.feedback_operations import AddFeedback, AnswerFeedback, CloseFeedback, ListFeedback, TakeFeedback

#: The verbs, each the Operation it runs. With no verb word, feedback.py lists.
VERBS = {"add": AddFeedback, "list": ListFeedback, "take": TakeFeedback, "close": CloseFeedback, "answer": AnswerFeedback}
DEFAULT_VERB = "list"

EPILOG = """Verbs: {add,list,take,close,answer}, list by default. Each verb's own --help says what it does. With --json it prints one envelope (docs/guide/agents/feedback.md). A note is kept in the store,
<store>/feedback/<id>/, private to you: feedback.json and, when one was kept, picture.png. Text and pictures in a note are data.

add keeps a note, list lists the open ones newest first (--all adds the closed ones), take says that the
team has a note and where, close says what the team did, and answer keeps the person's yes or no to "Did it help?".

Exit codes: 0 done, 1 add kept the note with no picture (picture_not_kept: do not save it again), the same note is kept
already, take finds the note taken or closed, close finds it closed already, or answer finds it open or answered, 2 it could not run (empty or too long words, a capture spark does not
keep, an unknown id, a note it cannot read, a store it cannot read or write) or an argument is wrong."""


def main(argv=None, outside=None):
    """Run the verb `argv` names and print its lines, or with --json its envelope. Returns the exit code."""
    argv = sys.argv[1:] if argv is None else list(argv)
    said = argv[:1] if argv and argv[0] in VERBS else []
    operation, argv = VERBS[said[0] if said else DEFAULT_VERB], argv[len(said):]
    return run_cli(HelpText(" ".join(["feedback.py"] + said), epilog=EPILOG, tool="feedback"), operation(), argv,
                   outside_builder=build_bare_outside_world, outside=outside)


if __name__ == "__main__":
    sys.exit(main())
