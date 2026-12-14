"""
A feedback note and what a screen hands in with it (P2135): the Values `FeedbackNote` and `ScreenCapture`, the picture's
check and the note's id. Plain dataclasses, because a note crosses a file boundary (patterns-and-names.md).
"""

import base64
import binascii
import dataclasses
import hashlib
import json
from typing import Optional

from spark.core import zone_time
from spark.core.errors import SparkError
from spark.feedback import feedback_codes

# --- MVP ---
SCHEMA = 1
#: The words of a note: 1 to this many characters after a strip.
TEXT_MAX = 4000
#: The largest picture a note keeps.
PICTURE_MAX_BYTES = 2 * 1024 * 1024
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
#: The file a kept picture is, in the note's folder.
PICTURE_FILE = "picture.png"
#: The kinds of mark a screen draws over its picture.
MARK_KINDS = ("pen", "loop", "arrow")
#: What a screen may say of itself in `state` (design §3); a key off it is refused, and a key the screen does not know is left out.
STATE_KEYS = ("host", "screen", "view", "focus", "surface", "step", "pick", "shown", "scene_fingerprint", "width", "theme")
#: The keys a capture may hold.
CAPTURE_KEYS = ("picture_png_base64", "marks", "state")


def _mark(mark):
    """`mark` as the note keeps it, or a refusal: a kind of MARK_KINDS, points each a pair from 0 to 1, and `under` a list of words."""
    if not isinstance(mark, dict) or set(mark) - {"kind", "points", "under"}:
        raise SparkError("a mark holds kind, points and under only: %r", mark, code=feedback_codes.CAPTURE_REFUSED)
    if mark.get("kind") not in MARK_KINDS:
        raise SparkError("a mark's kind is one of pen, loop and arrow, not %r", mark.get("kind"), code=feedback_codes.CAPTURE_REFUSED)
    points = mark.get("points")
    if not isinstance(points, list) or not all(isinstance(p, list) and len(p) == 2 and all(
            isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= 1 for v in p) for p in points):
        raise SparkError("a mark's points are pairs of fractions of the picture, each from 0 to 1: %r", points, code=feedback_codes.CAPTURE_REFUSED)
    under = mark.get("under", [])
    if not isinstance(under, list) or not all(isinstance(word, str) for word in under):
        raise SparkError("a mark's under is a list of the names shown under it: %r", under, code=feedback_codes.CAPTURE_REFUSED)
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
        """The capture of a screen's JSON object, or a SparkError `capture_refused` for a key, a mark or a state key spark does not keep."""
        if payload is None:
            return cls()
        if not isinstance(payload, dict) or set(payload) - set(CAPTURE_KEYS):
            raise SparkError("a capture is an object of picture_png_base64, marks and state only: %r", sorted(payload) if isinstance(payload, dict) else payload, code=feedback_codes.CAPTURE_REFUSED)
        state = payload.get("state")
        if state is not None and (not isinstance(state, dict) or set(state) - set(STATE_KEYS)):
            raise SparkError("the state's keys are spark's own: %r", sorted(set(state) - set(STATE_KEYS)) if isinstance(state, dict) else state, code=feedback_codes.CAPTURE_REFUSED)
        marks = payload.get("marks") or []
        if not isinstance(marks, list):
            raise SparkError("the marks are a list: %r", marks, code=feedback_codes.CAPTURE_REFUSED)
        encoded = payload.get("picture_png_base64")
        try:
            picture = base64.b64decode(encoded, validate=True) if encoded is not None else None
        except (binascii.Error, TypeError, ValueError):
            raise SparkError("picture_png_base64 is no base64 text", code=feedback_codes.CAPTURE_REFUSED) from None
        return cls(picture, tuple(_mark(mark) for mark in marks), state)

    def canonical(self):
        """The marks and the state as one JSON text, the same for the same capture."""
        return json.dumps({"marks": list(self.marks), "state": self.state}, sort_keys=True, ensure_ascii=False)


def picture_problem(data):
    """Why `data` is no picture a note keeps, or None: it must be a PNG of at most PICTURE_MAX_BYTES."""
    if not data.startswith(PNG_SIGNATURE):
        return "the picture is no PNG"
    if len(data) > PICTURE_MAX_BYTES:
        return "the picture has %d bytes, and a note keeps at most %d" % (len(data), PICTURE_MAX_BYTES)
    return None


def note_id(moment, text, capture, picture):
    """The id of a note: its local time to the second, then 4 hex of the sha256 of the words, the capture and the picture, so two
    notes that differ in any of them never share a folder."""
    digest = hashlib.sha256()
    for part in (text.encode("utf-8"), capture.canonical().encode("utf-8"), picture or b""):
        digest.update(hashlib.sha256(part).digest())
    return "%s-%s" % (moment.astimezone().strftime("%Y%m%d-%H%M%S"), digest.hexdigest()[:4])


@dataclasses.dataclass(frozen=True)
class FeedbackNote:
    """Value: one feedback note as `feedback.json` keeps it. `made` carries its zone; `spark` is the running version and commit
    (null when unknown); `project` the folder the person was in; `picture` the kept file's name or None; `closed` None, or
    `{made, says, link}` once the team closed it."""

    id: str
    made: str
    text: str
    spark: dict
    project: Optional[str]
    picture: Optional[str] = None
    marks: tuple = ()
    state: Optional[dict] = None
    closed: Optional[dict] = None
    schema: int = SCHEMA

    def as_json(self):
        """The note as the file's JSON object."""
        return dict(dataclasses.asdict(self), marks=list(self.marks))

    def text_of_file(self):
        return json.dumps(self.as_json(), indent=2, ensure_ascii=False) + "\n"

    @classmethod
    def from_json(cls, said):
        """The note of a file's object; a TypeError or a ValueError for an object that is no note."""
        if not isinstance(said, dict) or said.get("schema") != SCHEMA or not isinstance(said.get("id"), str) \
                or not isinstance(said.get("text"), str) or not zone_time.with_zone(said.get("made")):
            raise ValueError("no feedback note of schema %d with its id, words and time" % SCHEMA)
        return cls(**dict(said, marks=tuple(said.get("marks") or ())))
# --- end MVP ---
