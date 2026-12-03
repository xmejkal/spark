"""
P1523 step 4: `PadLatticeRules`, the rules of one weighted search of a trail, asked one move at a time on a small hand-made
board: the hard rules, and the weight each kind of step adds.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_pad_lattice_rules
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from test_trail_router import board, ledger_of, point  # noqa: E402
from spark.perfboard.join_weights import JoinWeights  # noqa: E402
from spark.perfboard.pad_lattice_rules import PadLatticeRules  # noqa: E402
from spark.perfboard.trail_router import OrderRun, PadNets  # noqa: E402

RIGHT, LEFT, DOWN, UP = (1, 0), (-1, 0), (0, 1), (0, -1)
WEIGHTS = JoinWeights()


def rules_for(*points, held, walls=(), trail=None, keeps_apart=False, weights=WEIGHTS, own=0, columns=9, rows=7):
    """The rules for the point numbered `own` among `points` (each its cells, its end names and optionally its contacts), over a
    board with the points' pins, `walls` (pins of no point) and the middle pads of `trail`, {cell: the number of its net}."""
    surface = board(columns, rows)
    wanted = [point(surface, *cells, names=names, contacts=rest[0] if rest else ()) for cells, names, *rest in points]
    ledger = ledger_of(surface, *wanted, walls=walls)
    run = OrderRun(surface, ledger.taken, nets=PadNets.of(wanted, ledger))
    run.net = own
    for cell, net in (trail or {}).items():
        run.taken.add(surface.cells[cell].name)
        run.trail_net[cell] = net
    return PadLatticeRules(run, held, weights, keeps_apart)


def moves(rules, state):
    return dict(rules.moves(state))


class TheHardRulesTest(unittest.TestCase):
    def test_a_pin_pad_of_another_point_and_a_trail_pad_of_another_net_give_no_move(self):
        rules = rules_for(([(1, 1), (9, 1)], "AB"), ([(4, 3)], "C"), held={(9, 1)}, walls=[(3, 2)], trail={(4, 2): 1})
        self.assertEqual(sorted(moves(rules, ((3, 3), None))), [((2, 3), LEFT), ((3, 4), DOWN)])
        self.assertNotIn(((4, 3), RIGHT), moves(rules, ((3, 3), None)))

    def test_a_pad_off_the_board_gives_no_move(self):
        rules = rules_for(([(1, 1), (9, 1)], "AB"), held={(9, 1)})
        self.assertEqual(sorted(step for (_, step) in moves(rules, ((1, 1), None))), [DOWN, RIGHT])

    def test_a_held_pad_is_a_move_and_the_goal_and_the_start_state_is_no_goal(self):
        rules = rules_for(([(1, 1), (3, 1)], "AB"), held={(3, 1)})
        self.assertIn(((3, 1), RIGHT), moves(rules, ((2, 1), RIGHT)))
        self.assertTrue(rules.is_goal(((3, 1), RIGHT)))
        self.assertFalse(rules.is_goal(((1, 1), None)))
        self.assertFalse(rules.is_goal(((2, 1), RIGHT)))

    def test_with_keeps_apart_a_pad_beside_another_nets_trail_or_pin_gives_no_move_and_other_pads_stay(self):
        kept = dict(held={(9, 1)}, walls=[(5, 3)], trail={(2, 2): 1})
        loose = rules_for(([(1, 1), (9, 1)], "AB"), **kept)
        strict = rules_for(([(1, 1), (9, 1)], "AB"), keeps_apart=True, **kept)
        state = ((3, 3), None)
        self.assertEqual(sorted(step for _, step in moves(loose, state)), sorted([UP, DOWN, LEFT, RIGHT]))
        self.assertEqual(list(moves(strict, state)), [((3, 4), DOWN)])


