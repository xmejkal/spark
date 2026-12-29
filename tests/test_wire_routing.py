"""
The wires around the parts (P953, #1359): each jumper of the drawn breadboard on tracks between the holes, never over
a part's body (scripts/spark/breadboard/wire_routing.py).

    python3 -m unittest tests.test_wire_routing
"""

import hashlib
import os
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ElementTree
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_temp  # noqa: E402,F401
import breadboard_numbers  # noqa: E402
from suite_runs import slow  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from plug_towards_parts import setUpModule, tearDownModule  # noqa: E402,F401  the XIAO sheet these tests were written for
from spark.breadboard import board_marks, breadboard_scene, drawing, label_measure, sheet, svg_diagram, wire_pills, wire_routing  # noqa: E402
from spark.breadboard.spacing import BodyBox  # noqa: E402
from spark.layout.layout_codes import join_subject  # noqa: E402
from spark.layout.surface import Hole  # noqa: E402

DATA = ROOT / "tests" / "data" / "breadboard"
#: The walk's fixture and those of the golden sheets with a picture (the rebuild's runs as its golden only), and the
#: wake-button, whose states P1351 measured.
FIXTURES = ("walk-c6-routes", "button-light-xiao", "button-light", "epaper", "wake-button")
#: The two axes of a run, as the router names them.
HORIZONTAL, VERTICAL = "h", "v"
NS = {"svg": "http://www.w3.org/2000/svg"}
#: Half the white under-stroke, in px: how far a wire reaches either side of its line.
HALF_STROKE = wire_pills.WIRE_SIZES_PX.under_stroke / 2


def _obstacles(layout, bodies):
    """The Obstacles of one drawing: its bodies, with the board's marks."""
    marks = board_marks.BoardMarks(layout.geometry.surface, board_marks.BoardPalette.load().sizes, label_measure.PxLabelMeasure(7))
    return marks.obstacles(bodies)


def routed(fixture):
    """(layout, its BodyBoxes, its TrackRouting) of one fixture, planned in process with an empty store."""
    with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}):
        layout = sheet._plan_layout(sheet._read_build(DATA / fixture / "requirements.json"))
    bodies = [BodyBox.of(part, layout.geometry.part(part.type)) for part in layout.parts]
    return layout, bodies, wire_routing.TrackJumperRouter().routing(layout, _obstacles(layout, bodies))


class NoTries(wire_routing.TrackWeights):
    """Today's weights with no try: a routing with its grid, rings and no_cross, and no wire taken."""
    __slots__ = ()

    def tries(self):
        return ()


class Unrouted(wire_routing.TrackRouting):
    """A routing that takes no search: its grid, rings and no_cross, with no wire taken."""

    def __init__(self, layout, obstacles):
        super().__init__(layout, obstacles, wire_routing.RoutingOptions(NoTries()))


def pieces(points):
    return list(zip(points, points[1:]))


def trimmed(points, by):
    """The points with the first and the last piece cut by `by` px at the hole: the half pitch out of each hole, which
    the planner's hole may put beside a body."""
    def toward(start, end):
        length = abs(end[0] - start[0]) + abs(end[1] - start[1])
        share = min(by, length) / length if length else 0
        return (start[0] + (end[0] - start[0]) * share, start[1] + (end[1] - start[1]) * share)
    points = list(points)
    points[0], points[-1] = toward(points[0], points[1]), toward(points[-1], points[-2])
    return points


def touches(piece, box, by):
    (x1, y1), (x2, y2) = piece
    return (min(x1, x2) - by < box.right and max(x1, x2) + by > box.left and min(y1, y2) - by < box.bottom
            and max(y1, y2) + by > box.top)


