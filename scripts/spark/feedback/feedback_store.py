"""
Where feedback notes are kept (P2135): `<store>/feedback/<id>/`, a private place of the store (0700 folders, 0600 files,
never inside a git work tree), each note its `feedback.json` and, when one was kept, `picture.png`.
"""

import json
import shutil
import tempfile
from pathlib import Path

from spark.core.errors import SparkError
from spark.core.outcomes import PROBLEMS
from spark.feedback import feedback_codes
from spark.feedback.feedback_note import PICTURE_FILE, FeedbackNote
from spark.records import store

# --- MVP ---
PLACE = "feedback"
NOTE_FILE = "feedback.json"


def _plain(note_id):
    """`note_id` when it is a plain key, else the refusal: an id that could leave the place never names a path."""
    if not isinstance(note_id, str) or not store.PLAIN.fullmatch(note_id):
        raise SparkError("%r is not a feedback note's id", note_id, code=feedback_codes.BAD_ARGUMENT_ID)
    return note_id


class FeedbackStore:
    """Store: the feedback notes in the person's store. It raises the store's StoreError for a store it cannot write."""

    @staticmethod
    def folder(note_id):
        return store.place(PLACE) / _plain(note_id)

    def add(self, note, picture=None):
        """Keep `note`, and `picture` (bytes) as its picture file: made whole in a temporary folder, then copied in under the
        store's lock. A note whose id is kept already is refused `feedback_exists`, and the kept one stays as it was."""
        made = Path(tempfile.mkdtemp(prefix="spark-feedback-"))
        try:
            store.write_file(made / NOTE_FILE, note.text_of_file(), private=True)
            if picture is not None:
                store.replace_file(made / PICTURE_FILE, picture, private=True)
            with store.locked():
                if self.folder(note.id).exists():
                    raise SparkError("a note %s is kept already", note.id, code=feedback_codes.FEEDBACK_EXISTS, status=PROBLEMS)
                store.copy_folder(PLACE, made, note.id)
        finally:
            shutil.rmtree(made, ignore_errors=True)
        return self.folder(note.id)

    def ids(self):
        """The kept notes' ids, newest first (an id starts with its time)."""
        place = store.place(PLACE)
        if not place.is_dir():
            return []
        return sorted((found.name for found in place.iterdir() if found.is_dir() and store.PLAIN.fullmatch(found.name)), reverse=True)

    def read(self, note_id):
        """The note of `note_id`. A note that is not kept raises SparkError `feedback_unknown`; a file that is no note raises
        OSError, ValueError or TypeError."""
        path = self.folder(note_id) / NOTE_FILE
        if not path.parent.is_dir():
            raise SparkError("the store keeps no feedback note %s", note_id, code=feedback_codes.FEEDBACK_UNKNOWN)
        return FeedbackNote.from_json(json.loads(path.read_text(encoding="utf-8")))

    def close(self, note_id, closed):
        """Set the note's `closed` to `closed`, under the store's lock: refused `feedback_unknown` for no such note and
        `feedback_closed` for one closed already, and neither changes a file."""
        with store.locked():
            note = self.read(note_id)
            if note.closed is not None:
                raise SparkError("the note %s is closed already", note_id, code=feedback_codes.FEEDBACK_CLOSED, status=PROBLEMS)
            note = FeedbackNote(**dict(note.__dict__, closed=closed))
            store.write_file(self.folder(note_id) / NOTE_FILE, note.text_of_file(), private=True)
        return note
# --- end MVP ---
