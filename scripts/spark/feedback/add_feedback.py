"""
`feedback.py add`: keep the person's words to the team as a feedback note (P2135), with when, which spark (its version and
commit), the project folder they were in and, from a screen, the picture, its marks and what the screen showed. A bad picture
never loses the words: the note is kept with no picture, and `picture_not_kept` says why.
"""

from pathlib import Path

from spark.core import zone_time
from spark.core.errors import SparkError
from spark.core.operation import COMMON_ARGUMENTS, JSON_DEST, READS, RUNS, WRITES, Argument, Operation
from spark.core.outcomes import PROBLEMS
from spark.core.result import Finding, NextStep, OperationResult
from spark.core.spark_version import CheckoutCommit, version
from spark.feedback import feedback_codes
from spark.feedback.feedback_note import PICTURE_FILE, PICTURE_MAX_BYTES, TEXT_MAX, FeedbackNote, ScreenCapture, note_id, picture_problem
from spark.feedback.feedback_store import FeedbackStore
from spark.records import store
from spark.records.paths_privacy import paths_privacy

# --- MVP ---
TEXT_HELP = "the note's words to the team: what you saw, what you expected, 1 to %d characters" % TEXT_MAX
PICTURE_HELP = "a PNG picture of what the words are about, such as a screenshot, at most 2 MB"
CAPTURE_HELP = "a JSON file a screen hands in: picture_png_base64, marks and state (docs/guide/agents/feedback.md); - reads stdin"
PROJECT_HELP = "the project folder you were in, kept as a fact of the note and never written to (default: here)"
NEXT_WHY = "list the open feedback notes, this one first"


def picture_bytes(path):
    """The bytes of the file `path`, at most one more than a note keeps, or (None, why) when it cannot be read."""
    try:
        with open(path, "rb") as given:
            return given.read(PICTURE_MAX_BYTES + 1), None
    except OSError as cannot:
        return None, "the picture %s cannot be read (%s)" % (path, cannot.strerror or cannot)


class AddFeedback(Operation):
    """Operation: keep one feedback note in the store's private feedback place. It writes no project."""

    name = "add-feedback"
    summary = "Keep your words to the team about spark as a feedback note, with a picture if you give one."
    arguments = (Argument(("text",), "text", str, TEXT_HELP, metavar="TEXT", required=True),
                 COMMON_ARGUMENTS["project"]._replace(help=PROJECT_HELP),
                 Argument(("--picture",), "picture", Path, PICTURE_HELP, metavar="FILE"),
                 Argument(("--capture",), "capture", str, CAPTURE_HELP, metavar="FILE", payload=0),
                 COMMON_ARGUMENTS[JSON_DEST])
    effects = (READS, WRITES, RUNS)
    data_keys = ("id", "made", "where", "picture")
    privacy_for = staticmethod(paths_privacy)

    def run(self, *, outside, text, project=Path("."), picture=None, capture=None):
        words = (text or "").strip()
        if not 1 <= len(words) <= TEXT_MAX:
            raise SparkError("a note's words are 1 to %d characters, and these are %d", TEXT_MAX, len(words), code=feedback_codes.BAD_ARGUMENT_TEXT)
        screen = ScreenCapture.of(capture)
        if picture is not None and screen.picture is not None:
            raise SparkError("a note keeps one picture, and both --picture and the capture give one", code=feedback_codes.CAPTURE_REFUSED)
        given, why = picture_bytes(picture) if picture is not None else (screen.picture, None)
        why = why or (picture_problem(given) if given is not None else None)
        kept = None if why else given
        moment = outside.clock.now()
        note = FeedbackNote(note_id(moment, words, screen, kept), zone_time.stamp(moment), words,
                            {"version": version(), "commit": CheckoutCommit(outside.run).commit()}, str(Path(project).resolve()),
                            PICTURE_FILE if kept is not None else None, screen.marks, screen.state)
        try:
            folder = FeedbackStore().add(note, kept)
        except store.StoreError as broken:  # a StoreError is no SparkError: the runner would crash on it
            raise SparkError("%s", str(broken), code=broken.code)
        findings = [Finding.of(PROBLEMS, "picture", feedback_codes.PICTURE_NOT_KEPT, why)] if why else []
        lines = ["kept feedback note %s%s" % (note.id, " with its picture" if kept is not None else "")]
        return OperationResult({"id": note.id, "made": note.made, "where": str(folder), "picture": kept is not None}, findings,
                               next=[NextStep("list-feedback", [], NEXT_WHY, (READS,), False)], lines=lines)
# --- end MVP ---