class TheRoutesTest(unittest.TestCase):
    """The done-when of P953's PR 2 on the walk and every golden's fixture."""

    @classmethod
    def setUpClass(cls):
        cls.routed = {fixture: routed(fixture) for fixture in FIXTURES}

    def each_path(self):
        for fixture, (layout, bodies, routing) in self.routed.items():
            for jumper in layout.jumpers:
                yield fixture, layout, bodies, jumper, routing.paths[jumper.step]

    def test_every_jumper_has_a_path_or_a_fallback(self):
        for fixture, (layout, _, routing) in self.routed.items():
            self.assertEqual(sorted(routing.paths), sorted(jumper.step for jumper in layout.jumpers), fixture)
            self.assertGreaterEqual(len(routing.paths), 4, fixture)

    def test_no_segment_touches_a_part_body(self):
        for fixture, _, bodies, jumper, path in self.each_path():
            with self.subTest(fixture=fixture, step=jumper.step):
                pitch = 9.6
                touched = [(piece, box) for piece in pieces(trimmed(path.points, pitch / 2)) for box in bodies
                           if touches(piece, box, HALF_STROKE)]
                self.assertEqual(touched, [])

    def test_each_path_starts_and_ends_on_its_holes(self):
        for fixture, _, _, jumper, path in self.each_path():
            with self.subTest(fixture=fixture, step=jumper.step):
                self.assertEqual((path.points[0], path.points[-1]), ((round(jumper.one.x, 3), round(jumper.one.y, 3)),
                                                                     (round(jumper.other.x, 3), round(jumper.other.y, 3))))

    def test_no_wire_has_more_than_4_bends_and_a_dashed_one_more_than_4_and_at_most_8(self):
        for fixture, _, _, jumper, path in self.each_path():
            with self.subTest(fixture=fixture, step=jumper.step):
                self.assertEqual(path.bends, len(path.points) - 2)
                if path.fallback:
                    self.assertEqual((path.fallback, path.bends > 4, path.bends <= 8), ("bends", True, True))
                else:
                    self.assertLessEqual(path.bends, 4)

    def test_every_segment_is_straight_and_after_its_first_half_pitch_lies_on_a_track_or_its_hole_s_column(self):
        for fixture, layout, _, jumper, path in self.each_path():
            surface = layout.geometry.surface
            half, x0, y0 = surface.pitch / 2, min(h.x for h in surface.terminal), min(surface.letters_y.values())
            with self.subTest(fixture=fixture, step=jumper.step):
                for (x1, y1), (x2, y2) in pieces(trimmed(path.points, half)):
                    self.assertTrue(x1 == x2 or y1 == y2)
                    if y1 == y2 and x1 != x2:
                        self.assertEqual(round((y1 - y0) / half) % 2, 1, y1)
                    elif y1 != y2 and x1 not in (round(jumper.one.x, 3), round(jumper.other.x, 3)):
                        self.assertEqual(round((x1 - x0) / half) % 2, 1, x1)

    def test_no_wire_passes_over_a_hole(self):
        for fixture, layout, _, jumper, path in self.each_path():
            holes = [(hole.x, hole.y) for hole in layout.geometry.surface.holes
                     if (hole.x, hole.y) not in ((jumper.one.x, jumper.one.y), (jumper.other.x, jumper.other.y))]
            with self.subTest(fixture=fixture, step=jumper.step):
                over = [hole for piece in pieces(path.points) for hole in holes if touches(piece, BodyBox(*hole, *hole), 1)]
                self.assertEqual(over, [])

    def test_no_two_wires_share_a_segment(self):
        for fixture, (layout, _, routing) in self.routed.items():
            with self.subTest(fixture):
                drawn = [(step, piece) for step, path in routing.paths.items() for piece in pieces(path.points)]
                shared = [(a, b) for index, (a, one) in enumerate(drawn) for b, other in drawn[index + 1:]
                          if a != b and _overlap(one, other) > 0.01]
                self.assertEqual(shared, [])

    def test_crossings_are_right_angles_a_pitch_from_every_bend_and_end(self):
        for fixture, (layout, _, routing) in self.routed.items():
            pitch = layout.geometry.surface.pitch
            with self.subTest(fixture):
                for step, path in routing.paths.items():
                    for other, path2 in routing.paths.items():
                        if step == other:
                            continue
                        for crossing in _crossings(path.points, path2.points):
                            corners = list(path.points) + list(path2.points)
                            self.assertGreaterEqual(min(abs(crossing[0] - x) + abs(crossing[1] - y) for x, y in corners),
                                                    pitch - 0.01, (step, other, crossing))

    def test_no_wire_kept_to_the_rules_passes_beside_another_jumper_s_end(self):
        # an end's dot is 6.8 px wide with its ring, and a wire's white edge reaches 2 px, so a wire closer than
        # `TrackWeights`' end clearance touches it and looks joined
        for fixture, layout, _, jumper, path in self.each_path():
            if path.fallback:
                continue
            ends = [(hole.x, hole.y) for other in layout.jumpers if other.step != jumper.step for hole in (other.one, other.other)]
            with self.subTest(fixture=fixture, step=jumper.step):
                near = [end for piece in pieces(path.points) for end in ends if wire_routing.is_beside_an_end(piece, end)]
                self.assertEqual(near, [])

    def test_the_rings_hold_the_cells_beside_every_end(self):
        # P1350, P1353: an end on the grid keeps the 4 cells beside it, never a diagonal. The XIAO's 3 off-grid rail
        # ends (steps 7, 8 and 9, y 196.3) keep left 3.45 px, down 3.85, down-left 4.74, and up as their leg
        plus = {(1, 0), (0, 1), (-1, 0), (0, -1)}
        off = {(-1, 0), (0, -1), (0, 1), (-1, 1)}
        for fixture, (layout, _, routing) in self.routed.items():
            for jumper in layout.jumpers:
                for hole in (jumper.one, jumper.other):
                    u, v = routing.grid.cell(hole.x, hole.y)
                    held = {(du, dv) for du in range(-3, 4) for dv in range(-3, 4)
                            if (du or dv) and jumper.step in routing.rings.get((u + du, v + dv), set())}
                    rail_end = fixture == "button-light-xiao" and jumper.step in (7, 8, 9) and hole.y == 196.3
                    with self.subTest(fixture=fixture, step=jumper.step):
                        self.assertEqual(held, off if rail_end else plus)

    def test_no_cross_holds_every_end_s_pitch_before_any_wire(self):
        # P1353: with no wire taken, no_cross holds the cells less than a pitch (x plus y) from each hole as drawn.
        # On the XIAO, (-1, -1) of step 7's rail end lies at (88.4, 190.2), 9.3 px from the hole, so it is held
        layout, bodies, _ = self.routed["button-light-xiao"]
        routing = Unrouted(layout, _obstacles(layout, bodies))
        held = {}
        for jumper in layout.jumpers:
            for hole in (jumper.one, jumper.other):
                u, v = routing.grid.cell(hole.x, hole.y)
                held[jumper.step, hole.x, hole.y] = {(du, dv) for du in range(-2, 3) for dv in range(-2, 3)
                                                     if (u + du, v + dv) in routing.no_cross}
        self.assertEqual(held[5, 54.8, 156.6], {(0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)})
        rail = [cells for (step, _, y), cells in held.items() if step == 7 and y == 196.3]
        self.assertEqual(rail, [{(-2, 0), (-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 0), (0, 1), (1, 0)}])

    def test_the_walk_s_result_is_pinned(self):
        # 7 wires around the parts with at most 4 bends, 4 dashed; none over a body (it was 7 before P953). P953 PR 3:
        # power and ground go through the rails, so the five rail wires (3, 4, 5, 8, 9) keep the rules and the four
        # dashed are signals (they were 7, 8, 9 and 11 of 9, now 6, 7, 10 and 11 of 11)
        # P1351: the estimate's ties put wire 6 on 4 bends, so 3 are dashed
        _, _, routing = self.routed["walk-c6-routes"]
        self.assertEqual({step: path.fallback for step, path in routing.paths.items()},
                         {3: "", 4: "", 5: "", 6: "", 8: "", 9: "", 12: "", 13: "", 7: "bends", 10: "bends",
                          11: "bends"})

    def test_the_xiao_s_wire_7_is_no_longer_dashed_as_ground_goes_to_the_rail(self):
        # before P953 PR 3 its wire 7 (board GND to the LED's K row) was dashed: its end lay between a body and another
        # end. Now board GND, the LED's K and the button's B each run to the bottom - rail, and every wire keeps the rules.
        _, _, routing = self.routed["button-light-xiao"]
        # P2029: the grid ends inside the body, so wires 5 and 9 bend more than 4 times; main drew them solid past its edge
        self.assertEqual({step: path.fallback for step, path in routing.paths.items()},
                         {5: "bends", 6: "", 7: "", 8: "", 9: "bends"})

    def test_the_other_fixtures_results_are_pinned(self):
        # each dashed wire's end lies between bodies or other ends, where 4 bends do not reach it
        # P953 PR 3: ground on the button-light goes to the - rail and no wire is dashed (its 7 was); the e-paper's
        # dashed are signals (they were 4 and 8 of 3 to 10, now 5, 11 and 12 of 3 to 12)
        self.assertEqual({step: path.fallback for step, path in self.routed["button-light"][2].paths.items()},
                         {5: "", 6: "", 7: "", 8: "", 9: ""})
        # P1334: the swapped FireBeetle rows move the e-paper's routes (measured in P1350's S1, 2026-11-28);
        # P1351: wire 4 is solid and wire 5 dashed (measured in P1351's S1)
        self.assertEqual({step: path.fallback for step, path in self.routed["epaper"][2].paths.items()},
                         {3: "", 4: "", 7: "", 8: "", 9: "", 10: "", 5: "bends", 6: "bends", 11: "bends", 12: "bends"})

    def test_no_search_is_cut_short_by_its_budget(self):
        # a search the budget stops returns no way as a search with no way does; the largest that found one took 35897,
        # and the largest with no way 73108 (P1351)
        self.assertEqual({fixture: routing.cut_short for fixture, (_, _, routing) in self.routed.items()},
                         {fixture: 0 for fixture in FIXTURES})

    def test_each_fixture_s_searches_take_their_pinned_states(self):
        # the states the searches took, in place of seconds: the walk's 233824 on 2026-11-20, 133191 on 2026-11-28
        # (P1351). P1356: each fixture's, pinned before the search moves (the design's PR 15). P1892: the XIAO's 20111 became
        # 20983 when the half board took its record's body and its numbers moved inside it. P2029: 23993, its grid ends inside the body
        self.assertEqual({fixture: routing.expanded for fixture, (_, _, routing) in self.routed.items()},
                         {"walk-c6-routes": 133191, "button-light-xiao": 23993, "button-light": 12497, "epaper": 241253,
                          "wake-button": 412})


class TheNumbersTest(unittest.TestCase):
    """Today's numbers of the five fixtures (P1559, seen on main 62f158ae): the table that a move of the search must not
    change. The wire px are the Manhattan pieces of each drawn path."""

    NUMBERS = {
        "walk-c6-routes": ((54, 8, [7, 10, 11], 6019), 133191),
        "button-light-xiao": ((26, 8, [5, 9], 1423), 23993),  # P2029: (20, 4, [], 1324) and 20983 before its grid ended inside the body;  # P1892: 1344 px and 20111 states before the half board stood for its record
        "button-light": ((20, 4, [], 970), 12497),
        "epaper": ((52, 8, [5, 6, 11, 12], 4061), 241253),
        "wake-button": ((16, 4, [], 643), 412),
    }

    def test_the_numbers_of_each_fixture_are_pinned(self):
        routed_ones = {fixture: routed(fixture)[2] for fixture in FIXTURES}
        self.assertEqual({fixture: (tuple(breadboard_numbers.numbers_of(routing)), routing.expanded, routing.cut_short)
                          for fixture, routing in routed_ones.items()},
                         {fixture: (numbers, expanded, 0) for fixture, (numbers, expanded) in self.NUMBERS.items()})


class TheEstimateTest(unittest.TestCase):
    """P1351: the search's estimate never counts more than the rest of the way can cost."""

    @classmethod
    def setUpClass(cls):
        cls.layout, bodies, _ = routed("button-light")
        cls.routing = Unrouted(cls.layout, _obstacles(cls.layout, bodies))

    def test_the_estimate_beside_the_goal_counts_one_bend(self):
        # came: 0 right, 1 down, 2 left, 3 up. A run across that stands on the goal's column bends into it at once
        # (1 bend), and the goal itself counts none. The cases: 4 beside the goal (main gave 13, 13, 17 and 8), then
        # 5 elsewhere
        goal = (10, 20)
        expected = {(10, 19, 0): 5, (10, 21, 2): 5, (10, 15, 0): 9, (10, 20, 1): 0, (7, 19, 0): 8, (13, 19, 0): 16,
                    (10, 17, 1): 3, (10, 23, 1): 11, (11, 15, 3): 14}
        got = {key: self.routing._estimate(key + (0, 2, 2), goal) for key in expected}
        self.assertEqual(got, expected)

    def test_no_move_lowers_the_estimate_by_more_than_it_costs(self):
        # the search closes a state for good, so it needs a consistent estimate: _estimate(state) <= extra +
        # _estimate(next), and 0 at the goal. The first 3000 states of each jumper, breadth first from its two legs
        for jumper in self.layout.jumpers:
            search = self.routing._of(jumper, 4, False)
            seen, queue = set(), []
            for move in (1, 3):
                leg = wire_routing._step(search.start, move)
                if self.routing._leg_ok(leg, search):
                    queue.append(leg + (move, 0, 1, 2))
            while queue and len(seen) < 3000:
                state = queue.pop(0)
                if state in seen:
                    continue
                seen.add(state)
                for nxt, extra in self.routing._moves(state, search):
                    with self.subTest(step=jumper.step, state=state, nxt=nxt):
                        self.assertLessEqual(self.routing._estimate(state, search.goal),
                                             extra + self.routing._estimate(nxt, search.goal))
                        if nxt[:2] == search.goal:
                            self.assertEqual(self.routing._estimate(nxt, search.goal), 0)
                    queue.append(nxt)


