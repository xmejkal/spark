"""
The one weighted search of the layout library (P1523): `GridSearch` finds the best path of a state graph by A star, and its
`SearchRules` say what a state is, where it can go, what each step weighs, when it is the goal and what it is least to go
on. The perfboard's trails use it (`perfboard.PadLatticeRules`); the breadboard's `TrackRouting` can move onto it with the
same bytes (its heap holds `(f, g) + state`, and its rules give the state as the tie key). It imports nothing.
"""

import collections
import heapq

# --- MVP ---
#: Result: the best path of one search, its `states` from a start to the goal, both counted, and its `weight`.
BestPath = collections.namedtuple("BestPath", "states weight")


class SearchRules:
    """
    Strategy: the rules of one search. A state is any hashable value. `moves(state)` gives each (next state, the weight of
    that step), `is_goal(state)` says whether a way ends there, and `heuristic(state)` is the least the rest of the way can
    weigh: never more than the truth, so that the first goal the search takes is a best one. `tie_key(state, pushed)` is the
    part of the heap's order after the weights: the order the states were pushed in by default, or the state itself when the
    rules want the lowest state to win a tie, as `TrackRouting`'s do. `pushed` is the number of states pushed so far.
    """

    def moves(self, state):
        raise NotImplementedError

    def is_goal(self, state):
        raise NotImplementedError

    def heuristic(self, state):
        raise NotImplementedError

    def tie_key(self, state, pushed):
        return (pushed,)


class GridSearch:
    """
    Service: `best_path(starts, rules, bound=None, budget=None)` gives the `BestPath` of the least weight from any of `starts`
    (each `(state, its weight)`) to a goal of `rules`, or None. A state leaves the heap in the order of (weight so far plus
    heuristic, weight so far, `rules.tie_key`), so the same input gives the same answer. `bound` keeps only ways that weigh
    less than it (a way that reaches it is cut, and so is every way the heuristic puts at or over it), and `budget` stops
    one search after that many states, which is no proof that there is no way. `expanded` is the number of states all the
    searches of this instance took, and `cut_short` the number that `budget` stopped before they found a way or ran out of
    states.
    """

    def __init__(self):
        self.expanded = 0
        self.cut_short = 0

    def best_path(self, starts, rules, bound=None, budget=None):
        heap, parents, weights, closed, pushed = [], {}, {}, set(), 0
        for state, weight in starts:
            if state in weights and weights[state] <= weight:
                continue
            at = weight + rules.heuristic(state)
            if bound is not None and at >= bound:
                continue
            parents[state], weights[state] = None, weight
            heapq.heappush(heap, (at, weight, rules.tie_key(state, pushed), state))
            pushed += 1
        taken = 0
        while heap and (budget is None or taken < budget):
            _, weight, _, state = heapq.heappop(heap)
            if state in closed:
                continue
            closed.add(state)
            taken += 1
            if rules.is_goal(state):
                self.expanded += taken
                return BestPath(self._back(state, parents), weight)
            for after, step in rules.moves(state):
                if after in closed:
                    continue
                total = weight + step
                at = total + rules.heuristic(after)
                if bound is not None and at >= bound:
                    continue
                if total < weights.get(after, total + 1):
                    parents[after], weights[after] = state, total
                    heapq.heappush(heap, (at, total, rules.tie_key(after, pushed), after))
                    pushed += 1
        self.expanded += taken
        self.cut_short += bool(heap) and budget is not None and taken >= budget
        return None

    @staticmethod
    def _back(state, parents):
        states = []
        while state is not None:
            states.append(state)
            state = parents[state]
        return states[::-1]
# --- end MVP ---
