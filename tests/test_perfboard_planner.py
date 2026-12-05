"""
P1359 S2 PR 2: the perfboard's placement. `BodyOnBoard` and `BodiesApart`, the two rules of a place that the perfboard asks
besides the layout library's four, `PerfboardPlanner`, which puts each part of a build on the pads of the FIT0193 by first fit,
and `PerfboardSteps`, one step to lay the board and one for each part.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_perfboard_planner
"""

import copy
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.breadboard import drawing, drawing_match, planned_layout  # noqa: E402
from spark.breadboard.spacing import BodyBox  # noqa: E402
from spark.layout.layout_codes import LayoutError  # noqa: E402
from spark.layout.placement import NotHereResult, PartPlacement, Place, PlaceHoles  # noqa: E402
from spark.perfboard.perfboard_steps import PartPlaceWords, PerfboardSteps, name_pads, pad_runs, pad_words, resistor_values  # noqa: E402
from spark.layout.surface import HoleLedger  # noqa: E402
from spark.perfboard.perfboard_planner import (BODY_GAP_PX, BodiesApart, BodyOnBoard, PerfboardFirstFitPartPlacement,  # noqa: E402
                                               PerfboardPlanner)
from spark.perfboard.perfboard_surface import PITCH_PX, PerfboardSurfaceMaker  # noqa: E402

DATA = ROOT / "tests" / "data"
RECORD = json.loads((ROOT / "parts" / "dfrobot-fit0193.json").read_text())
SURFACE = PerfboardSurfaceMaker().make(RECORD)
HOLES = {hole.name: hole for hole in SURFACE.holes}
BUTTON = drawing.WokwiGeometry.load().part("wokwi-pushbutton")


def holes_at(name, turn=0):
    """The PlaceHoles of the button's pin 1.l on pad `name`, which is all that the two rules read."""
    place = Place("1.l", HOLES[name], turn)
    return PlaceHoles(place, {"1.l": HOLES[name]}, ())


def off(side, why):
    return NotHereResult("body_off_bounds", {"side": side, "why": why})


class TheBodyOnBoardTest(unittest.TestCase):
    def test_a_body_that_crosses_the_right_edge_is_refused_and_one_inside_it_passes(self):
        rule = BodyOnBoard(SURFACE, BUTTON)
        self.assertEqual(rule.why_not(None, holes_at("a36"), None), off("left", "the board's right edge"))
        self.assertIsNone(rule.why_not(None, holes_at("a12"), None))

    def test_a_body_that_crosses_the_bottom_edge_is_told_to_move_up(self):
        self.assertEqual(BodyOnBoard(SURFACE, BUTTON).why_not(None, holes_at("z1"), None), off("up", "the board's bottom edge"))

    def test_a_body_that_crosses_the_left_or_the_top_edge_is_told_the_way_in(self):
        deep = BodyOnBoard(SURFACE, dict(BUTTON, pins={"1.l": (40, 13)}))  # its pin lies 40 px in from its left edge
        self.assertEqual(deep.why_not(None, holes_at("a1"), None), off("right", "the board's left edge"))
        low = BodyOnBoard(SURFACE, dict(BUTTON, pins={"1.l": (0, 30)}))  # its pin lies 30 px down from its top edge
        self.assertEqual(low.why_not(None, holes_at("a1"), None), off("down", "the board's top edge"))

    def test_the_body_is_the_box_of_its_turn(self):
        # turned 90 degrees the button is 45 px wide and 67 px tall: it fits in a column where it lay across the edge
        turned = Place("1.l", HOLES["a36"], 90)
        self.assertIsNone(BodyOnBoard(SURFACE, BUTTON).why_not(None, PlaceHoles(turned, {}, ()), None))