class TheWeightsTest(unittest.TestCase):
    """P1356: the router's weights, one Value with today's numbers."""

    @classmethod
    def setUpClass(cls):
        cls.layout, bodies, _ = routed("button-light")
        cls.obstacles = _obstacles(cls.layout, bodies)

    def routing(self, weights):
        return wire_routing.TrackRouting(self.layout, self.obstacles, wire_routing.RoutingOptions(weights))

    def test_each_default_is_today_s_number(self):
        self.assertEqual(wire_routing.TrackWeights()._asdict(),
                         {"cell": 1, "outside": 2, "beside_a_line": 2, "bend": 4, "cross": 6, "most_bends": 4,
                          "fallback_bends": 8, "band": 4, "leg_clearance_px": 2.5, "end_clearance_px": 5.8,
                          "budget": 80000, "bus_together": 0, "power_away": 0})

    def test_bus_together_weights_are_the_finding_s_4_and_6_over_today_s_numbers(self):
        # P1587's spike (p1587-bus-finding): 4 and 6 gave 3 dashed wires, 46 bends and 73% of the bus wire beside a mate
        self.assertEqual(wire_routing.BUS_TOGETHER_WEIGHTS, wire_routing.TrackWeights()._replace(bus_together=4, power_away=6))

    def test_the_tries_follow_the_value_s_own_bends(self):
        self.assertEqual(wire_routing.TrackWeights(most_bends=3, fallback_bends=6).tries(),
                         ((3, "", False), (6, "bends", False), (6, "bends", True)))

    def test_a_routing_stops_each_search_at_its_own_budget(self):
        # 5 jumpers, 3 tries each, each stopped after its one state
        routing = self.routing(wire_routing.TrackWeights(budget=1))
        self.assertEqual((routing.expanded, routing.cut_short, {path.fallback for path in routing.paths.values()}),
                         (15, 15, {"no_way"}))

    def test_the_rings_read_the_routing_s_own_clearance(self):
        # at 7.0 px the diagonal cells (6.79 px) join the 4 plus cells, on every on-grid end of the FireBeetle board
        routing = self.routing(NoTries(end_clearance_px=7.0))
        around = {(du, dv) for du in (-1, 0, 1) for dv in (-1, 0, 1) if du or dv}
        for jumper in self.layout.jumpers:
            for hole in (jumper.one, jumper.other):
                u, v = routing.grid.cell(hole.x, hole.y)
                held = {(du, dv) for du in range(-3, 4) for dv in range(-3, 4)
                        if (du or dv) and jumper.step in routing.rings.get((u + du, v + dv), set())}
                with self.subTest(step=jumper.step):
                    self.assertEqual(held, around)

    def test_a_routing_keeps_its_own_band(self):
        # P1356: a band of 1 wire changes button-light's searches (refuter 1): wire 5 needs 6 bends and is dashed
        routing = self.routing(wire_routing.TrackWeights(band=1))
        self.assertEqual((routing.expanded, {step: (path.fallback, path.bends) for step, path in routing.paths.items()}),
                         (14635, {8: ("", 4), 7: ("", 4), 9: ("", 4), 6: ("", 4), 5: ("bends", 6)}))

    def test_a_routing_keeps_its_own_leg_clearance(self):
        # P1356: a leg clearance of 8 px changes button-light's routes (refuter 1): wire 8 finds no way
        routing = self.routing(wire_routing.TrackWeights(leg_clearance_px=8))
        self.assertEqual((routing.expanded, {step: (path.fallback, path.bends) for step, path in routing.paths.items()}),
                         (12562, {7: ("", 4), 9: ("", 4), 6: ("", 4), 5: ("", 4), 8: ("no_way", 0)}))


class TheEndClearanceTest(unittest.TestCase):
    """P1350: one rule for a wire beside another jumper's end, which the router's rings and the routes test share."""

    END = (448.4, 118.2)

    def test_is_beside_an_end_holds_the_4_plus_cells_only(self):
        beside = wire_routing.is_beside_an_end
        self.assertTrue(beside(((448.4, 113.4),) * 2, self.END))  # the plus cell, 4.8 px off
        self.assertFalse(beside(((443.6, 113.4),) * 2, self.END))  # the diagonal, 6.79 px off
        self.assertFalse(beside(((438.8, 118.2),) * 2, self.END))  # one pitch off
        self.assertTrue(beside(((438.8, 113.4), (458.0, 113.4)), self.END))  # a piece that passes beside it
        self.assertFalse(beside(((458.0, 113.4), (468.0, 113.4)), self.END))  # a piece that ends short of it

    def test_is_beside_an_end_reads_the_clearance_it_is_given(self):
        # the plus cell lies 4.8 px off the end
        self.assertEqual([wire_routing.is_beside_an_end(((448.4, 113.4),) * 2, self.END, clearance)
                          for clearance in (4.7, 4.9)], [False, True])

    def test_the_end_clearance_covers_the_drawn_dot_and_the_wire_s_white_edge(self):
        sizes = wire_pills.WIRE_SIZES_PX
        reach = sizes.end_dot + sizes.end_ring / 2 + sizes.under_stroke / 2
        self.assertAlmostEqual(reach, 5.4)
        self.assertGreaterEqual(wire_routing.TrackWeights().end_clearance_px, reach)


def _overlap(one, other):
    (ax1, ay1), (ax2, ay2) = one
    (bx1, by1), (bx2, by2) = other
    if ay1 == ay2 == by1 == by2:
        return min(max(ax1, ax2), max(bx1, bx2)) - max(min(ax1, ax2), min(bx1, bx2))
    if ax1 == ax2 == bx1 == bx2:
        return min(max(ay1, ay2), max(by1, by2)) - max(min(ay1, ay2), min(by1, by2))
    return 0


def _crossings(points, others):
    """The points where a piece across of one path meets a piece along a column of the other, inside both."""
    found = []
    for (ax1, ay1), (ax2, ay2) in pieces(points):
        for (bx1, by1), (bx2, by2) in pieces(others):
            if ay1 == ay2 and bx1 == bx2 and min(ax1, ax2) < bx1 < max(ax1, ax2) and min(by1, by2) < ay1 < max(by1, by2):
                found.append((bx1, ay1))
            if ax1 == ax2 and by1 == by2 and min(bx1, bx2) < ax1 < max(bx1, bx2) and min(ay1, ay2) < by1 < max(ay1, ay2):
                found.append((ax1, by1))
    return found


def outline_of(layout):
    """The board's body (the outline) of a drawing with a record, as the router has it."""
    return board_marks.BoardMarks(layout.geometry.surface, board_marks.BoardPalette.load().sizes, label_measure.PxLabelMeasure(7)).box()


