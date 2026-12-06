"""
`LabelPlacer` (P1537, P1591): the one place where a label finds its room. A label takes the first of its tries that is clear of
everything taken (by `clear` px), else its fallback (and, with `bounds`, only a try inside them), and then is taken itself, so the next label keeps clear of it. The tries are the
caller's Strategy, in the order it prefers: the breadboard's captions (`part_captions`), the perfboard's labels
(`perfboard.part_labels`) and the preview's tags (`move_preview`) each bring their own. A try is a `Label`, or anything else with a `box()` that gives a `Box`.
"""

import collections


class Box(collections.namedtuple("Box", "left top right bottom")):
    """Value: a rectangle, its edges in px."""

    def meets(self, other, by):
        """True when this box and `other` overlap or come closer than `by` px."""
        return (self.left - by < other.right and other.left - by < self.right and self.top - by < other.bottom
                and other.top - by < self.bottom)


class LightBox(Box):
    """Value: a box that is cheaper to cover than another (a letter, a number or a sign of the board, against a part's body): `LabelPlacer.place_ranked` weighs it 1, any other box `HEAVY`."""

    HEAVY = 1000


class Label(collections.namedtuple("Label", "words x y size width named", defaults=(True,))):
    """Value: one label's text: its words, the start of its baseline (x, y), its font size and its width in px, as the view's measure gives them, and `named` when they
    are a record's name (an id is drawn muted; a caller with no such fact leaves it True)."""

    #: The reach of the letters above and below the baseline, each times the size.
    ASCENT, DESCENT = 0.75, 0.25

    def box(self):
        return Box(self.x, self.y - self.ASCENT * self.size, self.x + self.width, self.y + self.DESCENT * self.size)


def polyline_boxes(points, reach, step):
    """The Boxes, `reach` px each way round a point, at every point of the polyline `points` ((x, y) pairs) and one every `step` px between two of them: what a label keeps
    clear of where a trail, a jumper or a way runs. A single point is one Box."""
    out = []
    for (x1, y1), (x2, y2) in zip(points, points[1:]) if len(points) > 1 else [(points[0], points[0])] if points else ():
        count = max(1, int(max(abs(x2 - x1), abs(y2 - y1)) // step))
        out += [Box(x - reach, y - reach, x + reach, y + reach) for x, y in
                ((x1 + (x2 - x1) * k / count, y1 + (y2 - y1) * k / count) for k in range(count + 1))]
    return list(dict.fromkeys(out))  # a point that two pieces share, or a piece of no length, is one Box


class LabelPlacer:
    """Service: places labels one at a time (`place`) among the boxes in `taken`, each `clear` px apart at least and, when `bounds` (a Box) is given, inside it."""

    def __init__(self, taken, clear, bounds=None):
        self.taken, self.clear, self.bounds = list(taken), clear, bounds

    def _inside(self, box):
        """True when `box` lies in the bounds, or there are none."""
        return not self.bounds or (box.left >= self.bounds.left and box.top >= self.bounds.top and box.right <= self.bounds.right and box.bottom <= self.bounds.bottom)

    def clear_of(self, tries, within=True):
        """The first of `tries` whose box meets no taken box (and lies in the bounds when `within`), else None; nothing is taken."""
        def fits(box):
            return not any(box.meets(other, self.clear) for other in self.taken) and (not within or self._inside(box))
        return next((one for one in tries if fits(one.box())), None)

    def place(self, tries, fallback):
        """The first of `tries` that is clear and in the bounds, else `fallback`; its box is taken from now on."""
        found = self.clear_of(tries) or fallback
        self.taken.append(found.box())
        return found

    def covered(self, box):
        """What it costs to leave `box` where it is: `LightBox.HEAVY` for each taken box that is not a LightBox and 1 for each that is, of those it meets."""
        return sum(1 if isinstance(other, LightBox) else LightBox.HEAVY for other in self.taken if box.meets(other, self.clear))

    def place_ranked(self, tries):
        """The first of `tries` that is clear and in the bounds, else the one inside the bounds that covers the least (`covered`, the earlier try on a tie), else the first;
        its box is taken from now on. Where no try is clear, a tag then lies over a letter before a part (P1668)."""
        inside = [one for one in tries if self._inside(one.box())]
        found = self.clear_of(tries) or min(inside or tries, key=lambda one: self.covered(one.box()))
        self.taken.append(found.box())
        return found