class TheBodiesApartTest(unittest.TestCase):
    def setUp(self):
        self.first = BodyBox.of_place(BUTTON, Place("1.l", HOLES["a2"], 0))
        self.rule = BodiesApart(BUTTON, [self.first])

    def test_a_body_less_than_a_pitch_from_another_is_refused_and_one_at_two_pitches_passes(self):
        # the button is 67.28 px wide, 7.008 pitches: a2 + 8 columns leaves 9.52 px, a2 + 9 leaves 19.12 px
        self.assertEqual(self.rule.why_not(None, holes_at("a10"), None).code, "body_off_bounds")
        self.assertIsNone(self.rule.why_not(None, holes_at("a11"), None))
        self.assertEqual(self.rule.why_not(None, holes_at("a9"), None).code, "body_off_bounds")  # a body over the other

    def test_the_gap_is_one_pitch_and_the_refusal_names_the_way_away(self):
        self.assertEqual(BODY_GAP_PX, PITCH_PX)
        self.assertEqual(self.rule.why_not(None, holes_at("a10"), None), off("away", "it lies within one pitch of a part placed before it"))

    def test_a_body_below_another_is_apart_by_the_same_gap(self):
        # the button is 45 px tall, 4.7 pitches: 5 rows down leaves 2.6 px, 6 rows down leaves 12.2 px
        self.assertEqual(self.rule.why_not(None, holes_at("f2"), None).code, "body_off_bounds")
        self.assertIsNone(self.rule.why_not(None, holes_at("g2"), None))

    def test_the_boxes_of_the_parts_placed_later_are_read_too(self):
        later = BodiesApart(BUTTON, [])
        self.assertIsNone(later.why_not(None, holes_at("a10"), None))
        later.placed.append(self.first)
        self.assertEqual(later.why_not(None, holes_at("a10"), None).code, "body_off_bounds")


PROJECTS = ("button-light", "button-light-xiao")


def inputs_of(project):
    read = planned_layout.read_build(DATA / "breadboard" / project / "requirements.json")
    return planned_layout.load_part_inputs(read)


class ThePlannerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = {project: inputs_of(project) for project in PROJECTS}
        cls.layouts = {project: PerfboardPlanner().plan(SURFACE, geometry, catalog) for project, (geometry, catalog) in cls.inputs.items()}

    def test_every_component_of_the_catalog_is_placed_in_its_order(self):
        for project, (_, catalog) in self.inputs.items():
            with self.subTest(project=project):
                self.assertEqual([part.id for part in self.layouts[project].parts], list(catalog))
                self.assertEqual((self.layouts[project].surface, self.layouts[project].joins), (SURFACE, ()))

    def test_each_pin_lies_on_a_pad_and_no_two_parts_share_a_pad(self):
        pads = {hole.name for hole in SURFACE.pin_holes}
        for project, layout in self.layouts.items():
            with self.subTest(project=project):
                names = [hole.name for part in layout.parts for hole in part.holes.values()]
                self.assertEqual(len(names), len(set(names)))
                self.assertTrue(set(names) <= pads)
                self.assertTrue(all(hole.column for part in layout.parts for hole in part.holes.values()))  # never a rail hole

    def test_every_body_lies_on_the_board_and_no_two_bodies_meet_within_one_pitch(self):
        width, height = SURFACE.body
        for project, layout in self.layouts.items():
            geometry = self.inputs[project][0]
            boxes = [BodyBox.of(part, geometry.part(part.type)) for part in layout.parts]
            with self.subTest(project=project):
                for box in boxes:
                    self.assertTrue(box.left >= 0 and box.top >= 0 and box.right <= width and box.bottom <= height, box)
                for index, box in enumerate(boxes):
                    self.assertFalse(any(box.meets(other, BODY_GAP_PX) for other in boxes[:index]), box)

    def test_first_fit_is_the_first_turn_and_the_first_pads_row_by_row(self):
        holes = {part.id: {pin: hole.name for pin, hole in part.holes.items()} for part in self.layouts["button-light"].parts}
        self.assertEqual(holes["TactileButton"], {"1.l": "a12", "2.l": "c12", "1.r": "a15", "2.r": "c15"})
        self.assertEqual(holes["LedRed5mm"], {"A": "d19", "C": "d18"})
        self.assertEqual(holes["R1"], {"1": "a22", "2": "a28"})
        self.assertEqual({part.rotate for layout in self.layouts.values() for part in layout.parts}, {0})

    def test_the_board_comes_first_at_the_first_pads(self):
        board = self.layouts["button-light"].parts[0]
        self.assertEqual((board.id, min(hole.name for hole in board.holes.values())), ("board", "a1"))

    def test_the_same_input_gives_the_same_layout(self):
        geometry, catalog = self.inputs["button-light"]
        self.assertEqual(PerfboardPlanner().plan(SURFACE, geometry, catalog), self.layouts["button-light"])

    def test_a_part_with_no_drawing_stops_the_plan_before_any_is_placed(self):
        geometry, catalog = self.inputs["button-light"]
        catalog = drawing.Catalog(catalog, {"Mystery": "mystery-record"})
        small = PerfboardSurfaceMaker().make(self.cut_to_5_by_5())  # the board would not fit either: the undrawn part is named first
        for surface in (SURFACE, small):
            with self.subTest(pads=len(surface.pin_holes)), self.assertRaises(LayoutError) as stopped:
                PerfboardPlanner().plan(surface, geometry, catalog)
            self.assertEqual((stopped.exception.code, stopped.exception.subject, stopped.exception.record),
                             ("no_drawing_fact", "Mystery", "mystery-record"))

    @staticmethod
    def cut_to_5_by_5():
        record = copy.deepcopy(RECORD)
        record.pop("body_mm", None)
        record["facts"]["holes"]["value"].update({"rails": [], "grid": dict(record["facts"]["holes"]["value"]["grid"], columns=5, rows=5)})
        return record

    def test_a_board_cut_to_5_by_5_pads_stops_it_with_part_does_not_fit_naming_the_part(self):
        geometry, catalog = self.inputs["button-light"]
        small = PerfboardSurfaceMaker().make(self.cut_to_5_by_5())
        with self.assertRaises(LayoutError) as stopped:
            PerfboardPlanner().plan(small, geometry, catalog)
        self.assertEqual((stopped.exception.code, stopped.exception.subject), ("part_does_not_fit", "board"))

    def test_a_part_whose_pin_the_geometry_does_not_know_stops_it_with_no_pin_position(self):
        geometry, catalog = self.inputs["button-light"]
        catalog = drawing.Catalog(catalog)
        catalog["R1"] = drawing.DrawnPart("wokwi-resistor", {}, {"1": "1", "2": "9"})
        with self.assertRaises(LayoutError) as stopped:
            PerfboardPlanner().plan(SURFACE, geometry, catalog)
        self.assertEqual(stopped.exception.code, "no_pin_position")