class TheFallbackTest(unittest.TestCase):
    """A jumper with no way around the parts: never drawn over a part, and the note says so (UX 3.4)."""

    def test_a_walled_end_is_not_drawn_and_the_note_says_so(self):
        layout, bodies, _ = routed("button-light-xiao")
        jumper = next(one for one in layout.jumpers if one.step == 5)
        wall = BodyBox(jumper.other.x - 12, jumper.other.y - 12, jumper.other.x + 12, jumper.other.y + 12)
        routing = wire_routing.TrackJumperRouter().routing(layout, _obstacles(layout, bodies + [wall]))
        self.assertEqual(routing.paths[5], wire_routing.JumperPath((), 0, "no_way"))

        class Walled(wire_routing.JumperRouter):
            def route(self, layout, obstacles):
                return routing.paths

        root = ElementTree.fromstring(svg_diagram.SvgBreadboardDiagram().text(
            breadboard_scene.BreadboardSceneMaker(router=Walled()).make(layout)))
        group = root.find("svg:g[@data-step='5']", NS)
        self.assertEqual((len(group.findall("svg:path", NS)), len(group.findall("svg:circle", NS))), (0, 2))
        # P953 PR 4b: a note line is found by its class, in the grid text's grey
        notes = [text.text for text in root.iter("{http://www.w3.org/2000/svg}text") if text.get("class") == "note"]
        # P953 PR 3: the XIAO has no dashed wire now (its 7 was), so the note names only the walled wire
        # P2029: wire 9 has a way inside the body on a later try (dashed), so it stays inside and nothing runs past the edge
        self.assertEqual(notes, ["wire 9 bends more than 4 times to go around the parts and is drawn dashed, wire 5 finds no way",
                                 "around the parts and is not drawn"])
        self.assertEqual(routing.paths[9].fallback, "bends")
        self.assertTrue(all(wire_routing.strictly_in(outline_of(layout), point, 0) for point in routing.paths[9].points))

    def test_a_wire_with_an_inside_way_on_a_later_try_stays_inside_in_the_second_routing(self):
        layout, bodies, _ = routed("button-light-xiao")
        jumper = next(one for one in layout.jumpers if one.step == 5)
        wall = BodyBox(jumper.other.x - 12, jumper.other.y - 12, jumper.other.x + 12, jumper.other.y + 12)
        again = wire_routing.TrackJumperRouter()._routing(layout, _obstacles(layout, bodies + [wall]), (), False, frozenset({5, 9}))
        # wire 9 is dashed inside the body (its later try) even when it may go past the edge: the past-the-edge search comes last
        self.assertEqual(again.paths[9].fallback, "bends")
        self.assertTrue(all(wire_routing.strictly_in(outline_of(layout), point, 0) for point in again.paths[9].points))

    def test_a_wire_with_no_way_inside_goes_past_the_edge_and_the_scene_counts_it(self):
        layout, bodies, _ = routed("button-light-xiao")
        box = outline_of(layout)
        wall = BodyBox(box.left + 1, 59, box.right - 1, 67)  # across the whole body: only the margin past the edge is open
        routing = wire_routing.TrackJumperRouter().routing(layout, _obstacles(layout, bodies + [wall]))
        outside = {step: sum(not wire_routing.strictly_in(box, point, 0) for point in path.points) for step, path in routing.paths.items()}
        self.assertEqual(({path.fallback for path in routing.paths.values()}, outside), ({""}, {5: 0, 6: 2, 7: 0, 8: 0, 9: 3}))

        class Walled(wire_routing.JumperRouter):
            def route(self, layout, obstacles):
                return routing.paths

        scene = breadboard_scene.BreadboardSceneMaker(router=Walled()).make(layout)
        self.assertEqual(scene.off_board_pieces(), {5: 0, 6: 3, 7: 0, 8: 0, 9: 4})
        self.assertEqual(scene.wire_notes(), ["wire 6 goes past the board's edge in 3 places, wire 9 goes past the board's edge in 4 places: no room inside"])

    def test_a_dashed_wire_is_dashed_in_its_colour_only(self):
        # P953 PR 3: the XIAO has no dashed wire now (its 7 was), so the walk's dashed wire 7 (P1351: wire 6 is solid now) and its solid wire 3
        layout, _, _ = routed("walk-c6-routes")
        root = ElementTree.fromstring(svg_diagram.SvgBreadboardDiagram().text(breadboard_scene.BreadboardSceneMaker().make(layout)))
        under, color = root.find("svg:g[@data-step='7']", NS).findall("svg:path", NS)
        self.assertEqual((under.get("stroke-dasharray"), color.get("stroke-dasharray")), (None, "4 2"))
        self.assertIsNone(root.find("svg:g[@data-step='3']", NS).findall("svg:path", NS)[1].get("stroke-dasharray"))

    def test_the_lane_router_is_still_a_strategy(self):
        layout, _, _ = routed("epaper")
        paths = wire_routing.LaneJumperRouter().route(layout, None)
        self.assertEqual({path.bends for path in paths.values()}, {2})
        self.assertIn("M", svg_diagram.SvgBreadboardDiagram().text(
            breadboard_scene.BreadboardSceneMaker(router=wire_routing.LaneJumperRouter()).make(layout)))


class TheTrackGridTest(unittest.TestCase):
    """The half-pitch grid: holes on even cells, tracks on odd lines, bodies and marks blocked half a pitch round."""

    @classmethod
    def setUpClass(cls):
        cls.surface = drawing.BreadboardSurface.load_full()
        cls.marks = board_marks.BoardMarks(cls.surface, board_marks.BoardPalette.load().sizes, label_measure.PxLabelMeasure(7))

    def grid(self, bodies=()):
        return wire_routing.TrackGrid(self.surface, self.marks.obstacles(bodies))

    def test_every_terminal_hole_is_an_even_cell_and_not_free(self):
        grid = self.grid()
        cells = {grid.cell(hole.x, hole.y) for hole in self.surface.terminal}
        self.assertEqual({(u % 2, v % 2) for u, v in cells}, {(0, 0)})
        self.assertFalse(any(grid.free(cell) for cell in cells))
        self.assertEqual(grid.point(grid.cell(35.6, 60.6)), (35.6, 60.6))

    def test_a_body_blocks_its_cells_and_those_less_than_half_a_pitch_round(self):
        grid = self.grid([BodyBox(100, 100, 120, 110)])
        self.assertEqual((grid.point((15, 11)), grid.point((14, 11))), ((98.0, 103.8), (93.2, 103.8)))
        self.assertFalse(grid.free((17, 11)))  # 107.6, inside
        self.assertFalse(grid.free((15, 11)))  # 2 px off its left edge
        self.assertTrue(grid.free((14, 11)))  # 6.8 px off it
        self.assertTrue(grid.free((15, 9)))  # 94.2, 5.8 px above its top

    def test_the_grid_reaches_left_of_column_1_and_past_the_numbers(self):
        grid = self.grid()
        self.assertLessEqual(grid.low[0], -5)
        self.assertLessEqual(grid.point(grid.low)[1], 3.0 - 2 * 9.6)  # above the top numbers
        self.assertGreaterEqual(grid.point(grid.high)[1], 204.6 + 2 * 9.6)  # below the bottom numbers
        self.assertTrue(grid.outside((-5, 11)))
        self.assertFalse(grid.outside((1, 11)))

    def test_the_letters_and_numbers_block_their_cells(self):
        grid = self.grid()
        self.assertFalse(grid.free(grid.cell(16.4, 51)))  # the letter a
        self.assertFalse(grid.free(grid.cell(64.4, 3)))  # the number 5 above
        self.assertTrue(grid.free(grid.cell(45.2, 3)))  # between 1 and 5

    def test_a_run_beside_a_rail_line_is_marked_and_the_gap_holds_3_tracks(self):
        grid = self.grid()
        self.assertTrue(grid.beside_a_line(grid.cell(40.4, 27.0)))  # 0.96 px from the - rail's line at 26.04
        self.assertFalse(grid.beside_a_line(grid.cell(40.4, 36.6)))
        gap = [v for v in range(grid.cell(0, 89.4)[1] + 1, grid.cell(0, 118.2)[1]) if v % 2]
        self.assertEqual(len(gap), 3)


class TheNumbersInsideTheBodyTest(unittest.TestCase):
    """P1892 (the refuter's R2): on the half board, which stands for a record, the column numbers sit between the rails and
    rows a and j, out of the wire obstacles, so a rail jumper into row a runs as straight as it did with no number there."""

    def test_a_rail_jumper_into_5t_a_runs_as_straight_as_before_the_numbers_moved(self):
        layout, _, _ = routed("button-light-xiao")
        surface = layout.geometry.surface
        a = next(hole for hole in surface.holes if hole.name == "5t.a")
        rail = next(hole for hole in surface.holes if hole.name == "tn.4")  # the rail hole nearest column 5, 1.6 px off it
        layout = layout._replace(jumpers=[layout.jumpers[0]._replace(one=rail, other=a, step=1)], parts=[])
        obstacles = _obstacles(layout, ())
        path = wire_routing.TrackJumperRouter().routing(layout, obstacles).paths[1]
        # the points of the same jumper on the code before P1892, when no number lay between the rail and row a
        self.assertEqual((path.points, path.fallback), (((62.8, 22.3), (62.8, 27), (64.4, 27), (64.4, 51)), ""))
        grid = wire_routing.TrackGrid(surface, obstacles)
        above = [(grid.cell(a.x, a.y)[0], v) for v in range(grid.cell(a.x, 27)[1], grid.cell(a.x, a.y)[1])]
        self.assertEqual([cell for cell in above if cell in grid.blocked], [])


class TheStraightWayTest(unittest.TestCase):
    """P1559 stage 2: a way between two holes of one column is two points, though their x differ by a float's dust."""

    def test_two_holes_whose_x_differ_by_dust_are_one_straight_piece(self):
        points = wire_routing.TrackRouting._along_the_holes([(40.4, 10.0), (40.4 + 1e-9, 60.0)], 14.0)
        self.assertEqual(len(points), 2)

    def test_two_holes_a_pixel_apart_keep_their_two_corners_on_the_first_track(self):
        points = wire_routing.TrackRouting._along_the_holes([(40.4, 10.0), (41.4, 60.0)], 14.0)
        self.assertEqual(points, [(40.4, 10.0), (40.4, 14.0), (41.4, 14.0), (41.4, 60.0)])


def path_hash(routing):
    """A hash of the points, bends and fallback of every path, as main's routing made them before P1559 stage 2."""
    return hashlib.sha1(repr(sorted((step, path.points, path.bends, path.fallback)
                                    for step, path in routing.paths.items())).encode()).hexdigest()[:12]


