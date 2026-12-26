"""
The numbers of a perfboard's trails (P1523, from the spike P1544's measurer): one helper that gives, for the joins of a plan
and the pin pads of its parts, the length, the bends, the tight pads, the pads beside a pin, the smallest gap, the kinds and
the jumpers. P1527 and P1552 read their numbers from it. A pad is a hole name such as "a12": letters are the row, digits the
column.

The counting rules:
 - length: pitches end to end, the holes of a join less one. The sum counts a jumper's two holes as one pitch.
 - bend: a middle pad where a trail changes direction.
 - middle pad: a pad of a trail that is no pin's pad.
 - net: the trails that share an end name (the core's `DisjointSets`).
 - tight pad: a middle pad one pitch, in a straight line, from a middle pad of another net's trail. Both pads of such a pair
   count, each in its own trail. `TightPads` of the area counts them, the one place that does (the scene reads it too).
 - beside a pin: a middle pad that is a straight neighbour of a pin pad of another net. A pin that no trail uses counts as
   another net's, and so do the board's other ground pins.
 - smallest gap: the least distance in pitches between a middle pad and a middle pad or a pin pad of another net.
"""

import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import collections  # noqa: E402

from platform_base.core.disjoint_sets import DisjointSets  # noqa: E402
from spark.perfboard.tight_pads import TightPads  # noqa: E402

STRAIGHT = ((1, 0), (-1, 0), (0, 1), (0, -1))


#: A pad as `TightPads` reads it: its name and its cell.
Pad = collections.namedtuple("Pad", "name cell")
#: A join as `TightPads` reads it: its kind, its pads and its end names.
Join = collections.namedtuple("Join", "kind holes ends")


def cell_of(name):
    """The (column, row) of a pad name such as "a12" (column 12, row 1)."""
    letters, digits = re.fullmatch(r"([a-z]+)(\d+)", name).groups()
    row = 0
    for letter in letters:
        row = row * 26 + ord(letter) - 96
    return int(digits), row


class TrailNumbers:
    """
    Value: the numbers of `joins`, each a dict with `kind`, `holes` (pad names) and `ends`, over `pins`, the names of every
    pin pad of every part. `rows` are one dict for each join (`length`, `bends`, `beside_pin`, `kind`) and `tight_pads` the area's `TightPads` of them; the
    properties are the sums, and `gap` is the smallest gap in pitches of any trail, None when it has none.
    """

    def __init__(self, joins, pins):
        self.joins, self.pins = list(joins), set(pins)
        sets = DisjointSets([(join["ends"][0], join["ends"][-1]) for join in self.joins])
        self.net = [sets.find(join["ends"][0]) for join in self.joins]
        self.pin_net = {}
        for join, net in zip(self.joins, self.net):
            for hole in (join["holes"][0], join["holes"][-1]):
                if hole in self.pins:
                    self.pin_net[hole] = net
        self.middle = [[hole for hole in join["holes"] if hole not in self.pins] for join in self.joins]
        self.rows = [self._row(index) for index in range(len(self.joins))]
        self.tight_pads = TightPads([Join(join["kind"], tuple(Pad(name, cell_of(name)) for name in join["holes"]), tuple(join["ends"]))
                                     for join in self.joins])
        self.gap = self._gap()

    def _row(self, index):
        join, net = self.joins[index], self.net[index]
        cells = [cell_of(hole) for hole in join["holes"]]
        bends = sum(1 for before, here, after, hole in zip(cells, cells[1:], cells[2:], join["holes"][1:])
                    if hole not in self.pins and (here[0] - before[0], here[1] - before[1]) != (after[0] - here[0], after[1] - here[1]))
        other_pins = {cell_of(hole) for hole in self.pins if self.pin_net.get(hole) != net}
        mine = [cell_of(hole) for hole in self.middle[index]]
        return {"kind": join["kind"], "length": len(join["holes"]) - 1, "bends": bends,
                "beside_pin": sum(1 for cell in mine if self._beside(cell, other_pins))}

    @staticmethod
    def _beside(cell, cells):
        return any((cell[0] + dx, cell[1] + dy) in cells for dx, dy in STRAIGHT)

    def _gap(self):
        gaps = []
        for index, middle in enumerate(self.middle):
            net = self.net[index]
            others = [cell_of(hole) for other, row in enumerate(self.middle) if self.net[other] != net for hole in row]
            others += [cell_of(hole) for hole in self.pins if self.pin_net.get(hole) != net]
            gaps += [math.dist(cell_of(hole), other) for hole in middle for other in others]
        return min(gaps, default=None)

    def total(self, key):
        return sum(row[key] for row in self.rows)

    @property
    def length(self):
        return self.total("length")

    @property
    def bends(self):
        return self.total("bends")

    @property
    def most_bends(self):
        return max((row["bends"] for row in self.rows), default=0)

    @property
    def tight(self):
        return self.tight_pads.count

    @property
    def beside_pin(self):
        return self.total("beside_pin")

    @property
    def kinds(self):
        return [row["kind"] for row in self.rows]

    @property
    def jumpers(self):
        return self.kinds.count("jumper")


def scene_joins(trails):
    """The joins of a router's answer (`Trail`s and jumpers) as the dicts `TrailNumbers` reads."""
    return [{"kind": trail.kind, "holes": [hole.name for hole in trail.holes], "ends": list(trail.ends)} for trail in trails]


class RoutedProject:
    """Service: one project of `tests/data/breadboard` routed on the FIT0193 by `router`: its `points`, `trails`, `numbers`, the
    `connections` to join and the same-pins check's `differences`."""

    def __init__(self, name, router):
        import json
        from spark.breadboard import planned_layout
        from spark.breadboard.drawing_match import DrawnNets
        from spark.perfboard.perfboard_planner import PerfboardPlanner
        from spark.perfboard.perfboard_surface import PerfboardSurfaceMaker
        from spark.perfboard.point_pads import PointPadsBuilder
        root = Path(__file__).resolve().parent.parent
        record = json.loads((root / "parts" / "dfrobot-fit0193.json").read_text())
        board = PerfboardSurfaceMaker().make(record)
        read = planned_layout.read_build(root / "tests" / "data" / "breadboard" / name / "requirements.json")
        geometry, catalog = planned_layout.load_part_inputs(read)
        layout = PerfboardPlanner().plan(board, geometry, catalog)
        builder = PointPadsBuilder(geometry, catalog)
        self.points = builder.points(read.steps.points, layout.parts)
        ledger = builder.ledger(board, layout.parts)
        self.router = router
        self.trails = router.route(self.points, ledger)
        self.differences = DrawnNets(layout.parts, self.trails, geometry).differences(read.steps.points, catalog)
        self.connections = sum(len(point.ends) - 1 for point in self.points)
        pins = {hole.name for part in layout.parts for hole in part.holes.values()}
        self.numbers = TrailNumbers(scene_joins(self.trails), pins)
