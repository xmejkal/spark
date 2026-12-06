"""
A label for each part of a perfboard (P1537, #2192, the PO's B of 2026-12-03: the canvas's dark pill, solid): `PartLabels` gives each placed part its
caption's words (the breadboard's rule, `PartCaption.words`: the name up to its first comma, else the id) as a pill on the front face, on free pads within
NEAR_PITCHES of its body, trying below, above, right, then left, and never over a body, a pin, the ring of a pad of a trail or a jumper, or another label
(`LabelPlacer`). The pill hides the pads under it. With no free place it falls back to A: a lane under the board, with a leader, a hairline from the pill to
its part. Nothing here draws: `svg_perfboard` draws a `PartLabel` and `perfboard_kind` writes it into the scene.
"""

import collections

from spark.breadboard.part_captions import PartCaption
from spark.breadboard.spacing import BodyBox
from spark.layout.label_placer import Box, Label, LabelPlacer, polyline_boxes


class PartLabel(collections.namedtuple("PartLabel", "label pill named leader", defaults=(None,))):
    """Value: a part's label: its `label` (the Label of its words, drawn in white on the pill), its `pill` (the Box that it is drawn on and that nothing else may
    cover), `named` (the words are the record's name; an id is drawn muted) and its `leader` (the two points ((x, y), (x, y)) of its hairline to the part, None when the
    pill stands by the part itself)."""

    def box(self):
        return self.pill


class PartLabels:
    """Service: the labels of the parts of one perfboard face (`place`). Its tries are its own Strategy, `_near` (round a body) then `_lane` (under the board);
    `measure_for(size)` (a LabelMeasure class, such as PxLabelMeasure) gives each label's width at a size in px."""

    #: The size of a label's letters, the height of its pill and the room at each end of its words, in pitches (the canvas's: 1.3, 1.8, and 0.5), and how far from its
    #: body a label may stand, in pitches, with the space between them and the space it keeps from everything else in px.
    SIZE_PITCHES, HEIGHT_PITCHES, ROOM_PITCHES, NEAR_PITCHES, GAP, CLEAR = 1.3, 1.8, 0.5, 3, 2.4, 1.0
    #: The lane under the board: how many rows of pills it holds, the height of a row in pitches (a pill and a little more), and the space above it that the column numbers keep, in px.
    LANE_ROWS, LANE_PITCHES, LANE_TOP_PX = 2, 2.1, 14
    #: The reach of a pin's dot, and of the ring that a trail's or a jumper's pad has (the veil's ring, 5 px, with its width), in px.
    PIN_REACH, RING_REACH = 2.5, 5.5

    def __init__(self, measure_for):
        self.measure_for = measure_for

    @classmethod
    def lane_height(cls, pitch):
        """The height of the lane under the board in px, which the face's box holds."""
        return cls.LANE_ROWS * cls.LANE_PITCHES * pitch

    def place(self, board, parts, joins):
        """{part id: PartLabel} of `parts`, each (PlacedPart, its part_px), among the front face's `joins` (anything with `holes`) on `board` (a PerfboardSurface)."""
        pitch = board.pitch
        measure = self.measure_for(self.SIZE_PITCHES * pitch)
        bodies = [BodyBox.of(part, part_px) for part, part_px in parts]
        taken = bodies + [Box(hole.x - self.PIN_REACH, hole.y - self.PIN_REACH, hole.x + self.PIN_REACH, hole.y + self.PIN_REACH)
                          for part, _ in parts for hole in part.holes.values()]
        for join in joins:
            taken += polyline_boxes([(hole.x, hole.y) for hole in join.holes], self.RING_REACH, pitch / 2)
        placer = LabelPlacer(taken, self.CLEAR, Box(0, 0, board.body.width, board.body.height))
        labels = {}
        for (part, _), body in zip(parts, bodies):
            words, named = PartCaption.words(part)
            size, width = measure.caption(words)
            pill = (width + 2 * self.ROOM_PITCHES * pitch, self.HEIGHT_PITCHES * pitch)
            text = Label(words, 0, 0, size, width, named)
            make = lambda left, top: self._made(text, pill, left, top)  # noqa: E731
            lane = self._lane(make, body, board, pill)
            found = placer.clear_of(self._near(make, body, pill, pitch)) or placer.clear_of(lane, within=False) or lane[0]
            placer.taken.append(found.box())
            labels[part.id] = found._replace(leader=self._leader(found, body)) if found.pill.top > board.body.height else found
        return labels

    @staticmethod
    def _made(text, pill, left, top):
        """The PartLabel whose pill has its top left at (`left`, `top`), its words in the middle of the pill."""
        box = Box(left, top, left + pill[0], top + pill[1])
        at = (left + (pill[0] - text.width) / 2, top + pill[1] / 2 + (Label.ASCENT - Label.DESCENT) / 2 * text.size)
        return PartLabel(text._replace(x=at[0], y=at[1]), box, text.named)

    def _near(self, make, body, pill, pitch):
        """The tries round `body`, each side nearest first: below, above, right, then left, sliding along the side a pitch at a time."""
        gap = [self.GAP + away * pitch for away in range(self.NEAR_PITCHES + 1)]
        across = range(int((body.right - body.left) // pitch) + 1)
        along = range(int((body.bottom - body.top) // pitch) + 1)
        return ([make(body.left + step * pitch, body.bottom + away) for away in gap for step in across]
                + [make(body.left + step * pitch, body.top - away - pill[1]) for away in gap for step in across]
                + [make(body.right + away, body.top + step * pitch) for away in gap for step in along]
                + [make(body.left - away - pill[0], body.top + step * pitch) for away in gap for step in along])

    def _lane(self, make, body, board, pill):
        """The tries in the lane under the board, the first row first and in it nearest the middle of the body first: along the lane a pitch at a time."""
        middle = (body.left + body.right - pill[0]) / 2
        starts = {round(min(max(0, middle + sign * step * board.pitch), board.body.width - pill[0]), 3)
                  for step in range(int(board.body.width // board.pitch) + 1) for sign in (1, -1)}
        return [make(left, board.body.height + self.LANE_TOP_PX + row * self.LANE_PITCHES * board.pitch)
                for row in range(self.LANE_ROWS) for left in sorted(starts, key=lambda left: abs(left - middle))]

    @staticmethod
    def _leader(found, body):
        """The hairline from the top middle of a lane pill to the nearest point of its part's body."""
        x = (found.pill.left + found.pill.right) / 2
        return ((round(x, 3), round(found.pill.top, 3)), (round(min(max(x, body.left), body.right), 3), round(body.bottom, 3)))


def label_data(label):
    """The scene's `label` of a part: its `words`, whether they are its record's `name`, the `box` `[x, y, w, h]` of its pill and its `leader` (two points) or None."""
    box = label.pill
    return {"words": label.label.words, "named": label.named, "box": [round(box.left, 3), round(box.top, 3), round(box.right - box.left, 3),
            round(box.bottom - box.top, 3)], "leader": [list(point) for point in label.leader] if label.leader else None}
