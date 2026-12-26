"""
`MovePreview` (P1504): the facts and words the viewer needs to show an edit-layout move on the finished board, before it is kept
(a dry run) or after (a write). One job: from the scene before the edit, the scene after it, `changed` and the two sides' ways, the
`data.preview` of an edit-layout answer. Python writes every sentence and every number; the App draws marks from them and joins none.

    MovePreview(edit, written).of(before, after, changed, ways)
        -> {words, written, pitch, tag_size, parts: [{id, tag, tag_at, tag_extent, turned, before_box, after_box, arrow, ghost, rank, subject, words, because}],
            joins: [{step, tag, tag_at, tag_extent, kind, color, moved, way_before, way_after, rank, subject, words, because, parts}], groups: [{words, members: [{part} | {step}]}]}

`words` is the strip: a word of the layout words for a preview, a kept move or a put-back, then a sentence for the person (P1593) that Python writes
from the edit and the tagged parts and joins: the move, the parts that move to fit and the joins that are rewired. edit-layout's `tell` is for Claude and is not in it. A box is `[x, y, w, h]`
and a way a list of `[x, y]`, in the picture's units. A box is only the fallback of the part's drawing: the App measures the part's own group
(the ghost for the old place, the live part for the new one), which Python cannot, and takes the box where it cannot measure. `ghost` is the part's own group lifted from the picture
before the edit, with its `data-part`, `data-pin` and `data-step` and its `<title>` taken out, so the App draws it as a mark and no pick or step touches it.
`arrow` is `[[x, y], [x, y]]`, along the line between the centres of the old and the new box, from the edge of one to the edge of the other (P1697, C7), null when either box is missing, the boxes overlap or the arrow is less than `MIN_ARROW` apart,
and null for a part moved to fit (P1705: its ghost and outline show both places). `ghost` is null for a part whose old box is wider than `GHOST_PITCHES` of the surface's pitch:
the App draws its `before_box` as an outline alone. `rank`, `subject` (the part's id or the join's ends, the change list's label), `words`, `because`, a join's `parts` and the preview's `groups` are the change list's (`ChangeList`).
A join's `color` is the hex of its wire in the picture (`SurfaceKind.join_colors`, null where the surface has none) and `moved` says `[first end, last end]` of its new way: true for an end
that is neither end of the old way (both when it has no old way, none when it has no new way), so the App rings a moved end and compares no point. A join's `kind` is the one the scene gives it (a jumper, a bridge, a bare-wire), so the App draws a trail as a trail and a jumper as a jumper (P1642),
and the preview's `pitch` is the surface's own gap between two holes (`SurfaceKind.pitch`), in the picture's units, that the marks' widths are shares of. The word drawn on the board is the change's `subject` (the list button's name; `tag` stays the change's kind, the strip's count). Each tag has its own place, `tag_at` `[x, y]` (the start of its baseline, in the picture's units), at the font size `tag_size`, and `tag_extent` `[width, height]` (the size of its words, which the viewer pads into a pill): the tag takes the first place that meets no part (its body, label or caption), no letter, number or sign of the board (P1668; when none is clear, the one that covers the least, a body before a mark),
no way and no tag placed before it and stays in the view (`LabelPlacer`); a join with no way has none, and so has a join whose tag the picture does not draw: a rider and a
rewired or re-routed join (P1705: its color, halo and rings say it). Null when the picture of either side is missing (a run with no --svg, or a plan that stopped).
"""

import collections
import math
import re
from xml.sax.saxutils import escape

from platform_base.core.outcomes import PREVIEW_REST_STAYS
from spark.layout import layout_codes as words
from spark.layout.label_placer import Box, Label, LabelPlacer, polyline_boxes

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


