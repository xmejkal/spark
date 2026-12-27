"""
P1504: `data.preview` of edit-layout, the facts and words the viewer draws a move with on the finished board. The unit tests give `MovePreview`
small scenes; the story tests run `layout.py edit` on the golden fixtures, a dry run and a write.
"""

import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.breadboard.breadboard_kind import BreadboardSurfaceKind  # noqa: E402
from spark.breadboard.spacing import BodyBox  # noqa: E402
from spark.layout.surface_kind import SurfaceRef  # noqa: E402
from spark.layout import layout_codes as words  # noqa: E402
from platform_base.core.outcomes import PREVIEW_REST_STAYS  # noqa: E402  (P1769: moved from layout_codes)
from spark.layout.label_placer import Box, Label, polyline_boxes  # noqa: E402
from spark.layout.edit_layout import EditLayout, also_moved  # noqa: E402
from spark.layout.surface_kind import SurfaceKind  # noqa: E402
from spark.perfboard.perfboard_kind import PerfboardSurfaceKind  # noqa: E402
from spark.layout.move_preview import HistoryStepPreview, MovePreview, PreviewTags, SurfaceFacts, arrow_of, box_of, followers, lifted, pitch_of  # noqa: E402
from test_edit_layout import MOVE, copied, run_cli  # noqa: E402
from test_perfboard_kind import project_with_a_perfboard  # noqa: E402

BREADBOARD_REF = SurfaceRef("breadboard", "breadboard", None)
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

    def test_the_preview_names_the_surface_s_own_pitch_once_and_its_joins_name_their_kind(self):
        """P1642: the breadboard's pitch is its 9.6, from the surface and not from the holes' gaps; a join says `jumper` and holds no pitch of its own."""
        project = copied("button-light-xiao")
        _, envelope = run_cli(["edit", "--project", str(project), "--dry-run", "--svg", "--part", "LedRed5mm", "--pin", "A", "--hole", "20b.f"])
        preview = envelope["data"]["preview"]
        self.assertEqual(preview["pitch"], 9.6)
        self.assertEqual({(join["kind"], "pitch" in join) for join in preview["joins"]}, {("jumper", False)})

    def test_a_breadboard_jumper_carries_the_hex_of_its_wire_and_a_part_its_arrow(self):
        """P1697: the color is the picture's own, so the App draws the wire again in it and reads nothing back."""
        project = copied("button-light-xiao")
        _, envelope = run_cli(["edit", "--project", str(project), "--dry-run", "--svg", "--part", "LedRed5mm", "--pin", "A", "--hole", "30b.f"])
        preview = envelope["data"]["preview"]
        self.assertTrue(preview["joins"] and all(re.fullmatch(r"#[0-9a-fA-F]{6}", join["color"]) and join["color"].lower() in envelope["data"]["scene"]["svg"].lower()
                                                 for join in preview["joins"]), preview["joins"])
        self.assertTrue(all(len(one["moved"]) == 2 for one in preview["joins"]) and any(one["arrow"] for one in preview["parts"]))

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

    def test_a_part_gets_the_arrow_along_the_centre_line_from_the_edge_of_its_old_box_to_the_edge_of_its_new_one(self):
        """P1697: the viewer draws the arrow's two ends and joins nothing; P1705: a part moved to fit has no arrow; C7: it starts and ends at the boxes' edges."""
        self.assertEqual([one["arrow"] for one in self.preview()["parts"]], [[[15, 10], [25, 10]], None])  # boxes [5,5,10,10] and [25,5,10,10]; B moves to fit, so it has none

    def test_the_arrow_points_the_way_the_part_moved_up_down_left_and_right_and_starts_and_ends_at_the_boxes_edges(self):
        """C7: boxes 10 wide, 40 apart centre to centre: the arrow is the 30 between their edges, in the direction of the move."""
        box = [45, 45, 10, 10]
        for name, to, direction in (("up", [45, 5, 10, 10], (0, -1)), ("down", [45, 85, 10, 10], (0, 1)), ("left", [5, 45, 10, 10], (-1, 0)), ("right", [85, 45, 10, 10], (1, 0))):
            with self.subTest(name):
                start, tip = arrow_of(box, to)
                self.assertEqual(([tip[0] - start[0], tip[1] - start[1]], start), ([30 * direction[0], 30 * direction[1]], [50 + 5 * direction[0], 50 + 5 * direction[1]]))

    def test_the_arrow_crosses_no_box_on_a_slant_and_has_none_when_the_boxes_overlap(self):
        start, tip = arrow_of([0, 0, 10, 10], [60, 30, 10, 10])  # centres (5,5) and (65,35): the line leaves the first box through its right edge and enters the second through its left
        self.assertEqual((start, tip), ([10, 7.5], [60, 32.5]))
        self.assertIsNone(arrow_of([0, 0, 10, 10], [8, 3, 10, 10]))  # overlap
        self.assertIsNone(arrow_of([0, 0, 10, 10], [10, 0, 10, 10]))  # touching: nothing to point across

    def test_an_arrow_of_exactly_eight_units_between_the_edges_is_drawn_and_a_hair_less_is_not(self):
        """MIN_ARROW is the least length of the arrow between the two edges: at it there is one, under it none."""
        def arrow(gap):
            return arrow_of([0, 0, 10, 10], [10 + gap, 0, 10, 10])
        self.assertEqual((arrow(8), arrow(7.9)), ([[10, 5], [18, 5]], None))

    def test_a_move_shorter_than_eight_units_or_a_part_with_a_box_missing_has_no_arrow(self):
        near = {"parts": [{"id": "A", "before": ["h1"], "after": ["h1b"]}, {"id": "B", "before": ["g1"], "after": None}], "joins": []}
        before = scene({"h1": [10, 10], "g1": [50, 50]}, svg="<svg/>")
        after = scene({"h1b": [10, 10], "g2": [60, 50]}, svg="<svg/>")
        parts = MovePreview(EDIT, False).of(before, after, near, ({}, {}))["parts"]
        self.assertEqual([one["arrow"] for one in parts], [None, None])  # A moved 0 units, B has no new box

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
        turning = dict(EDIT, turn=90)  # A turns from 0 to 90 in these scenes
        self.assertEqual(self.preview(turning)["words"], words.PREVIEW_STRIP + " A, pin K, moves to h2, turned 90\u00b0. B moves to fit.")
        self.assertEqual(self.preview(turning, True)["words"], words.PREVIEW_KEPT + " A, pin K, moved to h2, turned 90\u00b0. B moved to fit.")

    def test_the_strip_is_its_word_and_the_sentence_for_the_person_and_a_written_put_back_has_its_own_word(self):
        clear = dict(EDIT, clear=True, part=None)
        self.assertEqual(MovePreview(clear, True).of(self.BEFORE, self.AFTER, self.CHANGED, ({}, {}))["words"],
                         words.PREVIEW_CLEARED + " Every move went back to where spark placed it.")
        self.assertEqual(MovePreview(clear, False).of(self.BEFORE, self.AFTER, self.CHANGED, ({}, {}))["words"],
                         words.PREVIEW_STRIP + " Every move goes back to where spark placed it.")
        self.assertNotIn("layout-edits", words.PREVIEW_KEPT + words.PREVIEW_CLEARED)

    def test_no_picture_on_a_side_gives_no_preview(self):
        self.assertIsNone(MovePreview(EDIT, False).of(dict(self.BEFORE, svg=None), self.AFTER, self.CHANGED, ({}, {})))
        self.assertIsNone(MovePreview(EDIT, False).of(self.BEFORE, dict(self.AFTER, svg=None), self.CHANGED, ({}, {})))

    def test_a_clear_tags_what_it_puts_back(self):
        clear = dict(EDIT, clear=True, part=None)
        self.assertEqual({one["tag"] for one in self.preview(clear)["parts"]}, {words.PREVIEW_PUT_BACK})


