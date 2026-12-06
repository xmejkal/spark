"""
`MovePreview` (P1504): the facts and words the viewer needs to show an edit-layout move on the finished board, before it is kept
(a dry run) or after (a write). One job: from the scene before the edit, the scene after it, `changed` and the two sides' ways, the
`data.preview` of an edit-layout answer. Python writes every sentence and every number; the App draws marks from them and joins none.

    MovePreview(edit, written).of(before, after, changed, ways)
        -> {words, written, pitch, tag_size, parts: [{id, tag, tag_at, turned, before_box, after_box, ghost}], joins: [{step, tag, tag_at, kind, way_before, way_after}]}

`words` is the strip: a word of the layout words for a preview, a kept move or a put-back, then a sentence for the person (P1593) that Python writes
from the edit and the tagged parts and joins: the move, the parts that move to fit and the joins that are rewired. edit-layout's `tell` is for Claude and is not in it. A box is `[x, y, w, h]`
and a way a list of `[x, y]`, in the picture's units. A box is only the fallback of the part's drawing: the App measures the part's own group
(the ghost for the old place, the live part for the new one), which Python cannot, and takes the box where it cannot measure. `ghost` is the part's own group lifted from the picture
before the edit, with its `data-part`, `data-pin` and `data-step` and its `<title>` taken out, so the App draws it as a mark and no pick or step touches it.
A join's `kind` is the one the scene gives it (a jumper, a bridge, a bare-wire), so the App draws a trail as a trail and a jumper as a jumper (P1642),
and the preview's `pitch` is the surface's own gap between two holes (`SurfaceKind.pitch`), in the picture's units, that the marks' widths are shares of. Each tag has its own place, `tag_at` `[x, y]` (the start of its baseline, in the picture's units), at the font size `tag_size`: the tag takes the first place that meets no part,
no way and no tag placed before it and stays in the view (`LabelPlacer`); a join with no way has none. Null when the picture of either side is missing (a run with no --svg, or a plan that stopped).
"""

import collections
import re
from xml.sax.saxutils import escape

from spark.layout import layout_codes as words
from spark.layout.label_placer import Box, Label, LabelPlacer

#: The attributes a ghost loses (they name a part, a pin or a step of the picture, which a mark is not) and the title of a part.
LOST_ATTRIBUTES = re.compile(r' data-(?:part|pin|step)="[^"]*"')
LOST_TITLES = re.compile(r"<title>.*?</title>", re.DOTALL)
#: An opening or closing `g` tag of the picture; a self-closing one has a "/" in its first group.
G_TAG = re.compile(r"<g\b[^>]*?(/?)>|</g>")


def join_keys(scene):
    """{key: join} of a scene's joins: a join is keyed by its ends as a set (P1237 L4), and by its ends and its step when two
    joins of the scene have the same ends."""
    joins = scene["joins"] or ()
    count = collections.Counter(frozenset(join["ends"]) for join in joins)
    return {(frozenset(join["ends"]) if count[frozenset(join["ends"])] == 1 else (frozenset(join["ends"]), join["step"])): join
            for join in joins}


def lifted(svg, part):
    """The group of `part` in picture `svg` (the one with class "part"), with LOST_ATTRIBUTES and LOST_TITLES taken out, else None."""
    pattern = re.compile(r'<g\b[^>]*\bdata-part="%s"[^>]*>' % re.escape(escape(part, {'"': "&quot;"})))
    opening = next((found for found in pattern.finditer(svg) if 'class="part"' in found.group(0)), None)  # a part has a second group, its pad labels
    if opening is None or opening.group(0).endswith("/>"):
        return None
    depth = 1
    for tag in G_TAG.finditer(svg, opening.end()):
        depth += -1 if tag.group(0) == "</g>" else (0 if tag.group(1) else 1)
        if depth == 0:
            return LOST_TITLES.sub("", LOST_ATTRIBUTES.sub("", svg[opening.start():tag.end()]))
    return None


