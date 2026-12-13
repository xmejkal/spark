"""
The scene of a layout as data (P1499, moved from the breadboard's `BreadboardJsonScene`): `JsonScene` writes one planned
layout as the dict of `surface_kind.SCHEMA`, schema 1, for `show-layout`. It knows no kind of board: the kind hands in
the surface's `{id, kind, record}`, the layout as a `SceneLayout`, the steps, the step that puts each pin in, and the
point of a hole in the picture's units. It imports the layout's `surface_kind` only, so every kind uses it.
"""

import collections

from spark.layout import surface_kind
from spark.layout.layout_codes import MOVES_WITH_WORDS

# --- MVP ---
#: Value: the layout shape the scene reads. `surface` holds the `holes` (each with `name` and `group`, and the point
#: `JsonScene.point` gives); `parts` are each `id`, `rotate`, `holes` {pin: hole} and `covered` (the holes under the
#: body); `joins` are each `kind`, `holes`, `ends` and `step`, and optionally `tight`.
SceneLayout = collections.namedtuple("SceneLayout", "surface parts joins")


#: The words of a pin in its hole and the mark between the parts of a part's words (P1483).
PIN_WORDS, WORDS_SEPARATOR = "%s in %s", " · "
#: A part with more pins than this gives their count in its words, not the list (a dev board's 32 pins would fill a live region).
MANY_PINS = 8


def pin_list(pins):
    """`pins` (each a dict with `pin` and `hole`) as "A in 18b.f, K in 17b.f", or "" when there are none. The scene's
    `words` and `show-layout`'s text both write a part's pins with it."""
    return ", ".join(PIN_WORDS % (pin["pin"], pin["hole"]) for pin in pins)


def part_words(part_id, record, pins):
    """P1483: what a person reads and Claude is told of a picked part: its id, the record's whole name and each pin in its
    hole, joined by a middle dot. A part with no record name has no title (none is invented), one with no pins no list, and one
    with more than `MANY_PINS` pins their count."""
    name = record.get("name") if isinstance(record, dict) else None
    listed = "%d pins" % len(pins) if len(pins) > MANY_PINS else pin_list(pins)
    return WORDS_SEPARATOR.join(item for item in (part_id, name if isinstance(name, str) else "", listed) if item)


