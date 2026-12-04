"""
P1504: `data.preview` of edit-layout, the facts and words the viewer draws a move with on the finished board. The unit tests give `MovePreview`
small scenes; the story tests run `layout.py edit` on the golden fixtures, a dry run and a write.
"""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.layout import layout_codes as words  # noqa: E402
from spark.layout.edit_layout import EditLayout  # noqa: E402
from spark.layout.move_preview import MovePreview, box_of, lifted, pitch_of  # noqa: E402
from test_edit_layout import MOVE, copied, run_cli  # noqa: E402

PART_SVG = ('<svg><g transform="translate(1 2)" class="part" data-part="A"><title>A</title><g data-pin="K" data-step="3"><circle r="1"/></g>'
            '<g/></g><g class="pad-labels" data-part="A"><text>x</text></g><g class="part" data-part="B"><rect/></g></svg>')


def scene(holes, parts=(), joins=(), svg="<svg/>"):
    return {"holes": [{"name": name, "at": at} for name, at in holes.items()], "parts": list(parts), "joins": list(joins), "svg": svg}


def part(name, *holes, turn=0):
    return {"id": name, "turn": turn, "pins": [{"pin": "P", "hole": hole} for hole in holes]}


EDIT = {"surface": "breadboard", "part": "A", "pin": "K", "hole": "h2", "turn": 0, "clear": False, "join": None, "holes": None}


class TheGhostTest(unittest.TestCase):
    def test_it_lifts_the_part_group_whole_with_no_part_pin_step_or_title(self):
        ghost = lifted(PART_SVG, "A")
        self.assertEqual(ghost, '<g transform="translate(1 2)" class="part"><g><circle r="1"/></g><g/></g>')

    def test_it_skips_the_pad_labels_group_of_the_same_part_and_takes_the_part_s_own(self):
        self.assertEqual(lifted(PART_SVG, "B"), '<g class="part"><rect/></g>')
        self.assertNotIn("pad-labels", lifted(PART_SVG, "A"))

    def test_the_pad_labels_group_that_comes_first_is_not_the_part(self):
        pad_first = '<svg><g class="pad-labels" data-part="A"><text>x</text></g><g class="part" data-part="A"><rect/></g></svg>'
        self.assertEqual(lifted(pad_first, "A"), '<g class="part"><rect/></g>')

    def test_a_part_the_picture_lacks_has_no_ghost(self):
        self.assertIsNone(lifted(PART_SVG, "C"))


class TheBoxTest(unittest.TestCase):
    HOLES = {"h1": [10, 10], "h2": [20, 10], "h3": [10, 30]}

    def test_the_box_is_round_the_holes_half_a_pitch_wider_on_every_side(self):
        one = scene(self.HOLES)
        self.assertEqual(pitch_of(one), 10)
        self.assertEqual(box_of(one, ["h1", "h2"]), [5, 5, 20, 10])

    def test_the_pitch_is_the_gap_most_holes_have_and_not_the_smallest_one(self):
        rails = scene({"a": [0, 0], "b": [9.6, 1.6], "c": [19.2, 0], "d": [28.8, 1.6], "e": [38.4, 0]})
        self.assertEqual(pitch_of(rails), 9.6)

    def test_a_one_row_part_on_the_golden_scene_has_a_box_as_tall_as_a_hole_row(self):
        project = copied("button-light-xiao")
        _, envelope = run_cli(["edit", "--project", str(project), "--dry-run", "--svg", "--part", "LedRed5mm", "--pin", "A", "--hole", "20b.f"])
        sizes = {one["id"]: one["after_box"] for one in envelope["data"]["preview"]["parts"]}
        self.assertTrue(sizes and all(box[3] >= 9.6 for box in sizes.values()), sizes)

    def test_a_hole_the_scene_lacks_gives_no_box(self):
        self.assertIsNone(box_of(scene(self.HOLES), ["h1", "nope"]))
        self.assertIsNone(box_of(scene(self.HOLES), None))


