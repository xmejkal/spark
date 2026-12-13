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
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import board  # noqa: E402
import check_backlog  # noqa: E402

TODAY = dt.date(2026, 12, 10)
CARDS = frozenset(range(1, 50))  # the release's cards in these tests: numbers 1 to 49
SLICE = "v0.11 The release"  # the release's slice in these tests, so a later slice is "later" whatever the real release is


def setUpModule():
    global _kept
    _kept = check_backlog.RELEASE_CARDS, check_backlog.RELEASE_SLICE
    check_backlog.RELEASE_CARDS, check_backlog.RELEASE_SLICE = CARDS, SLICE


def tearDownModule():
    check_backlog.RELEASE_CARDS, check_backlog.RELEASE_SLICE = _kept


def git_says(code):
    """A stand-in for subprocess.run that exits with `code`, or raises it when it is an exception."""
    def run(*args, **kwargs):
        if isinstance(code, Exception):
            raise code
        return types.SimpleNamespace(returncode=code)
    return run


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
        self.assertEqual(lines, ["next: every card of %s is Done — the PO walks it on his bench, then tags it"
                                 % SLICE, "release %s: 1 of 1 done" % SLICE, "  open: nothing"])

    def test_every_open_card_waits_and_the_line_names_them(self):
        lines = self.lines(card(1, "P1 — a", "Build", waiting="the PO"), done(2, "P2 — b"))
        self.assertEqual(lines[0], "next: every open card of the release waits: Build P1 (#1) 1 d (waits on the PO)")

    def test_a_card_outside_the_release_cards_is_no_release_card_though_it_stands_on_the_slice(self):
        # P1838 review R1: a closed card of an earlier release still on the slice, and a card outside the freeze.
        lines = self.lines(done(1, "P1 — a"), done(90, "P90 — old release"), card(91, "P91 — outside", "Build"))
        self.assertEqual(lines[1], "release %s: 1 of 1 done" % SLICE)

    def test_a_card_with_status_done_is_done_though_its_issue_is_open(self):
        # R2: the header counts Status Done as done, so the release lines do.
        lines = self.lines(card(1, "P1 — a", "Done"), card(2, "P2 — b", "Build"))
        self.assertEqual(lines[1:], ["release %s: 1 of 2 done" % SLICE, "  open: Build P2 (#2) 1 d"])

    def test_a_closed_card_with_no_reason_is_done_and_a_duplicate_is_dropped(self):
        # R3: only NOT_PLANNED and DUPLICATE are no completion.
        lines = self.lines(card(1, "P1 — a", "Review", closed=True, reason=None), card(2, "P2 — b", "Done", closed=True, reason="DUPLICATE"),
                           card(3, "P3 — c", "Build"))
        self.assertEqual(lines[1:], ["release %s: 1 of 2 done" % SLICE, "  open: Build P3 (#3) 1 d"])

    def test_no_release_card_gives_no_lines(self):
        self.assertEqual(self.lines(card(1, "P1 — a", "Build", slice_="10 The store")), [])

    def test_a_card_with_no_stage_says_no_stage_and_gives_no_error(self):
        self.assertEqual(self.lines(card(1, "P1 — a", None))[2], "  open: no stage P1 (#1)")

    def test_a_card_closed_as_not_planned_is_neither_done_nor_open_though_its_status_is_done(self):
        dropped = card(4, "P4 — d", "Done", closed=True, reason="NOT_PLANNED")
        lines = self.lines(done(1, "P1 — a"), dropped, card(2, "P2 — b", "Build"))
        self.assertEqual(lines[1:], ["release %s: 1 of 2 done" % SLICE, "  open: Build P2 (#2) 1 d"])


class TheShortNameTest(unittest.TestCase):
    def test_a_title_is_cut_after_its_p_number_at_a_dash_or_a_colon_and_a_title_with_no_p_number_keeps_its_colon(self):
        # P1847: the board's titles use a colon; "Later: ..." is an epic with no P-number and keeps its whole title.
        for title, said in (("P1610: three checks", "P1610"), ("P141 — buses", "P141"), ("P7a: x — y", "P7a"),
                            ("Later: a stranger's first install", "Later: a stranger's first install"), ("A — x", "A")):
            self.assertEqual(board._short(card(7, title, "Idea")), said + " (#7)")


