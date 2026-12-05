"""
P1379: a breadboard Jumper has a Join's three names, and every join router keeps the contract of `JoinRouter`.

    python3 -m unittest tests.test_join_router_contract
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from spark.breadboard import drawing, kept_moves  # noqa: E402
from spark.breadboard.kept_edits import BreadboardJoinEditRules  # noqa: E402
from spark.layout.connected import ConnectedGroups  # noqa: E402
from spark.layout.joins import KINDS, JoinRouter  # noqa: E402
from spark.layout.layout_edits import EditKeepingJoinRouter, JoinEdit  # noqa: E402
from spark.layout.surface import Hole, HoleLedger, Surface  # noqa: E402
from spark.perfboard.kept_trails import PerfboardJoinEditRules  # noqa: E402
from spark.perfboard.trail_router import JumperFallback, PadLatticeJoinRouter, PointPads  # noqa: E402
from spark.perfboard.trail_search import BreadthFirstTrailSearch, WeightedTrailSearch  # noqa: E402

SURFACE = drawing.BreadboardSurface.load_full()
HOLES = {hole.name: hole for hole in SURFACE.holes}


def breadboard_case():
    """(ledger, wanted) of the breadboard: one part's hole taken, and two jumpers in free holes with their ends."""
    ledger = drawing.BreadboardHoleLedger(SURFACE, {"10t.c": "R1"})
    return ledger, [drawing.Jumper(HOLES["10t.a"], HOLES["20t.a"], 1, ends=("R1 end 2", "board D3")),
                    drawing.Jumper(HOLES["30t.a"], HOLES["40t.a"], 2, ends=("board D4",))]


def crossing_case():
    """(ledger, wanted): two jumpers that end in one row (10t and 20t), as a point of three ends gives."""
    ledger = drawing.BreadboardHoleLedger(SURFACE, {"10t.c": "R1"})
    return ledger, [drawing.Jumper(HOLES["10t.a"], HOLES["20t.b"], 1, ends=("R1 end 2", "board D3")),
                    drawing.Jumper(HOLES["20t.a"], HOLES["40t.a"], 2, ends=("board D4",))]


PAD_BOARD = Surface([Hole("%d.%d" % (column, row), column * 10, row * 10, "%d.%d" % (column, row), column, (column, row))
                     for column in range(1, 11) for row in range(1, 7)])
PADS = {hole.name: hole for hole in PAD_BOARD.holes}


def perfboard_case():
    """(ledger, wanted) of the perfboard: one point of three ends, the third a contact of two pads (3.4 and 4.4), whose pads and
    the others' pins the ledger holds."""
    pins = [PADS[name] for name in ("1.1", "8.1", "3.4", "4.4")]
    ledger = HoleLedger(PAD_BOARD, {hole.name: "a pin" for hole in pins})
    return ledger, [PointPads("bridge", (pins[0], pins[1], pins[2]), ("A", "B", "C"), ((pins[2], pins[3]),))]


def walled_perfboard_case():
    """(ledger, wanted) of the perfboard with a way that has none: the third end's four neighbours are held, so only a jumper
    can join it."""
    pins = [PADS[name] for name in ("1.1", "8.1", "5.4")]
    held = {hole.name: "a pin" for hole in pins}
    held.update({name: "a wall" for name in ("4.4", "6.4", "5.3", "5.5")})
    return HoleLedger(PAD_BOARD, held), [PointPads("bridge", tuple(pins), ("A", "B", "C"))]


def earlier(*jumpers):
    return kept_moves.EarlierDiagram({}, jumpers=[kept_moves.EarlierJumper(*one, ()) for one in jumpers])


def kept(*jumpers):
    return lambda: kept_moves.KeepMovesJoinRouter(earlier(*jumpers))


def edit_keeping(router, *edits):
    """The breadboard's join edits (P1237 L4) held first, and `router` for the rest."""
    return lambda: EditKeepingJoinRouter(router(), edits, BreadboardJoinEditRules())