class TheStripSentenceTest(unittest.TestCase):
    """P1593: the strip's sentence is written for the person, from the edit and the tagged parts and joins, with no id of Claude's tell."""
    DRY = "Preview: nothing is kept yet. "
    KEPT = "Kept. This move is now the layout. "

    def scenes(self, was=0, now=0):
        holes = {"h1": [10, 10], "h3": [30, 10], "g1": [50, 50]}
        return (scene(holes, [part("A", "h1", turn=was), part("B", "g1"), part("C", "g1")], svg="<svg/>"),
                scene(holes, [part("A", "h3", turn=now), part("B", "g1"), part("C", "g1")], svg="<svg/>"))

    def joins(self, *moved):
        return [{"step": n, "ends": ["x%d" % n, "y"], "before": ["a"], "after": ["b"], "moved": how} for n, how in enumerate(moved, 1)]

    def words_of(self, edit=None, parts=("A",), joins=(), written=False, turns=(0, 0), noun="jumper"):
        changed = {"parts": [{"id": one, "before": ["h1"], "after": ["h3"]} for one in parts], "joins": self.joins(*joins)}
        before, after = self.scenes(*turns)
        return MovePreview(dict(EDIT, **(edit or {})), written, noun).of(before, after, changed, ({}, {}))["words"]

    def test_a_move_says_which_pin_goes_where_and_that_it_turns_with_the_unit(self):
        self.assertEqual(self.words_of({"hole": "16t.e", "turn": 90}, turns=(0, 90)), self.DRY + "A, pin K, moves to 16t.e, turned 90\u00b0. Everything else stays.")

    def test_a_move_with_no_pin_says_the_part_alone(self):
        self.assertEqual(self.words_of({"hole": "16t.e", "pin": None}), self.DRY + "A moves to 16t.e. Everything else stays.")

    def test_a_turn_the_part_keeps_is_not_a_turn_and_a_turn_to_0_is(self):
        self.assertEqual(self.words_of({"hole": "16t.e", "turn": 90}, turns=(90, 90)), self.DRY + "A, pin K, moves to 16t.e. Everything else stays.")
        self.assertEqual(self.words_of({"hole": "16t.e", "turn": 90}, turns=(0, 90)), self.DRY + "A, pin K, moves to 16t.e, turned 90\u00b0. Everything else stays.")
        self.assertEqual(self.words_of({"hole": "16t.e", "turn": 0}, turns=(90, 0)), self.DRY + "A, pin K, moves to 16t.e, turned 0\u00b0. Everything else stays.")

    def test_a_part_that_does_not_move_stays_where_it_is(self):
        self.assertEqual(self.words_of(parts=()), self.DRY + "A stays where it is.")
        self.assertEqual(self.words_of(parts=(), written=True), words.PREVIEW_NOTHING_MOVED + " A stayed where it was.")  # P1597: not "now the layout"
        self.assertEqual(self.words_of({"part": None, "pin": None, "hole": None, "join": ["x1"], "holes": ["a", "b"]}, parts=()),
                         self.DRY + "The jumper at x1 stays where it is.")

    def test_a_kept_edit_that_moved_nothing_says_nothing_moved_and_a_dry_run_and_a_put_back_keep_their_words(self):
        self.assertEqual(words.PREVIEW_NOTHING_MOVED, "Nothing moved.")
        self.assertNotIn("now the layout", self.words_of(parts=(), written=True))
        self.assertEqual(self.words_of(parts=(), written=True), "Nothing moved. A stayed where it was.")
        self.assertEqual(self.words_of(parts=()), self.DRY + "A stays where it is.")
        self.assertTrue(self.words_of(written=True).startswith(self.KEPT))  # a part that moved is still a kept move
        # a kept put-back that moved nothing keeps its own word: "Nothing moved" is for a kept edit (the record holds it)
        self.assertEqual(self.words_of({"clear": True}, parts=(), written=True), words.PREVIEW_CLEARED + " A went back to where spark placed it.")

    def in_place(self, hole, written=False, noun="jumper", pin="K"):
        """A turn of A by pin K: the pin has `hole` before and `h3` after, and the edit asks for `h3`."""
        leg = lambda at: {"id": "A", "turn": 0, "pins": [{"pin": "K", "hole": at}]}  # noqa: E731
        holes = {"h1": [10, 10], "h3": [30, 10]}
        before, after = scene(holes, [leg(hole)], svg="<svg/>"), scene(holes, [dict(leg("h3"), turn=180)], svg="<svg/>")
        changed = {"parts": [{"id": "A", "before": [hole], "after": ["h3"]}], "joins": []}
        return MovePreview(dict(EDIT, hole="h3", turn=180, pin=pin), written, noun).of(before, after, changed, ({}, {}))["words"]

    def test_a_turn_in_place_says_the_pin_stays_in_its_hole_in_both_tenses_and_on_both_boards(self):
        self.assertEqual(self.in_place("h3"), self.DRY + "A turns 180\u00b0, pin K stays in h3.")
        self.assertEqual(self.in_place("h3", True), self.KEPT + "A turned 180\u00b0, pin K stayed in h3.")
        self.assertEqual(self.in_place("h3", noun="trail"), self.DRY + "A turns 180\u00b0, pin K stays in h3.")  # a perfboard's wording is the same
        self.assertEqual(self.in_place("h3", pin="C"), self.DRY + "A turns 180\u00b0, pin C stays in h3.")  # the pin by its old name, which the scene does not hold
        self.assertEqual(self.in_place("h1"), self.DRY + "A, pin K, moves to h3, turned 180\u00b0.")  # the pin's hole changed: a move

    def test_the_parts_moved_to_fit_are_named_one_or_many(self):
        self.assertEqual(self.words_of(parts=("A", "B")), self.DRY + "A, pin K, moves to h2. B moves to fit. Everything else stays.")
        self.assertEqual(self.words_of(parts=("A", "B", "C")), self.DRY + "A, pin K, moves to h2. B and C move to fit.")

    def test_the_joins_rewired_are_counted_one_or_many_and_a_way_alone_is_re_routed(self):
        self.assertEqual(self.words_of(joins=("holes",)), self.DRY + "A, pin K, moves to h2. 1 jumper is rewired. Everything else stays.")
        self.assertEqual(self.words_of(joins=("holes", "holes", "way")),
                         self.DRY + "A, pin K, moves to h2. 2 jumpers are rewired, and 1 jumper is re-routed. Everything else stays.")

    def test_a_perfboard_s_join_is_a_trail_by_its_kind_and_not_by_a_name(self):
        self.assertEqual(self.words_of(joins=("holes", "holes"), noun="trail"), self.DRY + "A, pin K, moves to h2. 2 trails are rewired. Everything else stays.")
        self.assertEqual(SurfaceKind.join_noun, "jumper")
        self.assertEqual(PerfboardSurfaceKind.join_noun, "trail")

    def test_the_parts_and_the_joins_that_follow_are_one_clause_after_the_move(self):
        self.assertEqual(self.words_of({"hole": "16t.e", "turn": 90}, parts=("A", "B", "C"), joins=("holes",) * 4, turns=(0, 90)),
                         self.DRY + "A, pin K, moves to 16t.e, turned 90\u00b0. B and C move to fit, and 4 jumpers are rewired.")

    def test_a_join_move_names_both_ends_from_the_record_and_its_holes(self):
        edit = {"part": None, "pin": None, "hole": None, "join": ["x1", "y"], "holes": ["a", "b"]}
        self.assertEqual(self.words_of(edit, parts=(), joins=("holes",)), self.DRY + "The jumper x1 to y moves to holes a and b. Everything else stays.")

    def test_a_join_moved_to_one_hole_says_hole_and_a_trail_through_one_pad_says_through_pad(self):
        edit = {"part": None, "pin": None, "hole": None, "join": ["x1", "y"], "holes": ["e9"]}
        self.assertEqual(self.words_of(edit, parts=(), joins=("holes",)), self.DRY + "The jumper x1 to y moves to hole e9. Everything else stays.")
        self.assertEqual(self.words_of({**edit, "through": "e9"}, parts=(), joins=("holes",), noun="trail"), self.DRY + "The trail x1 to y moves through pad e9. Everything else stays.")

    def test_a_join_given_with_one_end_is_named_by_both_ends_the_record_gives(self):
        edit = {"part": None, "pin": None, "hole": None, "join": ["x1"], "holes": ["a", "b"]}
        self.assertEqual(self.words_of(edit, parts=(), joins=("holes",)), self.DRY + "The jumper x1 to y moves to holes a and b. Everything else stays.")

    def test_a_clear_says_what_goes_back_and_a_clear_of_everything_says_so(self):
        self.assertEqual(self.words_of({"clear": True}, parts=("A",)), self.DRY + "A goes back to where spark placed it. Everything else stays.")
        self.assertEqual(self.words_of({"clear": True, "part": None, "join": ["x1", "y"]}, parts=(), joins=("holes",)),
                         self.DRY + "The jumper x1 to y goes back to where spark placed it. Everything else stays.")
        self.assertEqual(self.words_of({"clear": True, "part": None}, parts=("A", "B"), joins=("holes",)),
                         self.DRY + "Every move goes back to where spark placed it. Everything else stays.")

    def test_a_clear_of_one_part_counts_the_joins_that_follow_and_says_the_parts_also_move_to_fit(self):
        """The two clears differ on purpose: everything put back leaves no join to follow, one part put back leaves the rest to."""
        self.assertEqual(self.words_of({"clear": True}, parts=("A", "B", "C"), joins=("holes", "holes")),
                         self.DRY + "A goes back to where spark placed it. B and C also move to fit, and 2 jumpers are rewired.")
        self.assertEqual(self.words_of({"clear": True}, parts=("A", "B"), joins=("holes",), written=True),
                         "Put back. This is now the layout. A went back to where spark placed it. B also moved to fit, and 1 jumper was rewired.")
        self.assertNotIn("jumper", self.words_of({"clear": True, "part": None}, parts=("A", "B"), joins=("holes", "holes")))

    def test_a_kept_move_is_in_the_past_and_has_no_i_and_no_order(self):
        said = self.words_of({"hole": "16t.e", "turn": 90}, parts=("A", "B", "C"), joins=("holes",) * 4, written=True, turns=(0, 90))
        self.assertEqual(said, self.KEPT + "A, pin K, moved to 16t.e, turned 90\u00b0. B and C moved to fit, and 4 jumpers were rewired.")
        self.assertNotRegex(said, r"\bI\b|\bKeep\b")
        self.assertEqual(self.words_of(parts=("A", "B"), joins=("holes",), written=True),
                         self.KEPT + "A, pin K, moved to h2. B moved to fit, and 1 jumper was rewired.")


