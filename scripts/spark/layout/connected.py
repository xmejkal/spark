"""Which groups of a surface its joins connect, and the one union-find in scripts/spark (P1355)."""


class DisjointSets:
    """Value: which keys the pairs it was given join, directly or through other keys: the one union-find in
    scripts/spark (P1355). A key is any hashable value and is never parsed: two keys are one only when they are equal."""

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
