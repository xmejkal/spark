"""`add-feedback`, `list-feedback`, `close-feedback`: the person's words to the app's team, each a note in the store
under the key `feedback/<id>/feedback.json`, and `feedback/<id>/picture.png` when one was kept, through the store's
`read`, `write`, `keys` and `locked` only, so any store of the store port keeps them. Each note has the app's version and commit and, from a
screen, its picture, its marks and what it showed. Moved from spark's `scripts/spark/feedback` at its commit 75146d815."""

import base64
import binascii
import dataclasses
import datetime
import hashlib
import json
from pathlib import Path
from typing import Optional

from spark.core import codes, zone_time
from spark.core.codes import Code
from spark.core.errors import SparkError
from spark.core.operation import COMMON_ARGUMENTS, JSON_DEST, READS, RUNS, WRITES, Argument, Operation
from spark.core.outcomes import COULD_NOT_RUN, PROBLEMS
from spark.core.result import Finding, NextStep, OperationResult
from spark.core.spark_version import CheckoutCommit
from spark.core.text_guards import printable
from spark.base.memory.projects import owner_only
from spark.base.memory.store import PLAIN

FEEDBACK_EXISTS = Code("feedback_exists", "a note with that id is kept already: the same words and capture were saved twice in one "
                       "second", "nothing is lost: the list of the notes shows the kept note, and words that differ save as a note of their own")
FEEDBACK_UNKNOWN = Code("feedback_unknown", "the store keeps no feedback note of that id", "list the notes, the closed ones too: it names every kept note")
FEEDBACK_CLOSED = Code("feedback_closed", "the feedback note is closed already, so its close stays as it was",
                       "list only the note of that id: it says how the note was closed")
FEEDBACK_UNREADABLE = Code("feedback_unreadable", "a feedback note's file cannot be read as a note, so it is not listed",
                           "open the note's feedback.json in the store's feedback folder and fix or move it")
PICTURE_NOT_KEPT = Code("picture_not_kept", "the picture is no PNG or is too large, so the note was kept with its words and no picture",
                        "the note is kept: do not save it again; give a PNG of at most 2 MB with a new note if the picture matters")
CAPTURE_REFUSED = Code("capture_refused", "the screen's capture is not one the app keeps, so no note was saved",
                       "give a capture with only picture_png_base64, marks and state, each mark a pen, loop or arrow with "
                       "points from 0 to 1, and state keys that the screen names; or give one picture only")
BAD_ARGUMENT_TEXT = Code(codes.BAD_ARGUMENT, codes.BAD_ARGUMENT.meaning, "give the note's words, 1 to 4000 characters")
BAD_ARGUMENT_SINCE = Code(codes.BAD_ARGUMENT, codes.BAD_ARGUMENT.meaning, "give the day as a date: 2026-12-14")
BAD_ARGUMENT_ID = Code(codes.BAD_ARGUMENT, codes.BAD_ARGUMENT.meaning, "give a note's id as the list shows it: 20261214-143110-3f9a")

SCHEMA = 1
TEXT_MAX = 4000
PICTURE_MAX_BYTES = 2 * 1024 * 1024
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
PLACE, NOTE_FILE, PICTURE_FILE = "feedback", "feedback.json", "picture.png"
NONE_LINE = "no feedback notes to list: add a note with your words to keep one"
#: The kinds of mark a screen draws over its picture.
MARK_KINDS = ("pen", "loop", "arrow")
#: What a screen may say of itself in `state`; a key off it is refused, and a key the screen does not know is left out.
STATE_KEYS = ("host", "screen", "view", "focus", "surface", "step", "pick", "shown", "scene_fingerprint", "width", "theme")
#: The keys a capture may hold.
CAPTURE_KEYS = ("picture_png_base64", "marks", "state")
#: The key in place of `app` in the notes that spark kept before it took these (its `feedback_note.py` at 75146d815).
OLD_APP_KEY = "spark"
#: The key of the app's name, version and commit in a note, unless the app names its own (`note_key`).
APP_KEY = "app"
#: The longest part of a note's words the text view shows on its row.
SHOWN_WORDS = 70


