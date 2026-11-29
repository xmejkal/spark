"""Which groups of a surface its joins connect, and the one union-find in scripts/spark (P1355)."""

import collections

from spark.layout.layout_codes import JOINED_TO_OTHER, JOINED_TO_UNUSED, NOT_JOINED


class DisjointSets:
    """Value: which keys the pairs it was given join, directly or through other keys: the one union-find in
    scripts/spark (P1355). A key is any hashable value and is never parsed: two keys are one only when they are
    equal."""

    def __init__(self, pairs=()):
        self._parent = {}
        for one, other in pairs:
            self._parent.setdefault(one, one)
            self._parent.setdefault(other, other)
            one, other = self.find(one), self.find(other)
            if one != other:
                self._parent[other] = one

    def __contains__(self, key):
        """Whether a pair named `key`."""
        return key in self._parent

    def find(self, key):
        """The root of `key`'s set: one key for every key joined with it, and `key` itself when no pair named it."""
        while self._parent.get(key, key) != key:
            key = self._parent[key]
        return key


#: Result: one end the joins connect differently from the points: its code, the end's name and the name of the end or
#: pin it is, or is not, joined to.
DifferenceResult = collections.namedtuple("DifferenceResult", "code subject other")


def _pairs(holes):
    """The pairs of groups that one join or one contact connects: its first hole's group with each other hole's."""
    return [(holes[0].group, hole.group) for hole in holes[1:]]


class ConnectedGroups:
    """Value: which groups of one surface its joins (anything with `kind`, `holes` and `ends`, such as `joins.Join`, each read as every hole it touches) and its parts'
    contacts (the holes of the pins joined inside one part) connect, and where that differs from the points."""

    def __init__(self, joins, contacts=()):
        self._sets = DisjointSets([pair for join in joins for pair in _pairs(join.holes)]
                                  + [pair for holes in contacts for pair in _pairs(holes)])

    def differences(self, points, unnamed):
        """[DifferenceResult], in the order of the points: each end not joined to its point's first end, then each end
        joined to an earlier point, one per pair of points; then each pin of `unnamed` whose group is in a point's set.
        `points` is each point's ends as (name, group); `unnamed` is (name, group) of each pin no point names."""
        found, owner, said = [], {}, set()
        for number, point in enumerate(points):
            ends = [(name, self._sets.find(group)) for name, group in point]
            if not ends:
                continue
            first, first_root = ends[0]
            found += [DifferenceResult(NOT_JOINED, name, first) for name, root in ends[1:] if root != first_root]
            for name, root in ends:
                other, other_name = owner.setdefault(root, (number, name))
                if other != number and (other, number) not in said:
                    said.add((other, number))
                    found.append(DifferenceResult(JOINED_TO_OTHER, name, other_name))
        roots = [(name, self._sets.find(group)) for name, group in unnamed]
        return found + [DifferenceResult(JOINED_TO_UNUSED, owner[root][1], name)
                        for name, root in roots if root in owner]