SINCE = dt.date(2026, 12, 9)


class TheNewCardsTest(unittest.TestCase):
    def line(self, *cards):
        return board.new_lines(list(cards), SINCE)

    def test_a_card_of_the_close_day_is_new_and_one_of_the_day_before_is_not(self):
        lines = self.line(card(1, "P1 — a", "Idea", created="2026-12-09T00:00:00Z"),
                          card(2, "P2 — b", "Idea", created="2026-12-08T23:59:59Z"))
        self.assertEqual(lines, ["  filed since 2026-12-09 (the close day included): 1 card (#1), found none"])

    def test_a_bug_is_named_as_found_and_is_not_in_the_card_count(self):
        lines = self.line(card(1, "P1 — a", "Idea", created="2026-12-10T08:00:00Z"),
                          card(2, "P2 — bug", "Idea", labels=("bug",), created="2026-12-10T08:00:00Z"))
        self.assertEqual(lines, ["  filed since 2026-12-09 (the close day included): 1 card (#1), found 1 bug: P2 (#2)"])

    def test_a_card_of_another_repository_or_with_no_date_or_dropped_is_not_counted(self):
        lines = self.line(card(1, "B1 — a", "Idea", repo="sisuo-brain-transplant", created="2026-12-10T08:00:00Z"),
                          card(2, "P2 — b", "Idea", created=None),
                          card(3, "P3 — c", "Done", created="2026-12-10T08:00:00Z", closed=True, reason="NOT_PLANNED"))
        self.assertEqual(lines, ["  filed since 2026-12-09 (the close day included): nothing"])

    def test_only_the_first_ten_numbers_are_listed(self):
        cards = [card(n, "P%d — a" % n, "Idea", created="2026-12-10T08:00:00Z") for n in range(1, 13)]
        line = self.line(*cards)[0]
        self.assertIn("12 cards (#1, #2, #3, #4, #5, #6, #7, #8, #9, #10 and 2 more)", line)

    def test_no_since_gives_no_line(self):
        self.assertEqual(board.new_lines([card(1, "P1 — a", "Idea")], None), [])


PHASES = ["idea", "needs", "parts", "requirements", "build", "breadboard", "firmware", "simulate", "deploy"]


def write(path, *lines):
    path.write_text("".join((line if isinstance(line, str) else json.dumps(line)) + "\n" for line in lines))


def walk(step, result, at="2026-12-10T11:03:00+01:00", by="the PO"):
    return {"step": step, "result": result, "at": at, "by": by}


