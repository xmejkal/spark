"""
The layout record (P1237 L3, design row 11): a person's layout edits of a project, in `<project>/.spark/layout-edits.json`.
An entry is one surface, a board that holds the whole circuit, and each of its part edits keeps one part with one pin in
one hole at one turn. The library reads the record and gives its text; the top writes it (`edit_layout.save`, through
`store.write_file`). The reader refuses what it does not know (design decision 22), and no file is an empty record.

    read_layout_edits(folder, known_kinds)  ->  LayoutEdits  ->  .parts_of(surface), .joins_of(surface), .with_part(...), .with_join(...), .without(...), .text()
    claim_part_edits(edits, ledger, footprints, check_of, on_claim)  ->  ({part: PlaceHoles}, {part: NotHereResult})
    EditKeepingPartPlacement(placement, edits, rules)  a Strategy of where one part goes: each part edit first, the rest by `placement`
    refused_findings(edits, refused)  ->  {subject: Finding} of each part or join edit a plan did not keep
    scene_edits(part_edits, refused, stopped)  ->  the scene's `edits`
"""

import collections
import json
from collections.abc import Mapping
from pathlib import Path

from spark.core.errors import SparkError
from spark.core.outcomes import PROBLEMS
from spark.core.result import Finding
from spark.layout.footprint import TURNS
from spark.layout.layout_codes import (EDIT_NOT_KEPT_MESSAGE, join_subject, HOLE_UNKNOWN, LAYOUT_RECORD_KEY_UNKNOWN, LAYOUT_RECORD_NEWER,
                                       LAYOUT_RECORD_UNREADABLE, PART_NOT_IN_PLAN, PIN_UNKNOWN)
from spark.layout.placement import NotHereResult, PartPlacement, Place, check_place, claim_place

# --- MVP ---
#: What the fix of `hole_unknown` adds when the hole is on the surface but takes no pin (a rail hole).
NO_PIN_WORDS = "a rail hole takes no pin; "
#: The record's file in a project, and its schema: a key added later keeps it, a key renamed or removed raises it.
RECORD_FILE = Path(".spark") / "layout-edits.json"
SCHEMA = 1
#: The keys the reader knows, at the top, in a surface's entry and in a part edit.
RECORD_KEYS, ENTRY_KEYS, PART_EDIT_KEYS = {"schema", "surfaces"}, {"kind", "record", "parts", "joins"}, {"part", "pin", "hole", "turn"}
#: The keys of a join edit (P1237 L4).
JOIN_EDIT_KEYS = {"ends", "holes"}


class PartEdit(collections.namedtuple("PartEdit", "part pin hole turn")):
    """Value: one part kept by the person, its pin `pin` in hole `hole`, the part turned `turn` degrees. Its `subject` is the part's id."""

    __slots__ = ()

    @property
    def subject(self):
        return self.part


class JoinEdit(collections.namedtuple("JoinEdit", "ends holes")):
    """Value (P1237 L4): one join kept by the person, the join of `ends` (one or two names, as the scene's join has them) held
    through `holes` (a jumper's two holes on a breadboard). It is keyed by its ends as a set, never by its step. Its `subject`
    is the ends joined by " to "."""

    __slots__ = ()

    @property
    def subject(self):
        return join_subject(self.ends)

    def is_of(self, ends):
        """True when `ends` are this join's ends, in either order."""
        return set(ends) == set(self.ends)


