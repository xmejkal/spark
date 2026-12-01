"""
P1501 S3a: the pass line. The pad lattice's router joins every connection of button-light (and of button-light-xiao) on the
FIT0193, and the same-pins check, `ConnectedGroups` over the trails and the contacts of the parts, finds no difference.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_perfboard_trails
"""

import json
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.breadboard import drawing, planned_layout  # noqa: E402
from spark.layout.connected import ConnectedGroups  # noqa: E402
from spark.perfboard.perfboard_planner import PerfboardPlanner  # noqa: E402
from spark.perfboard.perfboard_surface import PerfboardSurfaceMaker  # noqa: E402
from spark.perfboard.point_pads import PointPadsBuilder  # noqa: E402
from spark.perfboard.trail_router import PadLatticeJoinRouter  # noqa: E402

DATA = ROOT / "tests" / "data"
RECORD = json.loads((DATA / "perfboard" / "dfrobot-fit0193.json").read_text())


class Routed:
    """One project routed on the FIT0193: its points, its answer, the seconds it took and the check's differences."""

    def __init__(self, name):
        board = PerfboardSurfaceMaker().make(RECORD)
        read = planned_layout.read_build(DATA / "breadboard" / name / "requirements.json")
        geometry, catalog = planned_layout.load_part_inputs(read)
        layout = PerfboardPlanner().plan(board, geometry, catalog)
        builder = PointPadsBuilder(geometry, catalog)
        self.points = builder.points(read.build_points if False else read.steps.points, layout.parts)
        ledger = builder.ledger(board, layout.parts)
        self.router = PadLatticeJoinRouter()
        started = time.perf_counter()
        self.trails = self.router.route(self.points, ledger)
        self.seconds = time.perf_counter() - started
        contacts = [[part.holes[pin] for pin in pins if pin in part.holes] for part in layout.parts
                    for pins in (geometry.data["parts"].get(part.type) or {}).get("joined_pins", ())]
        # a pin is named when its pad, or a pad joined with it inside its part, is an end of a point (the spike's way)
        named = {hole.cell for point in self.points for hole in point.holes}
        named |= {hole.cell for node in (n for point in self.points for n in point.contacts) for hole in node}
        unnamed = [("%s %s" % (part.id, pin), hole.group) for part in layout.parts for pin, hole in part.holes.items()
                   if hole.cell not in named]
        ends = [[(name, hole.group) for name, hole in zip(point.ends, point.holes)] for point in self.points]
        self.differences = ConnectedGroups(self.trails, contacts).differences(ends, unnamed)
        self.connections = sum(len(point.ends) - 1 for point in self.points)


class ThePassLineTest(unittest.TestCase):
    def check(self, name):
        routed = Routed(name)
        print("%s: %d trails of %d connections, %d differences, %.4f s, %d orders" % (
            name, len(routed.trails), routed.connections, len(routed.differences), routed.seconds, routed.router.orders_tried))
        self.assertEqual(len(routed.trails), routed.connections)
        self.assertEqual(routed.differences, [])
        used = [hole.name for trail in routed.trails for hole in trail.holes]
        owner = {}
        for trail in routed.trails:
            for hole in trail.holes[1:-1]:
                self.assertNotIn(hole.name, owner)
                owner[hole.name] = trail

    def test_button_light_joins_five_of_five_with_no_difference(self):
        self.check("button-light")

    def test_button_light_xiao_joins_every_connection_with_no_difference(self):
        self.check("button-light-xiao")


if __name__ == "__main__":
    unittest.main()
