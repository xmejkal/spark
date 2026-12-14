"""
The codes of the feedback area (P2135), each a Code with its meaning and its fix (P853). A leaf: it imports nothing of spark
but `spark.core.codes`. `CODES` says in one sentence what each means. The codes every Operation can write are the core's.
"""

from spark.core import codes
from spark.core.codes import Code

# --- MVP ---
FEEDBACK_EXISTS = Code("feedback_exists", "a note with that id is kept already: the same words and capture were saved twice in one "
                       "second", "nothing is lost: feedback.py list shows the kept note, and words that differ save as a note of their own")
FEEDBACK_UNKNOWN = Code("feedback_unknown", "the store keeps no feedback note of that id", "feedback.py list --all names every kept note")
FEEDBACK_CLOSED = Code("feedback_closed", "the feedback note is closed already, so its close stays as it was",
                       "feedback.py list --id ID shows how it was closed")
FEEDBACK_UNREADABLE = Code("feedback_unreadable", "a feedback note's file cannot be read as a note, so it is not listed",
                           "open the note's feedback.json in the store's feedback folder and fix or move it")
PICTURE_NOT_KEPT = Code("picture_not_kept", "the picture is no PNG or is too large, so the note was kept with its words and no picture",
                        "the note is kept: do not save it again; give a PNG of at most 2 MB with a new note if the picture matters")
CAPTURE_REFUSED = Code("capture_refused", "the screen's capture is not one spark keeps, so no note was saved",
                       "give a capture with only picture_png_base64, marks and state, each mark a pen, loop or arrow with "
                       "points from 0 to 1, and state keys that spark names; or give one picture only")
#: A variant of the core's BAD_ARGUMENT: the note's words are empty or too long.
BAD_ARGUMENT_TEXT = Code(codes.BAD_ARGUMENT, codes.BAD_ARGUMENT.meaning, "give the note's words, 1 to 4000 characters")
#: A variant of the core's BAD_ARGUMENT: --since is no date.
BAD_ARGUMENT_SINCE = Code(codes.BAD_ARGUMENT, codes.BAD_ARGUMENT.meaning, "give --since as a date: 2026-12-14")
#: A variant of the core's BAD_ARGUMENT: the id is not one a note can have.
BAD_ARGUMENT_ID = Code(codes.BAD_ARGUMENT, codes.BAD_ARGUMENT.meaning, "give a note's id as feedback.py list shows it: 20261214-143110-3f9a")

#: Each code and the one sentence that says what it means.
CODES = {code: code.meaning for code in (FEEDBACK_EXISTS, FEEDBACK_UNKNOWN, FEEDBACK_CLOSED, FEEDBACK_UNREADABLE,
                                         PICTURE_NOT_KEPT, CAPTURE_REFUSED)}
# --- end MVP ---