class TheWeightsOfAStepTest(unittest.TestCase):
    def test_a_step_onto_a_free_pad_weighs_a_pad(self):
        rules = rules_for(([(1, 1), (9, 1)], "AB"), held={(9, 1)})
        self.assertEqual(moves(rules, ((3, 4), None))[((4, 4), RIGHT)], 10)

    def test_a_bend_adds_its_weight_at_the_pad_the_trail_turns_at(self):
        rules = rules_for(([(1, 1), (9, 1)], "AB"), held={(9, 1)})
        found = moves(rules, ((3, 4), RIGHT))
        self.assertEqual((found[((4, 4), RIGHT)], found[((3, 5), DOWN)], found[((3, 3), UP)]), (10, 18, 18))

    def test_a_pad_beside_another_nets_trail_adds_beside_trail(self):
        rules = rules_for(([(1, 1), (9, 1)], "AB"), held={(9, 1)}, trail={(4, 5): 1})
        self.assertEqual(moves(rules, ((3, 4), None))[((4, 4), RIGHT)], 10 + 40)

    def test_a_pad_beside_its_own_nets_trail_adds_nothing(self):
        rules = rules_for(([(1, 1), (9, 1)], "AB"), held={(9, 1)}, trail={(4, 5): 0})
        self.assertEqual(moves(rules, ((3, 4), None))[((4, 4), RIGHT)], 10)

    def test_a_pad_beside_a_pin_of_no_point_adds_beside_pin(self):
        rules = rules_for(([(1, 1), (9, 1)], "AB"), held={(9, 1)}, walls=[(4, 5)])
        self.assertEqual(moves(rules, ((3, 4), None))[((4, 4), RIGHT)], 10 + 15)

    def test_a_pad_beside_a_pin_of_another_point_adds_beside_pin(self):
        rules = rules_for(([(1, 1), (9, 1)], "AB"), ([(4, 5)], "C"), held={(9, 1)})
        self.assertEqual(moves(rules, ((3, 4), None))[((4, 4), RIGHT)], 10 + 15)

    def test_a_pad_beside_a_pin_of_its_own_point_adds_nothing(self):
        rules = rules_for(([(1, 1), (9, 1), (4, 5)], "ABC"), held={(9, 1)})
        self.assertEqual(moves(rules, ((3, 4), None))[((4, 4), RIGHT)], 10)

    def test_a_pad_beside_a_contact_pad_of_its_own_point_adds_nothing(self):
        rules = rules_for(([(1, 1), (9, 1)], "AB", [((9, 1), (4, 5))]), held={(9, 1)})
        self.assertEqual(moves(rules, ((3, 4), None))[((4, 4), RIGHT)], 10)

    def test_a_pad_beside_a_contact_pad_of_another_point_adds_beside_pin(self):
        rules = rules_for(([(1, 1), (9, 1)], "AB"), ([(2, 5), (4, 5)], "CD", [((2, 5), (4, 5))]), held={(9, 1)})
        self.assertEqual(moves(rules, ((3, 4), None))[((4, 4), RIGHT)], 10 + 15)

    def test_a_pad_beside_both_adds_both(self):
        rules = rules_for(([(1, 1), (9, 1)], "AB"), held={(9, 1)}, walls=[(4, 5)], trail={(5, 4): 1})
        self.assertEqual(moves(rules, ((3, 4), None))[((4, 4), RIGHT)], 10 + 40 + 15)

    def test_a_diagonal_is_not_beside(self):
        rules = rules_for(([(1, 1), (9, 1)], "AB"), held={(9, 1)}, walls=[(5, 5)], trail={(3, 5): 1})
        self.assertEqual(moves(rules, ((3, 4), None))[((4, 4), RIGHT)], 10)


class TheHeuristicTest(unittest.TestCase):
    def test_it_is_a_pad_for_each_pitch_to_the_nearest_held_pad(self):
        rules = rules_for(([(1, 1), (9, 1)], "AB"), held={(9, 1), (5, 5)})
        self.assertEqual(rules.heuristic(((5, 3), None)), 20)
        self.assertEqual(rules.heuristic(((9, 1), RIGHT)), 0)


if __name__ == "__main__":
    unittest.main()
