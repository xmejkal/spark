"""
The tight pads of a perfboard's trails (P1523): `TightPads` finds each middle pad that lies one pitch, in a straight line, from a
middle pad of another net's trail, which `show-layout` names in the step of the trail that makes it. The one place that counts
them: the scene, the plan's note and the tests all read it. It imports the core and the area's `pad_lattice_rules` (the neighbours) only.
"""

import collections

from platform_base.core.disjoint_sets import DisjointSets
from spark.perfboard.pad_lattice_rules import NEIGHBOURS

# --- MVP ---
#: Value: one tight pair: the `join` (its place in the list) of the later trail, its pad `hole`, and the other net's pad
#: `beside`, both holes of the surface (a `cell` and a `name`).
TightPair = collections.namedtuple("TightPair", "join hole beside")


class TightPads:
    """
    Value: the tight pads of `joins`, in the order of the steps they make. A middle pad is a pad of a trail that is neither of
    its two end pads (a pin's pad, or the pad where it meets an earlier trail of its point). A net is the trails that share an
    end name (the core's `DisjointSets`), so a trail never lies tight to its own net's. A pair is listed once, at the trail with
    the later place in `joins`, the one that "makes" it: `pairs` is every `TightPair`, `of(join)` those of one trail, `count` is
    the number of tight pads (both pads of a pair, each once however many neighbours it has) and `steps_of(steps)` the steps,
    each the number `steps` gives its trail, that make a pair. A jumper, which has two holes, has no middle pad.
    """

    def __init__(self, joins):
        joins = list(joins)
        sets = DisjointSets([(join.ends[0], join.ends[-1]) for join in joins])
        self.net = [sets.find(join.ends[0]) for join in joins]
        self.middle = [{hole.cell: hole for hole in join.holes[1:-1]} for join in joins]
        self.owner = {cell: (index, hole) for index, row in enumerate(self.middle) for cell, hole in row.items()}
        self.pairs, tight = [], collections.defaultdict(set)
        for index, hole, other, beside in self._touching():
            tight[index].add(hole.cell)
            tight[other].add(beside.cell)
            if other < index:
                self.pairs.append(TightPair(index, hole, beside))
        self.count = sum(len(cells) for cells in tight.values())
        self.pairs.sort(key=lambda pair: (pair.join, pair.hole.cell, pair.beside.cell))

    def _touching(self):
        """(the place of a trail, its middle pad, the place of another net's trail, its pad) for each pair of middle pads one
        pitch apart, straight, of two nets, in both directions."""
        for index, row in enumerate(self.middle):
            for cell, hole in row.items():
                found = (self.owner.get((cell[0] + dx, cell[1] + dy)) for dx, dy in NEIGHBOURS)
                yield from ((index, hole) + one for one in found if one is not None and self.net[one[0]] != self.net[index])

    def of(self, join):
        """The pairs of the trail at place `join`, by its pad."""
        return [pair for pair in self.pairs if pair.join == join]

    def steps_of(self, numbers):
        """The distinct numbers, `numbers[join]`, of the trails that make a pair, in order."""
        return sorted({numbers[pair.join] for pair in self.pairs})
# --- end MVP ---