class TheFollowersTest(unittest.TestCase):
    """P1647: the tell and the strip count one list, `followers`: the holes-moved joins less the edited join (even given by one end) and those on the edited part."""

    @staticmethod
    def rows(*ends, moved="holes"):
        return {"parts": [], "joins": [{"step": n, "ends": list(one), "before": ["a"], "after": ["b"], "moved": moved} for n, one in enumerate(ends, 1)]}

    def test_a_join_with_an_end_on_the_moved_part_is_left_out_and_so_is_one_that_only_moved_its_way(self):
        changed = self.rows(("A K", "board D8"), ("board D9", "R1 end 1"), ("R1 end 2", "A A"))
        self.assertEqual([one["step"] for one in followers(EDIT, changed)], [2])
        self.assertEqual(followers(EDIT, self.rows(("board D9", "R1 end 1"), moved="way")), [])

    def test_the_edited_join_is_found_by_one_end_as_well_as_by_both(self):
        edit = dict(EDIT, part=None, join=["x1"])
        changed = self.rows(("x1", "y"), ("p", "q"))
        self.assertEqual([one["step"] for one in followers(edit, changed)], [2])
        self.assertEqual([one["step"] for one in followers(dict(edit, join=["x1", "y"]), changed)], [2])

    def test_a_clear_of_everything_has_none_and_a_clear_of_one_part_has_the_rest(self):
        changed = self.rows(("A K", "board D8"), ("board D9", "R1 end 1"))
        self.assertEqual(followers(dict(EDIT, clear=True, part=None), changed), [])
        self.assertEqual([one["step"] for one in followers(dict(EDIT, clear=True), changed)], [2])

    def test_the_strip_counts_what_the_tell_counts(self):
        """Two joins on A, two off it: the strip says 2, as `also_moved` does."""
        changed = dict(self.rows(("A K", "board D8"), ("board D9", "R1 end 1"), ("A A", "R1 end 2"), ("board D4", "R2 end 1")),
                       parts=[{"id": "A", "before": ["h1"], "after": ["h3"]}])
        before = scene({"h1": [10, 10], "h3": [30, 10]}, [part("A", "h1")], svg="<svg/>")
        after = scene({"h1": [10, 10], "h3": [30, 10]}, [part("A", "h3")], svg="<svg/>")
        said = MovePreview(EDIT, False).of(before, after, changed, ({}, {}))["words"]
        self.assertTrue(said.endswith("2 jumpers are rewired."), said)
        self.assertTrue(also_moved(EDIT, changed, "jumper").endswith("2 jumpers"))


