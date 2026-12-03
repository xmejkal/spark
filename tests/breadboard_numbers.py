"""
The numbers of a breadboard's wire routing (P1559, as `perfboard_numbers.py` is for the perfboard's trails): one helper that
gives, for a `TrackRouting`, the bends of each wire, the bends in all, the most bends on one wire, the wire px and the
dashed wires, so that a change to the router shows what it moved.

The counting rules:
 - bends: `JumperPath.bends`, the corners of a drawn wire between its two holes.
 - wire px: the sum of the Manhattan pieces of `JumperPath.points`, rounded to whole px.
 - dashed: the steps whose `fallback` is `BENDS`; a step with `NO_WAY` is not drawn and has no px.
"""

import collections

Numbers = collections.namedtuple("Numbers", "bends_in_all most_on_one_wire dashed wire_px")


def of_wire(path):
    """The Manhattan length in px of one JumperPath."""
    return sum(abs(x2 - x1) + abs(y2 - y1) for (x1, y1), (x2, y2) in zip(path.points, path.points[1:]))


def numbers_of(routing):
    """The Numbers of one TrackRouting."""
    paths = routing.paths.values()
    return Numbers(sum(path.bends for path in paths), max(path.bends for path in paths),
                   sorted(step for step, path in routing.paths.items() if path.fallback == "bends"),
                   round(sum(of_wire(path) for path in paths)))