def rail_crossing_routed(fixture):
    """(layout, bodies, TrackRouting) of one fixture routed with the member rail-crossing."""
    layout, bodies, _ = routed(fixture)
    return layout, bodies, wire_routing.TrackJumperRouter(rail_crossing=True).routing(layout, _obstacles(layout, bodies))


def bus_together_routed(fixture):
    """(layout, bodies, TrackRouting) of one fixture routed with the member bus-together (P1587)."""
    layout, bodies, _ = routed(fixture)
    router = wire_routing.TrackJumperRouter(rail_crossing=True, weights=wire_routing.BUS_TOGETHER_WEIGHTS,
                                            buses=wire_routing.SamePartsBusFinder())
    return layout, bodies, router.routing(layout, _obstacles(layout, bodies))


def beside_a_mate(layout, routing):
    """(px of bus wire with a wire of its bus one pitch away on the same axis, px of all bus wire) of a routing: a bus is
    what `SamePartsBusFinder` finds. The share the member raises (P1587)."""
    buses = wire_routing.SamePartsBusFinder().buses_of(layout)
    pitch = layout.geometry.surface.pitch

    def span(piece, horizontal):
        return sorted((piece[0][0], piece[1][0]) if horizontal else (piece[0][1], piece[1][1]))

    total = covered = 0
    for step, bus in buses.items():
        for piece in pieces(routing.paths[step].points):
            horizontal = abs(piece[0][1] - piece[1][1]) < 0.01
            low, high = span(piece, horizontal)
            total += high - low
            mates = sorted(span(other, horizontal) for step2, bus2 in buses.items() if step2 != step and bus2 == bus
                           for other in pieces(routing.paths[step2].points)
                           if (abs(other[0][1] - other[1][1]) < 0.01) == horizontal
                           and abs(abs(piece[0][1 if horizontal else 0] - other[0][1 if horizontal else 0]) - pitch) < 1)
            reach = low
            for mate_low, mate_high in mates:
                start, stop = max(mate_low, reach, low), min(mate_high, high)
                covered += max(0, stop - start)
                reach = max(reach, stop)
    return covered, total


class TheRailCrossingTest(unittest.TestCase):
    """P1559 stage 2: a run on the goal's column may pass over the other rail's hole (rail-crossing), on by default (the sheet's)."""

    #: Each fixture: the hash of the one-pass paths (main's, measured on origin/main d8a22fbe), the bends and the dashed
    #: wires with the member off and on, and the states the searches took with it on.
    TABLE = {"walk-c6-routes": ("86a62f9371f5", (54, 3), (50, 3), 134015),
             "button-light-xiao": ("d55751256f99", (26, 2), (20, 1), 9681),  # P2029: 243f220fd6f0, (20, 0), (18, 0) and 16997 before the grid ended inside the body;  # P1892: 72fee7855f89 and 16161 before the record
             "button-light": ("7e5aa4efc6a8", (20, 0), (16, 0), 12487),
             "epaper": ("285bcba6ec54", (52, 4), (48, 4), 242696),
             "wake-button": ("6562b17c1914", (16, 0), (12, 0), 395)}
    #: The hash of each fixture's rail-crossing paths, measured on origin/main 7ce855ab before bus-together (P1587): a member
    #: added beside rail-crossing keeps these byte for byte.
    RAIL_CROSSING_HASHES = {"walk-c6-routes": "48f58356ab98", "button-light-xiao": "3e7ecb154eb3", "button-light": "3736939e3681",
                            "epaper": "dd973223c6f8", "wake-button": "13e13cec516d"}

    @classmethod
    def setUpClass(cls):
        cls.off = {fixture: routed(fixture) for fixture in FIXTURES}
        cls.on = {fixture: rail_crossing_routed(fixture) for fixture in FIXTURES}
        cls.together = {fixture + " bus-together": bus_together_routed(fixture) for fixture in FIXTURES}

    @staticmethod
    def counted(routing):
        return (sum(path.bends for path in routing.paths.values()), sum(1 for path in routing.paths.values() if path.fallback))

    def test_off_every_path_is_main_s_byte_for_byte(self):
        for fixture, (layout, _, routing) in self.off.items():
            with self.subTest(fixture):
                self.assertEqual(path_hash(routing), self.TABLE[fixture][0])

    def test_on_every_path_is_main_s_byte_for_byte(self):
        for fixture, (layout, _, routing) in self.on.items():
            with self.subTest(fixture):
                self.assertEqual(path_hash(routing), self.RAIL_CROSSING_HASHES[fixture])

    def test_the_bends_with_the_member_off_and_on(self):
        for fixture, (_, off, on, _) in self.TABLE.items():
            with self.subTest(fixture):
                self.assertEqual((self.counted(self.off[fixture][2]), self.counted(self.on[fixture][2])), (off, on))

    def test_the_states_rise_by_no_more_than_5_percent(self):
        for fixture, (_, _, _, states) in self.TABLE.items():
            with self.subTest(fixture):
                routing = self.on[fixture][2]
                self.assertEqual((routing.expanded, routing.cut_short), (states, 0))
                self.assertLessEqual(routing.expanded, 1.05 * self.off[fixture][2].expanded)  # never 5% more (the XIAO's takes 20% less)

    def test_the_walk_s_wire_8_runs_straight_over_the_hole_of_the_plus_rail(self):
        layout, _, routing = self.on["walk-c6-routes"]
        path = routing.paths[8]
        self.assertEqual((path.bends, len(path.points), path.fallback), (0, 2, ""))
        self.assertEqual(self.off["walk-c6-routes"][2].paths[8].bends, 4)
        hole = next(hole for hole in layout.geometry.surface.holes if hole.name == "bp.7")
        self.assertTrue(touches(path.points, BodyBox(hole.x, hole.y, hole.x, hole.y), 1))

    def test_only_a_wire_to_a_rail_passes_over_a_hole_and_only_a_rail_hole(self):
        for fixture, (layout, _, routing) in self.on.items():
            surface = layout.geometry.surface
            rails = {hole.name: hole.group for hole in surface.holes if hole.group in surface.rails}
            for jumper in layout.jumpers:
                with self.subTest(fixture=fixture, step=jumper.step):
                    path = routing.paths[jumper.step]
                    over = [hole for hole in surface.holes if (hole.x, hole.y) not in ((jumper.one.x, jumper.one.y), (jumper.other.x, jumper.other.y))
                            and any(touches(piece, BodyBox(hole.x, hole.y, hole.x, hole.y), 1) for piece in pieces(path.points))]
                    self.assertTrue(all(hole.name in rails for hole in over))
                    ends = {rails[one.name] for one in (jumper.one, jumper.other) if one.name in rails}
                    self.assertTrue(not over or ends)
                    self.assertTrue(all(hole.group not in ends for hole in over))

    def test_ends_listed_the_other_way_round_pass_over_the_hole_all_the_same(self):
        # a moved wire keeps its end order (kept_moves), so a wire listed rail-first must route as one listed rail-last
        layout, bodies, _ = self.off["walk-c6-routes"]
        swapped = [one._replace(one=one.other, other=one.one) if one.step == 8 else one for one in layout.jumpers]
        layout = layout._replace(jumpers=swapped)
        routing = wire_routing.TrackJumperRouter(rail_crossing=True).routing(layout, _obstacles(layout, bodies))
        self.assertEqual((routing.paths[8].bends, len(routing.paths[8].points)), (0, 2))

    def test_with_the_member_on_every_wire_keeps_the_rules(self):
        # P1587: the same rules hold for the member bus-together, which only adds costs to the search
        for fixture, (layout, bodies, routing) in [*self.on.items(), *self.together.items()]:
            for jumper in layout.jumpers:
                path = routing.paths[jumper.step]
                with self.subTest(fixture=fixture, step=jumper.step):
                    self.assertEqual(path.bends, len(path.points) - 2)
                    self.assertLessEqual(path.bends, 8 if path.fallback else 4)
                    touched = [piece for piece in pieces(trimmed(path.points, 4.8)) for box in bodies if touches(piece, box, HALF_STROKE)]
                    self.assertEqual(touched, [])
                    holes = [(hole.x, hole.y) for hole in layout.geometry.surface.holes if hole.group not in layout.geometry.surface.rails
                             and (hole.x, hole.y) not in ((jumper.one.x, jumper.one.y), (jumper.other.x, jumper.other.y))]
                    self.assertEqual([hole for piece in pieces(path.points) for hole in holes if touches(piece, BodyBox(*hole, *hole), 1)], [])
                    if not path.fallback:
                        ends = [(hole.x, hole.y) for other in layout.jumpers if other.step != jumper.step for hole in (other.one, other.other)]
                        self.assertEqual([end for piece in pieces(path.points) for end in ends if wire_routing.is_beside_an_end(piece, end)], [])
            drawn = [(step, piece) for step, path in routing.paths.items() for piece in pieces(path.points)]
            self.assertEqual([(a, b) for index, (a, one) in enumerate(drawn) for b, other in drawn[index + 1:]
                              if a != b and _overlap(one, other) > 0.01], [], fixture)

    def test_a_wire_that_touches_no_rail_keeps_its_bends_with_the_member_on(self):
        def shape(path):
            return path.bends, path.fallback

        # a tie in the search may move such a wire (the XIAO's wire 5), but never to more bends or a dash
        for fixture, (layout, _, routing) in self.on.items():
            rails = {hole.name for hole in layout.geometry.surface.holes if hole.group in layout.geometry.surface.rails}
            for jumper in layout.jumpers:
                if rails & {jumper.one.name, jumper.other.name}:
                    continue
                with self.subTest(fixture=fixture, step=jumper.step):
                    expected = shape(self.off[fixture][2].paths[jumper.step])
                    if (fixture, jumper.step) == ("button-light-xiao", 5):
                        expected = (6, "bends")  # P2029: 8 bends with the member off, 6 on, as its grid ends inside the body
                    self.assertEqual(shape(routing.paths[jumper.step]), expected)

    def open_cell(self, rail_crossing=True, held=False):
        """(routing, the cell of the walk's bp.7, wire 8's search): the walk with wire 8 to bn.7, a wire 99 that ends on bp.7
        when `held`, no wire taken."""
        layout, bodies, _ = self.off["walk-c6-routes"]
        if held:
            one = next(hole for hole in layout.geometry.surface.holes if hole.name == "bp.7")
            other = next(hole for hole in layout.geometry.surface.holes if hole.name == "1t.a")
            layout = layout._replace(jumpers=layout.jumpers + [layout.jumpers[0]._replace(one=one, other=other, step=99)])
        routing = wire_routing.TrackRouting(layout, _obstacles(layout, bodies), wire_routing.RoutingOptions(NoTries(), rail_crossing))
        jumper = next(one for one in layout.jumpers if one.step == 8)
        over = routing.grid.cell(*next((hole.x, hole.y) for hole in layout.geometry.surface.holes if hole.name == "bp.7"))
        return routing, over, routing._of(jumper, 4, False)

    def test_open_lets_a_vertical_run_on_the_goal_s_column_pass_over_the_other_rail_s_hole(self):
        routing, over, search = self.open_cell()
        self.assertEqual(over[0], search.goal[0])
        self.assertTrue(routing._open(over, VERTICAL, search))

    def test_open_refuses_the_hole_when_another_wire_ends_on_it(self):
        routing, over, search = self.open_cell(held=True)
        self.assertFalse(routing._open(over, VERTICAL, search))

    def test_open_refuses_the_hole_with_the_member_off(self):
        routing, over, search = self.open_cell(rail_crossing=False)
        self.assertFalse(routing._open(over, VERTICAL, search))

    def test_open_refuses_the_hole_to_a_run_across(self):
        routing, over, search = self.open_cell()
        self.assertFalse(routing._open(over, HORIZONTAL, search))

    def test_open_refuses_a_hole_off_the_goal_s_column(self):
        routing, over, search = self.open_cell()
        self.assertFalse(routing._open((over[0] + 2, over[1]), VERTICAL, search))

    def test_open_refuses_a_hole_of_the_goal_s_own_rail(self):
        routing, _, search = self.open_cell()
        self.assertEqual(routing.grid.rail_holes[search.goal].group, "bn")
        self.assertFalse(routing._open(search.goal, VERTICAL, search))

    def test_open_refuses_a_rail_hole_when_the_goal_is_no_rail_hole(self):
        routing, over, search = self.open_cell()
        self.assertFalse(routing._open(over, VERTICAL, search._replace(goal=search.start)))


