"""
P1838 (#2629): the status's release block: `next:`, the release's done count and open cards, the new cards and the
bugs found since the last close, and the last walk of each phase. It reads the cards the one board read gives (never
GitHub: a test here asks no network) and the file walks.jsonl in a temp folder.
"""

import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import board  # noqa: E402
import check_backlog  # noqa: E402

TODAY = dt.date(2026, 12, 10)
SLICE = check_backlog.RELEASE_SLICE


def card(number, title, stage, *, labels=(), waiting=None, days=1, slice_=SLICE, repo="spark", created="2026-12-01T08:00:00Z",
         closed=False, reason=None):
    """A card in the shape board_read.to_items gives."""
    changed = (TODAY - dt.timedelta(days=days)).isoformat() + "T10:00:00Z" if stage else None
    return {"labels": list(labels), "parent": None, "status": stage, "slice": slice_, "waiting on": waiting,
            "waiting since": "2026-12-08" if waiting else None, "status_changed": changed, "item_id": None,
            "content": {"number": number, "title": title, "body": "", "repo": repo, "created": created, "closed": closed,
                        "state_reason": reason}}


def done(number, title):
    return card(number, title, "Done", closed=True, reason="COMPLETED")


class TheReleaseTest(unittest.TestCase):
    def lines(self, *cards):
        return board.release_lines(list(cards), TODAY)

    def test_next_skips_a_card_that_waits_and_names_the_open_ones_with_their_days(self):
        lines = self.lines(card(1, "P1 — a", "Review", waiting="the PO"), card(2, "P2 — b", "Build", days=3), done(3, "P3 — c"))
        self.assertEqual(lines[0], "next: finish Build P2 (#2)")
        self.assertEqual(lines[1], "release %s: 1 of 3 done" % SLICE)
        self.assertEqual(lines[2], "  open: Review P1 (#1) 1 d (waits on the PO), Build P2 (#2) 3 d")

    def test_review_comes_before_ready_and_ready_before_idea_and_the_verbs_follow_the_stage(self):
        self.assertEqual(self.lines(card(1, "P1 — a", "Idea"), card(2, "P2 — b", "Ready"), card(3, "P3 — c", "Review"))[0],
                         "next: finish Review P3 (#3)")
        self.assertEqual(self.lines(card(1, "P1 — a", "Idea"), card(2, "P2 — b", "Ready"))[0], "next: pull Ready P2 (#2)")
        self.assertEqual(self.lines(card(1, "P1 — a", "Idea"))[0], "next: refine Idea P1 (#1)")

    def test_in_a_stage_the_board_s_order_stays(self):
        self.assertEqual(self.lines(card(5, "P5 — a", "Build"), card(4, "P4 — b", "Build"))[0], "next: finish Build P5 (#5)")

    def test_an_epic_and_a_task_riding_on_its_story_are_not_counted_and_another_slice_is_no_release_card(self):
        task = dict(card(9, "P9 — t", "Build", labels=("task",)), parent=1)
        lines = self.lines(done(1, "P1 — a"), card(8, "P8 — e", "Build", labels=("epic",)), task,
                           card(7, "P7 — o", "Build", slice_="10 The store"))
        self.assertEqual(lines, ["next: every card of %s is Done — the PO walks it from the idea to a blinking LED, then tags it"
                                 % SLICE, "release %s: 1 of 1 done" % SLICE, "  open: nothing"])

    def test_every_open_card_waits(self):
        lines = self.lines(card(1, "P1 — a", "Build", waiting="the PO"), done(2, "P2 — b"))
        self.assertEqual(lines[0], "next: every open card of the release waits, see the waits")

    def test_no_release_card_gives_no_lines(self):
        self.assertEqual(self.lines(card(1, "P1 — a", "Build", slice_="10 The store")), [])

    def test_a_card_with_no_stage_says_no_stage_and_gives_no_error(self):
        self.assertEqual(self.lines(card(1, "P1 — a", None))[2], "  open: no stage P1 (#1)")

    def test_a_card_closed_as_not_planned_is_neither_done_nor_open_though_its_status_is_done(self):
        dropped = card(4, "P4 — d", "Done", closed=True, reason="NOT_PLANNED")
        lines = self.lines(done(1, "P1 — a"), dropped, card(2, "P2 — b", "Build"))
        self.assertEqual(lines[1:], ["release %s: 1 of 2 done" % SLICE, "  open: Build P2 (#2) 1 d"])


class TheStatusLinesTest(unittest.TestCase):
    def lines(self, spark, worked=frozenset(), **view):
        return board.status_lines([("spark", spark), ("bin", [])], [], [], worked, TODAY, **view)

    def test_a_bang_line_comes_above_next_and_the_old_lines_follow_the_block(self):
        lines = self.lines([card(2, "P2 — b", "Build")], {dt.date(2026, 12, 9)})
        at = lines.index("next: finish Build P2 (#2)")
        self.assertEqual(lines[at - 1], "  ! the day of 2026-12-09 has no close — write it first")
        self.assertEqual(lines.count(lines[at - 1]), 1)
        self.assertTrue(lines[0].startswith("spark — "))
        self.assertTrue(lines[at + 3].startswith("  in flight:"))

    def test_a_block_that_cannot_run_says_so_alone(self):
        broken = card(2, "P2 — b", "Ready")
        broken["status_changed"] = "not a date"
        lines = self.lines([broken])
        self.assertTrue(any(line.startswith("  ! release: could-not-run — ") for line in lines))
        self.assertTrue(any(line.startswith("  in flight:") for line in lines))


if __name__ == "__main__":
    unittest.main()
