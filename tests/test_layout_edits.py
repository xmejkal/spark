"""
P1237 L3 (design row 11): the layout record, `.spark/layout-edits.json` (`spark.layout.layout_edits`): its reader, which
refuses what it does not know, its text, the claim of its part edits through the one place check, and the scene's
`edits`. On the hand-made surface of tests.test_layout_placement.

    python3 -m unittest tests.test_layout_edits
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit
from test_layout_placement import FOOTPRINT, hand_surface  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from platform_base.core.errors import SparkError  # noqa: E402
from platform_base.core.outcomes import COULD_NOT_RUN  # noqa: E402
from spark.layout.layout_codes import HOLE_TAKEN, HOLE_UNKNOWN, JOIN_NOT_IN_PLAN  # noqa: E402
from spark.layout.layout_edits import (EditKeepingJoinRouter, EditKeepingPartPlacement, JoinEdit, JoinEditRules, LayoutEdits, LayoutRecordError, PartEdit,  # noqa: E402
                                       PartEditRules, PlanFootprints, claim_part_edits, read_layout_edits,
                                       refused_findings, scene_edits, scene_join_edits)
from spark.layout.joins import Join, JoinRouter  # noqa: E402
from spark.layout.placement import NotHereResult, PartPlacement, PlaceRules  # noqa: E402
from spark.layout.surface import HoleLedger  # noqa: E402

KINDS = {"breadboard": "breadboard"}
RECORD = {"schema": 1, "surfaces": {"breadboard": {"kind": "breadboard", "record": None, "parts": [
    {"part": "TactileButton", "pin": "1.l", "hole": "50t.e", "turn": 90}]}}}


def project_with(record):
    """A scratch project whose .spark/layout-edits.json holds `record`, as JSON, or a str as it is."""
    project = Path(tempfile.mkdtemp())
    (project / ".spark").mkdir()
    text = record if isinstance(record, str) else json.dumps(record)
    (project / ".spark" / "layout-edits.json").write_text(text)
    return project


def with_part(**changed):
    record = json.loads(json.dumps(RECORD))
    record["surfaces"]["breadboard"]["parts"][0].update(changed)
    return record


class TheReaderTest(unittest.TestCase):
    def refused(self, record):
        with self.assertRaises(LayoutRecordError) as said:
            read_layout_edits(project_with(record), KINDS)
        self.assertIsInstance(said.exception, SparkError)
        self.assertEqual(said.exception.status, COULD_NOT_RUN)
        self.assertNotIn("%(", said.exception.fix)
        return said.exception.code

    def test_a_record_round_trips_byte_for_byte(self):
        text = json.dumps(RECORD, indent=1, sort_keys=True, ensure_ascii=False) + "\n"
        edits = read_layout_edits(project_with(text), KINDS)
        self.assertEqual(edits.text(), text)
        self.assertEqual(edits.parts_of("breadboard"), (PartEdit("TactileButton", "1.l", "50t.e", 90),))

    def test_no_file_is_an_empty_record(self):
        edits = read_layout_edits(Path(tempfile.mkdtemp()), KINDS)
        self.assertEqual(edits.parts_of("breadboard"), ())
        self.assertEqual(edits, LayoutEdits({}))

    def test_a_record_that_is_no_json_or_no_object_is_unreadable(self):
        self.assertEqual(self.refused("{"), "layout_record_unreadable")
        self.assertEqual(self.refused([RECORD]), "layout_record_unreadable")

    def test_a_newer_schema_is_newer_and_true_is_no_schema(self):
        self.assertEqual(self.refused(dict(RECORD, schema=2)), "layout_record_newer")
        self.assertEqual(self.refused(dict(RECORD, schema=True)), "layout_record_unreadable")

    def test_an_unknown_key_at_each_level_is_refused(self):
        self.assertEqual(self.refused(dict(RECORD, joins=[])), "layout_record_key_unknown")
        entry = dict(RECORD["surfaces"]["breadboard"], context="x")
        self.assertEqual(self.refused(dict(RECORD, surfaces={"breadboard": entry})), "layout_record_key_unknown")
        self.assertEqual(self.refused(with_part(name="6x6 mm tactile push button")), "layout_record_key_unknown")

    def test_a_turn_not_a_quarter_a_part_twice_and_another_kind_are_unreadable(self):
        self.assertEqual(self.refused(with_part(turn=45)), "layout_record_unreadable")
        twice = json.loads(json.dumps(RECORD))
        twice["surfaces"]["breadboard"]["parts"] *= 2
        self.assertEqual(self.refused(twice), "layout_record_unreadable")
        entry = dict(RECORD["surfaces"]["breadboard"], kind="perfboard")
        self.assertEqual(self.refused(dict(RECORD, surfaces={"breadboard": entry})), "layout_record_unreadable")
        self.assertEqual(self.refused(with_part(hole=12)), "layout_record_unreadable")


JOIN = {"ends": ["board D3", "TactileButton A"], "holes": ["20b.j", "32t.c"]}


def with_joins(*joins):
    record = json.loads(json.dumps(RECORD))
    record["surfaces"]["breadboard"]["joins"] = list(joins)
    return record


class TheJoinRecordTest(unittest.TestCase):
    """P1237 L4: a join edit is {ends, holes} in an entry's `joins`, the schema stays 1, and an L3 file is written as before."""

    def refused(self, record):
        with self.assertRaises(LayoutRecordError) as said:
            read_layout_edits(project_with(record), KINDS)
        self.assertEqual(said.exception.status, COULD_NOT_RUN)
        return said.exception.code

    def test_a_join_edit_round_trips_byte_for_byte(self):
        text = json.dumps(with_joins(JOIN), indent=1, sort_keys=True, ensure_ascii=False) + "\n"
        edits = read_layout_edits(project_with(text), KINDS)
        self.assertEqual(edits.text(), text)
        self.assertEqual(edits.joins_of("breadboard"), (JoinEdit(("board D3", "TactileButton A"), ("20b.j", "32t.c")),))
        self.assertEqual(edits.joins_of("perfboard"), ())

    def test_an_l3_file_with_no_join_edit_is_written_with_no_joins_key(self):
        text = json.dumps(RECORD, indent=1, sort_keys=True, ensure_ascii=False) + "\n"
        edits = read_layout_edits(project_with(text), KINDS)
        self.assertNotIn("joins", edits.text())
        self.assertEqual(edits.text(), text)
        self.assertNotIn("joins", LayoutEdits({}).with_surface("breadboard", "breadboard", None).text())

    def test_the_same_ends_twice_in_either_order_are_unreadable(self):
        self.assertEqual(self.refused(with_joins(JOIN, JOIN)), "layout_record_unreadable")
        self.assertEqual(self.refused(with_joins(JOIN, dict(JOIN, ends=["TactileButton A", "board D3"]))), "layout_record_unreadable")

    def test_an_unknown_key_in_a_join_edit_is_refused(self):
        self.assertEqual(self.refused(with_joins(dict(JOIN, step=6))), "layout_record_key_unknown")

    def test_ends_and_holes_of_the_wrong_type_are_unreadable(self):
        for bad in (dict(JOIN, ends=[]), dict(JOIN, ends=["a", "b", "c"]), dict(JOIN, ends="board D3"), dict(JOIN, ends=["a", 3]),
                    dict(JOIN, holes="20b.j"), dict(JOIN, holes=["20b.j", 5]), {"ends": ["a"]}, {"holes": []}, "no object"):
            with self.subTest(bad=bad):
                self.assertEqual(self.refused(with_joins(bad)), "layout_record_unreadable")
        record = with_joins(JOIN)
        record["surfaces"]["breadboard"]["joins"] = {"ends": []}
        self.assertEqual(self.refused(record), "layout_record_unreadable")