#: Value: one surface's entry: its kind, the id of its board's record (None on a breadboard), its PartEdits in order and its
#: JoinEdits in order (none by default, so an entry of the layout record's first form reads the same).
SurfaceEdits = collections.namedtuple("SurfaceEdits", "kind record parts joins", defaults=((),))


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

    def joins_of(self, surface):
        """The JoinEdits of one surface, in the record's order; () when it has none."""
        entry = self.surfaces.get(surface)
        return entry.joins if entry else ()

    def with_surface(self, surface, kind, record):
        """The record with a new entry `surface` of `kind` for the board `record`, holding no part edit."""
        return LayoutEdits(dict(self.surfaces, **{surface: SurfaceEdits(kind, record, (), ())}))

    def with_part(self, surface, kind, edit):
        """The record with `edit` last in its surface's entry, the part's older edit dropped first."""
        entry = self.surfaces.get(surface) or SurfaceEdits(kind, None, (), ())
        parts = tuple(one for one in entry.parts if one.part != edit.part) + (edit,)
        return LayoutEdits(dict(self.surfaces, **{surface: entry._replace(parts=parts)}))

    def with_join(self, surface, kind, edit):
        """The record with the JoinEdit `edit` last in its surface's entry, an older edit of the same ends dropped first."""
        entry = self.surfaces.get(surface) or SurfaceEdits(kind, None, (), ())
        joins = tuple(one for one in entry.joins if not one.is_of(edit.ends)) + (edit,)
        return LayoutEdits(dict(self.surfaces, **{surface: entry._replace(joins=joins)}))

    def without(self, surface, part=None, ends=None):
        """The record without `part`'s edit on `surface`, or without the join edit of `ends` (in either order), or, when both
        are None, without every part and join edit of it. Only what is named goes: a `part` keeps every join edit, and
        `ends` keeps every part edit."""
        entry = self.surfaces.get(surface)
        if entry is None:
            return self
        if part is None and ends is None:
            return LayoutEdits(dict(self.surfaces, **{surface: entry._replace(parts=(), joins=())}))
        parts = tuple(one for one in entry.parts if part is None or one.part != part)
        joins = tuple(one for one in entry.joins if ends is None or not one.is_of(ends))
        return LayoutEdits(dict(self.surfaces, **{surface: entry._replace(parts=parts, joins=joins)}))

    def text(self):
        """The record's text, as the check record's is written: one space of indent, keys sorted, and a newline."""
        surfaces = {surface: dict({"kind": entry.kind, "record": entry.record, "parts": [one._asdict() for one in entry.parts]},
                                  **({"joins": [one._asdict() for one in entry.joins]} if entry.joins else {}))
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
    kind, record, parts, joins = entry.get("kind"), entry.get("record"), entry.get("parts", []), entry.get("joins", [])
    if not isinstance(kind, str) or (known_kinds is not None and kind not in known_kinds):
        raise LayoutRecordError("the entry %s of .spark/layout-edits.json is of kind %r, which this spark does not know", surface, kind, code=LAYOUT_RECORD_UNREADABLE)
    if not (record is None or isinstance(record, str)) or not isinstance(parts, list) or not isinstance(joins, list):
        raise LayoutRecordError("the entry %s of .spark/layout-edits.json holds a value of the wrong type", surface, code=LAYOUT_RECORD_UNREADABLE)
    return SurfaceEdits(kind, record, _part_edits(surface, parts), _join_edits(surface, joins))


def _part_edits(surface, parts):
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
    return tuple(edits)


def _join_edits(surface, joins):
    """The JoinEdits of an entry's `joins`: each an object of `ends` (one or two strings) and `holes` (strings), no two of
    the same ends."""
    edits = []
    for one in joins:
        if not isinstance(one, dict):
            raise LayoutRecordError("a join edit of %s in .spark/layout-edits.json is no object", surface, code=LAYOUT_RECORD_UNREADABLE)
        _refuse_unknown(one, JOIN_EDIT_KEYS)
        ends, holes = one.get("ends"), one.get("holes")
        if (not isinstance(ends, list) or not 1 <= len(ends) <= 2 or not all(isinstance(end, str) for end in ends)
                or not isinstance(holes, list) or not all(isinstance(hole, str) for hole in holes)):
            raise LayoutRecordError("a join edit of %s in .spark/layout-edits.json holds ends or holes of the wrong type", surface, code=LAYOUT_RECORD_UNREADABLE)
        edit = JoinEdit(tuple(ends), tuple(holes))
        if any(earlier.is_of(edit.ends) for earlier in edits):
            raise LayoutRecordError("%s has two join edits on %s in .spark/layout-edits.json", edit.subject, surface, code=LAYOUT_RECORD_UNREADABLE)
        edits.append(edit)
    return tuple(edits)


def _refuse_unknown(found, known):
    unknown = sorted(set(found) - known)
    if unknown:
        raise LayoutRecordError(".spark/layout-edits.json holds the key %s, which this spark does not know", unknown[0], code=LAYOUT_RECORD_KEY_UNKNOWN,
                                key=unknown[0])


def claim_part_edits(edits, ledger, footprints, check_of, on_claim=None):
    """Claim each of `edits` (PartEdits, in the record's order) that the one place check passes, in a plan's `ledger`.
    `footprints` is {part id: Footprint} of the parts the plan holds, and `check_of(part)` gives a part's PlaceRules.
    `on_claim(part, holes)` is called once for each claim, right after it, so what a claim adds to the next edit's check
    (a kept body that the next body keeps a pitch from) is there before that check.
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
            found = NotHereResult(HOLE_UNKNOWN, {"hole": edit.hole, "holes": ledger.surface.hole_words})
        elif holes[edit.hole] not in ledger.surface.pin_holes:
            found = NotHereResult(HOLE_UNKNOWN, {"hole": edit.hole, "holes": NO_PIN_WORDS + ledger.surface.hole_words})
        else:
            place, found = check_place(footprint, Place(edit.pin, holes[edit.hole], edit.turn), ledger, check_of(edit.part))
        if found:
            refused[edit.part] = found
        else:
            claim_place(ledger, edit.part, place)
            claimed[edit.part] = place
            if on_claim:
                on_claim(edit.part, place)
    return claimed, refused


class PlanFootprints(Mapping):
    """Value: {part id: Footprint} of the parts a plan's `catalog` holds, each made when it is first read from `footprints`
    (`of(type)`), but the parts of type `skip` (a kind's parts that no edit may keep)."""

    def __init__(self, catalog, footprints, skip=None):
        self.catalog, self.footprints = catalog, footprints
        self.ids = [part for part, drawn in catalog.items() if drawn.type != skip]

    def __getitem__(self, part):
        if part not in self.ids:
            raise KeyError(part)
        return self.footprints.of(self.catalog[part].type)

    def __iter__(self):
        return iter(self.ids)

    def __len__(self):
        return len(self.ids)


class PartEditRules:
    """
    Strategy: what a kind adds to keeping part edits, the one thing `EditKeepingPartPlacement` asks of it. `footprints` is
    {part id: Footprint} of the parts an edit may keep, `refusal(part)` a NotHereResult for a part the kind never lets an
    edit keep (None by default), `check(part)` the part's PlaceRules, and `placed(part, holes)` the kind's placed part of a
    claim, which also gives the kind what a kept part takes besides its holes.
    """

    footprints = {}

    def refusal(self, part):
        return None

    def check(self, part):
        raise NotImplementedError

    def placed(self, part, holes):
        raise NotImplementedError


class EditKeepingPartPlacement(PartPlacement):
    """
    Strategy (a Decorator of `placement`): each part with a layout edit at its edited place when the place check passes,
    else what `placement` gives. Built for one plan: `reserve_first` claims the edits, then calls the wrapped placement's.
    `rules` is the kind's `PartEditRules`. `refused` is {part id: NotHereResult} for each edit the plan did not keep, with
    its Code and facts.
    """

    def __init__(self, placement, edits, rules):
        self.placement, self.edits, self.rules = placement, tuple(edits), rules
        self.reserved, self.refused = {}, {}

    def reserve_first(self, ledger):
        editable = []
        for edit in self.edits:
            why = self.rules.refusal(edit.part)
            if why is None:
                editable.append(edit)
            else:
                self.refused[edit.part] = why
        _, refused = claim_part_edits(editable, ledger, self.rules.footprints, self.rules.check, self._reserve)
        self.refused.update(refused)
        self.placement.reserve_first(ledger)

    def _reserve(self, part, holes):
        self.reserved[part] = self.rules.placed(part, holes)

    def place(self, part_id, drawn, ledger, after=0, pinned=None):
        kept = self.reserved.pop(part_id, None)
        return kept if kept is not None else self.placement.place(part_id, drawn, ledger, after, pinned)


def refused_findings(edits, refused):
    """{part: Finding}, a problem, in the record's order, for each of `edits` that `refused` ({part: NotHereResult}) holds:
    its Code, `EDIT_NOT_KEPT_MESSAGE` filled with the reason's fix, and that fix."""
    found = {}
    for edit in edits:
        why = refused.get(edit.part)
        if why is not None:
            fix = why.code.fix % why.facts
            found[edit.part] = Finding.of(PROBLEMS, edit.part, why.code, EDIT_NOT_KEPT_MESSAGE % fix, fix)
    return found


def scene_edits(part_edits, refused, stopped):
    """The scene's `edits`: each part edit of the surface in the record's order, with `kept`, false for a part in
    `refused` and null when the plan `stopped`."""
    return [{"part": edit.part, "pin": edit.pin, "hole": edit.hole, "turn": edit.turn,
             "kept": None if stopped else edit.part not in refused} for edit in part_edits]
# --- end MVP ---