class TheWalksTest(unittest.TestCase):
    def setUp(self):
        self.path = Path(tempfile.mkdtemp()) / "walks.jsonl"

    def line(self):
        return board.walk_lines(*board.last_walks(self.path))[0]

    def test_a_missing_file_says_every_phase_never_walked(self):
        self.assertEqual(self.line(), "  last walked: never: " + ", ".join(PHASES))

    def test_the_last_line_of_a_phase_is_shown_in_the_phases_order_and_the_rest_are_never(self):
        write(self.path, walk("needs", "failed", at="2026-12-01T10:00:00+01:00"), walk("idea", "passed", by="Anna"),
              walk("needs", "passed"))
        self.assertEqual(self.line(), "  last walked: idea 2026-12-10 passed (Anna), needs 2026-12-10 passed (the PO), never: "
                         + ", ".join(PHASES[2:]))

    def test_a_phase_that_did_not_pass_marks_the_line(self):
        write(self.path, walk("build", "failed", by="the automatic walk"))
        self.assertTrue(self.line().startswith("  ! last walked: build 2026-12-10 failed (the automatic walk), never: "))

    def test_a_broken_line_is_counted_and_marks_the_line(self):
        write(self.path, walk("idea", "passed"), "not json", {"step": "needs"}, "[1]")
        last, unread = board.last_walks(self.path)
        self.assertEqual((sorted(last), unread), (["idea"], 3))
        self.assertTrue(self.line().startswith("  ! last walked: idea "))
        self.assertTrue(self.line().endswith(", 3 lines unread"))

    def test_a_walk_whose_commit_is_not_on_origin_main_is_skipped_and_one_with_no_commit_counts(self):
        merged = "a" * 40
        write(self.path, dict(walk("idea", "passed"), note="%s browser walk: x" % merged),
              dict(walk("needs", "failed"), note="b" * 40 + " browser walk: x"), dict(walk("parts", "passed"), commit="c" * 40),
              walk("build", "passed"))
        last, unread = board.last_walks(self.path, on_main=lambda commit: commit == merged)
        self.assertEqual((sorted(last), unread), (["build", "idea"], 0))

    def test_a_commit_git_cannot_place_makes_the_line_unread_not_skipped(self):
        # R4: exit 128 (an unknown sha, no origin/main) is unknown, never "not on main".
        write(self.path, dict(walk("idea", "passed"), commit="d" * 40))
        last, unreadable = board.last_walks(self.path, on_main=lambda commit: None)
        self.assertEqual((last, unreadable), ({}, 1))

    def test_on_origin_main_reads_git_s_exit_code(self):
        kept = board.subprocess.run
        try:
            for code, said in ((0, True), (1, False), (128, None), (OSError("no git"), None)):
                board.subprocess.run = git_says(code)
                self.assertIs(board.on_origin_main("a" * 40), said, code)
        finally:
            board.subprocess.run = kept

    def test_a_step_that_is_no_phase_or_an_at_that_is_no_text_is_one_unread_line_and_no_crash(self):
        # R5
        write(self.path, walk("idea", "passed"), walk("bogus", "passed"), walk("needs", "passed", at=5), walk("parts", "passed", at=None))
        last, unreadable = board.last_walks(self.path)
        self.assertEqual((sorted(last), unreadable), (["idea"], 3))
        self.assertTrue(self.line().endswith(", 3 lines unread"))

    def test_git_is_asked_only_for_the_newest_line_of_a_phase_that_has_a_commit(self):
        # L4: a settled phase's older lines cost no git call.
        write(self.path, dict(walk("idea", "failed"), commit="e" * 40), dict(walk("idea", "passed"), commit="f" * 40),
              dict(walk("idea", "passed"), commit="1" * 40))
        asked = []
        last, unreadable = board.last_walks(self.path, on_main=lambda commit: asked.append(commit) or commit == "f" * 40)
        self.assertEqual((asked, last["idea"]["result"], unreadable), (["1" * 40, "f" * 40], "passed", 0))

    def test_a_file_that_cannot_be_read_says_could_not_run_for_this_block_only(self):
        self.path.mkdir()  # a folder where the file should be
        lines = board.view_lines([], TODAY, walked=lambda: board.last_walks(self.path))
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith("  ! last walked: could-not-run — "))