@dataclasses.dataclass(frozen=True)
class FeedbackNote:
    """Value: one note as `feedback.json` keeps it. `made` carries its zone; `app` the app's name, version and commit
    (each null when unknown); `project` the folder the person was in; `picture` the kept file's name or None; `marks` and
    `state` a screen's capture; `closed` None, or `{made, says, link}`. A key of a newer writer is kept in `more` and written back."""

    id: str
    made: str
    text: str
    app: dict
    project: Optional[str]
    picture: Optional[str] = None
    marks: tuple = ()
    state: Optional[dict] = None
    closed: Optional[dict] = None
    schema: int = SCHEMA
    #: The keys that this reader does not know (a newer writer's), kept so that a close writes them back.
    more: dict = dataclasses.field(default_factory=dict)

    def as_json(self):
        """The note as the file's JSON object, with the keys that this reader does not know as they were read."""
        said = dict(dataclasses.asdict(self), marks=list(self.marks))
        return dict(said.pop("more"), **said)

    def as_kept(self, key=APP_KEY):
        """The note as the file's JSON object, with `key` in the place of `app`."""
        return {(key if name == APP_KEY else name): value for name, value in self.as_json().items()}

    @classmethod
    def from_json(cls, said, key=OLD_APP_KEY):
        """The note of a file's object; a TypeError or a ValueError for an object that is no note. A note kept with `key`
        in place of `app` (an app's own key, or OLD_APP_KEY of an older app) reads too."""
        if not isinstance(said, dict) or said.get("schema") != SCHEMA or not isinstance(said.get("id"), str) \
                or not isinstance(said.get("text"), str) or not zone_time.with_zone(said.get("made")):
            raise ValueError("no feedback note of schema %d with its id, words and time" % SCHEMA)
        said = dict(said, marks=tuple(said.get("marks") or ()))
        if key != APP_KEY and key in said:
            if APP_KEY in said:
                raise ValueError("a feedback note names its app once, not as %s and as %s" % (APP_KEY, key))
            said[APP_KEY] = said.pop(key)
        known = {field.name for field in dataclasses.fields(cls)} - {"more"}
        return cls(**{name: value for name, value in said.items() if name in known},
                   more={name: value for name, value in said.items() if name not in known})


