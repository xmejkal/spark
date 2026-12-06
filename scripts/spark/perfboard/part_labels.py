"""
A label for each part of a perfboard (P1537, #2192, the PO's B of 2026-12-03): `PartLabels` gives each placed part its caption's words (the
breadboard's rule, `PartCaption.words`: the name up to its first comma, else the id) on the front face, on free pads within NEAR_PITCHES of its
body, trying below, above, right, then left, and never over a body, a pin, a trail, a jumper or another label (`LabelPlacer`). With no free
place it falls back to A: a lane under the board, with a leader, a hairline from the label to its part. Nothing here draws: `svg_perfboard`
draws a `PartLabel` and `perfboard_kind` writes it into the scene.
"""

import collections

from spark.breadboard.part_captions import Caption, PartCaption
from spark.breadboard.spacing import BodyBox
from spark.layout.label_placer import Box, LabelPlacer

#: Value: a part's label: its `caption` (a Caption: words, whether they are the record's name, where its baseline starts, its size and width) and its
#: `leader`, the two points ((x, y), (x, y)) of its hairline to the part, None when the label stands by the part itself.
PartLabel = collections.namedtuple("PartLabel", "caption leader")


class PartLabels:
    """Service: the labels of the parts of one perfboard face (`place`). Its tries are its own Strategy, `near` (round a body) then `lane` (under the board)."""

    #: How far from its body a label may stand, in pitches, the space between them, and the space a label keeps from everything else, in px.
    NEAR_PITCHES, GAP, CLEAR = 3, 2.4, 1.0
    #: The height of the lane under the board, in px, and the space above it that the column numbers keep.
    LANE_PX, LANE_TOP_PX = 9, 14
    #: The reach of a pin's dot and of a trail's line with its pads, in px.
    PIN_REACH, TRAIL_REACH = 2.5, 2.4

    def __init__(self, measure):
        """`measure` (a LabelMeasure) gives each label's size and width."""
        self.measure = measure

    def place(self, board, parts, joins):
        """{part id: PartLabel} of `parts`, each (PlacedPart, its part_px), among the front face's `joins` (anything with `holes`) on `board` (a PerfboardSurface)."""
        bodies = [BodyBox.of(part, part_px) for part, part_px in parts]
        placer = LabelPlacer(bodies + self._pins(parts) + self._ways(joins, board.pitch), self.CLEAR)
        labels = {}
        for (part, _), body in zip(parts, bodies):
            words, named = PartCaption.words(part)
            size, width = self.measure.caption(words)
            caption = Caption(words, named, body.left, body.top, size, width)
            near = [one for one in self._near(caption, body, board.pitch) if self._inside(one.box(), board)]
            lane = self._lane(caption, body, board)
            found = placer.place(near + lane, lane[0])
            labels[part.id] = PartLabel(found, self._leader(found, body, board) if found.y > board.body.height else None)
        return labels

    def _near(self, caption, body, pitch):
        """The tries round `body`, each side nearest first: below, above, right, then left, sliding along the side a pitch at a time."""
        gap = [self.GAP + away * pitch for away in range(self.NEAR_PITCHES + 1)]
        ascent, descent = Caption.ASCENT * caption.size, Caption.DESCENT * caption.size
        across = range(int((body.right - body.left) // pitch) + 1)
        along = range(int((body.bottom - body.top) // pitch) + 1)
        return ([caption._replace(x=body.left + step * pitch, y=body.bottom + away + ascent) for away in gap for step in across]
                + [caption._replace(x=body.left + step * pitch, y=body.top - away - descent) for away in gap for step in across]
                + [caption._replace(x=body.right + away, y=body.top + step * pitch + ascent) for away in gap for step in along]
                + [caption._replace(x=body.left - away - caption.width, y=body.top + step * pitch + ascent) for away in gap for step in along])

    def _lane(self, caption, body, board):
        """The tries in the lane under the board, nearest the middle of the body first: along the lane a pitch at a time."""
        y = board.body.height + self.LANE_TOP_PX + Caption.ASCENT * caption.size
        middle = (body.left + body.right - caption.width) / 2
        starts = sorted({round(min(max(0, middle + sign * step * board.pitch), board.body.width - caption.width), 3)
                         for step in range(int(board.body.width // board.pitch) + 1) for sign in (1, -1)}, key=lambda x: abs(x - middle))
        return [caption._replace(x=x, y=y) for x in starts]

    @staticmethod
    def _inside(box, board):
        return box.left >= 0 and box.top >= 0 and box.right <= board.body.width and box.bottom <= board.body.height

    @staticmethod
    def _leader(caption, body, board):
        """The hairline from the top middle of a lane label to the nearest point of its part's body."""
        top = caption.box().top
        x = caption.x + caption.width / 2
        return ((round(x, 3), round(top, 3)), (round(min(max(x, body.left), body.right), 3), round(body.bottom, 3)))

    def _pins(self, parts):
        reach = self.PIN_REACH
        return [Box(hole.x - reach, hole.y - reach, hole.x + reach, hole.y + reach) for part, _ in parts for hole in part.holes.values()]

    def _ways(self, joins, pitch):
        """A small box at every half pitch along each trail and each jumper of the front face, so a diagonal jumper does not wall off its corner."""
        reach, out = self.TRAIL_REACH, []
        for join in joins:
            for one, other in zip(join.holes, join.holes[1:]):
                count = max(1, int(max(abs(other.x - one.x), abs(other.y - one.y)) // (pitch / 2)))
                out += [Box(x - reach, y - reach, x + reach, y + reach) for x, y in
                        ((one.x + (other.x - one.x) * k / count, one.y + (other.y - one.y) * k / count) for k in range(count + 1))]
        return out


def label_data(label):
    """The scene's `label` of a part: its `words`, whether they are its record's `name`, its `box` `[x, y, w, h]` and its `leader` (two points) or None."""
    box = label.caption.box()
    return {"words": label.caption.words, "named": label.caption.named, "box": [round(box.left, 3), round(box.top, 3), round(box.right - box.left, 3),
            round(box.bottom - box.top, 3)], "leader": [list(point) for point in label.leader] if label.leader else None}