#: (name, make_router, make_case) of each breadboard member.
BREADBOARD_MEMBERS = [
    ("the step jumpers as planned", drawing.StepJumperJoinRouter, breadboard_case),
    ("kept moves, no earlier jumper", kept(), breadboard_case),
    ("kept moves, an earlier jumper on a taken hole", kept(("10t.c", "20t.b")), breadboard_case),
    ("kept moves, an earlier jumper the other way", kept(("20t.b", "10t.b")), breadboard_case),
    ("kept moves, jumpers that end in one row", kept(("20t.a", "10t.b")), crossing_case),
    ("join edits, none, over the step jumpers", edit_keeping(drawing.StepJumperJoinRouter), breadboard_case),
    ("join edits, a one-end jumper held, over the step jumpers",
     edit_keeping(drawing.StepJumperJoinRouter, JoinEdit(("board D4",), ("40t.b", "30t.b"))), breadboard_case),
    ("join edits, a jumper held in the hole of the next one, over the step jumpers",
     edit_keeping(drawing.StepJumperJoinRouter, JoinEdit(("board D3", "R1 end 2"), ("20t.a", "10t.b"))), crossing_case),
    ("join edits, a jumper held, over kept moves with an earlier jumper",
     edit_keeping(kept(("10t.c", "20t.b")), JoinEdit(("board D4",), ("30t.b", "40t.b"))), breadboard_case),
]
#: The perfboard's member (P1501): its wanted join is a point of any number of ends, with the contacts of its parts.
PERFBOARD_MEMBERS = [
    ("the pad lattice's weighted trails, no fallback (P1523)", PadLatticeJoinRouter, perfboard_case),
    ("the pad lattice's weighted trails with the jumper fallback (P1502, P1523)", lambda: PadLatticeJoinRouter(JumperFallback()),
     walled_perfboard_case),
    ("the pad lattice's breadth first trails", lambda: PadLatticeJoinRouter(search=BreadthFirstTrailSearch()), perfboard_case),
    ("the pad lattice's breadth first trails with the jumper fallback",
     lambda: PadLatticeJoinRouter(JumperFallback(), search=BreadthFirstTrailSearch()), walled_perfboard_case),
]
PERFBOARD_MEMBERS.append(("join edits (P1552), a trail held through a pad, over the pad lattice's trails",
                          lambda: EditKeepingJoinRouter(PadLatticeJoinRouter(), [JoinEdit(("A", "B"), ("5.2",))],
                                                        PerfboardJoinEditRules(WeightedTrailSearch())), perfboard_case))
MEMBERS = BREADBOARD_MEMBERS + PERFBOARD_MEMBERS


def contacts_of(wanted):
    """The contacts of a list of wanted joins, each the holes of the pins joined inside a part."""
    return [list(node) for join in wanted for node in getattr(join, "contacts", ())]


def points_of(wanted):
    return [[(hole.name, hole.group) for hole in join.holes] for join in wanted]


class TheJumperTest(unittest.TestCase):
    def test_a_jumper_has_a_join_s_kind_holes_and_ends(self):
        one, other = HOLES["10t.a"], HOLES["20t.a"]
        jumper = drawing.Jumper(one, other, 3)
        self.assertEqual((jumper.kind, jumper.holes, jumper.ends), ("jumper", (one, other), ()))

    def test_the_check_reads_a_jumper_through_a_join_s_names(self):
        one, other = HOLES["10t.a"], HOLES["20t.a"]
        groups = ConnectedGroups([drawing.Jumper(one, other, 3)])
        self.assertEqual(groups.differences([[("one", one.group), ("other", other.group)]], []), [])
        self.assertEqual([found.code for found in groups.differences([[("one", one.group)], [("other", other.group)]], [])],
                         ["joined_to_other"])


