"""The surface of a board of holes and the claims of one plan on it: what a breadboard and a perfboard share."""

import collections

from platform_base.core.errors import CodedMessageError
from spark.layout.layout_codes import PLANNER_FAULT


class LayoutError(CodedMessageError):
    """Error: the steps cannot be laid out: a fact the layout needs is missing, or the board has no room. `code` (one of
    the codes of the board's kind, required) and `subject` say which, so a caller never reads the message. `record` is
    the id of the part record that lacks the fact, None when no record is known. `drawing.NotDrawnError` is its old
    name, the same class, until N-K."""

    def __init__(self, template, *values, code, subject=None, record=None):
        super().__init__(template, *values, code=code)
        self.subject = subject
        self.record = record


#: Value: one hole, its name on its board (12t.a, tp.3), its center in px, its group (the holes joined with it inside the
#: board: a breadboard row such as 12t, or a rail such as tp), its column (from 1; a rail hole has none, 0) and its cell,
#: (column, row) in whole pitches from the least x and y of its surface. `x`, `y` and `column` stay until P1352's PR 8,
#: when the breadboard's own hole takes them. `cell` is None only for a hole made by hand without a surface (P1378).
Hole = collections.namedtuple("Hole", "name x y group column cell", defaults=(None,))


class Surface:
    """
    Value: the holes of one board and which are joined inside it. A group is the holes joined inside the board: on a
    breadboard a row of five or a rail, on a perfboard one pad. `pin_holes` are the holes a part's pin may take, every
    hole unless the board says fewer (a breadboard's terminal holes, P1237 L2). One {cell: hole} index serves both
    lookups; two holes on one cell are a planner fault. A hole with no cell stays out of the index.
    """

    def __init__(self, holes, pin_holes=None):
        self.holes = list(holes)
        self.pin_holes = self.holes if pin_holes is None else list(pin_holes)
        self.cells = {}
        for hole in self.holes:
            if hole.cell is not None and hole.cell in self.cells:
                raise LayoutError("holes %s and %s lie on one cell %s", self.cells[hole.cell].name, hole.name, hole.cell,
                                  code=PLANNER_FAULT, subject=hole.name)
            if hole.cell is not None:
                self.cells[hole.cell] = hole
        self._takes_a_pin = {hole.name for hole in self.pin_holes}

    #: What a person is told of the holes' names when an edit names one the surface does not hold (the fix of `hole_unknown`).
    hole_words = "a hole's name is one that show-layout --holes all lists"

    def hole_at_cell(self, cell):
        """The hole on one cell, of every hole (the holes under a body), else None."""
        return self.cells.get(cell)

    def pin_hole_at(self, cell):
        """The hole on one cell when it takes a pin (`pin_holes`), else None."""
        hole = self.cells.get(cell)
        return hole if hole is not None and hole.name in self._takes_a_pin else None


class HoleLedger:
    """Service: the claims on the holes of one plan on one surface. A claim of a taken hole is refused and names it."""

    def __init__(self, surface, taken=None):
        self.surface = surface
        self.taken = dict(taken or {})

    def claim(self, hole, by):
        if hole.name in self.taken:
            raise LayoutError("hole %s is taken by %s, and %s needs it too", hole.name, self.taken[hole.name], by,
                           code=PLANNER_FAULT, subject=hole.name)
        self.taken[hole.name] = by

    def is_free(self, hole):
        return hole.name not in self.taken

    def group_is_free(self, group):
        return all(self.is_free(hole) for hole in self.surface.holes if hole.group == group)
