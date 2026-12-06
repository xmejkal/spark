"""
P1501 S3a: the pass line. The pad lattice's router joins every connection of button-light (and of button-light-xiao) on the
FIT0193, and the same-pins check, `ConnectedGroups` over the trails and the contacts of the parts, finds no difference.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_perfboard_trails
"""

import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import layout  # noqa: E402
from spark.breadboard import planned_layout  # noqa: E402
from spark.breadboard.wiring_steps import StepPoint  # noqa: E402
from spark.layout.edit_layout import save  # noqa: E402
from spark.layout.layout_codes import LayoutError  # noqa: E402
from spark.layout.layout_edits import LayoutEdits, SurfaceEdits  # noqa: E402
from spark.breadboard.drawing_match import DrawnNets  # noqa: E402
from spark.perfboard.perfboard_planner import PerfboardPlanner  # noqa: E402
from spark.perfboard.perfboard_surface import PerfboardSurfaceMaker  # noqa: E402
from spark.perfboard.point_pads import PointPadsBuilder  # noqa: E402
from spark.perfboard.trail_router import PadLatticeJoinRouter  # noqa: E402

DATA = ROOT / "tests" / "data"
RECORD_ID = "dfrobot-fit0193"
RECORD = json.loads((ROOT / "parts" / "dfrobot-fit0193.json").read_text())


class Routed:
    """One project routed on the FIT0193: its points, its answer (the router keeps the states it took) and the check's differences."""

    def __init__(self, name):
        board = PerfboardSurfaceMaker().make(RECORD)
        read = planned_layout.read_build(DATA / "breadboard" / name / "requirements.json")
        geometry, catalog = planned_layout.load_part_inputs(read)
        layout = PerfboardPlanner().plan(board, geometry, catalog)
        builder = PointPadsBuilder(geometry, catalog)
        self.points = builder.points(read.steps.points, layout.parts)
        ledger = builder.ledger(board, layout.parts)
        self.router = PadLatticeJoinRouter()
        self.trails = self.router.route(self.points, ledger)
        self.differences = DrawnNets(layout.parts, self.trails, geometry).differences(read.steps.points, catalog)
        self.connections = sum(len(point.ends) - 1 for point in self.points)


def show_json(name):
    """(exit code, envelope) of `show --surface perfboard --json` on a scratch copy of the project `name`."""
    project = Path(tempfile.mkdtemp()) / name
    shutil.copytree(DATA / "breadboard" / name, project)
    (project / "parts").mkdir(exist_ok=True)
    shutil.copy(ROOT / "parts" / (RECORD_ID + ".json"), project / "parts")
    save(project, LayoutEdits({"perfboard": SurfaceEdits("perfboard", RECORD_ID, ())}))
    out = io.StringIO()
    with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}), contextlib.redirect_stdout(out):
        code = layout.main(["show", "--project", str(project), "--surface", "perfboard", "--json"])
    return code, json.loads(out.getvalue())


class ThePassLineTest(unittest.TestCase):
    #: P1703: the states each route may take, today's count and 10%. The count is the same on every machine, so a busy one
    #: does not fail the gate, as the clock's "under 1 s" did. Without the order memory (`OrderMemory`) they are 50 143 and 49 009.
    STATES = {"button-light": 39400, "button-light-xiao": 48800}

    def check(self, name):
        routed = Routed(name)
        self.assertEqual(len(routed.trails), routed.connections)
        self.assertEqual(routed.differences, [])
        self.assertLess(routed.router.expanded, self.STATES[name])
        owner = {}
        for trail in routed.trails:
            for hole in trail.holes[1:-1]:
                self.assertNotIn(hole.name, owner)
                owner[hole.name] = trail

    def test_button_light_joins_five_of_five_with_no_difference(self):
        self.check("button-light")

    def test_button_light_xiao_joins_every_connection_with_no_difference(self):
        self.check("button-light-xiao")

    def test_neither_project_needs_a_jumper(self):
        """P1502: the planner's router has the jumper fallback, and the two projects still get trails only."""
        for name in ("button-light", "button-light-xiao"):
            with self.subTest(name):
                code, envelope = show_json(name)
                self.assertEqual(code, 0)
                self.assertNotIn("jumper", {join["kind"] for join in envelope["data"]["joins"]})


class ThePointsTest(unittest.TestCase):
    def test_a_ground_point_is_a_bare_wire_and_a_signal_point_a_bridge(self):
        for name in ("button-light", "button-light-xiao"):
            with self.subTest(name):
                self.assertEqual([point.kind for point in Routed(name).points], ["bridge", "bridge", "bare-wire", "bridge"])

    def test_the_end_node_of_a_button_leg_holds_both_pads_of_its_contact(self):
        routed = Routed("button-light")
        ground = routed.points[2]
        self.assertEqual(ground.ends, ("board GND", "LedRed5mm K", "TactileButton B"))
        self.assertEqual([[hole.name for hole in node] for node in ground.contacts], [["c12", "c15"]])


class TheShowTest(unittest.TestCase):
    def test_both_projects_are_joined_with_no_finding_and_a_trail_for_each_connection(self):
        for name in ("button-light", "button-light-xiao"):
            with self.subTest(name):
                code, envelope = show_json(name)
                self.assertEqual((code, envelope["status"], envelope["problems"]), (0, "ok", []))
                self.assertEqual([join["step"] for join in envelope["data"]["joins"]], [6, 7, 8, 9, 10])

    def test_a_point_with_a_supply_stops_the_plan_as_not_drawn_yet(self):
        board = PerfboardSurfaceMaker().make(RECORD)
        read = planned_layout.read_build(DATA / "breadboard" / "button-light" / "requirements.json")
        geometry, catalog = planned_layout.load_part_inputs(read)
        supplied = [StepPoint(read.steps.points[0].ends, "5V", False)]
        with self.assertRaises(LayoutError) as stopped:
            PerfboardPlanner().plan(board, geometry, catalog, supplied)
        self.assertEqual((stopped.exception.code, stopped.exception.subject), ("not_drawn_yet", "5V"))


if __name__ == "__main__":
    unittest.main()