#: Value: what a preview takes from the surface kind besides the two scenes: its `pitch` (`SurfaceKind.pitch`, or None) and its `obstacles` (`SurfaceKind.obstacles`).
#: and its `colors`, {step: the hex of that join's wire in the picture} (`SurfaceKind.join_colors`).
SurfaceFacts = collections.namedtuple("SurfaceFacts", "pitch obstacles colors", defaults=(None, (), {}))

#: An arrow shorter than this, in the picture's units, is not drawn (P1697): the gap between the two boxes along the line.
MIN_ARROW = 8
#: A part whose old box is wider than this many of the surface's pitches gets no ghost (P1705, spark-main's decision 5: on button-light the board alone).
GHOST_PITCHES = 12
#: The rank of a change (P1705): the edit's own part or join (a put-back too), a join that rides on the edit's part, a join rewired or re-routed,
#: a part moved to fit, a join the picture does not draw. `GROUP_OF` puts each rank in one of the three groups (Moved, Moved to fit, the surface's join noun in the plural), in that order.
OWN, RIDER, REWIRED, FITTED, UNDRAWN = 1, 2, 3, 4, 5
GROUP_OF = {OWN: 0, RIDER: 0, FITTED: 1, REWIRED: 2, UNDRAWN: 2}


def arrow_of(before, after):
    """`[[x, y], [x, y]]` along the line between the centres of the boxes `before` and `after`, from the edge of the first to the edge of the second (never
    across a box, C7). None when either is missing, when the boxes overlap or touch (the line then leaves the first box after it enters the second: nothing between them to point across) or when the arrow is shorter than MIN_ARROW."""
    if not before or not after:
        return None
    centres = [(box[0] + box[2] / 2, box[1] + box[3] / 2) for box in (before, after)]
    dx, dy = centres[1][0] - centres[0][0], centres[1][1] - centres[0][1]

    def leave(box):
        """The share of the centre-to-centre line that lies inside `box`, from its centre to its edge."""
        return min((box[2] / 2 / abs(dx)) if dx else math.inf, (box[3] / 2 / abs(dy)) if dy else math.inf)
    start, tip = leave(before), 1 - leave(after)
    if start >= tip or math.hypot(dx, dy) * (tip - start) < MIN_ARROW:
        return None

    def at(share):
        return [round(centres[0][0] + dx * share, 1), round(centres[0][1] + dy * share, 1)]
    return [at(start), at(tip)]


def moved_ends(before, after):
    """`[first, last]`: whether each end of the way `after` is neither end of the way `before`; both when `before` is None, none when `after` is."""
    if not after:
        return [False, False]
    old = [before[0], before[-1]] if before else []
    return [after[0] not in old, after[-1] not in old]