class TheJoinValueTest(unittest.TestCase):
    ONE, OTHER = JoinEdit(("board D3", "TactileButton A"), ("20b.j", "32t.c")), JoinEdit(("board GND", "GND rail"), ("9b.j", "bn.25"))

    def test_a_join_edit_and_a_part_edit_name_their_subject(self):
        self.assertEqual(self.ONE.subject, "board D3 to TactileButton A")
        self.assertEqual(PartEdit("TactileButton", "1.l", "50t.e", 90).subject, "TactileButton")

    def test_a_new_join_edit_goes_last_and_drops_an_older_one_of_the_same_ends_in_either_order(self):
        edits = LayoutEdits({}).with_join("breadboard", "breadboard", self.ONE).with_join("breadboard", "breadboard", self.OTHER)
        again = JoinEdit(("TactileButton A", "board D3"), ("20b.i", "32t.b"))
        edits = edits.with_join("breadboard", "breadboard", again)
        self.assertEqual(edits.joins_of("breadboard"), (self.OTHER, again))

    def test_without_ends_drops_that_join_and_keeps_every_part_edit(self):
        # C-3: without(s, ends=X) keeps every part edit; only both None removes everything
        edits = LayoutEdits({}).with_part("breadboard", "breadboard", PartEdit("A", "1", "1.a", 0))
        edits = edits.with_join("breadboard", "breadboard", self.ONE).with_join("breadboard", "breadboard", self.OTHER)
        less = edits.without("breadboard", ends=("TactileButton A", "board D3"))
        self.assertEqual((less.joins_of("breadboard"), less.parts_of("breadboard")), ((self.OTHER,), (PartEdit("A", "1", "1.a", 0),)))
        self.assertEqual(edits.without("breadboard", part="A").joins_of("breadboard"), (self.ONE, self.OTHER))
        none = edits.without("breadboard")
        self.assertEqual((none.joins_of("breadboard"), none.parts_of("breadboard")), ((), ()))

    def test_a_part_edit_keeps_the_surface_s_join_edits(self):
        edits = LayoutEdits({}).with_join("breadboard", "breadboard", self.ONE)
        edits = edits.with_part("breadboard", "breadboard", PartEdit("A", "1", "1.a", 0))
        self.assertEqual(edits.joins_of("breadboard"), (self.ONE,))
        self.assertEqual(edits.with_surface("breadboard", "breadboard", None).joins_of("breadboard"), ())