class ThePreviewTest(unittest.TestCase):
    BEFORE = scene({"h1": [10, 10], "h2": [20, 10], "g1": [50, 50]}, [part("A", "h1"), part("B", "g1")], svg=PART_SVG)
    AFTER = scene({"h2": [20, 10], "h3": [30, 10], "g2": [60, 50]}, [part("A", "h3", turn=90), part("B", "g2")], svg="<svg/>")
    CHANGED = {"parts": [{"id": "A", "before": ["h1"], "after": ["h3"]}, {"id": "B", "before": ["g1"], "after": ["g2"]}], "joins": []}

    def preview(self, edit=EDIT, written=False):
        return MovePreview(edit, written).of(self.BEFORE, self.AFTER, self.CHANGED, ({}, {}))

    def test_a_part_gets_the_box_round_its_old_holes_in_before_and_its_new_holes_in_after_never_swapped(self):
        one = self.preview()["parts"][0]
        self.assertEqual((one["id"], one["before_box"], one["after_box"]), ("A", [10 - 5, 10 - 5, 10, 10], [30 - 5, 10 - 5, 10, 10]))

    def test_the_part_that_turned_says_so_and_the_other_does_not(self):
        parts = self.preview()["parts"]
        self.assertEqual([one["turned"] for one in parts], [True, False])

    def test_the_ghost_is_the_old_picture_s_group_and_the_one_the_picture_lacks_has_none(self):
        parts = self.preview()["parts"]
        self.assertTrue(parts[0]["ghost"].startswith('<g transform="translate(1 2)"'))
        self.assertEqual(parts[1]["ghost"], '<g class="part"><rect/></g>')

    def test_the_move_s_own_part_is_moved_and_the_part_spark_re_planned_is_moved_to_fit(self):
        self.assertEqual([one["tag"] for one in self.preview()["parts"]], [words.PREVIEW_MOVED, words.PREVIEW_REPLANNED])

    def test_a_dry_run_says_nothing_is_kept_and_a_write_says_it_is_kept(self):
        self.assertEqual(self.preview()["words"], words.PREVIEW_STRIP)
        self.assertEqual(self.preview(written=True)["words"], words.PREVIEW_KEPT)

    def test_the_strip_is_its_word_and_the_edit_s_own_tell_and_a_written_put_back_has_its_own_word(self):
        one = MovePreview(EDIT, False).of(self.BEFORE, self.AFTER, self.CHANGED, ({}, {}), "Keep A.")
        self.assertEqual(one["words"], words.PREVIEW_STRIP + " Keep A.")
        clear = dict(EDIT, clear=True, part=None)
        self.assertEqual(MovePreview(clear, True).of(self.BEFORE, self.AFTER, self.CHANGED, ({}, {}), "I put it back.")["words"],
                         words.PREVIEW_CLEARED + " I put it back.")
        self.assertEqual(MovePreview(clear, False).of(self.BEFORE, self.AFTER, self.CHANGED, ({}, {}), "Put it back.")["words"],
                         words.PREVIEW_STRIP + " Put it back.")
        self.assertNotIn("layout-edits", words.PREVIEW_KEPT + words.PREVIEW_CLEARED)

    def test_no_picture_on_a_side_gives_no_preview(self):
        self.assertIsNone(MovePreview(EDIT, False).of(dict(self.BEFORE, svg=None), self.AFTER, self.CHANGED, ({}, {})))
        self.assertIsNone(MovePreview(EDIT, False).of(self.BEFORE, dict(self.AFTER, svg=None), self.CHANGED, ({}, {})))

    def test_a_clear_tags_what_it_puts_back(self):
        clear = dict(EDIT, clear=True, part=None)
        self.assertEqual({one["tag"] for one in self.preview(clear)["parts"]}, {words.PREVIEW_PUT_BACK})


class TheJoinTest(unittest.TestCase):
    BEFORE = scene({}, joins=[{"step": 4, "ends": ["x", "y"], "holes": ["a", "b"]}, {"step": 6, "ends": ["p", "q"], "holes": ["c", "d"]}], svg="<svg/>")
    AFTER = scene({}, joins=[{"step": 5, "ends": ["y", "x"], "holes": ["a", "z"]}, {"step": 6, "ends": ["p", "q"], "holes": ["c", "d"]}], svg="<svg/>")
    CHANGED = {"parts": [], "joins": [{"step": 5, "ends": ["y", "x"], "before": ["a", "b"], "after": ["a", "z"], "moved": "holes"},
                                      {"step": 6, "ends": ["p", "q"], "before": ["c", "d"], "after": ["c", "d"], "moved": "way"}]}
    WAYS = ({4: ((0, 0), (1, 1)), 6: ((2, 2), (3, 3))}, {5: ((0, 0), (9, 9)), 6: ((2, 2), (4, 4))})

    def preview(self, edit):
        return MovePreview({**EDIT, "part": None, **edit}, False).of(self.BEFORE, self.AFTER, self.CHANGED, self.WAYS)

    def test_each_side_s_way_is_read_by_the_join_s_own_step_in_that_side(self):
        one, two = self.preview({"join": ["x"], "holes": ["a", "z"]})["joins"]
        self.assertEqual((one["step"], one["way_before"], one["way_after"]), (5, [[0, 0], [1, 1]], [[0, 0], [9, 9]]))
        self.assertEqual((two["way_before"], two["way_after"]), ([[2, 2], [3, 3]], [[2, 2], [4, 4]]))

    def test_the_join_asked_for_is_moved_a_join_by_its_holes_is_rewired_and_one_by_its_way_is_re_routed(self):
        own = self.preview({"join": ["x", "y"], "holes": ["a", "z"]})["joins"]
        self.assertEqual([one["tag"] for one in own], [words.PREVIEW_MOVED, words.PREVIEW_REROUTED])
        other = self.preview({"part": "A"})["joins"]
        self.assertEqual([one["tag"] for one in other], [words.PREVIEW_REWIRED, words.PREVIEW_REROUTED])