class TheGapsTest(unittest.TestCase):
    """P1847 (#2643): gaps, the phases whose last walk is missing or did not pass; never the word works."""
    def setUp(self):
        self.path = Path(tempfile.mkdtemp()) / "walks.jsonl"

    def gaps(self):
        return board.gap_lines(*board.last_walks(self.path))

    def test_a_missing_file_lists_all_nine_as_never(self):
        self.assertEqual(self.gaps(), ["  ! gaps, no passed walk: " + ", ".join("%s (never)" % p for p in PHASES)])

    def test_a_failed_phase_is_a_gap_with_its_result_and_day_and_a_passed_one_is_not(self):
        write(self.path, *[walk(p, "passed") for p in PHASES if p != "build"], walk("build", "failed"))
        self.assertEqual(self.gaps(), ["  ! gaps, no passed walk: build (failed 2026-12-10)"])

    def test_could_not_run_is_a_gap_and_the_gaps_come_in_the_phases_order(self):
        write(self.path, *[walk(p, "passed") for p in PHASES if p not in ("deploy", "idea")], walk("deploy", "could-not-run"))
        self.assertEqual(self.gaps(), ["  ! gaps, no passed walk: idea (never), deploy (could-not-run 2026-12-10)"])

    def test_all_nine_passed_says_none_with_no_bang(self):
        write(self.path, *[walk(p, "passed") for p in PHASES])
        self.assertEqual(self.gaps(), ["  gaps: none, each phase's last walk passed"])

    def test_an_unread_line_keeps_the_bang_and_is_said_also_with_every_phase_passed(self):
        write(self.path, *[walk(p, "passed") for p in PHASES], "not json")
        line = self.gaps()[0]
        self.assertEqual(line, "  ! gaps unknown: 1 line unread")
        self.assertNotIn("none", line)
        write(self.path, "not json", "[1]")
        self.assertTrue(self.gaps()[0].endswith(", and 2 lines unread"))

    def test_view_lines_shows_the_gaps_under_the_last_walks_from_one_read(self):
        reads = []
        lines = board.view_lines([], TODAY, walked=lambda: reads.append(1) or board.last_walks(self.path))
        self.assertEqual((len(reads), len(lines)), (1, 2))
        self.assertTrue(lines[0].startswith("  last walked: never: idea"))
        self.assertTrue(lines[1].startswith("  ! gaps, no passed walk: idea (never)"))


class TheLaterTest(unittest.TestCase):
    """P1847 (#2643): one line for each version slice after the release's, in version order."""
    def lines(self, *cards):
        return board.later_lines(list(cards))

    def test_later_slices_come_in_version_order_as_numbers_and_each_names_its_open_cards(self):
        lines = self.lines(card(1, "P1: a", "Idea", slice_="v0.100 Far"), card(2, "P2 — b", "Build", slice_="v0.13 B"),
                           card(3, "P3 — c", "Idea", slice_="v0.12 A"), card(4, "P4 — d", "Idea", slice_="v0.12 A"))
        self.assertEqual(lines, ["  later: v0.12 A — 2 open: P3 (#3), P4 (#4)", "  later: v0.13 B — 1 open: P2 (#2)",
                                 "  later: v0.100 Far — 1 open: P1 (#1)"])

    def test_the_release_s_own_slice_an_earlier_one_and_a_slice_with_no_version_are_not_later(self):
        lines = self.lines(card(1, "P1 — a", "Idea"), card(2, "P2 — b", "Idea", slice_="v0.9 Old"),
                           card(3, "P3 — c", "Idea", slice_="10 The store"), card(4, "P4 — d", "Idea", slice_=None),
                           card(5, "P5 — e", "Idea", slice_="xv99.1 odd"))
        self.assertEqual(lines, [])

    def test_an_epic_a_riding_task_a_done_card_and_a_dropped_card_are_not_listed(self):
        later = "v0.99 Z"
        task = dict(card(9, "P9 — t", "Build", labels=("task",), slice_=later), parent=1)
        lines = self.lines(card(1, "P1 — a", "Idea", slice_=later), card(2, "P2 — e", "Idea", labels=("epic",), slice_=later), task,
                           card(3, "P3 — d", "Done", slice_=later), card(4, "P4 — x", "Done", closed=True, reason="NOT_PLANNED", slice_=later),
                           done(5, "P5 — f"))
        self.assertEqual(lines, ["  later: v0.99 Z — 1 open: P1 (#1)"])

    def test_a_slice_of_only_done_cards_gives_no_line(self):
        self.assertEqual(self.lines(dict(done(1, "P1 — a"), slice="v0.99 Z")), [])

    def test_version_reads_the_head_of_a_slice_name_only(self):
        self.assertEqual((board._version("v0.12 Architecture"), board._version("10 The store"), board._version("xv0.1 a")),
                         ((0, 12), None, None))

    def test_view_lines_shows_a_later_line_right_after_the_release_block(self):
        lines = board.view_lines([card(1, "P1 — a", "Build"), card(2, "P2 — b", "Idea", slice_="v0.99 Z")], TODAY)
        self.assertEqual(lines[3:], ["  later: v0.99 Z — 1 open: P2 (#2)"])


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
