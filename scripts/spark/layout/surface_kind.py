"""
The kind of a board of holes (P1237): a Strategy that reads a project's build, plans its layout as the next build
does, and gives that layout as data, the scene of schema 1. `show-layout` runs a member through `kind_for`; the
breadboard's member is `breadboard.breadboard_kind.BreadboardSurfaceKind`, and a perfboard's comes with it. The library
holds the interface and the one list of the scene's keys, `SCENE_SCHEMA`, and imports the core and the layout only.
"""

import collections

from spark.layout import joins

# --- MVP ---
#: The scene's schema. A key added later keeps it; a key renamed, removed or given another meaning raises it.
SCHEMA = 1


#: Value: one surface of a project as the layout record names it: its `id`, its `kind` (a kind's `name`) and the `record`,
#: the id of the record whose facts the surface is drawn from: on a perfboard the person added it; a breadboard's layout
#: record holds none, and the scene's `surface.record` is the one spark chose (data/breadboards.json, P1892).
SurfaceRef = collections.namedtuple("SurfaceRef", "id kind record")


#: Value: one setting of a kind (P1523): its `name` (the flag is `--NAME`, and P1194's key is `<kind>-NAME`), the `members` it
#: takes, its `default` member and what it `means`. A kind lists its settings in `settings`; `show-layout` and `edit-layout`
#: build a flag for each from every kind's list, so a setting is declared once, here, and no frontend repeats it.
Setting = collections.namedtuple("Setting", "name members default means")


#: Value: what a written edit still needs of the kind's next build: the `notes` that say so, and the `headline` words that its
#: status line adds. Both are empty for a kind that show-layout draws whole.
Rebuild = collections.namedtuple("Rebuild", "notes headline")


class SurfaceKind:
    """
    Strategy: one sort of board of holes, as show-layout reads it. `name` is its `surface.kind` (and the surface id a
    project gives it while it has one surface). `accepts(record)` says whether a part record is a board of this kind, which
    `add-surface` asks of each kind (False unless a kind says so). `read(project, surface)` reads what the kind needs of
    the project for `surface` (a `SurfaceRef`), or raises a SparkError with its Code. `assumptions(plan)` gives what the
    answer rests on that nobody has checked, or None. `plan(project, read, edits)` plans the layout as the next build plans it, keeping the person's moves and
    the part edits of `edits` (a `layout_edits.LayoutEdits`; None reads the project's layout record).
    `scene(read, plan, all_holes, svg)` gives the scene as a dict of `SCENE_SCHEMA`: only the taken holes unless
    `all_holes`, and `view_box` and `svg` only with `svg`; `holes`, `parts` and `joins` are None when the plan stopped.
    `findings(plan)` gives the plan's Findings, and `notes(plan)` the envelope's notes, each a dict with `subject`,
    `code` and `sentence`. `moves_not_kept(plan)` gives the notes that are a move of the person's that the plan did not keep
    (the same dicts; none by default), which `edit-layout` compares: a note of another sort never refuses a move.
    `refused_edits(plan)` gives {part: Finding} of each layout edit the plan did not keep. `join_ways(plan)` gives {step: points} of each join's path where a join's route is more than its holes (none by default), and `rebuild_notes(project)` gives the notes of
    a written edit that the kind's next build has still to draw (none by default).
    `settings` lists the kind's `Setting`s (none by default), and `with_settings(chosen)` gives the kind that plans with
    `chosen`, {setting name: member}, the kind itself when it holds no setting (a kind never ignores a name it has no setting
    for: the caller refuses that first).
    """

    name = None
    settings = ()
    join_edit_argument = "holes"  # the argument of edit-layout that a join edit of this board takes: "holes" or "through" (P1552)
    join_noun = "jumper"  # what the person calls a join of this board (P1593): the strip says "2 jumpers are rewired, and 1 is not drawn"

    def with_settings(self, chosen):
        return self

    @classmethod
    def accepts(cls, record):
        return False

    def read(self, project, surface):
        raise NotImplementedError

    def input_files(self, surface):
        """The files of the project that `read` and `plan` read, as names in the project (P1579): what the scene's `fingerprint` hashes
        besides the layout record. A kind that reads none says (), and its scene never changes with a file."""
        return ()

    def plan(self, project, read, edits=None):
        raise NotImplementedError

    def before_power(self, read):
        """What to check before power, `{items, records}` of the build in `read` (P888), or None for a kind that has none: show-layout's
        answer only, never a scene that an edit repeats."""
        return None

    def scene(self, read, plan, all_holes, svg):
        raise NotImplementedError

    def findings(self, plan):
        raise NotImplementedError

    def notes(self, plan):
        raise NotImplementedError

    def holes_that_may_stand(self, read, plan, asked):
        """[]: a kind with no search for a hole that stands. `edit-layout` plans each name given, in order, for an edit whose hole
        `asked` the board does not hold (P1507, P1566). A kind that searches gives the names, and a kind that does not reads no hole."""
        return []

    def stale(self, project):
        """(notes, next steps), none here: a kind that keeps no file of its own beside the scene. The breadboard's says when its sheet is out of date,
        with the build as the next step (P1966)."""
        return [], []

    def moves_not_kept(self, plan):
        """None: a kind whose notes are no move of the person's that it did not keep."""
        return []

    def join_ways(self, plan):
        """{step: the points of that join's path} of the plan, {} here: a kind whose joins the picture does not draw by their own way. The
        breadboard gives its jumpers' routes, and the perfboard its trails' holes on the back face (P1642), so the preview can mark each
        trail's old and new way. `edit-layout` lists a join whose way differs."""
        return {}

    def join_colors(self, plan):
        """{step: the hex of that join's wire in the picture} of the plan, {} here: a kind whose joins are not wires of their own color. The breadboard gives its
        jumpers' colors, so a preview draws a changed jumper in its own (P1697)."""
        return {}

    def rebuild_notes(self, project):
        """A `Rebuild`, empty here: a written edit of this kind is all that `show-layout` draws. A kind whose next build still
        has to draw the edit (the breadboard's sheet) gives the notes that say so, and `edit-layout` then offers that build."""
        return Rebuild([], "")

    def build_again(self, refused, project):
        """None here. A kind whose layout is read from a build gives, for a SparkError that asks to build again, `(next steps, the fix in the page's
        words)`: show-layout then offers the build with the refusal (P1980)."""
        return None

    def pitch(self, plan):
        """The surface's own gap between two holes, in the picture's units (P1642), None here: a kind that draws a preview gives it, so the preview
        names it once and the App takes no pitch from the holes."""
        return None

    def obstacles(self, plan):
        """The Boxes, in the picture's units, that a preview's tags keep clear of: the true bodies of the plan's parts, their labels or captions and the board's own letters, numbers and signs (P1591, P1668); none here, a kind
        that draws a preview gives them, so tags, labels and captions share one source."""
        return []

    def assumptions(self, plan):
        """None: nothing the answer rests on unchecked."""
        return None

    def refused_edits(self, plan):
        """None refused, for a kind that keeps no layout edit."""
        return {}