class JsonScene:
    """
    Renderer: one planned layout as the scene of schema 1. `render(surface, layout, steps, put_in, all_holes)` gives the
    dict: with a layout of None (the plan stopped), `holes`, `parts` and `joins` are None. With `spotlight` on the Renderer (P1549; the breadboard's and the perfboard's, P1631) each step after the first says what it is about. Only the holes a pin or a
    join takes unless `all_holes`, which lists every hole and marks each hole under a body {"part": ID, "body": true}
    (P1237 L2). `point(hole)` gives a hole's [x, y]; `put_in` is {(part id, pin): the number of the step that puts it in},
    a pin of None for a step that puts in every pin of the part. `family()` makes the scene's family rule once per render (P1893:
    one read of the families file a scene), and the rule gives each part's `FamilyChoice`.
    """

    def __init__(self, point, spotlight=False, family=None):
        self.point = point
        self.spotlight = spotlight
        self.family = family

    def _family(self, part, rule):
        """P1889: a part's `family` key, {"id", "parameters"} and `"assumed": true` for a family that spark chose, and P1893's `sizes` and
        `conventions` (the family's numbers, for the 3D shapes) when the rule gives them, from `family(record,
        attrs)`, the rule this scene's `family()` made (the kind's: `picture_makers.scene_family_of`, the 2D picture's own rule with the
        numbers), or None for a part with none or a kind with no rule."""
        record = getattr(part, "record", None)
        record = record if isinstance(record, dict) else None  # as picture_makers.MadePartPictures does: a broken record is no record
        choice = rule(record, getattr(part, "attrs", None)) if rule else None
        if choice is None:
            return None
        family = {"id": choice.family, "parameters": dict(choice.parameters), **({"assumed": True} if choice.assumed else {})}
        if choice.sizes is not None:
            family["sizes"] = dict(choice.sizes)
        if choice.conventions is not None:
            family["conventions"] = dict(choice.conventions)
        if choice.bands is not None:  # P2037: the band colours by name; the viewer keeps their hexes as looks
            family["bands"] = list(choice.bands)
        return family

    def render(self, surface, layout, steps, put_in, all_holes=False):
        data = {"schema": surface_kind.SCHEMA, "surface": surface, "surfaces": [], "holes": None, "parts": None,
                "joins": None, "steps": [{"number": step.number, "words": step.words} for step in steps.numbered()]}
        if layout:
            data.update(self._layout(layout, put_in, all_holes, self.family() if self.family else None))
            if self.spotlight:
                self._spotlight(data)
        return data

    @staticmethod
    def _spotlight(data):
        """P1549: each step after the first gets `spotlight`, {"holes", "parts"}: the holes of the pins and then of the joins that
        step puts in, and the parts with such a pin (or whose own step it is). A step that opens nothing gets no key. For the App's veil."""
        for step in data["steps"][1:]:
            n = step["number"]
            pins = [(part["id"], pin["hole"]) for part in data["parts"] for pin in part["pins"] if pin["step"] == n]
            holes = list(dict.fromkeys([hole for _, hole in pins] + [hole for join in data["joins"] if join["step"] == n for hole in join["holes"]]))
            parts = list(dict.fromkeys([id_ for id_, _ in pins] + [part["id"] for part in data["parts"] if part["step"] == n]))
            if holes or parts:
                step["spotlight"] = {"holes": holes, "parts": parts}

    @staticmethod
    def _join(join):
        """One join as data. A join with a `tight` (a perfboard's, P1523) lists its pairs, each the join's pad `hole` and the
        other net's pad `beside_hole`; a join with none has no such key."""
        data = {"kind": join.kind, "holes": [hole.name for hole in join.holes], "ends": list(join.ends), "step": join.step}
        if getattr(join, "tight", None) is not None:
            data["tight"] = [{"hole": hole.name, "beside_hole": beside.name} for hole, beside in join.tight]
        return data

    def _layout(self, layout, put_in, all_holes, rule):
        """The holes, parts and joins of one layout: a part's pins first claim their holes, then with `all_holes` the
        holes under each body, then each join's."""
        taken = {}
        for part in layout.parts:
            taken.update({hole.name: {"part": part.id} for hole in part.holes.values()})
        for part in layout.parts if all_holes else ():
            for hole in part.covered:
                taken.setdefault(hole.name, {"part": part.id, "body": True})
        for join in layout.joins:
            for hole in join.holes:
                taken.setdefault(hole.name, {"join": join.step})
        holes = [{"name": hole.name, "group": hole.group, "at": self.point(hole), "taken_by": taken.get(hole.name)}
                 for hole in layout.surface.holes if all_holes or hole.name in taken]
        parts = []
        for part in layout.parts:
            names = dict(getattr(part, "names", ()))  # a part that holds no names keeps its pins' own
            pins = [{"pin": names.get(pin, pin), "hole": hole.name, "step": put_in.get((part.id, pin), put_in.get((part.id, None)))}
                    for pin, hole in part.holes.items()]
            numbers = [number for (id_, _), number in put_in.items() if id_ == part.id]
            words = part_words(part.id, getattr(part, "record", None), pins)
            with_part = getattr(part, "moves_with", None)  # P1646: only a part that has one carries the key, as `spotlight` and `tight` do
            parts.append({"id": part.id, "step": min(numbers, default=None), "turn": part.rotate, "pins": pins,
                          "words": WORDS_SEPARATOR.join([words, MOVES_WITH_WORDS % (part.id, with_part, with_part)]) if with_part else words})
            if with_part:
                parts[-1]["moves_with"] = with_part
            family = self._family(part, rule)  # P1889: only a part with a family carries the key; the viewer says unknown for one with none
            if family:
                parts[-1]["family"] = family
        joins = [self._join(join) for join in layout.joins]
        return {"holes": holes, "parts": parts, "joins": joins}
# --- end MVP ---