class TheUndrawnJoinTest(unittest.TestCase):
    """P1598: a jumper whose way is empty after the edit is drawn nowhere, so it is `not drawn`, never `rewired`."""
    EDIT = dict(EDIT, part="A")
    BEFORE = scene({"h1": [10, 10], "h3": [30, 10]}, [part("A", "h1")], joins=[{"step": 8, "ends": ["x", "y"], "holes": ["a", "b"]}], svg="<svg/>")
    AFTER = scene({"h1": [10, 10], "h3": [30, 10]}, [part("A", "h3")], joins=[{"step": 8, "ends": ["x", "y"], "holes": ["a", "c"]}], svg="<svg/>")
    CHANGED = {"parts": [{"id": "A", "before": ["h1"], "after": ["h3"]}],
               "joins": [{"step": 8, "ends": ["x", "y"], "before": ["a", "b"], "after": ["a", "c"], "moved": "holes"}]}

    def preview(self, ways, noun="jumper"):
        return MovePreview(self.EDIT, False, noun).of(self.BEFORE, self.AFTER, self.CHANGED, ways)

    def test_a_join_with_an_empty_way_after_is_not_drawn_and_the_strip_says_so(self):
        out = self.preview(({8: ((0, 0), (1, 1))}, {8: ()}))
        self.assertEqual((out["joins"][0]["tag"], out["joins"][0]["way_after"]), (words.PREVIEW_NOT_DRAWN, None))
        self.assertTrue(out["words"].endswith("1 jumper is not drawn."), out["words"])
        self.assertNotIn("rewired", out["words"])
        kept = MovePreview(self.EDIT, True).of(self.BEFORE, self.AFTER, self.CHANGED, ({8: ((0, 0),)}, {8: ()}))
        self.assertTrue(kept["words"].endswith("1 jumper was not drawn."), kept["words"])

    def test_a_count_after_another_says_the_noun_once_and_a_kept_one_is_in_the_past(self):
        changed = dict(self.CHANGED, joins=self.CHANGED["joins"] + [dict(self.CHANGED["joins"][0], step=9, ends=["p", "q"])])
        ways = ({8: ((0, 0),), 9: ((0, 0),)}, {8: (), 9: ((1, 1),)})
        out = MovePreview(self.EDIT, False).of(self.BEFORE, self.AFTER, changed, ways)["words"]
        self.assertTrue(out.endswith("moves to h2. 1 jumper is rewired, and 1 is not drawn."), out)
        kept = MovePreview(self.EDIT, True).of(self.BEFORE, self.AFTER, changed, ways)["words"]
        self.assertTrue(kept.endswith("moved to h2. 1 jumper was rewired, and 1 was not drawn."), kept)

    def test_a_join_with_a_way_is_rewired_and_a_surface_with_no_ways_of_its_own_never_says_not_drawn(self):
        self.assertEqual(self.preview(({8: ((0, 0), (1, 1))}, {8: ((0, 0), (2, 2))}))["joins"][0]["tag"], words.PREVIEW_REWIRED)
        out = self.preview(({}, {}), noun="trail")  # a perfboard's `join_ways` is {}: no key means no separate route, not an undrawn one
        self.assertEqual(out["joins"][0]["tag"], words.PREVIEW_REWIRED)
        self.assertTrue(out["words"].endswith("1 trail is rewired."), out["words"])

    def test_the_two_clauses_add_up_to_the_tell_s_count(self):
        changed = dict(self.CHANGED, joins=self.CHANGED["joins"] + [dict(self.CHANGED["joins"][0], step=9, ends=["p", "q"])])
        out = MovePreview(self.EDIT, False).of(self.BEFORE, self.AFTER, changed, ({8: (), 9: ((0, 0),)}, {8: (), 9: ()}))
        self.assertEqual(sorted(one["tag"] for one in out["joins"]), [words.PREVIEW_NOT_DRAWN, words.PREVIEW_NOT_DRAWN])
        self.assertTrue(out["words"].endswith("2 jumpers are not drawn."), out["words"])
        self.assertTrue(also_moved(self.EDIT, changed, "jumper").endswith("2 jumpers"))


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

    def test_a_join_says_which_of_its_ends_moved_and_its_own_color_from_the_surface(self):
        """P1697: an end is moved when it is neither end of the old way (so a flipped way moves none); a join with no old way moved both; a join the surface gives no color has none."""
        facts = SurfaceFacts(None, (), {5: "#d32f2f"})
        one, two = MovePreview({**EDIT, "part": None, "join": ["x"], "holes": ["a", "z"]}, False).of(self.BEFORE, self.AFTER, self.CHANGED, self.WAYS, facts)["joins"]
        self.assertEqual((one["moved"], one["color"], two["moved"], two["color"]), ([False, True], "#d32f2f", [False, True], None))
        flipped = ({4: ((9, 9), (0, 0))}, {5: ((0, 0), (9, 9))})
        new = ({}, {5: ((0, 0), (9, 9))})
        moves = [MovePreview({**EDIT, "part": None, "join": ["x"], "holes": ["a", "z"]}, False).of(self.BEFORE, self.AFTER, self.CHANGED, ways)["joins"][0]["moved"] for ways in (flipped, new)]
        self.assertEqual(moves, [[False, False], [True, True]])

    def test_a_join_that_is_not_drawn_moves_no_end(self):
        out = MovePreview(EDIT, False).of(self.BEFORE, self.AFTER, self.CHANGED, ({}, {5: (), 6: ()}))
        self.assertEqual([one["moved"] for one in out["joins"]], [[False, False], [False, False]])

    def test_a_clear_of_one_part_puts_its_own_joins_back_like_the_part_and_the_others_follow(self):
        changed = {"parts": [], "joins": [{"step": 5, "ends": ["A K", "x"], "before": ["a", "b"], "after": ["a", "z"], "moved": "holes"},
                                          {"step": 6, "ends": ["p", "q"], "before": ["c", "d"], "after": ["e", "d"], "moved": "holes"}]}
        edit = {**EDIT, "clear": True, "pin": None, "hole": None}
        out = MovePreview(edit, False).of(self.BEFORE, self.AFTER, changed, self.WAYS)
        self.assertEqual([one["tag"] for one in out["joins"]], [words.PREVIEW_PUT_BACK, words.PREVIEW_REWIRED])

    def test_the_join_asked_for_is_moved_a_join_by_its_holes_is_rewired_and_one_by_its_way_is_re_routed(self):
        own = self.preview({"join": ["x", "y"], "holes": ["a", "z"]})["joins"]
        self.assertEqual([one["tag"] for one in own], [words.PREVIEW_MOVED, words.PREVIEW_REROUTED])
        other = self.preview({"part": "A"})["joins"]
        self.assertEqual([one["tag"] for one in other], [words.PREVIEW_REWIRED, words.PREVIEW_REROUTED])