_STRING = {"type": "string"}
_NUMBERS = {"type": "array", "items": {"type": "number"}}
_HOLE = {"type": "object", "required": ["name", "group", "at", "taken_by"], "properties": {
    "name": _STRING, "group": _STRING, "at": dict(_NUMBERS, minItems=2, maxItems=2),
    "taken_by": {"type": ["object", "null"], "properties": {"part": _STRING, "join": {"type": "integer"}, "body": {"type": "boolean"}}}}}
_PICTURE = {"type": "object", "required": ["made_by", "likeness", "credit", "missing"], "properties": {
    "made_by": {"type": ["string", "null"]}, "likeness": {"type": ["string", "null"]}, "credit": {"type": ["string", "null"]},
    "missing": {"type": "array", "items": _STRING}}}
_LINK = {"type": "object", "required": ["holes", "ends", "step", "source"], "properties": {
    "holes": {"type": "array", "items": _STRING, "minItems": 2}, "ends": {"type": "array", "items": _STRING, "minItems": 2}, "step": {"type": "integer"}, "source": _STRING}}
_LABEL = {"type": "object", "required": ["words", "named", "box", "leader"], "properties": {
    "words": _STRING, "named": {"type": "boolean"}, "box": dict(_NUMBERS, minItems=4, maxItems=4),
    "leader": {"type": ["array", "null"], "items": dict(_NUMBERS, minItems=2, maxItems=2), "minItems": 2, "maxItems": 2}}}
_FAMILY = {"type": "object", "required": ["id", "parameters"], "properties": {
    "id": _STRING, "parameters": {"type": "object"}, "assumed": {"const": True},
    # P1893: the family's _mm facts (a verified value, else null) and its _mm drawing choices, each a number or a list of numbers
    "sizes": {"type": "object", "additionalProperties": {"type": ["number", "array", "null"], "items": {"type": "number"}}},
    "conventions": {"type": "object", "additionalProperties": {"type": ["number", "array"], "items": {"type": "number"}}},
    "bands": {"type": "array", "items": _STRING}}}  # P2037: a resistor's band colours by name, never a hex