class TheJoinRouterContractTest(unittest.TestCase):
    """What every member of `JoinRouter` keeps, read through `kind`, `holes` and `ends` only. The step jumpers and the
    first two kept-moves members give `wanted` back, so they pass by their shape. The last two kept-moves members move
    a jumper and claim again, so they are the ones that can fail cases 3 to 5."""

    def answers(self):
        """[(name, answer, wanted, the names of the holes the ledger held)] for each member, on a fresh router and case."""
        found = []
        for name, make_router, make_case in MEMBERS:
            ledger, wanted = make_case()
            before = set(ledger.taken)
            found.append((name, make_router().route(wanted, ledger), wanted, before))
        return found

    def test_the_base_has_no_route_of_its_own(self):
        with self.assertRaises(NotImplementedError):
            JoinRouter().route([], None)

    def test_nothing_wanted_gives_no_joins(self):
        for name, make_router, make_case in MEMBERS:
            with self.subTest(name):
                self.assertEqual(list(make_router().route([], make_case()[0])), [])

    def test_each_join_s_kind_is_a_kind(self):
        """Guards a future member that picks its own kind: today a Jumper's kind is a class attribute."""
        for name, answer, wanted, before in self.answers():
            with self.subTest(name):
                self.assertTrue(all(join.kind in KINDS for join in answer))

    def test_the_groups_of_each_wanted_join_are_connected_in_the_answer(self):
        """Each wanted join is one point, and the answer's joins and the contacts of the wanted ones connect it. Two wanted
        joins may end in one row, so only a `not_joined` is a fault. A member that has no way for one connection leaves it
        apart and the kind's check names it, so the cases here give every member a way."""
        for name, answer, wanted, before in self.answers():
            with self.subTest(name):
                groups = ConnectedGroups(answer, contacts_of(wanted))
                self.assertEqual([found for found in groups.differences(points_of(wanted), []) if found.code == "not_joined"], [])

    def test_the_answer_makes_no_short_the_wanted_joins_do_not(self):
        """The `joined_to_other` pairs of the answer are a subset of the wanted joins' own, the crossing case's two jumpers
        sharing row 20t being one of them."""
        for name, answer, wanted, before in self.answers():
            with self.subTest(name):
                def pairs(joins):
                    return {(found.subject, found.other) for found in
                            ConnectedGroups(joins, contacts_of(wanted)).differences(points_of(wanted), [])
                            if found.code == "joined_to_other"}
                self.assertLessEqual(pairs(answer), pairs(wanted))

    def test_a_join_serves_the_wanted_join_that_holds_its_ends_and_takes_held_holes_of_it_only(self):
        """An answer join serves a wanted join whose `ends` hold all of its own, and each hole it takes that the ledger held
        is a hole or a contact pad of that wanted join."""
        for name, answer, wanted, before in self.answers():
            with self.subTest(name):
                for join in answer:
                    self.assertTrue(join.ends)
                    served = [one for one in wanted if set(join.ends) <= set(one.ends)]
                    self.assertTrue(served)
                    own = {hole.name for one in served
                           for hole in tuple(one.holes) + tuple(h for node in getattr(one, "contacts", ()) for h in node)}
                    self.assertLessEqual({hole.name for hole in join.holes} & before, own)


class TheBreadboardRoutersTest(unittest.TestCase):
    """The breadboard's four members keep more than the base does: one join per wanted one, in its order, with its kind
    and its ends. This case is the breadboard's and not the base's."""

    def test_one_join_per_wanted_one_in_its_order_with_its_kind_and_ends(self):
        for name, make_router, make_case in BREADBOARD_MEMBERS:
            ledger, wanted = make_case()
            with self.subTest(name):
                answer = make_router().route(wanted, ledger)
                self.assertEqual([(join.kind, join.ends) for join in answer],
                                 [("jumper", join.ends) for join in wanted])

    def test_a_jumper_not_kept_takes_a_free_hole_that_is_not_walled_in(self):
        # P1237 L4 C-4: kept moves' claim_free_hole honours the ledger's walls (P1506)
        ledger, wanted = breadboard_case()
        ledger.walled = lambda hole: hole.name == "10t.a"
        answer = kept(("30t.b", "40t.b"))().route(wanted, ledger)
        self.assertEqual([hole.name for hole in answer[0].holes], ["10t.b", "20t.a"])

    def test_a_kept_jumper_runs_the_earlier_way_and_the_next_takes_a_free_hole_of_its_rows(self):
        ledger, wanted = breadboard_case()
        answer = BREADBOARD_MEMBERS[3][1]().route(wanted, ledger)
        self.assertEqual([hole.name for hole in answer[0].holes], ["20t.b", "10t.b"])
        self.assertEqual([hole.group for hole in answer[1].holes], ["30t", "40t"])
        self.assertEqual(answer[0].ends, ("R1 end 2", "board D3"))

    def answers(self):
        found = []
        for name, make_router, make_case in BREADBOARD_MEMBERS:
            ledger, wanted = make_case()
            before = set(ledger.taken)
            found.append((name, make_router().route(wanted, ledger), before))
        return found

    def test_no_hole_is_in_two_joins(self):
        for name, answer, before in self.answers():
            with self.subTest(name):
                names = [hole.name for join in answer for hole in join.holes]
                self.assertEqual(len(names), len(set(names)))

    def test_no_join_takes_a_hole_the_ledger_held(self):
        for name, answer, before in self.answers():
            with self.subTest(name):
                self.assertEqual({hole.name for join in answer for hole in join.holes} & before, set())
