"""
The layout record (P1237 L3, design row 11): a person's layout edits of a project, in `<project>/.spark/layout-edits.json`.
An entry is one surface, a board that holds the whole circuit, and each of its part edits keeps one part with one pin in
one hole at one turn. The library reads the record and gives its text; the top writes it (`edit_layout.save`, through
`store.write_file`). The reader refuses what it does not know (design decision 22), and no file is an empty record.

    read_layout_edits(folder, known_kinds)  ->  LayoutEdits  ->  .history (EditHistory, P1485), .state_of(surface), .with_state(...),   .parts_of(surface), .joins_of(surface), .with_part(...), .with_join(...), .without(...), .text()
    claim_part_edits(edits, ledger, footprints, check_of, on_claim)  ->  ({part: PlaceHoles}, {part: NotHereResult})
    EditKeepingPartPlacement(placement, edits, rules)  a Strategy of where one part goes: each part edit first, the rest by `placement`
    EditKeepingJoinRouter(router, edits, rules)  a Strategy of the plan's joins: each join edit held first, the rest by `router`, a join that
                                                 ends in a held hole routed round it
    refused_findings(edits, refused)  ->  {subject: Finding} of each part or join edit a plan did not keep
    scene_edits(part_edits, refused, stopped)  ->  the scene's `edits`
    scene_join_edits(join_edits, refused, stopped)  ->  the scene's `join_edits`
"""

import collections
import json
from collections.abc import Mapping
from pathlib import Path

from platform_base.core.errors import SparkError
from platform_base.core.outcomes import PROBLEMS
from platform_base.core.result import Finding
from platform_base.core.text_guards import flat_line, printable
from spark.layout.footprint import TURNS
from spark.layout.layout_codes import (EDIT_NOT_KEPT_MESSAGE, ON_PAGE, JOIN_NOT_IN_PLAN, LAST_WORDS, REDO_LAST_WORDS, join_subject, HOLE_UNKNOWN, LAYOUT_RECORD_KEY_UNKNOWN,
                                       LAYOUT_RECORD_NEWER, LAYOUT_RECORD_UNREADABLE, PART_NOT_IN_PLAN, PIN_UNKNOWN, label_words)
from spark.layout.joins import JoinRouter
from spark.layout.placement import NotHereResult, PartPlacement, Place, check_place, claim_place

# --- MVP ---
#: What the fix of `hole_unknown` adds when the hole is on the surface but takes no pin (a rail hole).
NO_PIN_WORDS = "a rail hole takes no pin; "
#: The record's file in a project, and its schema: a key added later keeps it, a key renamed or removed raises it.
RECORD_FILE = Path(".spark") / "layout-edits.json"
SCHEMA = 1
#: The keys the reader knows, at the top, in a surface's entry and in a part edit.
RECORD_KEYS, ENTRY_KEYS, PART_EDIT_KEYS = {"schema", "surfaces", "history"}, {"kind", "record", "parts", "joins"}, {"part", "pin", "hole", "turn"}
#: The keys of a join edit (P1237 L4).
JOIN_EDIT_KEYS = {"ends", "holes"}

#: The most rows a surface keeps on each side: the oldest drops.
HISTORY_DEPTH = 20
#: The keys of a label, those of edit-layout's `edit` but the surface, and the keys of a surface's stacks.
LABEL_KEYS, STACK_KEYS = ("part", "pin", "hole", "turn", "join", "holes", "through", "clear"), ("past", "future")