class ThePlacementSeamTest(unittest.TestCase):
    """P1527 S1: the planner places through a PartPlacement that `placement_for(surface, geometry)` makes for each plan."""

    def test_the_planner_reserves_once_then_places_each_part_in_the_catalog_s_order(self):
        geometry, catalog = inputs_of("button-light")
        calls, made = [], []
        first = PerfboardPlanner().plan(SURFACE, geometry, catalog)

        class Recording(PartPlacement):
            def __init__(self, surface, geometry):
                made.append((surface, geometry))
                self.inner = PerfboardFirstFitPartPlacement(surface, geometry, [])

            def reserve_first(self, ledger):
                calls.append("reserve_first")

            def place(self, part_id, drawn, ledger, after=0, pinned=None):
                calls.append(part_id)
                return self.inner.place(part_id, drawn, ledger, after, pinned)
        layout = PerfboardPlanner().plan(SURFACE, geometry, catalog, placement_for=Recording)
        self.assertEqual(calls, ["reserve_first"] + list(catalog))
        self.assertEqual([one[0] for one in made], [SURFACE])
        self.assertEqual(made[0][1].surface, SURFACE)
        self.assertEqual(layout, first)

    def test_first_fit_claims_each_place_and_keeps_each_body_for_the_next(self):
        geometry, catalog = inputs_of("button-light")
        geometry, bodies = geometry.with_surface(SURFACE), []
        placement, ledger = PerfboardFirstFitPartPlacement(SURFACE, geometry, bodies), HoleLedger(SURFACE)
        part = placement.place("TactileButton", catalog["TactileButton"], ledger)
        self.assertEqual(len(bodies), 1)
        self.assertTrue(all(hole.name in ledger.taken for hole in part.holes.values()))