class TheChangeListTest(unittest.TestCase):
    """P1705: each change of a preview has its rank, its words and why it moves, and the preview its groups, all Python's: the viewer counts nothing.
    A moves (the edit), B moves to fit, C stays; join 1 rides on A, join 2 has an end on B, join 3 follows A, join 4 stays."""
    HOLES = {name: [10 * at, 10] for at, name in enumerate(("h1", "h3", "g1", "g2", "c1", "a", "a2", "b", "c", "c2", "d", "e", "e2", "f", "m", "n"), 1)}
    BEFORE = scene(HOLES, [part("A", "h1"), part("B", "g1"), part("C", "c1")], joins=[
        {"step": 1, "ends": ["A K", "p"], "holes": ["a", "b"]}, {"step": 2, "ends": ["B P", "q"], "holes": ["c", "d"]},
        {"step": 3, "ends": ["x", "y"], "holes": ["e", "f"]}, {"step": 4, "ends": ["s", "t"], "holes": ["m", "n"]}], svg=PART_SVG)
    AFTER = scene(HOLES, [part("A", "h3"), part("B", "g2"), part("C", "c1")], joins=[
        {"step": 1, "ends": ["A K", "p"], "holes": ["a2", "b"]}, {"step": 2, "ends": ["B P", "q"], "holes": ["c2", "d"]},
        {"step": 3, "ends": ["x", "y"], "holes": ["e2", "f"]}, {"step": 4, "ends": ["s", "t"], "holes": ["m", "n"]}], svg="<svg/>")
    CHANGED = {"parts": [{"id": "A", "before": ["h1"], "after": ["h3"]}, {"id": "B", "before": ["g1"], "after": ["g2"]}],
               "joins": [{"step": n, "ends": ends, "before": was, "after": now, "moved": "holes"} for n, ends, was, now in (
                   (1, ["A K", "p"], ["a", "b"], ["a2", "b"]), (2, ["B P", "q"], ["c", "d"], ["c2", "d"]), (3, ["x", "y"], ["e", "f"], ["e2", "f"]))]}
    WAYS = ({n: ((n, 0), (n, 5)) for n in (1, 2, 3, 4)}, {n: ((n, 1), (n, 6)) for n in (1, 2, 3, 4)})

    def preview(self, edit=EDIT, written=False, changed=None, ways=None, before=None, after=None):
        return MovePreview(edit, written).of(before or self.BEFORE, after or self.AFTER, changed or self.CHANGED, ways or self.WAYS)

    def test_the_edit_s_part_is_rank_1_its_rider_2_a_rewired_join_3_and_a_part_moved_to_fit_4(self):
        out = self.preview()
        self.assertEqual(([one["rank"] for one in out["parts"]], [one["rank"] for one in out["joins"]]), ([1, 4], [2, 3, 3]))

    def test_the_words_of_a_change_hold_its_holes_before_and_after(self):
        out = self.preview()
        self.assertEqual(out["parts"][0]["words"], "A: pin P from h1 to h3.")
        self.assertEqual(out["joins"][1]["words"], "B P to q: was c and d, now c2 and d.")

    def test_a_rider_names_the_edit_s_part_and_a_join_on_a_part_moved_to_fit_names_that_part(self):
        out = self.preview()
        self.assertEqual([one["because"] for one in out["joins"]], ["because A moves", "because B moves to fit", "because A moves"])
        self.assertEqual([one["because"] for one in out["parts"]], [None, "because A moves"])
        kept = self.preview(written=True)
        self.assertEqual(kept["joins"][1]["because"], "because B moved to fit")

    def test_a_rider_rides_keeps_its_moved_tag_and_has_no_tag_at(self):
        rider = self.preview()["joins"][0]
        self.assertEqual((rider["rank"], rider["tag"], "tag_at" in rider, "rides" in rider), (2, words.PREVIEW_MOVED, False, False))

    def test_a_rewired_join_has_no_tag_at_and_does_not_ride_and_a_part_s_tag_is_placed(self):
        out = self.preview()
        self.assertEqual([("tag_at" in one, one["rank"]) for one in out["joins"][1:]], [(False, 3), (False, 3)])
        self.assertTrue(all("tag_at" in one for one in out["parts"]))

    def test_a_join_names_the_parts_at_its_ends_that_the_scene_holds(self):
        self.assertEqual([one["parts"] for one in self.preview()["joins"]], [["A"], ["B"], []])

    def test_a_part_moved_to_fit_has_no_arrow_and_the_edit_s_part_has_one(self):
        far = scene(self.HOLES, [part("A", "m"), part("B", "g2"), part("C", "c1")], joins=self.AFTER["joins"], svg="<svg/>")  # A moves 14 holes: its two boxes are apart
        changed = dict(self.CHANGED, parts=[dict(self.CHANGED["parts"][0], after=["m"]), self.CHANGED["parts"][1]])
        self.assertEqual([one["arrow"] is None for one in self.preview(after=far, changed=changed)["parts"]], [False, True])

    def test_a_part_wider_than_12_pitches_has_no_ghost_and_one_as_wide_keeps_it(self):
        holes = {"w%d" % at: [10 * at, 0] for at in range(21)}
        svg = '<svg><g class="part" data-part="A"><rect/></g><g class="part" data-part="B"><rect/></g></svg>'
        before = scene(holes, [part("A", "w0", "w11"), part("B", "w0", "w12")], svg=svg)  # A's box is 120 wide (12 pitches of 10), B's 130
        after = scene(holes, [part("A", "w20"), part("B", "w20")], svg="<svg/>")
        changed = {"parts": [{"id": "A", "before": ["w0", "w11"], "after": ["w20"]}, {"id": "B", "before": ["w0", "w12"], "after": ["w20"]}], "joins": []}
        out = MovePreview(EDIT, False).of(before, after, changed, ({}, {}), SurfaceFacts(10))
        self.assertEqual([one["ghost"] is None for one in out["parts"]], [False, True])

    def test_the_strip_of_a_preview_ends_with_everything_else_stays_and_a_write_s_and_an_undo_s_do_not(self):
        self.assertTrue(self.preview()["words"].endswith(" " + PREVIEW_REST_STAYS), self.preview()["words"])
        self.assertNotIn(PREVIEW_REST_STAYS, self.preview(written=True)["words"])
        undone = HistoryStepPreview(EDIT, "Undone.", "A is back.").of(self.BEFORE, self.AFTER, self.CHANGED, self.WAYS)
        self.assertEqual(undone["words"], "Undone. A is back.")
        self.assertEqual([one["rank"] for one in undone["joins"]], [2, 3, 3])  # the undo's marks have their ranks too

    def test_the_groups_are_moved_fitted_and_wires_in_rank_order_and_an_empty_one_is_left_out(self):
        self.assertEqual(self.preview()["groups"], [
            {"words": "Moved 2", "members": [{"part": "A"}, {"step": 1}]}, {"words": "Moved to fit 1", "members": [{"part": "B"}]},
            {"words": "Jumpers 2", "members": [{"step": 2}, {"step": 3}]}])
        unfit = dict(self.CHANGED, parts=self.CHANGED["parts"][:1])
        self.assertEqual([one["words"] for one in self.preview(changed=unfit)["groups"]], ["Moved 2", "Jumpers 2"])
        trails = MovePreview(EDIT, False, "trail").of(self.BEFORE, self.AFTER, self.CHANGED, self.WAYS)
        self.assertEqual(trails["groups"][2]["words"], "Trails 2")  # the surface kind's own noun, in the plural

    def test_each_change_has_its_subject_for_the_list_label(self):
        out = self.preview()
        self.assertEqual(([one["subject"] for one in out["parts"]], [one["subject"] for one in out["joins"]]), (["A", "B"], ["A K to p", "B P to q", "x to y"]))

    def test_an_edit_s_part_words_name_the_pin_the_person_moved_and_a_fitted_part_its_first_pin(self):
        def two(name, holes, turn=0):
            return {"id": name, "turn": turn, "pins": [{"pin": "A", "hole": holes[0]}, {"pin": "K", "hole": holes[1]}]}
        before = scene(self.HOLES, [two("A", ("h1", "g1")), two("B", ("c1", "a"))], svg=PART_SVG)
        after = scene(self.HOLES, [two("A", ("h3", "g1")), two("B", ("c2", "b"))], svg="<svg/>")
        changed = {"parts": [{"id": "A", "before": ["h1", "g1"], "after": ["h3", "g1"]}, {"id": "B", "before": ["c1", "a"], "after": ["c2", "b"]}], "joins": []}
        out = MovePreview(dict(EDIT, pin="K"), False).of(before, after, changed, ({}, {}))
        self.assertEqual([one["words"] for one in out["parts"]], ["A: pin K from g1 to g1.", "B: pin A from c1 to c2."])

    def test_the_undo_of_a_clear_of_everything_ranks_every_change_own_and_has_no_because(self):
        """R3: no part for a join to ride on, so no rider and no `because None moves`."""
        everything = dict(EDIT, clear=True, part=None, pin=None, hole=None)
        undone = HistoryStepPreview(everything, "Undone.", "All is back.").of(self.BEFORE, self.AFTER, self.CHANGED, self.WAYS)
        self.assertEqual({one["rank"] for one in undone["parts"] + undone["joins"]}, {1})
        self.assertEqual({one["because"] for one in undone["parts"] + undone["joins"]}, {None})

    def test_a_join_edit_has_no_rider(self):
        out = self.preview(dict(EDIT, part=None, pin=None, hole=None, join=["x", "y"], holes=["e2", "f"]))
        self.assertEqual([one["rank"] for one in out["joins"]], [3, 3, 1])
        self.assertEqual((out["parts"][0]["because"], out["joins"][0]["because"]), ("because x to y moves", "because A moves to fit"))  # A and B move to fit

    def test_a_clear_of_everything_is_all_rank_1_and_nothing_stays(self):
        everything = scene(self.HOLES, [part("A", "h3"), part("B", "g2")], joins=self.AFTER["joins"][:3], svg="<svg/>")
        out = self.preview(dict(EDIT, clear=True, part=None), after=everything)
        self.assertEqual({one["rank"] for one in out["parts"] + out["joins"]}, {1})
        self.assertEqual(out["words"], words.PREVIEW_STRIP + " Every move goes back to where spark placed it.")

    def test_a_join_not_drawn_with_no_changed_row_takes_its_ends_and_holes_from_the_scenes(self):
        """P1662: join 4 did not move and the picture draws it nowhere."""
        ways = (self.WAYS[0], {**self.WAYS[1], 4: ()})
        undrawn = self.preview(ways=ways)["joins"][-1]
        self.assertEqual((undrawn["step"], undrawn["rank"], undrawn["because"], undrawn["parts"]), (4, 5, None, []))
        self.assertEqual(undrawn["words"], "s to t: was m and n, now m and n.")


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
        self.assertEqual([(one["step"], one["tag"]) for one in self.preview["joins"]], [(5, "rewired"), (6, "moved"), (8, "rewired"), (9, "moved")])  # P1657: the button's own joins (6, 9) are moved, not rewired
        self.assertEqual(self.preview["words"], "Preview: nothing is kept yet. TactileButton, pin 1.l, moves to 50t.e. "  # the button already stood at 90, so the move turns nothing
                         "LedRed5mm and R1 move to fit, and 2 jumpers are rewired. Everything else stays.")  # P1705: the board and jumper 7 stay  # P1647: the tell's 2, not the 4 that the button's own joins make
        self.assertNotIn(self.envelope["data"]["tell"], self.preview["words"])
        self.assertEqual(self.preview["written"], False)

    def test_the_joins_tagged_rewired_are_the_ones_the_strip_counts_and_the_edited_part_s_own_joins_are_moved(self):
        """P1657: the strip counts 2 rewired joins, so the picture marks 2 as rewired and the button's own 2 as moved."""
        tags = [one["tag"] for one in self.preview["joins"]]
        self.assertEqual(tags.count(words.PREVIEW_REWIRED), 2)
        self.assertEqual(tags.count(words.PREVIEW_MOVED), 2)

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
        self.assertEqual(written["data"]["preview"]["words"], "Kept. This move is now the layout. TactileButton, pin 1.l, moved to 50t.e. "
                         "LedRed5mm and R1 moved to fit, and 2 jumpers were rewired.")
        self.assertTrue(written["data"]["tell"].startswith("I kept"))
        self.assertEqual(written["data"]["preview"]["written"], True)
        self.assertEqual(written["data"]["preview"]["parts"][0]["tag"], words.PREVIEW_MOVED)
        _, unsvg = run_cli(["edit", "--project", str(copied())] + MOVE)
        self.assertIsNone(unsvg["data"]["preview"])

    def test_a_move_that_leaves_a_jumper_not_drawn_is_refused_and_has_no_preview(self):
        """P1513 and P1617 (the old tests of P1598 and P1647 pinned the same two moves as a preview that says "1 is not drawn"): the LED to 18b.f turned
        180 leaves jumper 8 no way, and so does the button to 16t.e, so each is refused with `join_no_way` and drawn nowhere."""
        for argv in (["--part", "LedRed5mm", "--pin", "A", "--hole", "18b.f", "--turn", "180"], ["--part", "TactileButton", "--pin", "1.l", "--hole", "16t.e"]):
            code, envelope = run_cli(["edit", "--project", str(copied()), "--dry-run", "--svg"] + argv)
            self.assertEqual((code, [one["code"] for one in envelope["problems"]], envelope["data"]["preview"]), (1, ["join_no_way"], None), argv)

    def test_a_perfboard_move_says_trails_and_never_jumpers(self):
        _, envelope = run_cli(["edit", "--project", str(project_with_a_perfboard()), "--surface", "perfboard", "--dry-run", "--svg",
                               "--part", "TactileButton", "--pin", "1.l", "--hole", "e30"])  # P1647: the LED's own trails are no follower
        said = envelope["data"]["preview"]["words"]
        self.assertRegex(said, r"\d+ trails? (is|are) rewired")
        self.assertNotIn("jumper", said)

    def test_the_operation_lists_preview_as_a_data_key(self):
        self.assertIn("preview", EditLayout.data_keys)

    def test_the_answer_is_json_the_cli_prints(self):
        json.dumps(self.preview)