_BODY = {"type": "object", "required": ["made_by", "declines"], "properties": {  # P2037: the maker that answered, null when the part lies flat
    "made_by": {"type": ["string", "null"]},
    "declines": {"type": "array", "items": {"type": "object", "required": ["maker", "reason", "missing"], "properties": {
        "maker": _STRING, "reason": _STRING, "missing": {"type": "array", "items": _STRING}}}},
    # P2037 PR 2: a stored model's facts (never its path or bytes): the id of the record that keeps it (`show-model`'s `part_id`), the file's sha256, its counts and box (mm), where it sits, and what nobody verified
    "model": {"type": "object", "required": ["part_id", "sha256", "bytes", "triangles", "box_mm"], "properties": {
        "part_id": _STRING, "sha256": _STRING, "bytes": {"type": "integer"}, "triangles": {"type": "integer"}, "box_mm": {"type": "object"}}},
    "seat": {"type": "object", "required": ["turn_deg", "lift_mm"], "properties": {"turn_deg": {"type": "number"}, "lift_mm": {"type": "number"}}},
    "not_verified": {"type": "array", "items": {"type": "object", "required": ["name", "words", "value", "origin"], "properties": {
        "name": _STRING, "words": _STRING, "origin": _STRING}}}}}
_MM, _MM_OR_0 = {"type": "number", "exclusiveMinimum": 0}, {"type": "number", "minimum": 0}
_RELIEF = {"type": ["object", "null"], "required": ["channel", "holes", "table", "corner_radius_mm", "words"], "properties": {  # P2037 PR 7a-2: the 3D board's channel, holes and corners
    "channel": {"type": "object", "required": ["y", "width_mm", "mouth_mm", "depth_mm"], "properties": {
        "y": {"type": "number"}, "width_mm": _MM, "mouth_mm": _MM, "depth_mm": _MM}},
    "holes": {"type": "object", "required": ["at", "mouth_mm", "inside_mm", "funnel_mm", "depth_mm"], "properties": {
        "at": {"type": "array", "items": dict(_NUMBERS, minItems=2, maxItems=2)}, "mouth_mm": _MM, "inside_mm": _MM, "funnel_mm": _MM_OR_0, "depth_mm": _MM}},
    "table": dict(_NUMBERS, minItems=4, maxItems=4), "corner_radius_mm": _MM_OR_0, "words": {"type": ["string", "null"]}}}
_PART = {"type": "object", "required": ["id", "step", "turn", "pins"], "properties": {
    "id": _STRING, "step": {"type": ["integer", "null"]}, "turn": {"type": "integer"},
    "words": _STRING, "moves_with": _STRING, "family": _FAMILY, "body": _BODY, "picture": _PICTURE, "links": {"type": "array", "items": _LINK}, "label": _LABEL, "pins": {"type": "array", "items": {"type": "object", "required": ["pin", "hole", "step"],
                                        "properties": {"pin": _STRING, "hole": _STRING,
                                                       "step": {"type": ["integer", "null"]}}}}}}
_JOIN = {"type": "object", "required": ["kind", "holes", "ends", "step"], "properties": {
    "kind": {"enum": list(joins.KINDS)}, "holes": {"type": "array", "items": _STRING},
    "ends": {"type": "array", "items": _STRING, "minItems": 1, "maxItems": 2}, "step": {"type": "integer"},
    "tight": {"type": "array", "items": {"type": "object", "required": ["hole", "beside_hole"],
                                         "properties": {"hole": _STRING, "beside_hole": _STRING}}},
    "allowed_holes": {"type": "array", "items": {"type": "array", "items": _STRING}},
    "off_board_pieces": {"type": "integer", "minimum": 0, "description": "A breadboard join's drawn wire: how many of its pieces lie past the board's edge (0 when it runs inside or is not drawn, P2029). A wire runs past the edge only where no way inside the board's outline is free."}}}
_STEP = {"type": "object", "required": ["number", "words"], "properties": {"number": {"type": "integer"}, "words": _STRING,
         "holes": {"type": ["string", "null"]},
         "from": {"type": ["string", "null"]}, "to": {"type": ["string", "null"]},  # P1267 PR 2: a step's jumper holes, as its words say them
         "spotlight": {"type": "object", "required": ["holes", "parts"], "properties": {
             "holes": {"type": "array", "items": _STRING}, "parts": {"type": "array", "items": _STRING}}}}}
_EDIT = {"type": "object", "required": ["part", "pin", "hole", "turn", "kept"], "properties": {
    "part": _STRING, "pin": _STRING, "hole": _STRING, "turn": {"type": "integer"}, "kept": {"type": ["boolean", "null"]}}}

_JOIN_EDIT = {"type": "object", "required": ["ends", "holes", "kept"], "properties": {
    "ends": {"type": "array", "items": _STRING, "minItems": 1, "maxItems": 2}, "holes": {"type": "array", "items": _STRING},
    "kept": {"type": ["boolean", "null"]}}}

