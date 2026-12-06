"""
`LabelPlacer` (P1537, P1591): the one place where a label finds its room. A label takes the first of its tries that is clear of
everything taken (by `clear` px), else its fallback, and then is taken itself, so the next label keeps clear of it. The tries are the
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


class Label(collections.namedtuple("Label", "words named x y size width")):
    """Value: one label: its words, `named` when they are a record's name (else an id, drawn muted), the start of its baseline (x, y), its font size and
    its width in px, as the view's measure gives them."""

    #: The reach of the letters above and below the baseline, each times the size.
    ASCENT, DESCENT = 0.75, 0.25

    def box(self):
        return Box(self.x, self.y - self.ASCENT * self.size, self.x + self.width, self.y + self.DESCENT * self.size)


class LabelPlacer:
    """Service: places labels one at a time (`place`) among the boxes in `taken`, each `clear` px apart at least."""

    def __init__(self, taken, clear):
        self.taken, self.clear = list(taken), clear

    def place(self, tries, fallback):
        """The first of `tries` whose box meets no taken box, else `fallback`; its box is taken from now on."""
        found = next((one for one in tries if not any(one.box().meets(box, self.clear) for box in self.taken)), fallback)
        self.taken.append(found.box())
        return found