class EditHistory:
    """Value: {surface id: (past rows, future rows)}, each a tuple of row dicts. Each change gives a new EditHistory."""

    def __init__(self, stacks=None):
        self.stacks = {surface: (tuple(past)[-HISTORY_DEPTH:], tuple(future)[-HISTORY_DEPTH:])
                       for surface, (past, future) in (stacks or {}).items() if past or future}

    def __eq__(self, other):
        return isinstance(other, EditHistory) and self.stacks == other.stacks

    def __bool__(self):
        return bool(self.stacks)

    @staticmethod
    def label_of(edit):
        """The label of edit-layout's `edit`: the keys of its form (a put-back's part or join and `clear`, a join move's join and holes, a
        part move's part, pin, hole and turn), none that is None."""
        keys = ("part", "join", "clear") if edit.get("clear") else ("join", "holes", "through") if edit.get("join") else ("part", "pin", "hole", "turn")
        return {key: edit[key] for key in keys if edit.get(key) is not None}

    @staticmethod
    def words_of(label):
        """The words of a label, ids and holes only, through `printable`."""
        return printable(label_words(label))

    def _with(self, surface, past, future):
        return EditHistory(dict(self.stacks, **{surface: (past, future)}))

    def kept(self, surface, label, before, after):
        """The history after a kept edit `label` that took the surface from state `before` to state `after`: `before` is the newest
        row to undo and the redo side is dropped. The same history when the edit changed nothing."""
        if before == after:
            return self
        past, _ = self.stacks.get(surface, ((), ()))
        return self._with(surface, past + ({"label": label, "state": before},), ())

    def undone(self, surface, now):
        """(the row to restore, the history after the undo) or None with no row to undo. The undo moves the row to the redo
        side with `now`, the surface's state as it stands, so a redo puts it back."""
        past, future = self.stacks.get(surface, ((), ()))
        if not past:
            return None
        row = past[-1]
        return row, self._with(surface, past[:-1], future + ({"label": row["label"], "state": now},))

    def redone(self, surface, now):
        """The same of a redo: the newest row of the redo side, moved back to the undo side with `now`."""
        past, future = self.stacks.get(surface, ((), ()))
        if not future:
            return None
        row = future[-1]
        return row, self._with(surface, past + ({"label": row["label"], "state": now},), future[:-1])

    def counts(self, surface):
        """The history block of an answer: `last`, the words of the newest edit that can be undone (None with none), `redo_last`, the words of
        the edit a redo brings back (None with none), and how many edits `undo` and `redo` hold."""
        past, future = self.stacks.get(surface, ((), ()))
        return {"last": printable(LAST_WORDS % label_words(past[-1]["label"])) if past else None,
                "redo_last": printable(REDO_LAST_WORDS % label_words(future[-1]["label"])) if future else None, "undo": len(past), "redo": len(future)}

    def to_json(self):
        """The history as the record writes it: {surface: {"past": rows, "future": rows}}, an empty side left out."""
        return {surface: {key: list(rows) for key, rows in zip(STACK_KEYS, stack) if rows} for surface, stack in self.stacks.items()}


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


#: `LayoutEdits.source` of a record built, not read: `edit_layout.save` has no text to compare the file with.
NOT_READ = object()