#: The one list of the scene's keys, schema 1, as a JSON Schema: `data` of show-layout, and its `data_keys` in this
#: order (docs/guide/agents/layout.md says what each holds). `view_box`, `svg` and `undrawn` (P1717) come only with `--svg`, `fingerprint` only on an answer with no findings. `edits` came
#: with the layout record (P1237 L3), `join_edits` with its join edits (L4), and a join's optional `tight` with P1523, a breadboard join's optional `allowed_holes` with P1746, a part's optional `words` with P1483, a part's optional `picture` with P1450 L4 (only with `--svg`), a step's optional `spotlight` with P1549, a breadboard step's optional `holes` with P1267 (its `words` end with them), a part's optional `moves_with` with P1646, a part's optional `links` with P1540, a part's optional `label` with P1537 (a perfboard's, only with `--svg`), a surface's optional `thickness_mm` with P1891, a surface's optional `outline` with P1892 and `relief` with P2037 (only with `--svg`), a part's optional `family` with P1889 (`assumed` only for a family spark chose), a family's optional `sizes` and `conventions` with P1893, a part's optional `body` (a breadboard's), a family's optional `bands`, and `body_notes`, `picture_note` and `flat_note` (only with `--svg`) with P2037 (a body's optional `model`, `seat` and `not_verified` with its PR 2), `fingerprint` and `history` with P1579, `before_power` with P888 and `finished_words` with P1854 (both show-layout only), so the schema stays 1.
SCENE_SCHEMA = {
    "type": "object",
    "required": ["schema", "surface", "surfaces", "holes", "parts", "joins", "steps", "edits", "join_edits"],
    "properties": {
        "schema": {"const": SCHEMA},
        "surface": {"type": "object", "required": ["id", "kind", "record"],
                    "properties": {"id": _STRING, "kind": _STRING, "record": {"type": ["string", "null"]},
                                   "title": {"type": ["string", "null"]},  # optional: the board's name for a person (P1545)
                                   "thickness_mm": {"type": ["number", "null"], "exclusiveMinimum": 0},  # optional: the board's thickness in mm, null with no record (P1891)
                                   "outline": dict(_NUMBERS, type=["array", "null"], minItems=4, maxItems=4),  # optional, only with --svg: the body in px (P1892)
                                   "relief": _RELIEF}},  # optional, only with --svg: null for a record with no relief facts (P2037)
        "surfaces": {"type": "array", "items": _STRING},
        "holes": {"type": ["array", "null"], "items": _HOLE},
        "parts": {"type": ["array", "null"], "items": _PART},
        "joins": {"type": ["array", "null"], "items": _JOIN},
        "steps": {"type": "array", "items": _STEP},
        "edits": {"type": "array", "items": _EDIT},
        "join_edits": {"type": "array", "items": _JOIN_EDIT},
        "view_box": dict(_NUMBERS, type=["array", "null"], minItems=4, maxItems=4),
        "svg": {"type": ["string", "null"]},
        "undrawn": {"type": ["string", "null"]},  # P1717: with `svg`, the one sentence for the jumpers not drawn, or null
        "picture_note": {"type": ["string", "null"]},  # P2037: with `svg`, the note under a breadboard's picture in one sentence, for the 3D view
        "body_notes": {"type": ["array", "null"], "items": {"type": "object", "required": ["words", "parts"], "properties": {  # P2037: with `svg`
            "words": _STRING, "parts": {"type": "array", "items": _STRING}}}},
        "flat_note": {"type": ["string", "null"]},  # P2037: with `svg`, the words for a part whose model is not shown, `{parts}` once
        "fingerprint": _STRING,
        "before_power": {"type": "object", "required": ["items", "records"], "properties": {  # P888
            "items": {"type": "array", "items": {"type": "object", "required": ["kind", "subject", "pin", "record", "said", "users"], "properties": {
                "kind": _STRING, "subject": _STRING, "pin": {"type": ["string", "null"]}, "record": {"type": ["string", "null"]},
                "said": {"type": ["string", "null"]}, "users": {"type": "array", "items": _STRING}}}},
            "records": {"type": "array", "items": _STRING}}},
        "history": {"type": "object", "required": ["last", "redo_last", "undo", "redo"], "properties": {  # redo_last: P1629
            "last": {"type": ["string", "null"]}, "redo_last": {"type": ["string", "null"]}, "undo": {"type": "integer"}, "redo": {"type": "integer"}}},
        "finished_words": _STRING,  # P1854: show-layout only, on a board of more than one step, no finding and nothing dropped or out of date
    },
}
# --- end MVP ---
