"""
A perfboard trail kept through one pad (P1552): `PerfboardJoinEditRules`, the perfboard's `JoinEditRules`. A join edit holds the one pad
the trail runs through; the trail is two legs of the weighted search, one from each end to the pad. It imports the core, `spark.layout`
and the area's `trail_router` and `trail_search` only.
"""

from spark.layout.layout_codes import HOLE_TAKEN, HOLE_UNKNOWN, NO_TRAIL_THROUGH, THROUGH_ONE_PAD
from spark.layout.layout_edits import JoinEditRules, join_subject
from spark.layout.placement import NotHereResult
from spark.perfboard.trail_router import OrderRun, PadNets, PointPads, Trail, end_nodes, trail_kind


# --- MVP ---
class PerfboardJoinEditRules(JoinEditRules):
    """
    Strategy (P1552): a join edit of a perfboard names two ends of one point and one free pad of the lattice. `hold` gives the
    `Trail` from the later end (in the point's order) to the earlier one through the pad, its middle pads and the pad claimed in the
    ledger, or a NotHereResult. `rest` gives a point of three ends or more less its later end of the edit, the earlier end taking the
    kept trail's pads as its contact, so the other ends route to the kept trail. Searched by `search`, a `TrailSearch`.
    shortcut: the other trails are not weighed against the kept trail, a fresh `OrderRun` knows none of its pads as a trail's; upgrade
    when a run shows tight pads beside one.
    """

    def __init__(self, search):
        self.search = search

    def matches(self, edit, point):
        return len(edit.ends) == 2 and set(edit.ends) <= set(point.ends)

    def hold(self, edit, point, ledger):
        if len(edit.holes) != 1:
            return NotHereResult(THROUGH_ONE_PAD, {})
        surface = ledger.surface
        pad = next(hole for hole in surface.holes if hole.name == edit.holes[0])
        if surface.pin_hole_at(pad.cell) is None:
            return NotHereResult(HOLE_UNKNOWN, {"hole": pad.name, "holes": surface.hole_words})
        if not ledger.is_free(pad):
            return NotHereResult(HOLE_TAKEN, {"hole": pad.name, "by": ledger.taken[pad.name]})
        first, later = sorted(edit.ends, key=point.ends.index)
        nodes = dict(zip(point.ends, end_nodes(point)))
        run = OrderRun(surface, ledger.taken, self.search, PadNets.of([point], ledger))
        run.net = 0
        legs = []
        for end in (first, later):
            found = self.search.find(nodes[end], {pad.cell}, run)
            if found is None:
                return NotHereResult(NO_TRAIL_THROUGH, {"ends": edit.subject, "pad": pad.name})
            legs.append(found[0])
            for cell in found[0][1:]:  # the next leg may not take this one's pads
                run.taken.add(surface.cells[cell].name)
                run.trail_net[cell] = 0
        cells = legs[1] + legs[0][-2::-1]  # from the later end to the earlier one, the pad once
        holes = tuple(surface.cells[cell] for cell in cells)
        for hole in holes[1:-1]:
            ledger.claim(hole, join_subject(edit.ends))
        return Trail(trail_kind(point.kind, len(holes)), holes, (later, first))

    def rest(self, point, held):
        """The point less the later end of `held`, with the kept trail's pads in the earlier end's contact, or None with two ends."""
        later, first = held.ends
        if len(point.ends) < 3:
            return None
        nodes = dict(zip(point.ends, end_nodes(point)))
        nodes[first] = nodes[first] + tuple(hole for hole in held.holes if hole not in nodes[first])
        keep = [number for number, end in enumerate(point.ends) if end != later]
        return PointPads(point.kind, tuple(point.holes[number] for number in keep), tuple(point.ends[number] for number in keep),
                         tuple(nodes[point.ends[number]] for number in keep if len(nodes[point.ends[number]]) > 1))

    def reroute(self, join, held, ledger):
        return join
# --- end MVP ---