class HandJoinRules(JoinEditRules):
    """A kind's rules on the hand surface: a join is held when its holes are free, each of the group it joins; a reroute takes
    the first free hole of the replaced hole's group."""

    def hold(self, edit, join, ledger):
        holes = {hole.name: hole for hole in ledger.surface.holes}
        taken = next((name for name in edit.holes if name in ledger.taken), None)
        if taken:
            return NotHereResult("hole_taken", {"hole": taken, "by": ledger.taken[taken]})
        found = tuple(holes[name] for name in edit.holes)
        for hole in found:
            ledger.claim(hole, edit.subject)
        return join._replace(holes=found)

    def reroute(self, join, held, ledger):
        moved = []
        for hole in join.holes:
            if hole.name in held:
                hole = next(one for one in ledger.surface.holes if one.group == hole.group and ledger.is_free(one))
                ledger.claim(hole, "rerouted")
            moved.append(hole)
        return join._replace(holes=tuple(moved))


class AsPlanned(JoinRouter):
    """The step router: the wanted joins as they are, claiming nothing, and what its ledger held when it was asked."""

    def __init__(self):
        self.asked, self.seen = [], []

    def route(self, wanted, ledger):
        self.asked.append([join.ends for join in wanted])
        self.seen.append(dict(ledger.taken))
        return wanted


