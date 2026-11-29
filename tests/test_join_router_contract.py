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
from spark.layout.connected import ConnectedGroups  # noqa: E402
from spark.layout.joins import JoinRouter  # noqa: E402

SURFACE = drawing.BreadboardSurface.load_full()
HOLES = {hole.name: hole for hole in SURFACE.holes}


def breadboard_case():
    """(ledger, wanted) of the breadboard: one part's hole taken, and two jumpers in free holes with their ends."""
    ledger = drawing.BreadboardHoleLedger(SURFACE, {"10t.c": "R1"})
    return ledger, [drawing.Jumper(HOLES["10t.a"], HOLES["20t.a"], 1, ends=("R1 end 2", "board D3")),
                    drawing.Jumper(HOLES["30t.a"], HOLES["40t.a"], 2, ends=("board D4",))]


def earlier(*jumpers):
    return kept_moves.EarlierDiagram({}, jumpers=[kept_moves.EarlierJumper(*one, ()) for one in jumpers])


#: (make_router, make_case) of each member: a perfboard's member brings its own pair and runs the same shared cases.
MEMBERS = [
    ("the step jumpers as planned", drawing.StepJumperJoinRouter, breadboard_case),
    ("kept moves, no earlier jumper", lambda: kept_moves.KeepMovesJoinRouter(earlier()), breadboard_case),
    ("kept moves, an earlier jumper on a taken hole",
     lambda: kept_moves.KeepMovesJoinRouter(earlier(("10t.c", "20t.b"))), breadboard_case),
    ("kept moves, an earlier jumper the other way",
     lambda: kept_moves.KeepMovesJoinRouter(earlier(("20t.b", "10t.b"))), breadboard_case),
]
BREADBOARD_MEMBERS = MEMBERS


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
    first two kept-moves members give `wanted` back, so they pass by their shape. The fourth kept-moves member moves a
    jumper and claims again, so it is the one that can fail cases 3 to 5."""

    def each_member(self):
        for name, make_router, make_case in MEMBERS:
            ledger, wanted = make_case()
            before = set(ledger.taken)
            with self.subTest(name):
                yield make_router().route(wanted, ledger), wanted, before

    def test_the_base_has_no_route_of_its_own(self):
        with self.assertRaises(NotImplementedError):
            JoinRouter().route([], None)

    def test_nothing_wanted_gives_no_joins(self):
        for name, make_router, make_case in MEMBERS:
            with self.subTest(name):
                self.assertEqual(list(make_router().route([], make_case()[0])), [])

    def test_each_join_s_kind_is_a_kind(self):
        for answer, wanted, before in self.each_member():
            self.assertTrue(all(join.kind in ("jumper", "bare-wire", "bridge") for join in answer))

    def test_the_groups_of_each_wanted_join_are_connected_in_the_answer(self):
        for answer, wanted, before in self.each_member():
            points = [[(hole.name, hole.group) for hole in join.holes] for join in wanted]
            self.assertEqual(ConnectedGroups(answer).differences(points, []), [])

    def test_no_hole_is_in_two_joins(self):
        for answer, wanted, before in self.each_member():
            names = [hole.name for join in answer for hole in join.holes]
            self.assertEqual(len(names), len(set(names)))

    def test_no_join_takes_a_hole_the_ledger_held(self):
        for answer, wanted, before in self.each_member():
            self.assertEqual({hole.name for join in answer for hole in join.holes} & before, set())


class TheBreadboardRoutersTest(unittest.TestCase):
    """The breadboard's four members keep more than the base does: one join per wanted one, in its order, with its kind
    and its ends. This case is the breadboard's and not the base's."""

    def test_one_join_per_wanted_one_in_its_order_with_its_kind_and_ends(self):
        for name, make_router, make_case in BREADBOARD_MEMBERS:
            ledger, wanted = make_case()
            with self.subTest(name):
                answer = make_router().route(wanted, ledger)
                self.assertEqual([(join.kind, join.ends) for join in answer],
                                 [("jumper", ("R1 end 2", "board D3")), ("jumper", ("board D4",))])

    def test_a_kept_jumper_runs_the_earlier_way_and_the_next_takes_a_free_hole_of_its_rows(self):
        ledger, wanted = breadboard_case()
        answer = MEMBERS[3][1]().route(wanted, ledger)
        self.assertEqual([hole.name for hole in answer[0].holes], ["20t.b", "10t.b"])
        self.assertEqual([hole.group for hole in answer[1].holes], ["30t", "40t"])
        self.assertEqual(answer[0].ends, ("R1 end 2", "board D3"))
