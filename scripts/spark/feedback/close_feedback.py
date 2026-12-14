"""
`feedback.py close`: close a feedback note once the team acted on it (P2135): `closed` gets the time with its zone, what the
team says (`card #3041`) and a link, as free words. An unknown id and a note already closed are refused, and neither
changes a file.
"""

from spark.core import zone_time
from spark.core.errors import SparkError
from spark.core.operation import COMMON_ARGUMENTS, JSON_DEST, READS, WRITES, Argument, Operation
from spark.core.result import OperationResult
from spark.core.text_guards import printable
from spark.feedback import feedback_codes
from spark.feedback.feedback_store import FeedbackStore
from spark.records import store
from spark.records.paths_privacy import paths_privacy

# --- MVP ---
class CloseFeedback(Operation):
    """Operation: set one feedback note's `closed`, under the store's lock. It writes the note's own feedback.json only."""

    name = "close-feedback"
    summary = "Close a feedback note with what the team did about it, such as the card it became."
    arguments = (Argument(("note_id",), "note_id", str, "the note's id, as feedback.py list shows it", metavar="ID", required=True),
                 Argument(("--says",), "says", str, "what the team did about the note, in free words: card #3041", metavar="WORDS", required=True),
                 Argument(("--link",), "link", str, "a link to what the team did, such as the card's URL", metavar="URL"),
                 COMMON_ARGUMENTS[JSON_DEST])
    effects = (READS, WRITES)
    project_places = ()  # it writes the store, not a project
    data_keys = ("id", "closed")
    privacy_for = staticmethod(paths_privacy)

    def run(self, *, outside, note_id, says, link=None):
        closed = {"made": zone_time.stamp(outside.clock.now()), "says": says, "link": link}
        try:
            note = FeedbackStore().close(note_id, closed)
        except store.StoreError as broken:  # a StoreError is no SparkError: the runner would crash on it
            raise SparkError("%s", str(broken), code=broken.code)
        except (OSError, ValueError, TypeError) as broken:  # a feedback.json that is gone or is no note: nothing is written
            raise SparkError("the note %s cannot be read: %s", note_id, printable(broken), code=feedback_codes.FEEDBACK_UNREADABLE)
        return OperationResult({"id": note.id, "closed": note.closed}, lines=["closed feedback note %s: %s" % (note.id, printable(says))])
# --- end MVP ---
