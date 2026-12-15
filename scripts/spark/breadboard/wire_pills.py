"""
Where each jumper's pill goes on the drawn breadboard (P969, #1388): `WirePill`, the label on a wire with its step's
number and the two pads it joins (P953), `PillLayout`, the Service that places each in step order clear of everything,
`WireSizes`, the wire's sizes in px, and `wire_boxes`, the boxes a wire, its end dots and its pill take. The places are
made from the jumpers, their paths, the obstacles and a label measure alone, with no picture drawn, so the picture and
any other view read them one way. The scene maker (`breadboard_scene`) places them; `svg_diagram` draws them;
`wire_routing` gives the paths.
"""

import collections

from spark.breadboard.spacing import BodyBox
from spark.layout.label_placer import Box, LabelPlacer, LightBox

#: Value: a wire's sizes, in px: the white under-stroke, the colored stroke, and the end dot with its white ring.
WireSizes = collections.namedtuple("WireSizes", "under_stroke stroke end_dot end_ring")

#: Value: one run's rule for the rails (P2056): `boxes`, (rail, box) of every rail hole; `hard`, whether a pill keeps off the
#: holes of the other rails, those its wire's holes do not name; `kept`, {step: WirePill} of pills that keep their place.
RailRule = collections.namedtuple("RailRule", "boxes hard kept")

#: A wire's sizes in the SVG's px: the praised page's 7.5, 4, 5.5 and 1.5 at its 18 px pitch, times 9.6 / 18 (the
#: visual spec, P953).
WIRE_SIZES_PX = WireSizes(4.0, 2.2, 3.0, 0.8)


class WirePill(collections.namedtuple("WirePill", "step words x y turned free width height")):
    """
    Value: one jumper's pill (P953), the PO's "7  SDI to D11": its step's number at its left end, then its words
    (`Jumper.pill_words`). (x, y) is its centre in px; `turned` when it lies along a column, turned a quarter back so
    it reads bottom to top; `free` is False when no place clear of everything was found and it sits on the middle of
    its wire's longest run, or when it lies on a hole of a rail that its wire does not end in (P2056). `width`, along its words, and `height`, across them, are the room it takes in px, as the
    view's label measure gives them (P969, `breadboard_scene.LabelMeasure`).
    """

    def box(self):
        """Its BodyBox as drawn: turned along a column when `turned`."""
        across, along = (self.height, self.width) if self.turned else (self.width, self.height)
        return BodyBox(self.x - across / 2, self.y - along / 2, self.x + across / 2, self.y + along / 2)