class TheTagTest(unittest.TestCase):
    """P1591 (the tags half): each word tag of the preview has a place of its own, `tag_at`, that meets no obstacle (the true bodies and the labels or captions of the
    surface's parts, `SurfaceKind.obstacles`) and no other tag, and lies in the view; the font size is Python's, once, as `tag_size`."""

    @staticmethod
    def boxes(preview):
        """The Box of each tag of `preview`, with its size and its words' width as PreviewTags measures them."""
        return [Label(one["subject"], one["tag_at"][0], one["tag_at"][1], preview["tag_size"], PreviewTags.width(one["subject"])).box()
                for one in preview["parts"] + preview["joins"] if "tag_at" in one]

    def check(self, preview, view, obstacles):
        boxes = self.boxes(preview)
        self.assertEqual(len(boxes), len(preview["parts"]) + len([one for one in preview["joins"] if one["way_after"] and one["rank"] in (1, 5)]))  # P1705: a rider and a rewired join have no tag
        for index, box in enumerate(boxes):
            for other in boxes[:index] + list(obstacles):
                self.assertFalse(box.meets(other, 0), (box, other))
            left, top, width, height = view
            self.assertTrue(left <= box.left and top <= box.top and box.right <= left + width and box.bottom <= top + height, (box, view))

    def test_each_placed_tag_carries_the_size_of_its_words_and_an_unplaced_one_has_none(self):
        _, envelope = run_cli(["edit", "--project", str(copied()), "--svg", "--part", "LedRed5mm", "--pin", "A", "--hole", "20b.f"])
        preview = envelope["data"]["preview"]
        for one in preview["parts"] + preview["joins"]:
            self.assertEqual("tag_extent" in one, "tag_at" in one)
            if "tag_at" in one:
                self.assertEqual(one["tag_extent"], [round(PreviewTags.CHARACTER * preview["tag_size"] * len(one["subject"]), 1), preview["tag_size"]])
        self.assertTrue(any("tag_extent" in one for one in preview["parts"]))

    def test_the_word_on_the_board_is_the_subject_and_the_tag_stays_the_kind(self):
        """C6: the tag pill reads the same short name as the list button; `tag` stays the kind that the strip counts, and the pill's size follows the subject."""
        _, envelope = run_cli(["edit", "--project", str(copied()), "--svg", "--part", "LedRed5mm", "--pin", "A", "--hole", "20b.f"])
        preview = envelope["data"]["preview"]
        placed = [one for one in preview["parts"] + preview["joins"] if "tag_at" in one]
        self.assertTrue(placed and all(one["subject"] != one["tag"] for one in placed))
        self.assertEqual([one["tag_extent"][0] for one in placed], [PreviewTags.extent_of(one["subject"])[0] for one in placed])
        self.assertEqual({one["tag"] for one in preview["parts"]}, {words.PREVIEW_MOVED, words.PREVIEW_REPLANNED})

    def test_a_join_s_tag_is_tried_first_beside_the_end_that_moved(self):
        """C5: the same way, tagged beside its first end or beside its last, by which end moved."""
        way = [[0, 100], [200, 100]]
        def at(moved):
            return next(iter(self.place(moved, way)))
        first, last = at([True, False]), at([False, True])
        self.assertTrue(first[0] < 50 and last[0] > 150, (first, last))

    @staticmethod
    def place(moved, way):
        joins = [{"tag": "moved", "subject": "moved", "way_after": way, "moved": moved}]
        PreviewTags(10).place([], joins, {}, {})
        return [joins[0]["tag_at"]]

    def test_the_golden_breadboard_move_has_no_tag_over_a_body_a_caption_or_another_tag(self):
        project = copied()
        _, envelope = run_cli(["edit", "--project", str(project), "--svg", "--part", "LedRed5mm", "--pin", "A", "--hole", "20b.f"])  # P1513: the button to 16t.e leaves jumper 8 no way, so it is refused
        preview = envelope["data"]["preview"]
        self.assertEqual(preview["tag_size"], PreviewTags.SIZE)
        kind = BreadboardSurfaceKind()
        plan = kind.plan(project, kind.read(project, BREADBOARD_REF))
        obstacles = kind.obstacles(plan)
        self.assertEqual(len(obstacles), 2 * len(plan.layout.parts) + len(plan.layout.jumpers) + 36 + 4)  # a body and a caption for each part, a pill for each wire, the board's 36 letters and numbers and its 4 rail signs (P1668)
        self.check(preview, envelope["data"]["scene"]["view_box"], obstacles)

    def test_the_breadboard_led_move_to_20b_f_has_no_tag_over_a_part_or_a_row_or_column_number_or_a_rail_sign(self):
        """P1668: the number of a column and the sign of a rail are obstacles of a tag, as a part's body is."""
        project = copied()
        _, envelope = run_cli(["edit", "--project", str(project), "--svg", "--part", "LedRed5mm", "--pin", "A", "--hole", "20b.f"])
        kind = BreadboardSurfaceKind()
        made = kind.json_scene.made(kind.plan(project, kind.read(project, BREADBOARD_REF)).layout)
        marks = list(made.marks.obstacles(()).marks) + list(made.marks.sign_boxes())
        self.assertGreater(len(marks), 30)  # the letters, the numbers of both edges and the signs
        self.check(envelope["data"]["preview"], envelope["data"]["scene"]["view_box"], [part.body for part in made.parts] + marks)

    def overlaps(self, preview, obstacles):
        """[(words, obstacle)] of each tag of `preview` over an obstacle."""
        return [(one["subject"], other) for one, box in zip([one for one in preview["parts"] + preview["joins"] if "tag_at" in one], self.boxes(preview))
                for other in obstacles if box.meets(other, 0)]

    def breadboard_move(self, fixture, hole):
        """(the preview of the LED's pin A moved to `hole` and kept, the bodies of the parts, the marks of the board) on the golden project `fixture`."""
        project = copied(fixture)
        _, envelope = run_cli(["edit", "--project", str(project), "--svg", "--part", "LedRed5mm", "--pin", "A", "--hole", hole])
        kind = BreadboardSurfaceKind()
        made = kind.json_scene.made(kind.plan(project, kind.read(project, BREADBOARD_REF)).layout)
        return envelope["data"]["preview"], [part.body for part in made.parts], list(made.marks.obstacles(()).marks) + list(made.marks.sign_boxes())

    def test_a_tag_with_no_clear_place_lies_over_no_part_body_on_a_xiao_board_with_the_led_at_20b_f(self):
        """P1668: R1's "moved to fit" lay over two bodies (the first try, kept silently) when no place was clear."""
        preview, bodies, marks = self.breadboard_move("button-light-xiao", "20b.f")
        self.assertEqual(self.overlaps(preview, bodies), [])
        self.assertEqual(self.overlaps(preview, marks), [])

    def test_a_tag_with_no_clear_place_lies_over_no_part_body_with_the_led_at_10b_f(self):
        """P1668: the LED's "moved" lay over 2 bodies and R1's "moved to fit" over 3."""
        preview, bodies, marks = self.breadboard_move("button-light", "10b.f")
        self.assertEqual(self.overlaps(preview, bodies), [])

    def test_the_perfboard_button_move_to_a1_has_no_trail_tag_over_a_mark_of_the_back_face(self):
        """P1668: a trail's tag stands on the back face, and its numbers and letters are obstacles too (found by the tag that met one when only the front's were)."""
        project = project_with_a_perfboard()
        _, envelope = run_cli(["edit", "--project", str(project), "--surface", "perfboard", "--svg", "--part", "TactileButton", "--pin", "A", "--hole", "a1"])
        kind = PerfboardSurfaceKind()
        board = kind.plan(project, kind.read(project, SurfaceRef("perfboard", "perfboard", "dfrobot-fit0193"))).read.board
        diagram = kind.picture
        size = diagram.FONT_PX
        back = [Box(x - 0.3 * size * len(text), y - 0.75 * size, x + 0.3 * size * len(text), y + 0.25 * size) for text, x, y, _ in diagram.mark_texts(board, diagram.faces(board)[1])]
        self.assertGreater(len(back), 15)
        self.assertEqual(self.overlaps(envelope["data"]["preview"], back), [])

    def test_the_perfboard_led_move_has_no_tag_over_a_part_label(self):
        project = project_with_a_perfboard()
        _, envelope = run_cli(["edit", "--project", str(project), "--surface", "perfboard", "--dry-run", "--svg", "--part", "LedRed5mm", "--pin", "A", "--hole", "h20"])
        after = envelope["data"]["scene"]
        obstacles = [Box(x, y, x + width, y + height) for x, y, width, height in (one["label"]["box"] for one in after["parts"])]
        obstacles += [Box(x, y, x + width, y + height) for x, y, width, height in (box_of(after, [pin["hole"] for pin in one["pins"]]) for one in after["parts"])]
        self.assertEqual(len(obstacles), 2 * len(after["parts"]))
        self.check(envelope["data"]["preview"], after["view_box"], obstacles)

    def test_the_perfboard_led_move_has_no_tag_over_a_body_or_a_letter_a_number_or_a_sign_of_either_face(self):
        """P1668: the board's own marks are obstacles of a tag, on both faces (a trail's tag stands on the back face)."""
        project = project_with_a_perfboard()
        _, envelope = run_cli(["edit", "--project", str(project), "--surface", "perfboard", "--svg", "--part", "LedRed5mm", "--pin", "A", "--hole", "h20"])
        kind = PerfboardSurfaceKind()
        plan = kind.plan(project, kind.read(project, SurfaceRef("perfboard", "perfboard", "dfrobot-fit0193")))
        marks = kind.picture.mark_boxes(plan.read.board)
        self.assertGreater(len(marks), 30)
        self.check(envelope["data"]["preview"], envelope["data"]["scene"]["view_box"], [BodyBox.of(part, plan.geometry.part(part.type)) for part in plan.layout.parts] + marks)

    def test_the_kind_s_obstacles_hold_the_bodies_the_labels_and_the_marks(self):
        project = project_with_a_perfboard()
        kind = PerfboardSurfaceKind()
        plan = kind.plan(project, kind.read(project, SurfaceRef("perfboard", "perfboard", "dfrobot-fit0193")))
        self.assertEqual(len(kind.obstacles(plan)), 2 * len(plan.layout.parts) + len(kind.picture.mark_boxes(plan.read.board)))

    def test_a_tag_that_would_cover_another_goes_somewhere_else(self):
        before = scene({"h1": [10, 10], "g1": [50, 10]}, [part("A", "h1"), part("B", "g1")])
        after = dict(scene({"h2": [10, 10], "g2": [14, 10]}, [part("A", "h2"), part("B", "g2")], svg="<svg/>"), view_box=[0, 0, 200, 100])
        changed = {"parts": [{"id": "A", "before": ["h1"], "after": ["h2"]}, {"id": "B", "before": ["g1"], "after": ["g2"]}], "joins": []}
        out = MovePreview(EDIT, False).of(dict(before, svg="<svg/>"), after, changed, ({}, {}))
        self.assertNotEqual(out["parts"][0]["tag_at"], out["parts"][1]["tag_at"])
        self.check(out, after["view_box"], [])

    def test_a_tag_keeps_clear_of_the_obstacles_it_is_given_and_a_join_s_tag_of_its_own_way(self):
        before = dict(scene({"h1": [10, 10]}, [part("A", "h1")]), svg="<svg/>")
        after = dict(scene({"h2": [100, 50]}, [part("A", "h2")], joins=[{"step": 5, "ends": ["x", "y"], "holes": ["h2"]}], svg="<svg/>"), view_box=[0, 0, 300, 200])
        changed = {"parts": [{"id": "A", "before": ["h1"], "after": ["h2"]}], "joins": [{"step": 5, "ends": ["x", "y"], "before": ["a"], "after": ["h2"], "moved": "holes"}]}
        wall = Box(90, 30, 140, 70)  # on the part's own box, and on the first place of its tag
        way = [[100, 50], [200, 50]]
        edit = dict(EDIT, part=None, pin=None, hole=None, join=["x", "y"], holes=["h2"])  # P1705: the edited join's tag is drawn, a rewired one's is not
        out = MovePreview(edit, False).of(before, after, changed, ({}, {5: way}), SurfaceFacts(10, [wall]))
        self.check(out, after["view_box"], [wall] + polyline_boxes(way, 5, 5))
        self.assertTrue(out["joins"][0]["tag_at"][1] != 46 or out["joins"][0]["tag_at"][0] != 104)  # not where the App had it: that is on its own way


if __name__ == "__main__":
    unittest.main()