class TheJoinRouterTest(unittest.TestCase):
    """P1237 L4: `EditKeepingJoinRouter` holds each join edit first, hands the other joins on, and routes round the held holes."""

    def setUp(self):
        self.ledger = HoleLedger(hand_surface())
        holes = {hole.name: hole for hole in self.ledger.surface.holes}
        self.holes = holes
        self.wanted = [Join("jumper", (holes["1.a"], holes["2.a"]), ("board D3", "Btn A")),
                       Join("jumper", (holes["3.a"], holes["4.a"]), ("board D4", "Led A")),
                       Join("jumper", (holes["5.a"], holes["2.b"]), ("board GND", "Btn B"))]

    def route(self, *edits):
        router = EditKeepingJoinRouter(AsPlanned(), edits, HandJoinRules())
        return router, router.route(self.wanted, self.ledger)

    def names(self, answer):
        return [[hole.name for hole in join.holes] for join in answer]

    def test_with_no_edit_the_wrapped_router_gets_every_join_and_its_answer_stands(self):
        router, answer = self.route()
        self.assertEqual((answer, router.refused, router.router.asked), (self.wanted, {}, [[one.ends for one in self.wanted]]))

    def test_an_edit_holds_its_join_in_the_edit_s_holes_in_the_wanted_order(self):
        router, answer = self.route(JoinEdit(("Led A", "board D4"), ("3.b", "4.b")))
        self.assertEqual(self.names(answer), [["1.a", "2.a"], ["3.b", "4.b"], ["5.a", "2.b"]])
        self.assertEqual([join.ends for join in answer], [join.ends for join in self.wanted])
        self.assertEqual(router.refused, {})

    def test_the_wrapped_router_gets_the_other_joins_and_the_held_holes_claimed(self):
        # the order is hold, the wrapped router: no hole in two joins rests on it
        router, _ = self.route(JoinEdit(("board D4", "Led A"), ("3.b", "4.b")))
        self.assertEqual(router.router.asked, [[("board D3", "Btn A"), ("board GND", "Btn B")]])
        self.assertEqual(router.router.seen, [{"3.b": "board D4 to Led A", "4.b": "board D4 to Led A"}])

    def test_a_join_that_ends_in_a_held_hole_is_routed_round_it_and_no_hole_is_in_two_joins(self):
        router, answer = self.route(JoinEdit(("board D4", "Led A"), ("1.a", "4.b")))
        names = [name for holes in self.names(answer) for name in holes]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(self.names(answer)[0][1], "2.a")
        self.assertNotEqual(self.names(answer)[0][0], "1.a")
        self.assertEqual(self.holes["1.a"].group, [hole for hole in answer[0].holes][0].group)
        self.assertTrue(all(not self.ledger.is_free(hole) for join in answer for hole in join.holes))

    def test_the_rest_of_a_held_join_goes_to_the_wrapped_router_after_the_others_and_none_is_no_rest(self):
        class Rest(HandJoinRules):
            def rest(self, join, held):
                return join._replace(ends=("rest of",) + join.ends)

        router = EditKeepingJoinRouter(AsPlanned(), [JoinEdit(("board D4", "Led A"), ("3.b", "4.b"))], Rest())
        answer = router.route(self.wanted, self.ledger)
        self.assertEqual(router.router.asked, [[("board D3", "Btn A"), ("board GND", "Btn B"), ("rest of", "board D4", "Led A")]])
        self.assertEqual([join.ends for join in answer[:3]], [join.ends for join in self.wanted])
        self.assertEqual(answer[3].ends, ("rest of", "board D4", "Led A"))
        self.assertEqual(len(answer), 4)

    def test_ends_no_join_has_are_refused_as_join_not_in_plan_with_the_joins_named(self):
        router, answer = self.route(JoinEdit(("board D9", "Fan"), ("1.b", "2.c")))
        self.assertEqual(router.refused, {"board D9 to Fan": NotHereResult(
            "join_not_in_plan", {"ends": "board D9 to Fan", "joins": "board D3 to Btn A, board D4 to Led A, board GND to Btn B"})})
        self.assertEqual(answer, self.wanted)

    def test_a_hole_the_surface_lacks_is_refused_as_hole_unknown(self):
        router, answer = self.route(JoinEdit(("board D3", "Btn A"), ("1.b", "99.z")))
        self.assertEqual(router.refused["board D3 to Btn A"], NotHereResult("hole_unknown", {"hole": "99.z", "holes": hand_surface().hole_words}))
        self.assertEqual(answer, self.wanted)

    def test_a_kind_s_refusal_holds_nothing_and_the_join_stays_as_planned(self):
        self.ledger.claim(self.holes["3.a"], "a pin")
        router, answer = self.route(JoinEdit(("board D3", "Btn A"), ("1.b", "3.a")))
        self.assertEqual(router.refused["board D3 to Btn A"], NotHereResult("hole_taken", {"hole": "3.a", "by": "a pin"}))
        self.assertNotIn("1.b", self.ledger.taken)
        self.assertEqual(answer, self.wanted)

    def test_two_edits_of_the_same_ends_hold_one_join_each_in_order(self):
        # the second edit of the same ends finds the first wanted join held and takes no other
        self.wanted[1] = self.wanted[1]._replace(ends=("board D3", "Btn A"))
        router, answer = self.route(JoinEdit(("board D3", "Btn A"), ("1.b", "2.b")), JoinEdit(("Btn A", "board D3"), ("3.b", "4.b")))
        self.assertEqual(self.names(answer)[:2], [["1.b", "2.b"], ["3.b", "4.b"]])

    def test_refused_findings_are_by_subject_with_the_reason_s_fix(self):
        edits = (JoinEdit(("board D9", "Fan"), ("1.b", "2.c")), PartEdit("Btn", "1", "1.a", 0))
        found = refused_findings(edits, {"board D9 to Fan": NotHereResult(JOIN_NOT_IN_PLAN, {"ends": "x", "joins": "a, b"})})
        self.assertEqual(list(found), ["board D9 to Fan"])
        self.assertEqual(found["board D9 to Fan"].code, "join_not_in_plan")
        self.assertIn("pick the ends of one of the plan's joins: a, b", found["board D9 to Fan"].fix)

    def test_a_hole_with_a_line_break_in_a_kept_edit_stays_on_one_line_in_the_sentence(self):
        # P1673 (#2386): the sentence holds the fix, whose hole comes from the record, and a sentence keeps its line breaks
        edits = (PartEdit("Btn", "1", "1.a\nFAKELINE", 0),)
        found = refused_findings(edits, {"Btn": NotHereResult(HOLE_UNKNOWN, {"hole": "1.a\nFAKELINE", "holes": "a to e"})})
        self.assertEqual(found["Btn"].sentence.splitlines(), [found["Btn"].sentence])
        self.assertIn("FAKELINE", found["Btn"].sentence)