class LayoutEdits:
    """Value: the record, {surface id: SurfaceEdits}. Each change gives a new LayoutEdits. `source` is the file's text as
    `read_layout_edits` read it (None: no file), which every change keeps, so a save can tell that another run wrote since (P1608)."""

    def __init__(self, surfaces, history=None, source=NOT_READ):
        self.surfaces = dict(surfaces)
        self.history = history or EditHistory()
        self.source = source

    def __eq__(self, other):
        return isinstance(other, LayoutEdits) and self.surfaces == other.surfaces and self.history == other.history

    def _of(self, surfaces):
        return LayoutEdits(surfaces, self.history, self.source)

    def with_history(self, history):
        """The record with `history` (P1485), its surfaces as they are."""
        return LayoutEdits(self.surfaces, history, self.source)

    def state_of(self, surface):
        """The state of one surface that a history row keeps (P1485): {"parts": [...], "joins": [...]}, each edit as the record writes it,
        "joins" left out when it has none. {"parts": []} for a surface with no entry."""
        entry = self.surfaces.get(surface)
        parts, joins = (entry.parts, entry.joins) if entry else ((), ())
        return dict({"parts": [dict(one._asdict()) for one in parts]},
                    **({"joins": [{"ends": list(one.ends), "holes": list(one.holes)} for one in joins]} if joins else {}))

    def with_state(self, surface, kind, state):
        """The record with `surface`'s parts and joins put back to `state` (a history row's), its kind and board record kept, a new
        entry of `kind` when it has none."""
        entry = self.surfaces.get(surface) or SurfaceEdits(kind, None, (), ())
        return self._of(dict(self.surfaces, **{surface: entry._replace(parts=_part_edits(surface, state["parts"]),
                                                                          joins=_join_edits(surface, state.get("joins", [])))}))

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
        return self._of(dict(self.surfaces, **{surface: SurfaceEdits(kind, record, (), ())}))

    def with_part(self, surface, kind, edit):
        """The record with `edit` last in its surface's entry, the part's older edit dropped first."""
        entry = self.surfaces.get(surface) or SurfaceEdits(kind, None, (), ())
        parts = tuple(one for one in entry.parts if one.part != edit.part) + (edit,)
        return self._of(dict(self.surfaces, **{surface: entry._replace(parts=parts)}))

    def with_join(self, surface, kind, edit):
        """The record with the JoinEdit `edit` last in its surface's entry, an older edit of the same ends dropped first."""
        entry = self.surfaces.get(surface) or SurfaceEdits(kind, None, (), ())
        joins = tuple(one for one in entry.joins if not one.is_of(edit.ends)) + (edit,)
        return self._of(dict(self.surfaces, **{surface: entry._replace(joins=joins)}))

    def without(self, surface, part=None, ends=None):
        """The record without `part`'s edit on `surface`, or without the join edit of `ends` (in either order), or, when both
        are None, without every part and join edit of it. Only what is named goes: a `part` keeps every join edit, and
        `ends` keeps every part edit."""
        entry = self.surfaces.get(surface)
        if entry is None:
            return self
        if part is None and ends is None:
            return self._of(dict(self.surfaces, **{surface: entry._replace(parts=(), joins=())}))
        parts = tuple(one for one in entry.parts if part is None or one.part != part)
        joins = tuple(one for one in entry.joins if ends is None or not one.is_of(ends))
        return self._of(dict(self.surfaces, **{surface: entry._replace(parts=parts, joins=joins)}))

    def text(self):
        """The record's text, as the check record's is written: one space of indent, keys sorted, and a newline."""
        surfaces = {surface: dict({"kind": entry.kind, "record": entry.record, "parts": [one._asdict() for one in entry.parts]},
                                  **({"joins": [one._asdict() for one in entry.joins]} if entry.joins else {}))
                    for surface, entry in self.surfaces.items()}
        record = dict({"schema": SCHEMA, "surfaces": surfaces}, **({"history": self.history.to_json()} if self.history else {}))
        return json.dumps(record, indent=1, sort_keys=True, ensure_ascii=False) + "\n"


def read_layout_edits(folder, known_kinds=None):
    """The LayoutEdits of the record in project `folder`, empty when there is no file, or a LayoutRecordError. `known_kinds`
    holds the kind names the caller knows: an entry of another kind is unreadable. None accepts any kind name, for a
    reader that keeps to its own entry (the breadboard build) and leaves an entry of another kind to the top."""
    path = Path(folder) / RECORD_FILE
    if not path.is_file():
        return LayoutEdits({}, source=None)
    try:
        text = path.read_text(encoding="utf-8")
        record = json.loads(text)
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
    return LayoutEdits({surface: _entry(surface, entry, known_kinds) for surface, entry in surfaces.items()}, _history(record.get("history", {})), text)


def _history(found):
    """The EditHistory of the record's `history` (P1485): {surface: {"past": rows, "future": rows}}, each row {"label", "state"} with the
    state's parts and joins read as the entry's are. The newest HISTORY_DEPTH rows of a side stay."""
    if not isinstance(found, dict):
        raise LayoutRecordError("the history of .spark/layout-edits.json is no object", code=LAYOUT_RECORD_UNREADABLE)
    stacks = {}
    for surface, stack in found.items():
        if not isinstance(stack, dict):
            raise LayoutRecordError("the history of %s in .spark/layout-edits.json is no object", surface, code=LAYOUT_RECORD_UNREADABLE)
        _refuse_unknown(stack, set(STACK_KEYS))
        stacks[surface] = tuple(tuple(_row(surface, row) for row in _rows(surface, stack.get(key, []))) for key in STACK_KEYS)
    return EditHistory(stacks)


def _rows(surface, rows):
    if not isinstance(rows, list):
        raise LayoutRecordError("a history of %s in .spark/layout-edits.json is no list", surface, code=LAYOUT_RECORD_UNREADABLE)
    return rows


