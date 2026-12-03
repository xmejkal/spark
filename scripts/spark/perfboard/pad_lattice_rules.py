"""
The rules of one weighted search of a trail on the pad lattice (P1523): `PadLatticeRules`, a `SearchRules` of `GridSearch`.
A state is a pad and the way the trail came into it, so that a bend has a weight. It imports the layout library only.
"""

from spark.layout.grid_search import SearchRules

# --- MVP ---
#: The neighbours of a pad (column, row) that a trail steps to: right, left, down, up. The same four as the breadth first search's.
STEPS = ((1, 0), (-1, 0), (0, 1), (0, -1))


class PadLatticeRules(SearchRules):
    """
    Strategy: the rules of one trail from the pads of one end to the pads `held`, over an `OrderRun` (`run`) that says which
    pad is `free`, which net each laid trail's pad and each pin pad belongs to (`run.trail_net`, `run.nets.pin_net`) and the net
    of the point now routed (`run.net`). A state is (pad, the step it came by), the step None at a start pad.

    Hard rules: a pad that is no pad, a pin's pad or another trail's pad is never entered, as today's, and so no bare trail
    crosses another. With `keeps_apart` a pad beside another net's trail or pin is never entered either. The weights of a
    step (`JoinWeights`): the pad it enters, a bend where it turns at the pad it leaves, a pad beside another net's trail
    laid so far, a pad beside a pin of another net. A pin of no point is another net's to every trail; a point's own pins and
    contact pads are its own. A held pad is the goal and weighs a pad. The heuristic is the pad weight for each pitch to the
    nearest held pad, never more than the way weighs, and the tie goes to the state pushed first.
    """

    def __init__(self, run, held, weights, keeps_apart=False):
        self.run, self.held, self.weights, self.keeps_apart = run, held, weights, keeps_apart
        self.net, self.pin_net, self.trail_net = run.net, run.nets.pin_net, run.trail_net
        self._nearest = {}

    def moves(self, state):
        cell, came = state
        weights = self.weights
        for step in STEPS:
            near = (cell[0] + step[0], cell[1] + step[1])
            if near in self.held:
                weight = weights.pad
            elif self.run.free(near):
                tight, beside_pin = self.is_beside_trail(near), self.is_beside_pin(near)
                if self.keeps_apart and (tight or beside_pin):
                    continue
                weight = weights.pad + (weights.beside_trail if tight else 0) + (weights.beside_pin if beside_pin else 0)
            else:
                continue
            if came is not None and step != came:
                weight += weights.bend
            yield (near, step), weight

    def is_goal(self, state):
        return state[0] in self.held and state[1] is not None

    def heuristic(self, state):
        cell = state[0]
        if cell not in self._nearest:
            self._nearest[cell] = self.weights.pad * min(abs(cell[0] - goal[0]) + abs(cell[1] - goal[1]) for goal in self.held)
        return self._nearest[cell]

    def is_beside_trail(self, cell):
        """True when a pad one pitch, straight, from `cell` is a middle pad of another net's trail laid so far."""
        return any(self.trail_net.get((cell[0] + dx, cell[1] + dy), self.net) != self.net for dx, dy in STEPS)

    def is_beside_pin(self, cell):
        """True when a pad one pitch, straight, from `cell` is a pin pad of another net, or of no net."""
        return any(self.pin_net.get((cell[0] + dx, cell[1] + dy), self.net) != self.net for dx, dy in STEPS)
# --- end MVP ---
