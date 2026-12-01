"""
The layout record (P1237 L3, design row 11): a person's layout edits of a project, in `<project>/.spark/layout-edits.json`.
An entry is one surface, a board that holds the whole circuit, and each of its part edits keeps one part with one pin in
one hole at one turn. The library reads the record and gives its text; the top writes it (`edit_layout.save`, through
`store.write_file`). The reader refuses what it does not know (design decision 22), and no file is an empty record.

    read_layout_edits(folder, known_kinds)  ->  LayoutEdits  ->  .parts_of(surface), .with_part(...), .without(...), .text()
    claim_part_edits(edits, ledger, footprints, check_of)  ->  ({part: PlaceHoles}, {part: NotHereResult})
    scene_edits(part_edits, refused, stopped)  ->  the scene's `edits`
"""

import collections
import json
from pathlib import Path

from spark.core.errors import SparkError
from spark.layout.footprint import TURNS
from spark.layout.layout_codes import (HOLE_UNKNOWN, LAYOUT_RECORD_KEY_UNKNOWN, LAYOUT_RECORD_NEWER,
                                       LAYOUT_RECORD_UNREADABLE, PART_NOT_IN_PLAN, PIN_UNKNOWN)
from spark.layout.placement import NotHereResult, Place, check_place, claim_place

# --- MVP ---
#: The record's file in a project, and its schema: a key added later keeps it, a key renamed or removed raises it.
RECORD_FILE = Path(".spark") / "layout-edits.json"
SCHEMA = 1
#: The keys the reader knows, at the top, in a surface's entry and in a part edit.
RECORD_KEYS, ENTRY_KEYS, PART_EDIT_KEYS = {"schema", "surfaces"}, {"kind", "record", "parts"}, {"part", "pin", "hole", "turn"}

#: Value: one part kept by the person, its pin `pin` in hole `hole`, the part turned `turn` degrees.
PartEdit = collections.namedtuple("PartEdit", "part pin hole turn")
#: Value: one surface's entry: its kind, the id of its board's record (None on a breadboard) and its PartEdits in order.
SurfaceEdits = collections.namedtuple("SurfaceEdits", "kind record parts")


class LayoutRecordError(SparkError):
    """Error: the layout record cannot be used, could-not-run, with one of the record's three Codes and its fix filled
    from `facts` and `why`, the message."""

    def __init__(self, template, *values, code, **facts):
        super().__init__(template, *values, code=code, fix="")
        self.fix = code.fix % dict(facts, why=str(self))


class LayoutEdits:
    """Value: the record, {surface id: SurfaceEdits}. Each change gives a new LayoutEdits."""

    def __init__(self, surfaces):
        self.surfaces = dict(surfaces)

    def __eq__(self, other):
        return isinstance(other, LayoutEdits) and self.surfaces == other.surfaces

    def parts_of(self, surface):
        """The PartEdits of one surface, in the record's order; () when it has none."""
        entry = self.surfaces.get(surface)
        return entry.parts if entry else ()

    def with_surface(self, surface, kind, record):
        """The record with a new entry `surface` of `kind` for the board `record`, holding no part edit."""
        return LayoutEdits(dict(self.surfaces, **{surface: SurfaceEdits(kind, record, ())}))

    def with_part(self, surface, kind, edit):
        """The record with `edit` last in its surface's entry, the part's older edit dropped first."""
        entry = self.surfaces.get(surface) or SurfaceEdits(kind, None, ())
        parts = tuple(one for one in entry.parts if one.part != edit.part) + (edit,)
        return LayoutEdits(dict(self.surfaces, **{surface: entry._replace(parts=parts)}))

    def without(self, surface, part=None):
        """The record without `part`'s edit on `surface`, or without every part edit of it when `part` is None."""
        entry = self.surfaces.get(surface)
        if entry is None:
            return self
        parts = tuple(one for one in entry.parts if part is not None and one.part != part)
        return LayoutEdits(dict(self.surfaces, **{surface: entry._replace(parts=parts)}))

    def text(self):
        """The record's text, as the check record's is written: one space of indent, keys sorted, and a newline."""
        surfaces = {surface: {"kind": entry.kind, "record": entry.record, "parts": [one._asdict() for one in entry.parts]}
                    for surface, entry in self.surfaces.items()}
        return json.dumps({"schema": SCHEMA, "surfaces": surfaces}, indent=1, sort_keys=True, ensure_ascii=False) + "\n"