def pitch_of(scene):
    """The gap between two holes' x or y that `scene`'s holes have most often (a breadboard's 9.6, not the 1.6 that a rail's offset leaves
    between two coordinates), or 0 with fewer than two."""
    holes = scene["holes"] or ()
    gaps = collections.Counter()
    for axis in (0, 1):
        values = sorted({hole["at"][axis] for hole in holes})
        gaps.update(round(later - earlier, 1) for earlier, later in zip(values, values[1:]) if later - earlier > 0)
    return gaps.most_common(1)[0][0] if gaps else 0


def box_of(scene, holes):
    """`[x, y, w, h]` round the named `holes` of `scene` (the scene's own `at` of each), half a hole's pitch wider on every side, else None
    when a hole is not in the scene or `holes` is empty."""
    at = {hole["name"]: hole["at"] for hole in scene["holes"] or ()}
    if not holes or any(name not in at for name in holes):
        return None
    xs, ys = [at[name][0] for name in holes], [at[name][1] for name in holes]
    margin = pitch_of(scene) / 2
    return [round(min(xs) - margin, 1), round(min(ys) - margin, 1), round(max(xs) - min(xs) + 2 * margin, 1),
            round(max(ys) - min(ys) + 2 * margin, 1)]


def followers(edit, changed):
    """The rows of `changed["joins"]` that follow `edit` (P1647), the one list that the tell and the strip both count: the joins whose holes moved,
    less the edited join (found by its ends as a subset, as `_joins` does: the person may give one end) and those with an end on the edited part
    (their move is the edit's own). A clear of every part and join has none: all of them move."""
    if edit["clear"] and edit["part"] is None and edit["join"] is None:
        return []
    mine = (edit["part"] or "") + " "  # a join end is named "<part id> <pin>" (`join_subject`)
    return [row for row in changed["joins"] if row["moved"] == "holes" and not row["ends"][0].startswith(mine) and not row["ends"][-1].startswith(mine)
            and not (edit["join"] and set(edit["join"]) <= set(row["ends"]))]


def way_of(points):
    """A way as a list of `[x, y]`, else None."""
    return [list(point) for point in points] if points else None