class NamePadsTest(unittest.TestCase):
    """The words of a list of pads (P1529): runs of three or more, the rest by name."""

    @staticmethod
    def pads(*names):
        return [SimpleNamespace(name=name, cell=(int(name[1:]), ord(name[0]) - ord("a"))) for name in names]

    def test_one_pad_says_pad_and_none_says_nothing(self):
        self.assertEqual(name_pads(self.pads("l21")), "pad l21")
        self.assertEqual(name_pads([]), "")

    def test_a_run_and_a_single_read_as_a_list(self):
        self.assertEqual(name_pads(self.pads("a1", "b1", "c1", "e1", "r10")), "pads a1 to c1, e1 and r10")
        self.assertEqual(name_pads(self.pads("a1", "b1", "c1", "r10")), "pads a1 to c1 and r10")

    def test_a_part_of_one_run_says_pads_for_the_run(self):
        self.assertEqual(name_pads(self.pads("a1", "b1", "c1")), "pads a1 to c1")

    def test_two_neighbours_are_named_not_run(self):
        self.assertEqual(name_pads(self.pads("d18", "d19", "f2")), "pads d18, d19 and f2")
        self.assertEqual(name_pads(self.pads("d18", "d19")), "pads d18 and d19")

    def test_a_tie_in_pieces_goes_to_the_direction_with_fewer_runs(self):
        self.assertEqual(name_pads(self.pads("a1", "a2", "c1", "c2", "e5")), "pads a1, a2, c1, c2 and e5")

    def test_a_gap_is_two_runs(self):
        self.assertEqual(name_pads(self.pads("a1", "b1", "c1", "e1", "f1", "g1")), "pads a1 to c1 and e1 to g1")


class ShortNameTest(unittest.TestCase):
    """P1539: one rule, `short_name or name or id`, for the perfboard's title, step 1 and `board_components.record_short_name`."""

    def test_a_record_with_no_short_name_is_called_by_its_name_and_one_with_neither_by_its_id(self):
        from spark.design import board_components
        from spark.sourcing import part_records
        record = {key: value for key, value in RECORD.items() if key != "short_name"}
        self.assertEqual(PerfboardSurfaceMaker().make(record).title, record["name"])
        self.assertEqual(part_records.short_name_of({"id": "x", "name": "X board"}), "X board")
        self.assertEqual(part_records.short_name_of({"id": "x"}), "x")
        self.assertEqual(part_records.short_name_of({"id": "x", "name": "X board", "short_name": "X"}), "X")
        self.assertEqual(board_components.record_short_name({"id": "x", "name": "X board"}), "X board")
        self.assertEqual(board_components.record_short_name({"id": "x"}), "x")
        steps = PerfboardSteps(PerfboardSurfaceMaker().make(record), None).numbered()
        self.assertTrue(steps[0].words.startswith("Lay the perfboard %s on the bench" % record["name"]))


class PadWordsTest(unittest.TestCase):
    """P1539: the turns of a trail are one pad or several, and a list joins with "and" before the last."""

    def test_one_turn_says_pad_and_several_say_pads_with_and_before_the_last(self):
        self.assertEqual(pad_words(["o12"], 1), "pad o12")
        self.assertEqual(pad_words(["a11", "d11"], 2), "pads a11 and d11")
        self.assertEqual(pad_words(["a11", "d11", "f11"], 3), "pads a11, d11 and f11")


