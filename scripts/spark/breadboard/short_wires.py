"""
The rules that keep a breadboard's wires short (the PO, 2026-12-26: "just pick the shortest paths"). Each picks where a wire ends, before
`wire_routing` draws its way around the parts:

    rail first           power and ground meet on a rail (P953, `wiring_steps`); every other rule keeps it
    near side            a part goes on the side of the gap where the board's pins that it is wired to are (`near_side`, `near_place`)
    nearest rail         of the two rails of a sign, a point takes the one with the shortest wires (`rail_run`)
    nearest ground pin   a board with more than one ground pin uses the one with the shortest wires (`nearest_ground`)

A length is an estimate in px: along the rows and columns, with the way around a body that stands between (`run_px`). Nothing here imports `drawing`.
"""

import collections

from spark.design.circuit_ends import BOARD, RESISTOR
from spark.layout.placement import legal_places

#: The side above the gap, the last letter of its rows' groups. Below it is first fit's own side.
TOP = "t"


def run_px(one, other, boxes):
    """About how long a wire from hole `one` to hole `other` is, and the way to the nearer edge of each body that stands between them
    over the column of `one`: the wire goes along that body to get out, beside others that do the same."""
    top, bottom = sorted((one.y, other.y))
    around = sum(min(one.x - box.left, box.right - one.x) for box in boxes
                 if box.left < one.x < box.right and top < box.bottom and box.top < bottom)
    return abs(one.x - other.x) + bottom - top + around


def rail_run(rail, holes, free, boxes):
    """How long the wires from `holes` to `rail` are, each to its best hole of `free`; endless when the rail has none. Rounded, so
    that equal ways tie."""
    return round(sum(min((run_px(one, hole, boxes) for hole in free if hole.group == rail), default=float("inf")) for one in holes), 3)


def near_side(component, points, side_of):
    """The side of the gap (t or b) where most of the board's pins that `component` is wired to are, straight or through a resistor;
    None on a tie. `side_of(end)` is the side of a board's end."""
    own = [point for point in points if any(end.component == component for end in point.ends)]
    through = {end.component for point in own for end in point.ends if end.kind == RESISTOR} - {component}
    reached = own + [point for point in points if point not in own and any(end.component in through for end in point.ends)]
    sides = collections.Counter(side_of(end) for point in reached for end in point.ends if end.kind == BOARD).most_common(2)
    return None if not sides or len(sides) == 2 and sides[0][1] == sides[1][1] else sides[0][0]


def near_place(footprint, places_of, turns, pins, allowed):
    """The PlaceHoles of a part with the most of its wired `pins` on its near side, or None when it fits nowhere. Above the gap the part is
    tried the other way round first, so that its body looks at the gap and the holes behind its pins stay free. `places_of(turns)`
    gives the places in first fit's order, and `allowed` is (ledger, check)."""
    ledger, check = allowed
    orders = [turns] if ledger.near_side != TOP else [tuple((turn + 180) % 360 for turn in turns), turns]
    fits = [next(legal_places(footprint, places_of(order), ledger, check), None) for order in orders]
    return min((one for one in fits if one), key=lambda one: sum(one.pins[pin].group[-1] != ledger.near_side for pin in pins), default=None)


def nearest_ground(choices, plan, boxes_of):
    """The one of `choices` (each a geometry and its catalog, with one ground pin) whose layout, `plan(*choice)`, has the shortest wires; the first
    on a tie."""
    def length(choice):
        layout = plan(*choice)
        return round(sum(run_px(jumper.one, jumper.other, boxes_of(layout)) for jumper in layout.jumpers), 3)

    return min(choices, key=length) if len(choices) > 1 else choices[0]
