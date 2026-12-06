"""
P1540: `PartLinks` finds the pins that a part joins inside itself when the trails use the link: a trail on each of the link's pads. A
jumper is no trail, a link with a pad no trail reaches is not used, and one trail that has both pads uses nothing.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_part_links
"""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.perfboard.part_links import PartLinks  # noqa: E402


def button():
    """A button whose pins 1.l and 1.r are joined inside it, on pads c12 and c15, and whose 2.l and 2.r are joined on a12 and a15."""
    pins = {"1.l": "c12", "1.r": "c15", "2.l": "a12", "2.r": "a15"}
    return SimpleNamespace(id="B", holes=pins, name_of=lambda pin: {"1.l": "B", "2.l": "A"}.get(pin, pin), names=(("1.l", "B"), ("2.l", "A")))


def trail(step, *holes, kind="bare-wire"):
    return SimpleNamespace(kind=kind, holes=holes, step=step)


CONTACTS = [(button(), ["1.l", "1.r"]), (button(), ["2.l", "2.r"])]


class ThePartLinksTest(unittest.TestCase):
    def found(self, *joins):
        return PartLinks(CONTACTS, joins).found()

    def test_a_trail_on_each_pad_uses_the_link_and_it_shows_with_the_later_trail(self):
        early, late = trail(6, "c12", "o10"), trail(7, "d18", "c15")
        link, = self.found(early, late)
        self.assertEqual((link.part, link.holes, link.ends, link.step, link.via, link.source),
                         ("B", ("c15", "c12"), ("B B", "B B"), 7, early, "joined_pins"))

    def test_the_order_of_the_joins_does_not_say_which_trail_is_later(self):
        early, late = trail(6, "c12", "o10"), trail(7, "d18", "c15")
        self.assertEqual(self.found(late, early)[0].step, 7)

    def test_a_pad_no_trail_reaches_leaves_the_link_unused(self):
        self.assertEqual(self.found(trail(6, "c12", "o10")), [])

    def test_a_jumper_is_no_trail(self):
        self.assertEqual(self.found(trail(6, "c12", "o10"), trail(7, "d18", "c15", kind="jumper")), [])

    def test_one_trail_with_both_pads_uses_nothing(self):
        self.assertEqual(self.found(trail(6, "c12", "c15")), [])

    def test_each_group_is_its_own_link(self):
        links = self.found(trail(6, "c12", "o10"), trail(7, "d18", "c15"), trail(8, "a12", "d10"), trail(9, "a15", "a28"))
        self.assertEqual([(link.holes, link.step) for link in links], [(("c15", "c12"), 7), (("a15", "a12"), 9)])

    def test_a_pin_the_part_has_no_pad_for_is_left_out(self):
        part = SimpleNamespace(id="B", holes={"1.l": "c12"}, name_of=lambda pin: {"1.l": "B", "2.l": "A"}.get(pin, pin), names=(("1.l", "B"), ("2.l", "A")))
        self.assertEqual(PartLinks([(part, ["1.l", "1.r"])], [trail(6, "c12", "o10")]).found(), [])


if __name__ == "__main__":
    unittest.main()