class PreviewTags:
    """Service (P1591, the tags half): the place of each word tag of a preview (`place`). A part's tag tries above its box's left edge, where the App had it, then below, right
    and left, out a step at a time; a join's tag tries up and right of the middle of its way, then the corners of its other points, out a step at a time. Each takes the first
    place that is in the view and meets no part, no way and no tag placed before it (`LabelPlacer`, the layout's one), the parts' tags first."""

    #: The size of a tag's letters in px, how wide a character of them is (bold, times the size) with the room its halo takes, the space a tag keeps from anything else, the room
    #: round a part's holes box that its own drawing takes, how many steps a tag may move out from its mark, and its distance from the mark in px, above a part and beside a way.
    SIZE, CHARACTER, ROOM, CLEAR, PART_PAD, FARTHEST, ABOVE, BESIDE = 9, 0.62, 3, 1.5, 4, 6, 3, 4

    def __init__(self, pitch):
        """`pitch` is the surface's own gap between two holes, or None: a step is then a tag's size."""
        self.pitch = pitch
        self.step = pitch or self.SIZE

    @classmethod
    def width(cls, words):
        """The width of a tag's words in px."""
        return cls.CHARACTER * cls.SIZE * len(words) + cls.ROOM

    def place(self, parts, joins, after, ways):
        """Give each of `parts` and each of `joins` that has a way its `tag_at`, among the boxes of the parts of the scene `after`, the points of `ways` ({step: points}) and the
        tags before it, inside the `view_box` of `after` (anywhere when it has none)."""
        reach = (self.pitch or 2 * self.BESIDE) / 2
        taken = [self._grown(box_of(after, [pin["hole"] for pin in part["pins"]])) for part in after["parts"] or ()] + [self._grown(one["after_box"]) for one in parts]
        taken += [Box(x - reach, y - reach, x + reach, y + reach) for way in ways.values() for x, y in self._sampled(way)]
        placer, view = LabelPlacer([box for box in taken if box], self.CLEAR), after.get("view_box")
        for one in parts:
            if one["after_box"]:
                one["tag_at"] = self._placed(placer, self._around(one["after_box"], one["tag"]), view)
        for one in joins:
            if one["way_after"]:
                one["tag_at"] = self._placed(placer, self._along(one["way_after"], one["tag"]), view)

    def _grown(self, box):
        """`[x, y, w, h]` as a Box, wider on every side by what a part's own drawing takes (PART_PAD); None for None."""
        return Box(box[0] - self.PART_PAD, box[1] - self.PART_PAD, box[0] + box[2] + self.PART_PAD, box[1] + box[3] + self.PART_PAD) if box else None

    def _sampled(self, way):
        """The points of `way` and one every step between them, as (x, y)."""
        points = []
        for (x1, y1), (x2, y2) in zip(way, way[1:]) if len(way) > 1 else [(way[0], way[0])] if way else ():
            count = max(1, int(max(abs(x2 - x1), abs(y2 - y1)) // self.step))
            points += [(x1 + (x2 - x1) * k / count, y1 + (y2 - y1) * k / count) for k in range(count + 1)]
        return points

    def _label(self, words, x, y):
        return Label(words, True, x, y, self.SIZE, self.width(words))

    def _around(self, box, words):
        x, y, width, height = box
        ascent, text = Label.ASCENT * self.SIZE, self.width(words)
        return [self._label(words, px, py) for away in range(self.FARTHEST + 1) for px, py in (
            (x, y - self.ABOVE - away * self.step), (x, y + height + ascent + self.ABOVE + away * self.step),
            (x + width + self.ABOVE + away * self.step, y + ascent), (x - text - self.ABOVE - away * self.step, y + ascent))]

    def _along(self, way, words):
        middle = way[max(len(way) // 2 - 1, 0):len(way) // 2 + 1]
        centre = ((middle[0][0] + middle[-1][0]) / 2, (middle[0][1] + middle[-1][1]) / 2)
        anchors = [centre] + sorted(self._sampled(way), key=lambda at: abs(at[0] - centre[0]) + abs(at[1] - centre[1]))
        text, ascent = self.width(words), Label.ASCENT * self.SIZE
        return [self._label(words, ax + (away if right else -away - text), ay + (-away if above else away + ascent))
                for away in (self.BESIDE + k * self.step for k in range(self.FARTHEST + 1)) for ax, ay in anchors for right, above in ((1, 1), (1, 0), (0, 1), (0, 0))]

    @staticmethod
    def _in(box, view):
        left, top, width, height = view
        return box.left >= left and box.top >= top and box.right <= left + width and box.bottom <= top + height

    def _placed(self, placer, tries, view):
        """The `[x, y]` of the first of `tries` that is clear and in `view`, else the first try; that tag is taken."""
        inside = [one for one in tries if view is None or self._in(one.box(), view)]
        found = placer.place(inside or tries, tries[0])
        return [round(found.x, 1), round(found.y, 1)]


class MovePreview:
    """Service: the `data.preview` of one edit. `edit` is edit-layout's dict, `written` says whether the edit is kept and `join_noun` is what the
    surface kind calls a join (`SurfaceKind.join_noun`: a breadboard's jumper, a perfboard's trail)."""

    def __init__(self, edit, written, join_noun="jumper"):
        self.edit, self.written, self.join_noun = edit, written, join_noun

    def of(self, before, after, changed, ways, pitch=None):
        """The preview, or None when `before` or `after` has no picture. `ways` is the two sides' {step: points} and `pitch` the surface's
        own gap between two holes (`SurfaceKind.pitch`): the key is left out when it is not given."""
        if not before.get("svg") or not after.get("svg"):
            return None
        parts = [self._part(row, before, after) for row in changed["parts"]]
        joins = self._joins(changed["joins"], before, after, ways)
        nothing = not (parts or joins)  # a kept edit that moved nothing says so (P1597)
        PreviewTags(pitch).place(parts, joins, after, ways[1])
        return {"words": "%s %s" % (self._strip(nothing), self._sentence(parts, joins, changed)), "written": self.written, **({"pitch": pitch} if pitch else {}),
                "tag_size": PreviewTags.SIZE, "parts": parts, "joins": joins}

    def _strip(self, nothing):
        """The strip's own word: a preview's, a kept move's, a kept put-back's, or that a kept edit moved nothing."""
        if not self.written:
            return words.PREVIEW_STRIP
        if nothing and not self.edit["clear"]:  # a put-back keeps its own word
            return words.PREVIEW_NOTHING_MOVED
        return words.PREVIEW_CLEARED if self.edit["clear"] else words.PREVIEW_KEPT

    def _sentence(self, parts, joins, changed):
        """The sentence for the person: what the person asked for, then the parts that move to fit and the joins that follow, in one clause."""
        now = int(self.written)
        fit, joined, two = self._followers(parts, joins, changed, now)
        # the parts and the joins are two sentences when the joins hold two counts after a not drawn one: "B moves to fit. 2 jumpers are rewired, and 1 is not drawn."
        clauses = [". ".join(filter(None, (", and ".join(fit), ", and ".join(joined))))] if two and fit else fit + joined
        return " ".join(part for part in (self._own(parts, joins, changed, now), ", and ".join(clauses) + "." if clauses else "") if part)

    def _own(self, parts, joins, changed, now):
        """The move the person asked for, a put-back, or that the place is the one it already has."""
        edit = self.edit
        ends = next((row["ends"] for row, one in zip(changed["joins"], joins) if one["tag"] in (words.PREVIEW_MOVED, words.PREVIEW_PUT_BACK)), edit["join"])
        if edit["clear"]:
            subject = self._join_name(ends) if edit["join"] else edit["part"] or words.PREVIEW_ALL_SUBJECT
            return words.PREVIEW_BACK[now] % subject
        if edit["join"]:
            if not any(one["tag"] == words.PREVIEW_MOVED for one in joins):
                return words.PREVIEW_STAYS[now] % self._join_name(ends)
            where = words.PREVIEW_THROUGH_PAD if edit.get("through") else words.PREVIEW_TO_HOLES[len(edit["holes"]) > 1]
            return words.PREVIEW_JOIN_MOVE[now] % (self._join_name(ends), where, words.names_list(edit["holes"]))
        moved = next((one for one in parts if one["id"] == edit["part"]), None)
        if moved is None:
            return words.PREVIEW_STAYS[now] % edit["part"]
        row = next(one for one in changed["parts"] if one["id"] == edit["part"])
        # holes, not pin names (a pin has an old name too): a hole of the part that is the edit's before and after is a pin that did not move
        if moved["turned"] and edit["pin"] and any(was == now_hole == edit["hole"] for was, now_hole in zip(row["before"], row["after"])):
            return words.PREVIEW_TURN_IN_PLACE[now] % (edit["part"], edit["turn"], edit["pin"], edit["hole"])
        turned = words.PREVIEW_TURNED % edit["turn"] if moved["turned"] else ""  # the part's own turn changed, whatever it ends at
        return words.PREVIEW_PART_MOVE[now] % (words.PREVIEW_PIN % (edit["part"], edit["pin"]) if edit["pin"] else edit["part"], edit["hole"], turned)

    def _followers(self, parts, joins, changed, now):
        """(the clauses of what moves to fit, the clauses of the joins, whether they are two sentences): the joins that follow (`followers`, the tell's count)
        are rewired, the joins the picture does not draw are not drawn (every one) and the joins re-routed follow; a put-back's parts move to fit `also`."""
        fit = [one["id"] for one in parts if one["tag"] == words.PREVIEW_REPLANNED]
        templates = words.PREVIEW_FIT_ALSO if self.edit["clear"] else words.PREVIEW_FIT
        clauses, joined = [templates[now][len(fit) > 1] % words.names_list(fit)] if fit else [], []
        # a clear of everything puts every join back, so none is "rewired"; a clear of one part leaves the others to follow it
        follow = followers(self.edit, changed)
        for tag in (words.PREVIEW_REWIRED, words.PREVIEW_NOT_DRAWN, words.PREVIEW_REROUTED):
            # a jumper not drawn is counted wherever it is, the joins on the moved part too (P1598); a rewired one only if it follows
            count = sum(1 for one, row in zip(joins, changed["joins"]) if one["tag"] == tag and (tag != words.PREVIEW_REWIRED or row in follow))
            if count and tag == words.PREVIEW_NOT_DRAWN and joined:  # after another count the noun is said once: "2 jumpers are rewired, and 1 is not drawn"
                joined.append(words.PREVIEW_COUNT_ONLY[now][count > 1] % (count, tag))
            elif count:
                joined.append(words.PREVIEW_JOINS[now][count > 1] % (count, self.join_noun, tag))
        two = len(joined) > 1 and any(words.PREVIEW_NOT_DRAWN in one for one in joined)
        return clauses, joined, two

    def _join_name(self, ends):
        """`The jumper x to y` by its two ends, `The jumper at x` by the one the person gave."""
        if len(ends) > 1:
            return words.PREVIEW_JOIN_SUBJECT % (self.join_noun, words.join_subject(ends))
        return words.PREVIEW_JOIN_AT % (self.join_noun, ends[0])

    def _part(self, row, before, after):
        """One changed part: its tag, whether it turned, its box on each side and its ghost."""
        turns = {one["id"]: one["turn"] for one in (before["parts"] or ())}, {one["id"]: one["turn"] for one in (after["parts"] or ())}
        own = self.edit["part"] == row["id"] or self.edit["clear"] and self.edit["part"] is None and self.edit["join"] is None
        ghost = lifted(before["svg"], row["id"]) if row["before"] else None
        return {"id": row["id"], "tag": self._tag(own, words.PREVIEW_MOVED, words.PREVIEW_REPLANNED),
                "turned": row["id"] in turns[0] and turns[0][row["id"]] != turns[1].get(row["id"]),
                "before_box": box_of(before, row["before"]), "after_box": box_of(after, row["after"]), "ghost": ghost}

    def _joins(self, rows, before, after, ways):
        """One entry per changed join: its tag and its way on each side (the step of the join in each scene)."""
        earlier = {join["step"]: join_keys(before).get(key) for key, join in join_keys(after).items()}
        kinds = {join["step"]: join.get("kind") for join in after["joins"] or ()}
        out = []
        for row in rows:
            old = earlier.get(row["step"])
            own = bool(self.edit["join"]) and set(self.edit["join"]) <= set(row["ends"])
            own = own or self.edit["clear"] and self.edit["part"] is None and self.edit["join"] is None
            rewired = words.PREVIEW_REWIRED if row["moved"] == "holes" else words.PREVIEW_REROUTED
            if rewired == words.PREVIEW_REWIRED and not ways[1].get(row["step"], True):  # a key with no points; a surface with no ways of its own has no key
                rewired = words.PREVIEW_NOT_DRAWN
            out.append({"step": row["step"], "tag": self._tag(own, words.PREVIEW_MOVED, rewired), "kind": kinds.get(row["step"]),
                        "way_before": way_of(ways[0].get(old["step"])) if old else None, "way_after": way_of(ways[1].get(row["step"]))})
        return out

    def _tag(self, own, mine, other):
        """`mine` for what the person asked for (`own`), put back for a --clear, else `other`."""
        if own and self.edit["clear"]:
            return words.PREVIEW_PUT_BACK
        return mine if own else other


class HistoryStepPreview(MovePreview):
    """Service (P1629): the `data.preview` of a written undo or redo. The marks are MovePreview's; the strip is the step's word and sentence
    (`strip`, `sentence`), and a part is never "put back": undoing a put-back moves it away from spark's place."""

    def __init__(self, edit, strip, sentence, join_noun="jumper"):
        super().__init__(edit, True, join_noun)
        self.strip, self.sentence = strip, sentence

    def _strip(self, nothing):
        return self.strip

    def _sentence(self, parts, joins, changed):
        return self.sentence

    def _tag(self, own, mine, other):
        return mine if own else other