def _row(surface, row):
    if not isinstance(row, dict) or set(row) != {"label", "state"}:
        raise LayoutRecordError("a history row of %s in .spark/layout-edits.json is no object of a label and a state", surface, code=LAYOUT_RECORD_UNREADABLE)
    label, state = row["label"], row["state"]
    if not isinstance(label, dict) or not isinstance(state, dict) or not isinstance(state.get("parts"), list) or not isinstance(state.get("joins", []), list):
        raise LayoutRecordError("a history row of %s in .spark/layout-edits.json holds a value of the wrong type", surface, code=LAYOUT_RECORD_UNREADABLE)
    _refuse_unknown(label, set(LABEL_KEYS))
    _refuse_unknown(state, {"parts", "joins"})
    if not _label_is_typed(label):
        raise LayoutRecordError("a history label of %s in .spark/layout-edits.json holds a value of the wrong type", surface, code=LAYOUT_RECORD_UNREADABLE)
    held = LayoutEdits({}).with_state(surface, "", state)  # the parts and joins read as an entry's are
    return {"label": label, "state": held.state_of(surface)}


def _label_is_typed(label):
    texts = all(isinstance(label.get(key, ""), str) for key in ("part", "pin", "hole", "through"))
    lists = all(isinstance(label.get(key, []), list) and all(isinstance(one, str) for one in label.get(key, [])) for key in ("join", "holes"))
    return texts and lists and type(label.get("turn", 0)) is int and type(label.get("clear", True)) is bool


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
        elif not footprint.holds(edit.pin):
            found = NotHereResult(PIN_UNKNOWN, {"pin": edit.pin, "pins": ", ".join(footprint.pins)})
        elif edit.hole not in holes:
            found = NotHereResult(HOLE_UNKNOWN, {"hole": edit.hole, "holes": ledger.surface.hole_words})
        elif holes[edit.hole] not in ledger.surface.pin_holes:
            found = NotHereResult(HOLE_UNKNOWN, {"hole": edit.hole, "holes": NO_PIN_WORDS + ledger.surface.hole_words})
        else:
            place, found = check_place(footprint, Place(footprint.surface_pin(edit.pin), holes[edit.hole], edit.turn), ledger, check_of(edit.part))
        if found:
            refused[edit.part] = found
        else:
            claim_place(ledger, edit.part, place, footprint)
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


class NamedFootprints(Mapping):
    """Value: {part id: Footprint} of `plan_footprints` (`PlanFootprints`), each one that knows its part's record pin names
    (`Footprint.named`, from the part's `drawn.person_names()` in `catalog`, P1482), so an edit says `K` and the plan places `C`."""

    def __init__(self, plan_footprints, catalog):
        self.plan_footprints, self.catalog = plan_footprints, catalog

    def __getitem__(self, part):
        return self.plan_footprints[part].named(self.catalog[part].person_names())

    def __iter__(self):
        return iter(self.plan_footprints)

    def __len__(self):
        return len(self.plan_footprints)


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


class JoinEditRules:
    """
    Strategy (P1237 L4): what a kind adds to keeping join edits, the two things `EditKeepingJoinRouter` asks of it, and
    `matches`, which compares the ends of an edit and of a wanted join as sets (a kind may say otherwise).
    `hold(edit, join, ledger)` gives the wanted `join` through the holes of `edit`, claimed in `ledger`, or a
    NotHereResult with its Code and facts when the kind refuses it (nothing is claimed then).
    `reroute(join, held, ledger)` gives `join` with each hole whose name is in `held` replaced by a free hole of the same
    group, claimed in `ledger`, or raises a LayoutError when its group has none.
    `rest(join, held)` gives what is left of the wanted `join` once `held` took its place, to be routed with the others, or None
    (the breadboard's: a held jumper leaves nothing, P1552).
    """

    def matches(self, edit, join):
        return edit.is_of(join.ends)

    def hold(self, edit, join, ledger):
        raise NotImplementedError

    def reroute(self, join, held, ledger):
        raise NotImplementedError

    def rest(self, join, held):
        return None