class PreviewTags:
    """Service (P1591, the tags half): the place of each word tag of a preview (`place`). A part's tag tries above its box's left edge, then below, right and left, out a step
    at a time; a join's tag tries up and right of the middle of its way, then the corners of the other points of the way, out a step at a time. Each takes the first place that
    is in the view and meets no obstacle (the true bodies and the labels of the surface's parts, `SurfaceKind.obstacles`), no way and no tag placed before it
    (`LabelPlacer`, the layout's one), the parts' tags first."""

    #: The size of a tag's letters in px, how wide a character of them is (bold, times the size) with the room its halo takes, the space a tag keeps from anything else,
    #: how many steps a tag may move out from its mark, and its distance from the mark in px, above a part and beside a way.
    SIZE, CHARACTER, ROOM, CLEAR, FARTHEST, ABOVE, BESIDE = 7.2, 0.62, 3, 1.5, 6, 3, 4

    def __init__(self, pitch):
        """`pitch` is the surface's own gap between two holes, or None: a step is then a tag's size."""
        self.pitch = pitch
        self.step = pitch or self.SIZE

    @classmethod
    def width(cls, words):
        """The width of a tag's words in px."""
        return cls.CHARACTER * cls.SIZE * len(words) + cls.ROOM

    @classmethod
    def extent_of(cls, words):
        """The `[width, height]` of a tag's words in px, which the viewer pads into the pill it draws behind them."""
        return [round(cls.CHARACTER * cls.SIZE * len(words), 1), cls.SIZE]

    def place(self, parts, joins, after, ways, obstacles=()):
        """Give each of `parts` and each of `joins` that has a way its `tag_at`, among `obstacles` (Boxes), the points of `ways` ({step: points}) and the tags before it, inside the
        `view_box` of the scene `after` (anywhere when it has none)."""
        reach = (self.pitch or 2 * self.BESIDE) / 2
        taken = list(obstacles) + [box for way in ways.values() for box in polyline_boxes(way, reach, self.step)]
        view = after.get("view_box")
        placer = LabelPlacer(taken, self.CLEAR, Box(view[0], view[1], view[0] + view[2], view[1] + view[3]) if view else None)
        for one in parts:
            if one["after_box"]:
                one["tag_at"] = self._placed(placer, self._around(one["after_box"], one["subject"]))
                one["tag_extent"] = self.extent_of(one["subject"])
        for one in joins:
            if one["way_after"]:
                one["tag_at"] = self._placed(placer, self._along(one["way_after"], one["subject"], one["moved"]))
                one["tag_extent"] = self.extent_of(one["subject"])

    @staticmethod
    def _placed(placer, tries):
        """The `[x, y]` of the first of `tries` that is clear and in the view, else the one that covers the least (parts before marks, P1668); that tag is taken."""
        found = placer.place_ranked(tries)
        return [round(found.x, 1), round(found.y, 1)]

    def _label(self, words, x, y):
        return Label(words, x, y, self.SIZE, self.width(words))

    def _around(self, box, words):
        """The tries of a part's tag: above its box's left edge, then below, right and left, out a step at a time; then, when none is clear, above and below shifted along the
        box a step at a time, the nearer shifts first (P1668)."""
        x, y, width, height = box
        ascent, text = Label.ASCENT * self.SIZE, self.width(words)
        straight = [self._label(words, px, py) for away in range(self.FARTHEST + 1) for px, py in (
            (x, y - self.ABOVE - away * self.step), (x, y + height + ascent + self.ABOVE + away * self.step),
            (x + width + self.ABOVE + away * self.step, y + ascent), (x - text - self.ABOVE - away * self.step, y + ascent))]
        shifted = [self._label(words, x + shift * self.step, py) for away in range(self.FARTHEST + 1) for shift in sorted(range(-self.FARTHEST, self.FARTHEST + 1), key=abs) if shift
                   for py in (y - self.ABOVE - away * self.step, y + height + ascent + self.ABOVE + away * self.step)]
        return straight + shifted

    def _along(self, way, words, moved=(False, False)):
        """The tries of a join's tag: first beside the end of the way that moved (C5), then the middle and the other points, out a step at a time."""
        middle = way[max(len(way) // 2 - 1, 0):len(way) // 2 + 1]
        centre = ((middle[0][0] + middle[-1][0]) / 2, (middle[0][1] + middle[-1][1]) / 2)
        ends = [tuple(point) for point, was in zip((way[0], way[-1]), moved) if was]
        anchors = ends + [centre] + sorted(map(tuple, way), key=lambda at: abs(at[0] - centre[0]) + abs(at[1] - centre[1]))
        text, ascent = self.width(words), Label.ASCENT * self.SIZE
        return [self._label(words, ax + (away if right else -away - text), ay + (-away if above else away + ascent))
                for away in (self.BESIDE + k * self.step for k in range(self.FARTHEST + 1)) for ax, ay in anchors for right, above in ((1, 1), (1, 0), (0, 1), (0, 0))]


class ChangeList:
    """Service (P1705): the change list of one preview, for the viewer's list, the one change looked at and Claude. `mark` gives each part and join its
    `rank`, its `words` (its holes before and after) and its `because` (why a change that follows another moves: a rider and a join off the fitted parts
    name the edit's part or join, a join with an end on a part moved to fit names that part; null for rank 1 and 5), and each join the `parts` of the
    scene at its ends and the `subject` of each. It answers the preview's `groups`: the changes in rank order, with no empty group."""

    def __init__(self, edit, written, join_noun="jumper"):
        self.edit, self.now, self.join_noun = edit, int(written), join_noun

    def mark(self, parts, joins, changed, before, after):
        """Mark `parts` and `joins` (the preview's, in `changed`'s order; a join not drawn that no edit moved comes after the rows) and answer the groups."""
        rows = {row["step"]: row for row in changed["joins"]}
        scene = {join["step"]: join for join in after["joins"] or ()}
        earlier = {join["step"]: join_keys(before).get(key) for key, join in join_keys(after).items()}
        ids = [one["id"] for one in after["parts"] or ()]
        pins = {one["id"]: [pin["pin"] for pin in one["pins"]] for one in after["parts"] or ()}
        subject = self._subject(changed)
        for row, one in zip(changed["parts"], parts):
            one["rank"] = FITTED if one["tag"] == words.PREVIEW_REPLANNED else OWN
            # the pin the person moved (the edit's), else the part's first pin (L5)
            at = pins[one["id"]].index(self.edit["pin"]) if one["rank"] == OWN and one["id"] == self.edit["part"] and self.edit["pin"] in pins.get(one["id"], ()) else 0
            one["subject"] = one["id"]
            one["words"] = self._part_words(one["id"], pins[one["id"]][at] if pins.get(one["id"]) else "1", row["before"], row["after"], at)
            one["because"] = words.PREVIEW_BECAUSE_MOVED[self.now] % subject if one["rank"] == FITTED and subject else None
        fitted = [one["id"] for one in parts if one["rank"] == FITTED]
        for one in joins:
            row = rows.get(one["step"])  # a join not drawn that no edit moved has no row (P1662): its ends and holes are the scenes' (spark-main's decision 2)
            ends = row["ends"] if row else scene[one["step"]]["ends"]
            was = row["before"] if row else (earlier.get(one["step"]) or {}).get("holes")
            one["rank"] = self._rank(one["tag"])
            one["subject"] = words.join_subject(ends)
            one["words"] = self._words(words.join_subject(ends), was, row["after"] if row else scene[one["step"]]["holes"])
            one["parts"] = list(dict.fromkeys(name for end in ends for name in ids if end.startswith(name + " ")))  # an end is "<part> <pin>"; "GND rail" names no part
            fit = next((name for name in one["parts"] if name in fitted), None)
            one["because"] = (None if one["rank"] in (OWN, UNDRAWN) or not subject else words.PREVIEW_BECAUSE_FIT[self.now] % fit if fit and one["rank"] == REWIRED
                              else words.PREVIEW_BECAUSE_MOVED[self.now] % subject)
        order = sorted(parts + joins, key=lambda one: (GROUP_OF[one["rank"]], one["rank"]))  # stable: the scene's order within a rank
        grouped = [[{"part": one["id"]} if "id" in one else {"step": one["step"]} for one in order if GROUP_OF[one["rank"]] == group]
                   for group in range(3)]
        noun = self.join_noun.capitalize() + "s"
        return [{"words": "%s %d" % ((words.PREVIEW_MOVED_GROUP, words.PREVIEW_FITTED_GROUP, noun)[group], len(members)), "members": members} for group, members in enumerate(grouped) if members]

    def _rank(self, tag):
        """A join's rank by its tag: a moved join of a part's edit rides on it; the edited join and a put-back are the edit's own."""
        if tag == words.PREVIEW_NOT_DRAWN:
            return UNDRAWN
        if tag in (words.PREVIEW_REWIRED, words.PREVIEW_REROUTED):
            return REWIRED
        return RIDER if tag == words.PREVIEW_MOVED and self.edit["part"] else OWN  # a clear of everything has no part for a join to ride on

    def _subject(self, changed):
        """What the edit moves, as a because names it: the part, or the edited join by both its ends (the person may give one), else None (a clear of everything)."""
        if self.edit["part"] or not self.edit["join"]:
            return self.edit["part"]
        return words.join_subject(next((row["ends"] for row in changed["joins"] if set(self.edit["join"]) <= set(row["ends"])), self.edit["join"]))

    @staticmethod
    def _part_words(subject, pin, was, now, at=0):
        """A part names one pin's hole before and after (`at` is that pin's place), never all its holes."""
        now = (now or ["?"] * (at + 1))[at]
        return words.PREVIEW_CHANGE_PART % (subject, pin, was[at], now) if was else words.PREVIEW_CHANGE_NEW % (subject, now)

    @staticmethod
    def _words(subject, was, now):
        return words.PREVIEW_CHANGE % (subject, words.names_list(was), words.names_list(now or ())) if was else words.PREVIEW_CHANGE_NEW % (subject, words.names_list(now or ()))


class MovePreview:
    """Service: the `data.preview` of one edit. `edit` is edit-layout's dict, `written` says whether the edit is kept and `join_noun` is what the
    surface kind calls a join (`SurfaceKind.join_noun`: a breadboard's jumper, a perfboard's trail)."""

    def __init__(self, edit, written, join_noun="jumper"):
        self.edit, self.written, self.join_noun = edit, written, join_noun

    def of(self, before, after, changed, ways, facts=SurfaceFacts()):
        """The preview, or None when `before` or `after` has no picture. `ways` is the two sides' {step: points} and `pitch` the surface's
        own gap between two holes (`SurfaceKind.pitch`) and its `obstacles`, the Boxes that a tag keeps clear of (`SurfaceKind.obstacles`): both in `facts`, a SurfaceFacts; the pitch's key is
        left out when it is not given."""
        if not before.get("svg") or not after.get("svg"):
            return None
        parts = [self._part(row, before, after, facts.pitch) for row in changed["parts"]]
        joins = self._joins(changed["joins"], before, after, ways, facts.colors)
        groups = ChangeList(self.edit, self.written, self.join_noun).mark(parts, joins, changed, before, after)
        nothing = not (parts or joins)  # a kept edit that moved nothing says so (P1597)
        # a rider and a rewired or re-routed join get no tag: their color, halo and rings say it, and the change list names them (P1705)
        PreviewTags(facts.pitch).place(parts, [one for one in joins if one["rank"] in (OWN, UNDRAWN)], after, ways[1], facts.obstacles)
        return {"words": "%s %s" % (self._strip(nothing), self._sentence(parts, joins, changed, after)), "written": self.written, **({"pitch": facts.pitch} if facts.pitch else {}),
                "tag_size": PreviewTags.SIZE, "parts": parts, "joins": joins, "groups": groups}

    def _strip(self, nothing):
        """The strip's own word: a preview's, a kept move's, a kept put-back's, or that a kept edit moved nothing."""
        if not self.written:
            return words.PREVIEW_STRIP
        if nothing and not self.edit["clear"]:  # a put-back keeps its own word
            return words.PREVIEW_NOTHING_MOVED
        return words.PREVIEW_CLEARED if self.edit["clear"] else words.PREVIEW_KEPT

    def _sentence(self, parts, joins, changed, after):
        """The sentence for the person: what the person asked for, then the parts that move to fit and the joins that follow, in one clause; a preview that
        changes something and leaves a part or join of `after` as it is ends with PREVIEW_REST_STAYS (P1705), a kept move does not."""
        now = int(self.written)
        fit, joined, two = self._followers(parts, joins, changed, now)
        # the parts and the joins are two sentences when the joins hold two counts after a not drawn one: "B moves to fit. 2 jumpers are rewired, and 1 is not drawn."
        clauses = [". ".join(filter(None, (", and ".join(fit), ", and ".join(joined))))] if two and fit else fit + joined
        stays = ({one["id"] for one in after["parts"] or ()} - {one["id"] for one in parts}) or ({one["step"] for one in after["joins"] or ()} - {one["step"] for one in joins})
        rest = PREVIEW_REST_STAYS if not self.written and (parts or joins) and stays else ""
        return " ".join(part for part in (self._own(parts, joins, changed, now), ", and ".join(clauses) + "." if clauses else "", rest) if part)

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
            count = sum(1 for at, one in enumerate(joins) if one["tag"] == tag and (tag != words.PREVIEW_REWIRED or changed["joins"][at] in follow))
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

    def _part(self, row, before, after, pitch=None):
        """One changed part: its tag, whether it turned, its box on each side, its arrow (the edit's own part only) and its ghost (none wider than
        GHOST_PITCHES of the surface's `pitch`)."""
        turns = {one["id"]: one["turn"] for one in (before["parts"] or ())}, {one["id"]: one["turn"] for one in (after["parts"] or ())}
        own = self.edit["part"] == row["id"] or self.edit["clear"] and self.edit["part"] is None and self.edit["join"] is None
        boxes = box_of(before, row["before"]), box_of(after, row["after"])
        wide = bool(pitch and boxes[0] and boxes[0][2] > GHOST_PITCHES * pitch)
        ghost = lifted(before["svg"], row["id"]) if row["before"] and not wide else None
        return {"id": row["id"], "tag": self._tag(own, words.PREVIEW_MOVED, words.PREVIEW_REPLANNED),
                "turned": row["id"] in turns[0] and turns[0][row["id"]] != turns[1].get(row["id"]),
                "before_box": boxes[0], "after_box": boxes[1], "arrow": arrow_of(*boxes) if own else None, "ghost": ghost}

    def _joins(self, rows, before, after, ways, colors=None):
        """One entry per changed join: its tag and its way on each side (the step of the join in each scene)."""
        earlier = {join["step"]: join_keys(before).get(key) for key, join in join_keys(after).items()}
        kinds = {join["step"]: join.get("kind") for join in after["joins"] or ()}
        colors = colors or {}
        out, follow = [], followers(self.edit, {"joins": rows})
        for row in rows:
            old = earlier.get(row["step"])
            own = bool(self.edit["join"]) and set(self.edit["join"]) <= set(row["ends"])
            own = own or self.edit["clear"] and self.edit["part"] is None and self.edit["join"] is None
            rewired = words.PREVIEW_REWIRED if row["moved"] == "holes" else words.PREVIEW_REROUTED
            if rewired == words.PREVIEW_REWIRED and not ways[1].get(row["step"], True):  # a key with no points; a surface with no ways of its own has no key
                rewired = words.PREVIEW_NOT_DRAWN
            own = own or rewired == words.PREVIEW_REWIRED and row not in follow  # the edited part's own joins are the edit's, as the strip counts (P1657)
            way_before, way_after = (way_of(ways[0].get(old["step"])) if old else None), way_of(ways[1].get(row["step"]))
            out.append({"step": row["step"], "tag": self._tag(own, words.PREVIEW_MOVED, rewired), "kind": kinds.get(row["step"]), "color": colors.get(row["step"]),
                        "moved": moved_ends(way_before, way_after), "way_before": way_before, "way_after": way_after})
        # a jumper the picture does not draw is marked and counted wherever it is, also one that no edit moved (P1662)
        out += [{"step": step, "tag": words.PREVIEW_NOT_DRAWN, "kind": kinds.get(step), "color": colors.get(step), "moved": [False, False], "way_before": None, "way_after": None}
                for step, way in ways[1].items() if not way and step not in {row["step"] for row in rows}]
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

    def _sentence(self, parts, joins, changed, after):
        return self.sentence

    def _tag(self, own, mine, other):
        return mine if own else other