class TheEditsValueTest(unittest.TestCase):
    def test_a_new_edit_goes_last_and_drops_the_part_s_older_one(self):
        edits = LayoutEdits({}).with_part("breadboard", "breadboard", PartEdit("A", "1", "1.a", 0))
        edits = edits.with_part("breadboard", "breadboard", PartEdit("B", "1", "2.a", 0))
        edits = edits.with_part("breadboard", "breadboard", PartEdit("A", "1", "3.a", 90))
        self.assertEqual(edits.parts_of("breadboard"), (PartEdit("B", "1", "2.a", 0), PartEdit("A", "1", "3.a", 90)))

    def test_without_drops_one_part_or_every_part_of_the_surface(self):
        edits = LayoutEdits({}).with_part("breadboard", "breadboard", PartEdit("A", "1", "1.a", 0))
        edits = edits.with_part("breadboard", "breadboard", PartEdit("B", "1", "2.a", 0))
        self.assertEqual(edits.without("breadboard", "A").parts_of("breadboard"), (PartEdit("B", "1", "2.a", 0),))
        self.assertEqual(edits.without("breadboard").parts_of("breadboard"), ())
        self.assertEqual(json.loads(edits.text())["surfaces"]["breadboard"]["record"], None)


class TheClaimTest(unittest.TestCase):
    def setUp(self):
        self.ledger = HoleLedger(hand_surface())

    def claim(self, *edits):
        footprints = {"Btn": FOOTPRINT, "Led": FOOTPRINT}
        return claim_part_edits(edits, self.ledger, footprints, lambda part: PlaceRules((), None))

    def test_an_edit_that_passes_claims_its_holes(self):
        claimed, refused = self.claim(PartEdit("Btn", "1", "1.a", 0))
        self.assertEqual((sorted(claimed["Btn"].pins), refused), (["1", "2"], {}))
        self.assertEqual(self.ledger.taken, {"1.a": "Btn 1", "3.a": "Btn 2", "2.a": "Btn, which covers it"})

    def test_a_second_edit_on_a_taken_hole_is_refused_and_names_the_first(self):
        claimed, refused = self.claim(PartEdit("Btn", "1", "1.a", 0), PartEdit("Led", "1", "3.b", 0))
        self.assertEqual(list(claimed), ["Btn"])
        self.assertEqual(refused, {"Led": NotHereResult("group_shared", {"pin": "1", "group": "3"})})
        claimed, refused = self.claim(PartEdit("Led", "2", "3.a", 0))
        self.assertEqual(refused, {"Led": NotHereResult("hole_taken", {"hole": "1.a", "by": "Btn 1"})})

    def test_an_unknown_part_pin_or_hole_is_refused_by_its_code_with_its_facts(self):
        claimed, refused = self.claim(PartEdit("Fan", "1", "1.a", 0), PartEdit("Btn", "9", "1.a", 0),
                                      PartEdit("Led", "1", "99.z", 0))
        self.assertEqual(claimed, {})
        self.assertEqual(refused, {"Fan": NotHereResult("part_not_in_plan", {"part": "Fan", "parts": "Btn, Led"}),
                                   "Btn": NotHereResult("pin_unknown", {"pin": "9", "pins": "1, 2"}),
                                   "Led": NotHereResult("hole_unknown", {"hole": "99.z", "holes": hand_surface().hole_words})})
        for found in refused.values():
            self.assertNotIn("%(", found.code.fix % found.facts)

    def test_each_claim_is_called_back_once_before_the_next_edit_is_checked(self):
        # P1527 C-1: what a claim adds to the next check is there before that check
        seen = []

        def check_of(part):
            seen.append(("check", part))
            return PlaceRules((), None)
        edits = (PartEdit("Btn", "1", "1.a", 0), PartEdit("Led", "1", "1.b", 0))
        claim_part_edits(edits, self.ledger, {"Btn": FOOTPRINT, "Led": FOOTPRINT}, check_of, lambda part, holes: seen.append(("claim", part, sorted(holes.pins))))
        self.assertEqual(seen, [("check", "Btn"), ("claim", "Btn", ["1", "2"]), ("check", "Led")])

    def test_an_unknown_hole_names_the_surface_s_words(self):
        _, refused = self.claim(PartEdit("Btn", "1", "99.z", 0))
        self.assertEqual(refused["Btn"].facts["holes"], hand_surface().hole_words)
        self.assertIn("is none; " + hand_surface().hole_words, refused["Btn"].code.fix % refused["Btn"].facts)