class EditKeepingJoinRouter(JoinRouter):
    """
    Strategy (a Decorator of `router`, P1237 L4): each join with a layout edit held through the edit's holes when the kind's
    rules hold it, else what `router` gives. Built for one plan: `route` works in four steps, in this order.
    1. Each edit, in the record's order, takes the first wanted join of its ends that no edit holds: with none, the plan has
       no such join (join_not_in_plan); a hole the surface lacks is hole_unknown; else `rules.hold`, which claims its holes.
    2. `router` routes the wanted joins that no edit holds, and the `rules.rest` of each held one, in a ledger that holds the held holes.
    3. The answer's holes that the ledger lacks are claimed, so no join takes a hole twice.
    4. Each join of the answer that ends in a held hole is rerouted (`rules.reroute`) to a free hole of the same group.
    The answer is in `wanted`'s order, a held join where its wanted one was. `refused` is {edit subject: NotHereResult} for each
    edit the plan did not keep. `rules` is the kind's `JoinEditRules`.
    """

    def __init__(self, router, edits, rules):
        self.router, self.edits, self.rules = router, tuple(edits), rules
        self.refused = {}

    def route(self, wanted, ledger):
        held, rest = self._hold_edits(list(wanted), ledger)
        routed = list(self.router.route([join for index, join in rest], ledger))
        taken = {hole.name for join in held.values() for hole in join.holes}
        for join in routed:
            for hole in join.holes:
                if ledger.is_free(hole):
                    ledger.claim(hole, join_subject(join.ends))
        routed = [self.rules.reroute(join, taken, ledger) if taken & {hole.name for hole in join.holes} else join for join in routed]
        fresh = iter(routed)
        answer = [held[index] if index in held else next(fresh, None) for index in range(len(wanted))]
        return [join for join in answer if join is not None] + list(fresh)

    def _hold_edits(self, wanted, ledger):
        """({index in wanted: the held join}, [(index, join)] of the wanted joins no edit holds, then the rest of each held one)."""
        held, names, left = {}, {hole.name for hole in ledger.surface.holes}, []
        for edit in self.edits:
            index = next((i for i, join in enumerate(wanted) if i not in held and self.rules.matches(edit, join)), None)
            unknown = next((name for name in edit.holes if name not in names), None)
            if index is None:
                self.refused[edit.subject] = NotHereResult(JOIN_NOT_IN_PLAN, {
                    "ends": edit.subject, "joins": ", ".join(join_subject(join.ends) for join in wanted)})
            elif unknown is not None:
                self.refused[edit.subject] = NotHereResult(HOLE_UNKNOWN, {"hole": unknown, "holes": ledger.surface.hole_words})
            else:
                found = self.rules.hold(edit, wanted[index], ledger)
                if isinstance(found, NotHereResult):
                    self.refused[edit.subject] = found
                else:
                    held[index] = found
                    left.append(self.rules.rest(wanted[index], found))
        rest = [(index, join) for index, join in enumerate(wanted) if index not in held]
        return held, rest + [(len(wanted) + number, join) for number, join in enumerate(left) if join is not None]


def _on_page(page, facts):
    """The (sentence, fix) of `page`, an `ON_PAGE` pair, filled with `facts`; None when there is no pair or a fact it names is missing (the chat words stand)."""
    try:
        return (page[0] % facts, page[1] % facts) if page else None
    except KeyError:
        return None


def refused_findings(edits, refused):
    """{subject: Finding}, a problem, in the record's order, for each of `edits` (part and join edits) that `refused`
    ({subject: NotHereResult}) holds: its Code, `EDIT_NOT_KEPT_MESSAGE` filled with the reason's fix, and that fix."""
    found = {}
    for edit in edits:
        why = refused.get(edit.subject)
        if why is not None:
            fix = why.code.fix % why.facts
            found[edit.subject] = Finding.of(PROBLEMS, edit.subject, why.code, flat_line(EDIT_NOT_KEPT_MESSAGE, fix), fix)._replace(
                on_page=_on_page(ON_PAGE.get(why.code), why.facts))
    return found


def scene_edits(part_edits, refused, stopped):
    """The scene's `edits`: each part edit of the surface in the record's order, with `kept`, false for a part in
    `refused` and null when the plan `stopped`."""
    return [{"part": edit.part, "pin": edit.pin, "hole": edit.hole, "turn": edit.turn,
             "kept": None if stopped else edit.part not in refused} for edit in part_edits]


def scene_join_edits(join_edits, refused, stopped):
    """The scene's `join_edits` (P1237 L4): each join edit of the surface in the record's order, `ends` and `holes` as the record
    has them, with `kept`, false for a join in `refused` (by subject) and null when the plan `stopped`."""
    return [{"ends": list(edit.ends), "holes": list(edit.holes), "kept": None if stopped else edit.subject not in refused}
            for edit in join_edits]
# --- end MVP ---