def read_layout_edits(folder, known_kinds=None):
    """The LayoutEdits of the record in project `folder`, empty when there is no file, or a LayoutRecordError. `known_kinds`
    holds the kind names the caller knows: an entry of another kind is unreadable. None accepts any kind name, for a
    reader that keeps to its own entry (the breadboard build) and leaves an entry of another kind to the top."""
    path = Path(folder) / RECORD_FILE
    if not path.is_file():
        return LayoutEdits({})
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as broken:
        raise LayoutRecordError(".spark/layout-edits.json is no JSON (%s)", broken, code=LAYOUT_RECORD_UNREADABLE) from broken
    if not isinstance(record, dict):
        raise LayoutRecordError(".spark/layout-edits.json is no object", code=LAYOUT_RECORD_UNREADABLE)
    schema = record.get("schema")
    if type(schema) is not int or schema > SCHEMA:
        if type(schema) is int:
            raise LayoutRecordError(".spark/layout-edits.json has schema %d, newer than this spark reads", schema, code=LAYOUT_RECORD_NEWER, schema=schema)
        raise LayoutRecordError(".spark/layout-edits.json has the schema %r, which is no whole number", schema, code=LAYOUT_RECORD_UNREADABLE)
    _refuse_unknown(record, RECORD_KEYS)
    surfaces = record.get("surfaces", {})
    if not isinstance(surfaces, dict):
        raise LayoutRecordError("the surfaces of .spark/layout-edits.json are no object", code=LAYOUT_RECORD_UNREADABLE)
    return LayoutEdits({surface: _entry(surface, entry, known_kinds) for surface, entry in surfaces.items()})


def _entry(surface, entry, known_kinds):
    if not isinstance(entry, dict):
        raise LayoutRecordError("the entry %s of .spark/layout-edits.json is no object", surface, code=LAYOUT_RECORD_UNREADABLE)
    _refuse_unknown(entry, ENTRY_KEYS)
    kind, record, parts = entry.get("kind"), entry.get("record"), entry.get("parts", [])
    if not isinstance(kind, str) or (known_kinds is not None and kind not in known_kinds):
        raise LayoutRecordError("the entry %s of .spark/layout-edits.json is of kind %r, which this spark does not know", surface, kind, code=LAYOUT_RECORD_UNREADABLE)
    if not (record is None or isinstance(record, str)) or not isinstance(parts, list):
        raise LayoutRecordError("the entry %s of .spark/layout-edits.json holds a value of the wrong type", surface, code=LAYOUT_RECORD_UNREADABLE)
    edits = []
    for one in parts:
        if not isinstance(one, dict):
            raise LayoutRecordError("a part edit of %s in .spark/layout-edits.json is no object", surface, code=LAYOUT_RECORD_UNREADABLE)
        _refuse_unknown(one, PART_EDIT_KEYS)
        edit = PartEdit(*(one.get(key) for key in PartEdit._fields))
        if not all(isinstance(value, str) for value in edit[:3]) or type(edit.turn) is not int:
            raise LayoutRecordError("a part edit of %s in .spark/layout-edits.json holds a value of the wrong type", surface, code=LAYOUT_RECORD_UNREADABLE)
        if edit.turn not in TURNS:
            raise LayoutRecordError("the turn %d of %s in .spark/layout-edits.json is no quarter turn", edit.turn, edit.part, code=LAYOUT_RECORD_UNREADABLE)
        if any(earlier.part == edit.part for earlier in edits):
            raise LayoutRecordError("%s has two edits on %s in .spark/layout-edits.json", edit.part, surface, code=LAYOUT_RECORD_UNREADABLE)
        edits.append(edit)
    return SurfaceEdits(kind, record, tuple(edits))


def _refuse_unknown(found, known):
    unknown = sorted(set(found) - known)
    if unknown:
        raise LayoutRecordError(".spark/layout-edits.json holds the key %s, which this spark does not know", unknown[0], code=LAYOUT_RECORD_KEY_UNKNOWN,
                                key=unknown[0])


def claim_part_edits(edits, ledger, footprints, check_of):
    """Claim each of `edits` (PartEdits, in the record's order) that the one place check passes, in a plan's `ledger`.
    `footprints` is {part id: Footprint} of the parts the plan holds, and `check_of(part)` gives a part's PlaceRules.
    Returns ({part: PlaceHoles} claimed, {part: NotHereResult} refused): part_not_in_plan, pin_unknown, hole_unknown, or
    the place check's reason."""
    holes = {hole.name: hole for hole in ledger.surface.holes}
    claimed, refused = {}, {}
    for edit in edits:
        footprint = footprints.get(edit.part)
        found = None
        if footprint is None:
            found = NotHereResult(PART_NOT_IN_PLAN, {"part": edit.part, "parts": ", ".join(footprints)})
        elif edit.pin not in footprint.pins:
            found = NotHereResult(PIN_UNKNOWN, {"pin": edit.pin, "pins": ", ".join(footprint.pins)})
        elif edit.hole not in holes:
            found = NotHereResult(HOLE_UNKNOWN, {"hole": edit.hole})
        else:
            place, found = check_place(footprint, Place(edit.pin, holes[edit.hole], edit.turn), ledger, check_of(edit.part))
        if found:
            refused[edit.part] = found
        else:
            claim_place(ledger, edit.part, place)
            claimed[edit.part] = place
    return claimed, refused


def scene_edits(part_edits, refused, stopped):
    """The scene's `edits`: each part edit of the surface in the record's order, with `kept`, false for a part in
    `refused` and null when the plan `stopped`."""
    return [{"part": edit.part, "pin": edit.pin, "hole": edit.hole, "turn": edit.turn,
             "kept": None if stopped else edit.part not in refused} for edit in part_edits]
# --- end MVP ---