class ThePlaceWordsTest(unittest.TestCase):
    """`PartPlaceWords`, one part alone: a record with no name, a resistor with no value, a 7-pin row and a mark."""

    @staticmethod
    def part(part_id, pads, record=None, names=()):
        holes = {pin: HOLES[pad] for pin, pad in pads.items()}
        return drawing.PlacedPart(part_id, "x", {}, 0, 0, 0, holes, record, (), names)

    def test_a_part_with_no_record_name_has_no_title(self):
        words = PartPlaceWords((), {}).words(self.part("X1", {"1": "a1", "2": "a5"}, {"id": "x"}))
        self.assertEqual(words, "Put X1: 1 in pad a1, 2 in pad a5.")

    def test_a_resistor_with_no_value_is_a_resistor(self):
        self.assertEqual(PartPlaceWords((), {"R2": ""}).words(self.part("R2", {"1": "a1", "2": "a7"})),
                         "Put R2, a resistor: end 1 in pad a1, end 2 in pad a7.")

    def test_the_article_follows_the_sound_of_the_value(self):
        words = PartPlaceWords((), {"R3": "820Ω"}).words(self.part("R3", {"1": "a1", "2": "a7"}))
        self.assertEqual(words, "Put R3, an 820Ω resistor: end 1 in pad a1, end 2 in pad a7.")

    def test_a_joined_pair_is_one_pin_in_both_pads(self):
        part = self.part("S1", {"1.l": "a1", "1.r": "a4"}, None, (("1.l", "A"),))
        self.assertEqual(PartPlaceWords([(part, ["1.l", "1.r"])], {}).words(part), "Put S1: A in pads a1 and a4.")

    def test_a_joined_pair_takes_the_pin_the_record_names_not_the_first(self):
        part = self.part("S2", {"1.l": "a1", "1.r": "a4"}, None, (("1.r", "B"),))
        self.assertEqual(PartPlaceWords([(part, ["1.l", "1.r"])], {}).words(part), "Put S2: B in pads a1 and a4.")

    def test_a_row_of_seven_pads_is_a_module_named_by_the_first_pin_of_its_run(self):
        part = self.part("M1", {"P%d" % n: "a%d" % n for n in range(1, 8)}, {"name": "A module, with more"})
        self.assertEqual(PartPlaceWords((), {}).words(part), "Put M1, an A module, in pads a1 to a7: P1 in pad a1.")

    def test_a_mark_names_the_pad_of_its_pin_through_the_record_names(self):
        record = {"marks": {"K": "the flat of the rim", "verified": False}}
        part = self.part("L1", {"A": "d19", "C": "d18"}, record, (("C", "K"),))
        self.assertTrue(PartPlaceWords((), {}).words(part).endswith(", the flat of the rim by pad d18."))

    def test_the_board_runs_give_the_pin_at_each_run_start(self):
        holes = [HOLES[name] for name in ("a1", "b1", "c1", "a10", "b10", "c10")]
        self.assertEqual([run[0].name for run in pad_runs(holes)], ["a1", "a10"])


class TheStepsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        geometry, catalog = inputs_of("button-light")
        cls.layout = PerfboardPlanner().plan(SURFACE, geometry, catalog)
        read = planned_layout.read_build(DATA / "breadboard" / "button-light" / "requirements.json")
        cls.steps = PerfboardSteps(SURFACE, cls.layout, drawing_match.contacts_of(cls.layout.parts, geometry),
                                   resistor_values(read.steps.points))

    def test_step_one_lays_the_perfboard_and_names_it_a_perfboard(self):
        first = self.steps.numbered()[0]
        self.assertEqual(first.number, 1)
        self.assertEqual(first.words, "Lay the perfboard ProtoBoard Pro (100x75mm) on the bench, "
                                      "front face up: rows a to z from the top, columns 1 to 36 from the left.")

    def test_then_one_step_per_part_in_placing_order_each_naming_its_pads(self):
        numbered = self.steps.numbered()
        self.assertEqual([step.number for step in numbered], [1, 2, 3, 4, 5])
        self.assertEqual(numbered[2].words, "Put TactileButton, a 6x6 mm tactile push button: A in pads a12 and a15, B in pads c12 and c15.")
        self.assertEqual(numbered[3].words, "Put LedRed5mm, a Kingbright L-7113ID 5 mm red LED: A in pad d19, K in pad d18, "
                                            "the flat of the rim by pad d18.")
        self.assertEqual(numbered[4].words, "Put R1, a 330Ω resistor: end 1 in pad a22, end 2 in pad a28.")
        self.assertEqual(numbered[1].words, "Put the board, a DFRobot FireBeetle 2 ESP32-S3, in pads a1 to n1 and a10 to r10: "
                                            "D10 in pad a1, RX in pad a10.")
        self.assertTrue(all(step.edge is None for step in numbered))

    def test_each_part_is_put_in_by_its_own_step_with_no_pin_named(self):
        self.assertEqual(self.steps.put_in(), {("board", None): 2, ("TactileButton", None): 3, ("LedRed5mm", None): 4, ("R1", None): 5})

    def test_a_stopped_plan_has_the_one_step(self):
        stopped = PerfboardSteps(SURFACE, None)
        self.assertEqual([step.number for step in stopped.numbered()], [1])
        self.assertEqual(stopped.put_in(), {})


if __name__ == "__main__":
    unittest.main()