def _part(part_id, *holes):
    """A PlacedPart with the given terminal holes, one pin each."""
    return drawing.PlacedPart(part_id, "t", {}, 0, 0, 0, {"p%d" % number: hole for number, hole in enumerate(holes)}, None)


def _hole(group, name=None):
    return Hole(name or group + ".x", 0, 0, group, 1)


def _wire(step, one, other, role="signal"):
    return drawing.Jumper(_hole(one), _hole(other), step, role=role)


class FakeLayout:
    """The two things a BusFinder reads of a layout: its parts and its jumpers."""

    def __init__(self, parts, jumpers):
        self.parts, self.jumpers = parts, jumpers


class TheBusTogetherFixturesTest(unittest.TestCase):
    """P1587: the member bus-together on the fixtures, as floors and never exact numbers: the two fixtures with a bus (the
    epaper and the walk, each with six signal wires between the board and the module) keep the search whole, draw no more
    dashed wires than rail-crossing and run more of the bus beside a mate; a project with no bus is rail-crossing's, byte for
    byte. His real project's numbers are in docs/observations/rows/p1587-bus-together.md."""

    @classmethod
    def setUpClass(cls):
        cls.rail = {fixture: rail_crossing_routed(fixture) for fixture in FIXTURES}
        cls.together = {fixture: bus_together_routed(fixture) for fixture in FIXTURES}

    def test_no_search_is_cut_short_and_no_wire_is_undrawn(self):
        for fixture, (_, _, routing) in self.together.items():
            with self.subTest(fixture):
                self.assertEqual(routing.cut_short, 0)
                self.assertEqual([step for step, path in routing.paths.items() if path.fallback == "no_way"], [])

    def test_no_more_dashed_wires_than_rail_crossing(self):
        for fixture, (_, _, routing) in self.together.items():
            with self.subTest(fixture):
                self.assertLessEqual(len(breadboard_numbers.numbers_of(routing).dashed),
                                     len(breadboard_numbers.numbers_of(self.rail[fixture][2]).dashed))

    def test_more_of_the_bus_runs_beside_a_mate_than_in_rail_crossing(self):
        for fixture in ("epaper", "walk-c6-routes"):
            with self.subTest(fixture):
                layout = self.together[fixture][0]
                beside, total = beside_a_mate(layout, self.together[fixture][2])
                rail_beside, rail_total = beside_a_mate(layout, self.rail[fixture][2])
                self.assertGreater(beside / total, rail_beside / rail_total)

    def test_the_epaper_and_the_walk_draw_another_picture_than_rail_crossing(self):
        for fixture in ("epaper", "walk-c6-routes"):
            with self.subTest(fixture):
                self.assertNotEqual(path_hash(self.together[fixture][2]), TheRailCrossingTest.RAIL_CROSSING_HASHES[fixture])

    def test_a_project_with_no_bus_keeps_rail_crossing_s_paths_byte_for_byte(self):
        for fixture in ("button-light-xiao", "button-light", "wake-button"):
            with self.subTest(fixture):
                self.assertEqual(path_hash(self.together[fixture][2]), TheRailCrossingTest.RAIL_CROSSING_HASHES[fixture])
                self.assertEqual(self.together[fixture][2].expanded, self.rail[fixture][2].expanded)