class FakeRules(PartEditRules):
    """A kind's rules with nothing of a kind: `Fan` is never editable, a claim is its own part id, and each is recorded."""

    def __init__(self):
        self.footprints = {"Btn": FOOTPRINT, "Led": FOOTPRINT, "Fan": FOOTPRINT}
        self.log = []

    def refusal(self, part):
        return NotHereResult("resistor_not_editable", {"part": part}) if part == "Fan" else None

    def check(self, part):
        return PlaceRules((), None)

    def placed(self, part, holes):
        self.log.append(part)
        return "placed " + part


class RecordingPlacement(PartPlacement):
    def __init__(self):
        self.calls = []

    def reserve_first(self, ledger):
        self.calls.append("reserve_first")

    def place(self, part_id, drawn, ledger, after=0, pinned=None):
        self.calls.append(("place", part_id))
        return "first fit " + part_id


class TheEditKeepingPlacementTest(unittest.TestCase):
    """P1527 S1: the Decorator that keeps part edits, over a fake kind's rules and a recording placement."""

    def setUp(self):
        self.ledger, self.inner, self.rules = HoleLedger(hand_surface()), RecordingPlacement(), FakeRules()

    def decorated(self, *edits):
        placement = EditKeepingPartPlacement(self.inner, edits, self.rules)
        placement.reserve_first(self.ledger)
        return placement

    def test_a_kept_edit_is_placed_by_the_rules_and_every_other_part_by_the_wrapped_placement(self):
        placement = self.decorated(PartEdit("Btn", "1", "1.a", 0))
        self.assertEqual(placement.place("Btn", None, self.ledger), "placed Btn")
        self.assertEqual(placement.place("Led", None, self.ledger), "first fit Led")
        self.assertEqual((self.inner.calls, placement.refused), (["reserve_first", ("place", "Led")], {}))

    def test_reserve_first_claims_the_edits_then_calls_the_wrapped_placement_s(self):
        self.decorated(PartEdit("Btn", "1", "1.a", 0))
        self.assertEqual(self.ledger.taken["1.a"], "Btn 1")
        self.assertEqual(self.inner.calls, ["reserve_first"])

    def test_the_kind_s_refusal_is_named_and_its_part_is_never_claimed(self):
        placement = self.decorated(PartEdit("Fan", "1", "1.a", 0))
        self.assertEqual(placement.refused, {"Fan": NotHereResult("resistor_not_editable", {"part": "Fan"})})
        self.assertEqual((self.ledger.taken, self.rules.log), ({}, []))
        self.assertEqual(placement.place("Fan", None, self.ledger), "first fit Fan")

    def test_a_refused_edit_by_the_place_check_is_named_with_its_code(self):
        placement = self.decorated(PartEdit("Btn", "1", "1.a", 0), PartEdit("Led", "1", "1.a", 0))
        self.assertEqual(placement.refused["Led"].code, "hole_taken")
        self.assertEqual(self.rules.log, ["Btn"])


