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
from spark.layout.joins import KINDS, JoinRouter  # noqa: E402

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


def earlier(*jumpers):
    return kept_moves.EarlierDiagram({}, jumpers=[kept_moves.EarlierJumper(*one, ()) for one in jumpers])


def kept(*jumpers):
    return lambda: kept_moves.KeepMovesJoinRouter(earlier(*jumpers))


#: (name, make_router, make_case) of each breadboard member. A perfboard's member brings its own pair of factories.
BREADBOARD_MEMBERS = [
    ("the step jumpers as planned", drawing.StepJumperJoinRouter, breadboard_case),
    ("kept moves, no earlier jumper", kept(), breadboard_case),
    ("kept moves, an earlier jumper on a taken hole", kept(("10t.c", "20t.b")), breadboard_case),
    ("kept moves, an earlier jumper the other way", kept(("20t.b", "10t.b")), breadboard_case),
    ("kept moves, jumpers that end in one row", kept(("20t.a", "10t.b")), crossing_case),
]
MEMBERS = list(BREADBOARD_MEMBERS)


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
        """Each wanted join is one point. Two wanted joins may end in one row, so only a `not_joined` is a fault."""
        for name, answer, wanted, before in self.answers():
            with self.subTest(name):
                points = [[(hole.name, hole.group) for hole in join.holes] for join in wanted]
                self.assertEqual([found for found in ConnectedGroups(answer).differences(points, [])
                                  if found.code == "not_joined"], [])

    def test_no_hole_is_in_two_joins(self):
        for name, answer, wanted, before in self.answers():
            with self.subTest(name):
                names = [hole.name for join in answer for hole in join.holes]
                self.assertEqual(len(names), len(set(names)))

    def test_no_join_takes_a_hole_the_ledger_held(self):
        for name, answer, wanted, before in self.answers():
            with self.subTest(name):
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
                                 [("jumper", join.ends) for join in wanted])

    def test_a_kept_jumper_runs_the_earlier_way_and_the_next_takes_a_free_hole_of_its_rows(self):
        ledger, wanted = breadboard_case()
        answer = BREADBOARD_MEMBERS[3][1]().route(wanted, ledger)
        self.assertEqual([hole.name for hole in answer[0].holes], ["20t.b", "10t.b"])
        self.assertEqual([hole.group for hole in answer[1].holes], ["30t", "40t"])
        self.assertEqual(answer[0].ends, ("R1 end 2", "board D3"))