class PillLayout:
    """
    Service: where each jumper's pill goes (P953), in step order, over the jumpers, their paths and the obstacles it
    is given, each pill as big as the label `measure` says; the scene maker builds one, and no caller swaps it. A pill lies on a straight piece of its own wire,
    centred on its line: first the runs across, longest first, then the runs along a column, turned. On a piece it
    starts at the middle and slides along it, SLIDE px at a time either way, until it is clear of every body and
    printed letter, number or rail sign, every end dot, every other wire and every pill placed before it, by CLEAR px. A pill
    keeps CLEAR px plus half the white under-stroke from each end of its piece, so it never hides a bend. A wire too
    short to hold it (a stub into a rail) gets it across beside a piece, 2 CLEAR off its wire or its end dot, or past
    an end of the wire, along its last piece. With none of these free, the pill lies across at the nearest free place
    within NEAR px of its wire (`LabelPlacer.place_near`, P1512): first clear of everything, then over a printed
    letter, number or rail sign, never over a wire, an end dot, a body or a pill. A wire with no such place gets its
    pill on the middle of its longest run, not `free`. On a board with a record, its outline is passed as `bounds`
    (P2039): every place outside it is skipped, and the last-resort place is clamped into it.

    A pill never lies on a hole of a rail its wire does not end in (P2056). The holes of the other rails, those its wire's
    holes do not name, are given as `rail_boxes` and are hard, as a body is. When no place within NEAR is free off them, the pill
    looks again within FAR (P2124); when still none is, it is placed without them, in its old place, and is not `free` if it lies on one. When that leaves a pill with no
    place at all where it had one in its old place, those pills keep their old places and the others are placed
    again off the other rails; if one still has none, every pill keeps its old place.
    """

    #: How far a pill slides at a time, and the space it keeps from everything it must not touch, in px.
    SLIDE, CLEAR = 1.2, 1.0
    #: How far from its own wire a pill that has no place on or by it may lie (three pitches), and the grid it is tried on, in px (P1512).
    NEAR, NEAR_STEP = 28.8, 4.8
    #: How far (nine pitches, as `PartCaption.FARTHEST`) a pill with no place within NEAR that keeps off the other rails may lie from its wire, before it keeps its old place on one (P2124).
    FAR = 86.4

    def __init__(self, under_stroke, end_dot, measure):
        """`under_stroke` is the wire's white under-stroke's width and `end_dot` the radius of an end's dot with its
        ring, in px: how far a wire and a dot reach. `measure` (a LabelMeasure) gives each pill's width and height."""
        self.reach, self.dot, self.measure = under_stroke / 2, end_dot, measure

    def place(self, jumpers, paths, obstacles, bounds=None, rail_boxes=()):
        """{step: WirePill} of every jumper, `paths` its JumperPaths and `obstacles` the drawing's
        `wire_routing.Obstacles`, whose bodies and marks (the rail signs among them) a pill keeps clear of; with
        `bounds` (the board's outline, P2039) every pill lies inside it; with `rail_boxes` (`BoardMarks.rail_hole_boxes`,
        P2056) it lies off every rail hole but its own wire's rails."""
        rule = RailRule(rail_boxes, True, {})
        pills, stuck = self._pass(jumpers, paths, obstacles, bounds, rule)
        if stuck and rail_boxes:  # a pill with no place at all, where in its old place it had one: it keeps that place
            old, bare = self._pass(jumpers, paths, obstacles, bounds, rule._replace(hard=False))
            held = stuck - bare
            if held:
                again, still = self._pass(jumpers, paths, obstacles, bounds, rule._replace(kept={step: old[step] for step in held}))
                return again if not still - bare else old
        return pills

    def _pass(self, jumpers, paths, obstacles, bounds, rule):
        """(pills, stuck) of one run in step order under `rule` (a RailRule): `stuck` is the steps whose pill found no free
        place. With `rule.hard`, the holes of the other rails are hard boxes, and a pill with no place off them is placed
        again without them. A pill on one of those holes is not `free`. The pills of `rule.kept` stay where they are."""
        blocked = list(obstacles.bodies) + [LightBox(*mark) for mark in obstacles.marks]
        dots = [Box(hole.x - self.dot, hole.y - self.dot, hole.x + self.dot, hole.y + self.dot)
                for jumper in jumpers for hole in (jumper.one, jumper.other)]
        pills, stuck = dict(rule.kept), set()
        for jumper in sorted(jumpers, key=lambda one: one.step):
            if jumper.step in rule.kept:
                continue
            mine = [_box(piece, 0) for piece in _pieces(paths[jumper.step].points)]
            others = [_box(piece, self.reach) for step, path in paths.items() if step != jumper.step for piece in _pieces(path.points)]
            taken = blocked + dots + others + [one.box() for one in pills.values()]
            other_rails = self._other_rail_boxes(jumper, rule.boxes)
            pill = self._placed(jumper, paths, taken + (other_rails if rule.hard else []), (mine, self.NEAR), bounds)
            if rule.hard and other_rails and not pill.free:  # no place off the other rails within NEAR: a wider reach, then its old place
                pill = self._placed(jumper, paths, taken + other_rails, (mine, self.FAR), bounds)
                if not pill.free:
                    pill = self._placed(jumper, paths, taken, (mine, self.NEAR), bounds)
            if not pill.free:
                stuck.add(jumper.step)
            pills[jumper.step] = pill._replace(free=pill.free and not any(pill.box().meets(box, 0) for box in other_rails))
        return pills, stuck

    def _placed(self, jumper, paths, taken, near, bounds):
        """The jumper's pill among the boxes in `taken`, within `reach` px of its own pieces `mine` when it has no place on them; `near` is (mine, reach)."""
        mine, reach = near
        placer = LabelPlacer(taken, self.CLEAR, bounds)
        return placer.place_near(self._tries(jumper, paths[jumper.step].points),
                                 lambda: placer.near(self._pill(jumper), mine, reach, self.NEAR_STEP),
                                 self._fallback(jumper, paths[jumper.step].points, bounds))

    @staticmethod
    def _other_rail_boxes(jumper, rail_boxes):
        """The boxes of the rail holes of every rail that the jumper's wire does not end in (its holes' groups)."""
        return [box for rail, box in rail_boxes if rail not in (jumper.one.group, jumper.other.group)]

    def _tries(self, jumper, points):
        """Each place to try, in order: on each run across, longest first, then on each run along a column, turned; on
        each, from its middle out. Then, for a wire too short to hold it (a stub into a rail), across beside each
        piece, longest first: either side of a piece along a column, above or below one across. Then past each end,
        along the wire's last piece there."""
        pieces = sorted(_pieces(points), key=lambda piece: (piece[0][1] != piece[1][1], -_length(piece)))
        pill = self._pill(jumper)
        for (x1, y1), (x2, y2) in pieces:
            turned = x1 == x2
            low, high = sorted((y1, y2) if turned else (x1, x2))
            room = (high - low - pill.width) / 2 - self.reach - self.CLEAR
            for offset in self._slides(room):
                middle = (low + high) / 2 + offset
                yield pill._replace(x=x1, y=middle, turned=True) if turned else pill._replace(x=middle, y=y1)
        for (x1, y1), (x2, y2) in sorted(pieces, key=lambda piece: -_length(piece)):
            along = x1 == x2
            low, high = sorted((y1, y2) if along else (x1, x2))
            for offset in self._slides((high - low) / 2 if along else (high - low - pill.width) / 2):
                middle = (low + high) / 2 + offset
                for side, reach in ((side, reach) for reach in (self.reach, self.dot) for side in (-1, 1)):
                    away = side * ((pill.width if along else pill.height) / 2 + reach + 2 * self.CLEAR)
                    yield pill._replace(x=x1 + away, y=middle) if along else pill._replace(x=middle, y=y1 + away)
        for (x1, y1), (x2, y2) in [(points[1], points[0]), (points[-2], points[-1])] if len(points) > 1 else ():
            turned, sign = x1 == x2, 1 if (y2 - y1 if x1 == x2 else x2 - x1) > 0 else -1
            past = sign * (pill.width / 2 + self.dot + 2 * self.CLEAR)
            yield pill._replace(x=x2, y=y2 + past, turned=True) if turned else pill._replace(x=x2 + past, y=y2)

    def _slides(self, room):
        """The offsets from a piece's middle that keep the pill on it, nearest first."""
        count = int(room // self.SLIDE) if room >= 0 else -1
        return [sign * index * self.SLIDE for index in range(count + 1) for sign in ((1, -1) if index else (1,))]

    def _pill(self, jumper):
        """The jumper's pill at (0, 0), across, free, as big as the measure says."""
        return WirePill(jumper.step, jumper.pill_words, 0, 0, False, True, *self.measure.pill(jumper.pill_words))

    def _fallback(self, jumper, points, bounds=None):
        """The pill on the middle of the wire's longest run, or of the line between its holes when it is not drawn;
        clamped into `bounds` when given."""
        pieces = _pieces(points) or [((jumper.one.x, jumper.one.y), (jumper.other.x, jumper.other.y))]
        (x1, y1), (x2, y2) = max(pieces, key=_length)
        pill = self._pill(jumper)._replace(x=(x1 + x2) / 2, y=(y1 + y2) / 2, turned=x1 == x2 and y1 != y2, free=False)
        return _clamped(pill, bounds) if bounds else pill


def _clamped(pill, bounds):
    """`pill` moved the least way that puts its box (`WirePill.box`, turned as drawn) inside `bounds` (P2039). The svg's
    0.53 px white stroke round a pill can still reach 0.265 px past an edge it sits on. A pill larger than `bounds`
    cannot occur on the half board (63.18 x 9.6 px against 310.3 x 200.3), and is not handled."""
    box = pill.box()
    return pill._replace(x=pill.x + max(0, bounds.left - box.left) - max(0, box.right - bounds.right),
                         y=pill.y + max(0, bounds.top - box.top) - max(0, box.bottom - bounds.bottom))


def _pieces(points):
    return [piece for piece in zip(points, points[1:]) if piece[0] != piece[1]]


def _box(piece, by):
    (x1, y1), (x2, y2) = piece
    return Box(min(x1, x2) - by, min(y1, y2) - by, max(x1, x2) + by, max(y1, y2) + by)


def _length(piece):
    (x1, y1), (x2, y2) = piece
    return abs(x2 - x1) + abs(y2 - y1)


def wire_boxes(jumpers, paths, pills, sizes=WIRE_SIZES_PX):
    """The BodyBoxes of the wires, which a caption keeps clear of: each piece with its white under-stroke, each end
    dot with its ring, and each pill."""
    reach, dot = sizes.under_stroke / 2, sizes.end_dot + sizes.end_ring / 2
    return ([BodyBox(min(a[0], b[0]) - reach, min(a[1], b[1]) - reach, max(a[0], b[0]) + reach,
                     max(a[1], b[1]) + reach) for path in paths.values() for a, b in _pieces(path.points)]
            + [BodyBox(hole.x - dot, hole.y - dot, hole.x + dot, hole.y + dot)
               for jumper in jumpers for hole in (jumper.one, jumper.other)]
            + [pill.box() for pill in pills.values()])
