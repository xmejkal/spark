"""
`feedback.py list`: the kept feedback notes (P2135), the open ones by default, each list newest first, each note whole with its
picture's path and its project's name. A note whose file cannot be read is one `feedback_unreadable` Finding with its id, and
the others are still listed. It writes nothing.
"""

import datetime
from pathlib import Path

from spark.core.errors import SparkError
from spark.core.operation import COMMON_ARGUMENTS, JSON_DEST, READS, Argument, Operation
from spark.core.outcomes import COULD_NOT_RUN
from spark.core.result import Finding, OperationResult
from spark.core.text_guards import printable
from spark.feedback import feedback_codes
from spark.feedback.feedback_store import FeedbackStore
from spark.records import store
from spark.records.paths_privacy import paths_privacy

# --- MVP ---
NONE_LINE = "no feedback notes to list: feedback.py add \"WORDS\" keeps one"
#: The longest part of a note's words the text view shows on its row.
SHOWN_WORDS = 70


def since_date(since):
    """The date `since` names (an ISO date), or the refusal."""
    try:
        return datetime.date.fromisoformat(since)
    except (TypeError, ValueError):
        raise SparkError("--since takes a date, not %r", since, code=feedback_codes.BAD_ARGUMENT_SINCE) from None


def project_name(note):
    """The name of the note's project folder, or None: a note made in the home folder names no project, and its name is the user's."""
    return Path(note.project).name if note.project and Path(note.project) != Path.home() else None


def listed(note, folder):
    """The note as the list gives it: whole, with `picture` as the kept file's path or null and `project_name`."""
    return dict(note.as_json(), picture=str(folder / note.picture) if note.picture else None, project_name=project_name(note))


def row(note):
    """A note's one line: its id, open or closed, its project's name and the start of its words, on one line."""
    words = " ".join(note.text.split())
    words = words if len(words) <= SHOWN_WORDS else words[:SHOWN_WORDS - 1] + "…"
    return "  %s  %-6s  %s  %s" % (note.id, "closed" if note.closed else "open", printable(project_name(note) or "-"), printable(words))


class ListFeedback(Operation):
    """Operation: the kept feedback notes, as data and one row each. It reads only."""

    name = "list-feedback"
    summary = "List the feedback notes kept in your store, the open ones by default, newest first."
    arguments = (Argument(("--all",), "all_notes", bool, "list the closed notes too, after the open ones"),
                 Argument(("--since",), "since", str, "only the notes made on this day or later, as 2026-12-14", metavar="DATE"),
                 Argument(("--id",), "note_id", str, "only the note of this id, open or closed; --all and --since do not apply", metavar="ID"),
                 COMMON_ARGUMENTS[JSON_DEST])
    effects = (READS,)
    project_places = ()  # it reads the store, not a project
    data_keys = ("feedback",)
    privacy_for = staticmethod(paths_privacy)

    def run(self, *, outside, all_notes=False, since=None, note_id=None):
        after = since_date(since) if since is not None else None
        kept = FeedbackStore()
        try:
            ids = [kept.folder(note_id).name] if note_id is not None else kept.ids()
            notes, findings = [], []
            for each in ids:
                try:
                    notes.append(kept.read(each))
                except (OSError, ValueError, TypeError) as broken:
                    findings.append(Finding.of(COULD_NOT_RUN, each, feedback_codes.FEEDBACK_UNREADABLE,
                                               "the note %s cannot be read: %s" % (each, printable(broken))))
        except store.StoreError as broken:  # a StoreError is no SparkError: the runner would crash on it
            raise SparkError("%s", str(broken), code=broken.code)
        if note_id is None:
            notes = [note for note in notes if all_notes or not note.closed]
            notes = [note for note in notes if after is None or datetime.datetime.fromisoformat(note.made).date() >= after]
        notes.sort(key=lambda note: note.closed is not None)  # stable: open first, each part newest first
        lines = [row(note) for note in notes] or [NONE_LINE]
        return OperationResult({"feedback": [listed(note, kept.folder(note.id)) for note in notes]}, findings, lines=lines)
# --- end MVP ---