class TheBusFinderTest(unittest.TestCase):
    """P1587: which jumpers are one bus (`BusFinder`). A bus on the board is the signal jumpers between the same two parts,
    two or more; it is not the records' `bus` (spi, i2c, i2s)."""

    @classmethod
    def setUpClass(cls):
        cls.routed = {fixture: routed(fixture) for fixture in ("epaper", "walk-c6-routes", "button-light", "wake-button")}

    def test_the_base_finds_none_the_null_object_of_one_pass_and_rail_crossing(self):
        layout, _, _ = self.routed["epaper"]
        self.assertEqual(wire_routing.BusFinder().buses_of(layout), {})

    def test_the_epaper_s_six_signal_wires_between_the_board_and_the_module_are_one_bus(self):
        layout, _, _ = self.routed["epaper"]
        found = wire_routing.SamePartsBusFinder().buses_of(layout)
        self.assertEqual(sorted(found), [5, 6, 7, 8, 11, 12])
        self.assertEqual(len(set(found.values())), 1)

    def test_the_walk_s_six_signal_wires_are_one_bus_too(self):
        layout, _, _ = self.routed["walk-c6-routes"]
        self.assertEqual(sorted(wire_routing.SamePartsBusFinder().buses_of(layout)), [6, 7, 10, 11, 12, 13])

    def test_a_project_with_no_two_wires_between_two_parts_has_no_bus(self):
        for fixture in ("button-light", "wake-button"):
            with self.subTest(fixture):
                self.assertEqual(wire_routing.SamePartsBusFinder().buses_of(self.routed[fixture][0]), {})

    def test_a_lone_signal_wire_is_no_bus(self):
        parts = [_part("a", _hole("1b")), _part("b", _hole("2b"))]
        self.assertEqual(wire_routing.SamePartsBusFinder().buses_of(FakeLayout(parts, [_wire(1, "1b", "2b")])), {})

    def test_two_signal_wires_between_two_parts_are_one_bus(self):
        parts = [_part("a", _hole("1b"), _hole("3b")), _part("b", _hole("2b"), _hole("4b"))]
        found = wire_routing.SamePartsBusFinder().buses_of(FakeLayout(parts, [_wire(1, "1b", "2b"), _wire(2, "3b", "4b")]))
        self.assertEqual(sorted(found), [1, 2])
        self.assertEqual(found[1], found[2])

    def test_wires_between_two_other_pairs_of_parts_are_two_buses(self):
        parts = [_part("a", _hole("1b"), _hole("3b")), _part("b", _hole("2b"), _hole("4b")),
                 _part("c", _hole("5b"), _hole("7b")), _part("d", _hole("6b"), _hole("8b"))]
        jumpers = [_wire(1, "1b", "2b"), _wire(2, "3b", "4b"), _wire(3, "5b", "6b"), _wire(4, "7b", "8b")]
        found = wire_routing.SamePartsBusFinder().buses_of(FakeLayout(parts, jumpers))
        self.assertEqual((found[1] == found[2], found[3] == found[4], found[1] == found[3]), (True, True, False))

    def test_a_power_wire_and_a_ground_wire_are_no_bus(self):
        parts = [_part("a", _hole("1b"), _hole("3b")), _part("b", _hole("2b"), _hole("4b"))]
        for role in ("power", "ground"):
            with self.subTest(role):
                jumpers = [_wire(1, "1b", "2b"), _wire(2, "3b", "4b", role=role)]
                self.assertEqual(wire_routing.SamePartsBusFinder().buses_of(FakeLayout(parts, jumpers)), {})

    def test_a_wire_of_role_unknown_never_joins_a_bus(self):
        parts = [_part("a", _hole("1b"), _hole("3b")), _part("b", _hole("2b"), _hole("4b"))]
        jumpers = [_wire(1, "1b", "2b"), _wire(2, "3b", "4b", role="unknown")]
        self.assertEqual(wire_routing.SamePartsBusFinder().buses_of(FakeLayout(parts, jumpers)), {})

    def test_a_wire_to_a_rail_is_no_bus(self):
        parts = [_part("a", _hole("1b"), _hole("3b")), _part("b", _hole("2b"))]
        jumpers = [_wire(1, "1b", "2b"), _wire(2, "3b", "bp")]
        self.assertEqual(wire_routing.SamePartsBusFinder().buses_of(FakeLayout(parts, jumpers)), {})

    def test_a_wire_inside_one_part_is_no_bus(self):
        parts = [_part("a", _hole("1b"), _hole("2b"), _hole("3b"), _hole("4b"))]
        jumpers = [_wire(1, "1b", "2b"), _wire(2, "3b", "4b")]
        self.assertEqual(wire_routing.SamePartsBusFinder().buses_of(FakeLayout(parts, jumpers)), {})

    def test_a_pull_up_resistor_that_shares_a_module_s_row_leaves_the_bus(self):
        # today's rule: the row holds the pins of two parts (the module's and the resistor's), so its wire joins no bus
        parts = [_part("a", _hole("1b"), _hole("3b"), _hole("5b")), _part("b", _hole("2b"), _hole("4b")),
                 _part("R1", _hole("5b", "5b.y"), _hole("9b"))]
        jumpers = [_wire(1, "1b", "2b"), _wire(2, "3b", "4b"), _wire(3, "5b", "4b")]
        found = wire_routing.SamePartsBusFinder().buses_of(FakeLayout(parts, jumpers))
        self.assertEqual(sorted(found), [1, 2])


class TheBusCostsTest(unittest.TestCase):
    """P1587: what `_moves` adds for the member `bus-together`, on a NoTries routing of the epaper (no wire taken, the bus's
    cells and boxes set by the test). The four readings: beside = a routed wire of the same bus one pitch (2 cells) away
    on the same axis; the first wire of a bus pays on every cell; the box of a bus's ends includes its edge; the start
    legs and the goal move pay like any step."""

    BUS_WEIGHTS = dict(bus_together=4, power_away=6)
    OTHER_BUS = ("x", "y")

    @classmethod
    def setUpClass(cls):
        layout, bodies, _ = routed("epaper")
        obstacles = _obstacles(layout, bodies)
        cls.finder = wire_routing.SamePartsBusFinder()
        cls.layout = layout
        cls.base = wire_routing.TrackRouting(layout, obstacles, wire_routing.RoutingOptions(NoTries(), True, cls.finder))
        cls.together = wire_routing.TrackRouting(layout, obstacles, wire_routing.RoutingOptions(NoTries(**cls.BUS_WEIGHTS), True, cls.finder))
        cls.bus = cls.together.bus_of[5]
        cls.box = cls.together.boxes[cls.bus]
        by_step = {jumper.step: jumper for jumper in layout.jumpers}
        cls.signal = cls.together._of(by_step[5], 4, False)
        cls.power = cls.together._of(by_step[3], 4, False)

    def setUp(self):
        self.together.bus_cells, self.together.boxes = {}, {self.bus: self.box}

    def free_run(self, axis, search=None):
        """(state, the next cell) of a free run along `axis` for the search, found on the routing with no weights."""
        search = search or self.signal
        grid = self.base.grid
        came = 0 if axis == HORIZONTAL else 1
        for v in range(grid.low[1], grid.high[1]):
            for u in range(grid.low[0], grid.high[0]):
                state = (u, v, came, 0, 2, 2)
                for nxt, _ in self.base._moves(state, search):
                    if nxt[2] == came and nxt[:2] != search.goal:
                        return state, nxt[:2]
        self.fail("no free run")

    def extra(self, axis, search=None, state_next=None):
        """What the member adds to the move into one cell, over the same move with both weights 0."""
        search = search or self.signal
        state, nxt = state_next or self.free_run(axis, search)
        cost = {n[:2]: c for n, c in self.together._moves(state, search)}[nxt]
        return cost - {n[:2]: c for n, c in self.base._moves(state, search)}[nxt]

    def mate(self, cell, axis, bus=None, du=0, dv=0):
        self.together.bus_cells = {bus or self.bus: {(cell[0] + du, cell[1] + dv): {axis}}}

    def test_the_first_wire_of_a_bus_pays_on_every_cell(self):
        self.assertEqual((self.extra(HORIZONTAL), self.extra(VERTICAL)), (4, 4))

    def test_a_mate_one_pitch_across_on_the_same_axis_makes_the_cell_free_either_side(self):
        for axis, offsets in ((HORIZONTAL, ((0, 2), (0, -2))), (VERTICAL, ((2, 0), (-2, 0)))):
            _, nxt = self.free_run(axis)
            for du, dv in offsets:
                with self.subTest(axis=axis, offset=(du, dv)):
                    self.mate(nxt, axis, du=du, dv=dv)
                    self.assertEqual(self.extra(axis), 0)

    def test_a_mate_at_1_cell_or_at_3_or_4_cells_or_in_the_run_does_not_count(self):
        _, nxt = self.free_run(HORIZONTAL)
        for offset in ((0, 1), (0, -1), (0, 3), (0, 4), (2, 0), (0, 0)):
            with self.subTest(offset=offset):
                self.mate(nxt, HORIZONTAL, du=offset[0], dv=offset[1])
                self.assertEqual(self.extra(HORIZONTAL), 4)

    def test_a_mate_on_the_other_axis_or_of_another_bus_does_not_count(self):
        _, nxt = self.free_run(HORIZONTAL)
        self.mate(nxt, VERTICAL, dv=2)
        self.assertEqual(self.extra(HORIZONTAL), 4)
        self.mate(nxt, HORIZONTAL, bus=self.OTHER_BUS, dv=2)
        self.assertEqual(self.extra(HORIZONTAL), 4)

    def test_a_wire_in_no_bus_pays_nothing_for_the_bus(self):
        self.assertEqual(self.extra(HORIZONTAL, search=self.signal._replace(bus=None)), 0)

    def test_a_power_wire_pays_power_away_in_the_box_of_a_bus_and_its_edge_counts(self):
        state_next = self.free_run(HORIZONTAL, self.power)
        u, v = state_next[1]
        for box, paid in (((u - 1, v - 1, u + 3, v + 1), 6), ((u, v, u, v), 6), ((u - 3, v - 1, u - 1, v + 1), 0),
                          ((u + 1, v - 1, u + 3, v + 1), 0), ((u - 1, v + 1, u + 1, v + 3), 0), ((u - 1, v - 3, u + 1, v - 1), 0)):
            with self.subTest(box=box):
                self.together.boxes = {self.bus: box}
                self.assertEqual(self.extra(HORIZONTAL, self.power, state_next), paid)

    def test_a_ground_wire_pays_power_away_as_a_power_wire_does(self):
        ground = self.together._of(next(jumper for jumper in self.layout.jumpers if jumper.role == "ground"), 4, False)
        state_next = self.free_run(HORIZONTAL, ground)
        u, v = state_next[1]
        self.together.boxes = {self.bus: (u, v, u, v)}
        self.assertEqual(self.extra(HORIZONTAL, ground, state_next), 6)

    def test_a_bus_wire_pays_no_power_away_and_a_power_wire_no_bus_together(self):
        state_next = self.free_run(HORIZONTAL, self.power)
        u, v = state_next[1]
        self.together.boxes = {self.bus: (u, v, u, v)}
        self.assertEqual(self.extra(HORIZONTAL, self.signal, state_next), 4)
        self.assertEqual(self.extra(HORIZONTAL, self.power, state_next), 6)

    def test_the_box_of_a_bus_is_its_ends_holes_edge_included(self):
        cells = [self.together.grid.cell(hole.x, hole.y) for jumper in self.layout.jumpers if jumper.step in self.together.bus_of
                 for hole in jumper.holes]
        self.assertEqual(self.together.boxes[self.bus], (min(u for u, _ in cells), min(v for _, v in cells),
                                                         max(u for u, _ in cells), max(v for _, v in cells)))

    def starts_of(self, routing):
        """The starts (state, weight) that `_search` hands to the grid search, which is stood in for by a function that
        keeps them and finds no way."""
        taken = []
        routing.grid_search.best_path = lambda starts, rules, budget: taken.append(starts)
        try:
            routing._search(self.signal)
        finally:
            del routing.grid_search.best_path
        return taken[0]

    def test_the_start_legs_pay_like_any_step(self):
        base, together = self.starts_of(self.base), self.starts_of(self.together)
        self.assertEqual([weight for _, weight in together], [weight + 4 for _, weight in base])
        self.mate(self.signal.start, VERTICAL, du=2, dv=1)
        self.assertEqual(sorted(weight for _, weight in self.starts_of(self.together)),
                         sorted(weight + 4 * (state[1] != self.signal.start[1] + 1) for state, weight in base))

    def test_the_goal_move_pays_like_any_step(self):
        goal = self.signal.goal
        state = (goal[0], goal[1] - 1, 1, 1, 2, 2)
        goal_move = {n[:2]: c for n, c in self.together._moves(state, self.signal)}[goal]
        self.assertEqual(goal_move - {n[:2]: c for n, c in self.base._moves(state, self.signal)}[goal], 4)
        self.mate(goal, VERTICAL, du=2)
        self.assertEqual({n[:2]: c for n, c in self.together._moves(state, self.signal)}[goal],
                         {n[:2]: c for n, c in self.base._moves(state, self.signal)}[goal])

    def test_with_both_weights_0_a_bus_routing_costs_what_no_finder_costs(self):
        plain = wire_routing.TrackRouting(self.layout, _obstacles(self.layout, [BodyBox.of(part, self.layout.geometry.part(part.type))
                                                                                for part in self.layout.parts]), wire_routing.RoutingOptions(NoTries(), True))
        state, _ = self.free_run(HORIZONTAL)
        self.assertEqual(list(self.base._moves(state, self.signal)), list(plain._moves(state, self.signal)))

    def test_a_taken_wire_of_a_bus_is_a_mate_for_the_next(self):
        routing = wire_routing.TrackRouting(self.layout, _obstacles(self.layout, [BodyBox.of(part, self.layout.geometry.part(part.type))
                                                                                  for part in self.layout.parts]),
                                            wire_routing.RoutingOptions(wire_routing.BUS_TOGETHER_WEIGHTS, True, self.finder))
        self.assertEqual(sorted(routing.bus_cells), [self.bus])
        self.assertEqual(sorted(routing.bus_of), [5, 6, 7, 8, 11, 12])