class TheStoryTest(unittest.TestCase):
    """The golden fixture, a TactileButton move that re-plans the LED and R1 (3 parts, 4 joins)."""

    @classmethod
    def setUpClass(cls):
        cls.project = copied()
        cls.code, cls.envelope = run_cli(["edit", "--project", str(cls.project), "--dry-run", "--svg"] + MOVE)
        cls.preview = cls.envelope["data"]["preview"]

    def test_the_preview_holds_the_three_parts_and_four_joins_the_move_re_plans_with_the_person_s_part_tagged_moved(self):
        self.assertEqual([(one["id"], one["tag"]) for one in self.preview["parts"]],
                         [("TactileButton", "moved"), ("LedRed5mm", "moved to fit"), ("R1", "moved to fit")])
        self.assertEqual([(one["step"], one["tag"]) for one in self.preview["joins"]], [(5, "rewired"), (6, "rewired"), (8, "rewired"), (9, "rewired")])
        self.assertEqual(self.preview["words"], "Preview: nothing is kept yet. " + self.envelope["data"]["tell"])
        self.assertEqual(self.preview["written"], False)

    def test_the_old_box_is_the_old_holes_and_the_new_box_the_new_ones_and_each_part_has_a_ghost_with_no_data_attribute(self):
        button = self.preview["parts"][0]
        self.assertEqual((button["before_box"], button["after_box"]), ([299.6, 84.6, 28.8, 38.4], [472.4, 84.6, 28.8, 38.4]))
        for one in self.preview["parts"]:
            self.assertTrue(one["ghost"].startswith("<g "))
            self.assertNotRegex(one["ghost"], r"data-(part|pin|step)=|<title")

    def test_a_join_has_its_old_way_and_its_new_way(self):
        one = self.preview["joins"][1]
        self.assertEqual((one["way_before"][-1], one["way_after"][-1]), ([323.6, 51], [496.4, 51]))

    def test_no_svg_a_refusal_and_a_written_edit_with_no_svg_give_null_and_a_write_with_svg_says_it_is_kept(self):
        _, plain = run_cli(["edit", "--project", str(self.project), "--dry-run"] + MOVE)
        self.assertIsNone(plain["data"]["preview"])
        _, refused = run_cli(["edit", "--project", str(self.project), "--dry-run", "--svg", "--part", "TactileButton", "--pin", "1.l", "--hole", "nope"])
        self.assertIsNone(refused["data"]["preview"])
        project = copied()
        _, written = run_cli(["edit", "--project", str(project), "--svg"] + MOVE)
        self.assertEqual(written["data"]["preview"]["words"], "Kept. This move is now the layout. " + written["data"]["tell"])
        self.assertTrue(written["data"]["tell"].startswith("I kept"))
        self.assertEqual(written["data"]["preview"]["written"], True)
        self.assertEqual(written["data"]["preview"]["parts"][0]["tag"], words.PREVIEW_MOVED)
        _, unsvg = run_cli(["edit", "--project", str(copied())] + MOVE)
        self.assertIsNone(unsvg["data"]["preview"])

    def test_the_operation_lists_preview_as_a_data_key(self):
        self.assertIn("preview", EditLayout.data_keys)

    def test_the_answer_is_json_the_cli_prints(self):
        json.dumps(self.preview)


if __name__ == "__main__":
    unittest.main()