def text_of_file(said):
    """The bytes of `feedback.json` for the note's JSON object `said`."""
    return (json.dumps(said, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def _mark(mark):
    """`mark` as the note keeps it, or a refusal: a kind of MARK_KINDS, points each a pair from 0 to 1, and `under` a list of words."""
    if not isinstance(mark, dict) or set(mark) - {"kind", "points", "under"}:
        raise SparkError("a mark holds kind, points and under only: %r", mark, code=CAPTURE_REFUSED)
    if mark.get("kind") not in MARK_KINDS:
        raise SparkError("a mark's kind is one of pen, loop and arrow, not %r", mark.get("kind"), code=CAPTURE_REFUSED)
    points = mark.get("points")
    if not isinstance(points, list) or not all(isinstance(p, list) and len(p) == 2 and all(
            isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= 1 for v in p) for p in points):
        raise SparkError("a mark's points are pairs of fractions of the picture, each from 0 to 1: %r", points, code=CAPTURE_REFUSED)
    under = mark.get("under", [])
    if not isinstance(under, list) or not all(isinstance(word, str) for word in under):
        raise SparkError("a mark's under is a list of the names shown under it: %r", under, code=CAPTURE_REFUSED)
    return {"kind": mark["kind"], "points": points, "under": under}


@dataclasses.dataclass(frozen=True)
class ScreenCapture:
    """Value: what a screen hands in with a note: the PNG's bytes or None, the marks drawn over it and what the screen showed
    (`state`, None from the CLI)."""

    picture: Optional[bytes] = None
    marks: tuple = ()
    state: Optional[dict] = None

    @classmethod
    def of(cls, payload):
        """The capture of a screen's JSON object, or a SparkError `capture_refused` for a key, a mark or a state key the app does not keep."""
        if payload is None:
            return cls()
        if not isinstance(payload, dict) or set(payload) - set(CAPTURE_KEYS):
            raise SparkError("a capture is an object of picture_png_base64, marks and state only: %r", sorted(payload) if isinstance(payload, dict) else payload, code=CAPTURE_REFUSED)
        state = payload.get("state")
        if state is not None and (not isinstance(state, dict) or set(state) - set(STATE_KEYS)):
            raise SparkError("the state's keys are the screen's own: %r", sorted(set(state) - set(STATE_KEYS)) if isinstance(state, dict) else state, code=CAPTURE_REFUSED)
        marks = payload.get("marks") or []
        if not isinstance(marks, list):
            raise SparkError("the marks are a list: %r", marks, code=CAPTURE_REFUSED)
        encoded = payload.get("picture_png_base64")
        try:
            picture = base64.b64decode(encoded, validate=True) if encoded is not None else None
        except (binascii.Error, TypeError, ValueError):
            raise SparkError("picture_png_base64 is no base64 text", code=CAPTURE_REFUSED) from None
        return cls(picture, tuple(_mark(mark) for mark in marks), state)

    def canonical(self):
        """The marks and the state as one JSON text, the same for the same capture."""
        return json.dumps({"marks": list(self.marks), "state": self.state}, sort_keys=True, ensure_ascii=False)


def note_id(moment, text, capture, picture):
    """The note's local time to the second, then 4 hex of the sha256 of the words, the capture and the picture, so two
    notes that differ in any of them never share a folder."""
    digest = hashlib.sha256()
    for part in (text.encode("utf-8"), capture.canonical().encode("utf-8"), picture or b""):
        digest.update(hashlib.sha256(part).digest())
    return "%s-%s" % (moment.astimezone().strftime("%Y%m%d-%H%M%S"), digest.hexdigest()[:4])


def read_picture(path):
    """(the file's bytes, at most one more than a note keeps, None), or (None, why it cannot be read)."""
    try:
        with open(path, "rb") as given:
            return given.read(PICTURE_MAX_BYTES + 1), None
    except OSError as cannot:
        return None, "the picture %s cannot be read (%s)" % (path, cannot.strerror or cannot)


def picture_problem(data):
    """Why `data` is no picture a note keeps, or None: it must be a PNG of at most PICTURE_MAX_BYTES."""
    if not data.startswith(PNG_SIGNATURE):
        return "the picture is no PNG"
    if len(data) > PICTURE_MAX_BYTES:
        return "the picture has more than %d bytes, the most a note keeps" % PICTURE_MAX_BYTES
    return None


def key_of(given, name=NOTE_FILE):
    """The key of the file `name` of the note `given`; an id that could leave the place never names a key."""
    if not isinstance(given, str) or not PLAIN.fullmatch(given):
        raise SparkError("%r is not a feedback note's id", given, code=BAD_ARGUMENT_ID)
    return "%s/%s/%s" % (PLACE, given, name)


def shown(store, key):
    """Where `key` is, for the answer: its file in a store of files (the folder store's `path`), else the key itself."""
    return str(store.path(key)) if hasattr(store, "path") else key


def read_said(store, given):
    """The JSON object of the kept note `given`: a SparkError `feedback_unknown` for none, a SparkError, an OSError or a
    ValueError for a file that cannot be read."""
    kept = store.read(key_of(given))
    if kept is None:
        raise SparkError("no feedback note %s", given, code=FEEDBACK_UNKNOWN)
    try:
        return json.loads(kept.decode("utf-8"))
    except RecursionError:
        raise ValueError("the note is nested too deeply to be read") from None


def read_note(store, given, key=OLD_APP_KEY):
    """The kept note `given`, kept with `key` or `app`: a SparkError `feedback_unknown` for none, a SparkError, an OSError,
    ValueError or TypeError for a broken one."""
    return FeedbackNote.from_json(read_said(store, given), key)


def project_name(note):
    """The name of the note's project folder, or None: a note made in the home folder names no project, and its name is the user's."""
    return Path(note.project).name if note.project and Path(note.project) != Path.home() else None


class _FeedbackOperation(Operation):
    project_places = ()  # it works on the store, not on a project
    store = None  # `memory_operations` binds it
    checkout = None  # the app's own folder, whose git commit a note keeps; `memory_operations` binds it
    note_key = APP_KEY  # an app that kept its notes under a key of its own names it, so its older versions read the new notes

    def __init_subclass__(cls, **kept):
        super().__init_subclass__(**kept)
        taken = {field.name for field in dataclasses.fields(FeedbackNote)} - {APP_KEY}
        if cls.note_key in taken:
            raise ValueError("note_key %r is a field of the note itself; name the app's key otherwise" % cls.note_key)

    def old_key(self):
        """The key in place of `app` that this app's notes from before may have."""
        return OLD_APP_KEY if self.note_key == APP_KEY else self.note_key

    def privacy_for(self, project):
        return self.store.privacy_for(project)


class AddFeedback(_FeedbackOperation):
    """Operation: keep one note in the store. It writes no project."""

    name = "add-feedback"
    summary = "Keep your words to the team as a feedback note, with a picture if you give one."
    details = ("Give the words as they are: what you saw and what you expected. A picture or a screen's capture may "
               "go with them. The note stays private in your own store until the team brings it in.")
    then = ("list-feedback",)
    arguments = (Argument(("text",), "text", str, "the note's words: what you saw, what you expected, 1 to %d characters" % TEXT_MAX,
                          metavar="TEXT", required=True),
                 COMMON_ARGUMENTS["project"]._replace(help="the project folder you were in, kept as a fact of the note (default: here)"),
                 Argument(("--picture",), "picture", Path, "a PNG picture of what the words are about, at most 2 MB", metavar="FILE"),
                 Argument(("--capture",), "capture", str, "a JSON file a screen hands in: picture_png_base64, marks and state; - reads stdin",
                          metavar="FILE", payload=0),
                 COMMON_ARGUMENTS[JSON_DEST])
    effects = (READS, WRITES, RUNS)  # RUNS: git, for the app's commit
    project_places = ("project",)
    data_keys = ("id", "made", "where", "picture")

    def run(self, *, outside, text, project=Path("."), picture=None, capture=None):
        words = (text or "").strip()
        if not 1 <= len(words) <= TEXT_MAX:
            raise SparkError("a note's words are 1 to %d characters, and these are %d", TEXT_MAX, len(words), code=BAD_ARGUMENT_TEXT)
        screen = ScreenCapture.of(capture)
        if picture is not None and screen.picture is not None:
            raise SparkError("a note keeps one picture, and both the picture file and the capture give one", code=CAPTURE_REFUSED)
        given, why = read_picture(picture) if picture is not None else (screen.picture, None)
        why = why or (picture_problem(given) if given is not None else None)
        kept = None if why else given
        commit = CheckoutCommit(outside.run, self.checkout).commit() if self.checkout is not None else None
        moment = outside.clock.now()
        note = FeedbackNote(note_id(moment, words, screen, kept), zone_time.stamp(moment), words,
                            {"name": self.store.app, "version": self.store.version, "commit": commit}, str(Path(project).resolve()),
                            PICTURE_FILE if kept is not None else None, screen.marks, screen.state)
        key = key_of(note.id)
        if self.store.read(key) is not None:  # a note kept already is refused before its picture is touched
            raise SparkError("a note %s is kept already", note.id, code=FEEDBACK_EXISTS, status=PROBLEMS)
        if kept is not None:  # the picture first, so a note is never kept without it
            self.store.write(key_of(note.id, PICTURE_FILE), kept)
        try:
            self.store.write(key, text_of_file(note.as_kept(self.note_key)), was=None)
        except SparkError as refused:  # the same note in the same instant, from another writer
            if refused.code != "store_changed":
                raise
            raise SparkError("a note %s is kept already", note.id, code=FEEDBACK_EXISTS, status=PROBLEMS) from None
        findings = [Finding.of(PROBLEMS, "picture", PICTURE_NOT_KEPT, why)] if why else []
        lines = ["kept feedback note %s%s" % (note.id, " with its picture" if kept is not None else "")]
        return OperationResult({"id": note.id, "made": note.made, "where": shown(self.store, key.rpartition("/")[0]), "picture": kept is not None},
                               findings, next=[NextStep("list-feedback", [], "list the open feedback notes", (READS,), False)], lines=lines)


class ListFeedback(_FeedbackOperation):
    """Operation: the kept notes, the open ones by default, newest first. It writes nothing."""

    name = "list-feedback"
    summary = "List the feedback notes kept in your store, the open ones by default, newest first."
    details = ("With no option it lists the open notes. --all adds the closed ones, --since keeps the newer ones, "
               "and --id shows one note. Only the app's owner sees them.")
    then = ("close-feedback",)
    arguments = (Argument(("--all",), "all_notes", bool, "list the closed notes too, after the open ones"),
                 Argument(("--since",), "since", str, "only the notes made on this day or later, as 2026-12-14", metavar="DATE"),
                 Argument(("--id",), "note_id", str, "only the note of this id, open or closed; the other choices do not apply", metavar="ID"),
                 COMMON_ARGUMENTS[JSON_DEST])
    effects = (READS,)
    data_keys = ("feedback",)

    def run(self, *, outside, all_notes=False, since=None, note_id=None):
        refused = owner_only(self.name)  # the notes and their project folders are the owner's
        if refused:
            return refused
        try:
            after = datetime.date.fromisoformat(since) if since is not None else None
        except (TypeError, ValueError):
            raise SparkError("the day takes a date, not %r", since, code=BAD_ARGUMENT_SINCE) from None
        ids = [key_of(note_id).split("/")[1]] if note_id is not None else kept_ids(self.store)
        notes, pictures, findings = [], {}, []
        for each in ids:
            try:
                note = read_note(self.store, each, self.old_key())
                pictures[each] = shown(self.store, key_of(each, note.picture)) if note.picture else None
                notes.append(note)
            except (SparkError, OSError, ValueError, TypeError) as broken:
                if getattr(broken, "code", None) == FEEDBACK_UNKNOWN:  # an --id that the store does not keep
                    raise
                findings.append(Finding.of(COULD_NOT_RUN, each, FEEDBACK_UNREADABLE,
                                           "the note %s cannot be read: %s" % (each, printable(broken))))
        if note_id is None:
            notes = [note for note in notes if all_notes or not note.closed]
            notes = [note for note in notes if after is None or zone_time.parsed(note.made).date() >= after]
        notes.sort(key=lambda note: note.closed is not None)  # stable: open first, each part newest first
        listed = [dict(note.as_kept(self.note_key), picture=pictures[note.id], project_name=project_name(note)) for note in notes]
        return OperationResult({"feedback": listed}, findings, lines=[_row(note) for note in notes] or [NONE_LINE])


def kept_ids(store):
    """The ids of the notes that `store` keeps, newest first: each `feedback/<id>/feedback.json`."""
    found = (key.split("/") for key in store.keys(PLACE + "/"))
    return sorted({parts[1] for parts in found if len(parts) == 3 and parts[2] == NOTE_FILE and PLAIN.fullmatch(parts[1])},
                  reverse=True)


def _row(note):
    words = " ".join(note.text.split())
    words = words if len(words) <= SHOWN_WORDS else words[:SHOWN_WORDS - 1] + "…"
    return "  %s  %-6s  %s  %s" % (note.id, "closed" if note.closed else "open", printable(project_name(note) or "-"), printable(words))


class CloseFeedback(_FeedbackOperation):
    """Operation: set one note's `closed`, under the store's lock."""

    name = "close-feedback"
    summary = "Close a feedback note with what the team did about it."
    details = ("Name the note by the id that list-feedback shows, and say in --says what was done; --link points to "
               "it, such as a pull request. The note is kept, marked closed.")
    arguments = (Argument(("note_id",), "note_id", str, "the note's id, as the list shows it", metavar="ID", required=True),
                 Argument(("--says",), "says", str, "what the team did about the note, in free words", metavar="WORDS", required=True),
                 Argument(("--link",), "link", str, "a link to what the team did", metavar="URL"),
                 COMMON_ARGUMENTS[JSON_DEST])
    effects = (READS, WRITES)
    data_keys = ("id", "closed")

    def run(self, *, outside, note_id, says, link=None):
        refused = owner_only(self.name)  # the notes and their project folders are the owner's
        if refused:
            return refused
        closed = {"made": zone_time.stamp(outside.clock.now()), "says": says, "link": link}
        key = key_of(note_id)  # a bad id is refused before the store is made
        with self.store.locked():
            try:
                said = read_said(self.store, note_id)
                note = FeedbackNote.from_json(said, self.old_key())
            except (OSError, ValueError, TypeError) as broken:
                raise SparkError("the note %s cannot be read: %s", note_id, printable(broken), code=FEEDBACK_UNREADABLE) from None
            if note.closed:
                raise SparkError("the note %s is closed already", note_id, code=FEEDBACK_CLOSED, status=PROBLEMS)
            note = dataclasses.replace(note, closed=closed)
            # only `closed` changes: a note an older app kept stays one that it reads
            self.store.write(key, text_of_file(dict(said, closed=closed)))
        return OperationResult({"id": note.id, "closed": note.closed}, lines=["closed feedback note %s: %s" % (note.id, printable(says))])