class CountingRouter(wire_routing.TrackJumperRouter):
    """The track router, counting its routings of one drawing."""

    def __init__(self, rail_crossing=False):
        super().__init__(rail_crossing)
        self.routings, self.alone = 0, []

    def routing(self, layout, obstacles, first=(), alone=False):
        self.routings += 1
        self.alone.append(alone)
        return super().routing(layout, obstacles, first, alone)


class StatesCountingRouter(CountingRouter):
    """The counting router, with the states that each of its routings took (`expanded`), in order."""

    def __init__(self, rail_crossing=False):
        super().__init__(rail_crossing)
        self.states = []

    def routing(self, layout, obstacles, first=(), alone=False):
        routing = super().routing(layout, obstacles, first, alone)
        self.states.append(routing.expanded)
        return routing


class TheRetryTest(unittest.TestCase):
    """P1717 (#2448): a jumper with no way is routed again, once, with the undrawn jumpers first (rip-up and reroute, P1199's
    pre-analysis G6 said it was missing)."""

    SCK = "board SCK to e-paper SCLK"

    @classmethod
    def setUpClass(cls):
        cls.layout, bodies, _ = routed("epaper-c6-built")
        cls.obstacles = _obstacles(cls.layout, bodies)

    def undrawn(self, paths):
        return sorted(step for step, path in paths.items() if path.fallback == "no_way")

    def step_of_sck(self):
        return next(one.step for one in self.layout.jumpers if join_subject(one.ends) == self.SCK)

    @slow("routes the e-paper on the C6 four times with its set-up, 15.8 s on 2026-12-11")
    def test_the_e_paper_on_the_c6_draws_every_jumper(self):
        for rail_crossing in (False, True):
            router = wire_routing.TrackJumperRouter(rail_crossing=rail_crossing)
            with self.subTest(rail_crossing=rail_crossing):
                self.assertEqual(self.undrawn(router.routing(self.layout, self.obstacles).paths), [self.step_of_sck()])
                self.assertEqual(self.undrawn(router.route(self.layout, self.obstacles)), [])

    @slow("routes the e-paper on the C6 seven times with its set-up, 16.0 s on 2026-12-19")
    def test_the_e_paper_s_retry_takes_three_routings_and_these_states(self):
        """P2011 (N3): the worst real retry is the first routing, the precheck of the undrawn jumper alone (475 states) and
        the retry itself, about two routings' states in all. `bus-together` draws it at once and routes once."""
        for rail_crossing, states in ((False, [203274, 475, 205728]), (True, [203963, 475, 206563])):
            router = StatesCountingRouter(rail_crossing)
            with self.subTest(rail_crossing=rail_crossing):
                self.assertEqual(self.undrawn(router.route(self.layout, self.obstacles)), [])
                self.assertEqual((router.routings, router.states), (3, states))

    def test_a_retry_routes_the_undrawn_steps_first(self):
        router, step = wire_routing.TrackJumperRouter(), self.step_of_sck()
        self.assertEqual(router.routing(self.layout, self.obstacles, first={step}).paths[step].fallback, "")
        self.assertEqual(router.routing(self.layout, self.obstacles).paths[step].fallback, "no_way")

    @slow("routes five fixtures twice with their set-up, 12.3 s on 2026-12-11")
    def test_a_layout_with_nothing_undrawn_routes_once(self):
        for fixture in FIXTURES:
            layout, bodies, routing = routed(fixture)
            router = CountingRouter()
            with self.subTest(fixture=fixture):
                self.assertEqual(router.route(layout, _obstacles(layout, bodies)), routing.paths)
                self.assertEqual(router.routings, 1)

    def test_a_jumper_with_no_way_even_alone_gets_no_retry(self):
        """P1958: a wall round a jumper's own end (the walled end of TheFallbackTest): routed alone it finds no way, so no
        retry runs, the step stays undrawn and the paths are the first routing's."""
        layout, bodies, _ = routed("button-light-xiao")
        jumper = next(one for one in layout.jumpers if one.step == 5)
        wall = BodyBox(jumper.other.x - 12, jumper.other.y - 12, jumper.other.x + 12, jumper.other.y + 12)
        obstacles, router = _obstacles(layout, bodies + [wall]), CountingRouter()
        first = router.routing(layout, obstacles).paths
        router.alone = []
        self.assertEqual(router.route(layout, obstacles), first)
        self.assertEqual((router.alone, self.undrawn(first)), ([False, True], [5]))  # the first routing's twin and the precheck, no retry
        self.assertEqual(router.undrawn_alone(layout, obstacles, {5}), {5})

    def test_a_jumper_walled_in_only_by_other_wires_finds_a_way_alone(self):
        """P1958: the e-paper's SCK has no way among the other wires, but one alone, so its retry runs."""
        step = self.step_of_sck()
        self.assertEqual(wire_routing.TrackJumperRouter().undrawn_alone(self.layout, self.obstacles, {step}), set())


if __name__ == "__main__":
    unittest.main()