class TheRefusedFindingsTest(unittest.TestCase):
    def test_each_refused_edit_gets_a_problem_with_its_code_and_filled_fix_in_the_record_s_order(self):
        edits = (PartEdit("Btn", "1", "1.a", 0), PartEdit("Led", "1", "1.a", 0), PartEdit("Fan", "1", "1.a", 0))
        refused = {"Fan": NotHereResult(HOLE_TAKEN, {"hole": "1.a", "by": "Btn 1"}),
                   "Led": NotHereResult(HOLE_TAKEN, {"hole": "1.a", "by": "Btn 1"})}
        found = refused_findings(edits, refused)
        self.assertEqual(list(found), ["Led", "Fan"])
        self.assertEqual((found["Led"].code, found["Led"].fix), ("hole_taken", "pick a free hole: 1.a holds Btn 1"))
        self.assertEqual(found["Led"].sentence, "your layout edit is not kept, so spark placed it: pick a free hole: 1.a holds Btn 1")

    def test_the_plan_footprints_leave_out_the_skipped_type_and_make_each_when_read(self):
        made = []

        class Footprints:
            def of(self, wokwi):
                made.append(wokwi)
                return wokwi.upper()
        catalog = {"R1": type("D", (), {"type": "resistor"})(), "Btn": type("D", (), {"type": "button"})()}
        footprints = PlanFootprints(catalog, Footprints(), "resistor")
        self.assertEqual((list(footprints), len(footprints), made), (["Btn"], 1, []))
        self.assertEqual(footprints["Btn"], "BUTTON")
        with self.assertRaises(KeyError):
            footprints["R1"]


class TheSceneEditsTest(unittest.TestCase):
    def test_each_edit_is_kept_or_not_and_null_when_the_plan_stopped(self):
        edits = (PartEdit("Btn", "1", "1.a", 0), PartEdit("Led", "1", "3.b", 90))
        refused = {"Led": NotHereResult("hole_taken", {})}
        self.assertEqual(scene_edits(edits, refused, False), [
            {"part": "Btn", "pin": "1", "hole": "1.a", "turn": 0, "kept": True},
            {"part": "Led", "pin": "1", "hole": "3.b", "turn": 90, "kept": False}])
        self.assertEqual([one["kept"] for one in scene_edits(edits, refused, True)], [None, None])

    def test_each_join_edit_is_kept_or_not_by_its_subject_and_null_when_the_plan_stopped(self):
        edits = (JoinEdit(("board D3", "Btn A"), ("1.b", "2.b")), JoinEdit(("board GND",), ("3.b", "4.b")))
        refused = {"board GND": NotHereResult("hole_taken", {})}
        self.assertEqual(scene_join_edits(edits, refused, False), [
            {"ends": ["board D3", "Btn A"], "holes": ["1.b", "2.b"], "kept": True},
            {"ends": ["board GND"], "holes": ["3.b", "4.b"], "kept": False}])
        self.assertEqual([one["kept"] for one in scene_join_edits(edits, refused, True)], [None, None])
        self.assertEqual(scene_join_edits((), {}, False), [])


if __name__ == "__main__":
    unittest.main()
