"""P102c: the state of both boards in a dozen lines, and the day-close (docs/2026-10-05-session-status-design.md)."""

import contextlib
import datetime as dt
import io
import json
import os
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import board  # noqa: E402
import board_read  # noqa: E402

TODAY = dt.date(2026, 10, 7)
BODY = "### Needed by\n\nthe PO\n\n### Value proven by\n\nx\n"


def setUpModule():
    """P1838: main(["status"]) reads walks.jsonl from the store and asks git about a walk's commit; no test touches the PO's store or git."""
    global _env, _kept
    # P2031: SPARK_BOARD_READ_SECONDS=0 is the saved read's off value, so these tests keep their fresh reads.
    _env = mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp(), "SPARK_BOARD_READ_SECONDS": "0"})
    _env.start()
    _kept = board.on_origin_main
    board.on_origin_main = lambda commit: True


def tearDownModule():
    board.on_origin_main = _kept
    _env.stop()


def without_disk(text):
    """`text` without the disk line (P435): it follows the real free space, which these tests do not set."""
    return "".join(line for line in text.splitlines(keepends=True) if not line.startswith("disk:"))


def node(number, title, status, changed="2026-10-05T10:00:00Z", labels=("story",), waiting=None, since=None, slice_="team tools",
         parent=None, parent_closed=False, closed=False):
    """A board item as board_read.QUERY answers it: each field asked by its name, null when the card has none (P811)."""
    return {"content": {"number": number, "title": title, "body": BODY, "closed": closed, "repository": {"name": "spark"},
                        "labels": {"nodes": [{"name": label} for label in labels]},
                        "parent": {"number": parent, "closed": parent_closed} if parent else None},
            "status": {"name": status, "updatedAt": changed}, "slice": {"name": slice_},
            "waitingOn": {"name": waiting} if waiting else None, "waitingSince": {"date": since} if since else None}


def project(*nodes):
    return {"id": "P", "items": {"totalCount": len(nodes), "nodes": list(nodes)}, "statusUpdates": {"nodes": []}}


# R2.6 says since when it waits on the PO: since P146 the gate names a Waiting on with no Waiting since, and this is the
# board whose limits hold (the status and the close read the gate's verdict). A wait nobody dated is its own card, in
# the one test that needs it.
SPARK = board.to_items(project(
    node(26, "P102c — The state in view", "Build", "2026-10-05T10:00:00Z"),
    node(24, "P102 — The tools chore", "Build", labels=("epic",)),
    node(32, "P103 — The process documented", "Ready"),
    node(18, "P97 — Store 1c", "Ready"),
    node(15, "R2.6 — A fourth cold test", "Idea", waiting="the PO", since="2026-10-05"),
    {"content": {}, "status": None}))
BIN = board.to_items(project(node(1, "B1 — Identify the audio module", "Idea", waiting="the PO", since="2026-09-25")))
# Spark's eight cards in flight are the cap (P146, P978, P1037, the PO 2026-11-30); a ninth, flying on the bin's board, breaks it.
SPARK_AT_THE_CAP = board.to_items(project(node(1, "P1 — a", "Discovery"), node(2, "P2 — b", "Design"),
                                          node(3, "P3 — c", "Build"), node(4, "P4 — d", "Review"),
                                          node(5, "P5 — f", "Build"), node(6, "P6 — g", "Build"),
                                          node(7, "P7 — h", "Review"), node(8, "P8 — i", "Build")))
BIN_NINTH = board.to_items(project(node(19, "B19 — e", "Build")))


class FixedToday(dt.date):
    """A `date` whose today() is 2026-10-09, patched in for board.dt in the tests that drive main()."""

    @classmethod
    def today(cls):
        return cls(2026, 10, 9)


class TheCoreTest(unittest.TestCase):
    def test_items_carry_status_slice_waiting_and_when_status_changed(self):
        first = SPARK[0]
        self.assertEqual((first["status"], first["slice"], first["status_changed"], first["content"]["number"]),
                         ("Build", "team tools", "2026-10-05T10:00:00Z", 26))
        self.assertEqual((BIN[0]["waiting on"], BIN[0]["waiting since"]), ("the PO", "2026-09-25"))

    def test_a_board_item_that_is_not_an_issue_is_skipped(self):
        self.assertEqual(len(SPARK), 5)

    def test_in_flight_names_stage_item_and_age_and_leaves_an_epic_in_build_out(self):
        self.assertEqual(board.in_flight(SPARK, TODAY), ["Build P102c (#26) 2 d"])

    def test_in_flight_shows_no_epic_in_any_stage_and_never_a_task_under_its_story(self):
        # P146: the status counts as the check does (check_backlog.counts), so it cannot hide what the gate counts; R9's
        # experiment A (2026-10-18): no epic counts, in Discovery and Design either. The
        # story sits under its epic (parent 24) and still counts: a parent changes how a task counts, and nothing else.
        crowded = board.to_items(project(node(70, "P136 — Full circuit checks", "Discovery", labels=("epic",)),
                                         node(71, "P100 — The flows", "Design", labels=("epic",)),
                                         node(24, "P102 — The tools chore", "Build", labels=("epic",)),
                                         node(29, "P102e — A discovery skill", "Build", parent=24),
                                         node(31, "P102e step one", "Build", labels=("task",), parent=29)))
        self.assertEqual(board.in_flight(crowded, TODAY),
                         ["Build P102e (#29) 2 d"])

    def test_items_carry_a_task_s_parent_story(self):
        items = board.to_items(project(node(9, "T9 — x", "Build", labels=("task",), parent=1), node(10, "T10 — y", "Build", labels=("task",))))
        self.assertEqual([i.get("parent") for i in items], [1, None])

    def test_a_task_under_a_closed_story_is_a_card_of_its_own_in_the_flight(self):
        # The same rule as the gate's (check_backlog.open_parent): a finished story carries nothing, so its task counts.
        items = board.to_items(project(node(29, "P102e — A story", "Build"),
                                       node(31, "P102e step one", "Build", labels=("task",), parent=29, parent_closed=True),
                                       node(32, "P102e step two", "Build", labels=("task",), parent=29)))
        self.assertEqual([i["parent"] for i in items], [None, None, 29])
        self.assertEqual(board.in_flight(items, TODAY), ["Build P102e (#29) 2 d", "Build P102e step one (#31) 2 d"])

    def test_in_flight_counts_a_parentless_task_as_a_card(self):
        items = board.to_items(project(node(10, "T10 — y", "Build", labels=("task",))))
        self.assertEqual(board.in_flight(items, dt.date(2026, 10, 9)), ["Build T10 (#10) 4 d"])

    def test_waiting_on_the_po_says_since_when_and_marks_more_than_three_days(self):
        self.assertEqual(board.all_waiting([("spark", BIN)], TODAY), ["B1 (#1) since 2026-09-25, 12 d !"])
        self.assertEqual(board.all_waiting([("spark", SPARK)], TODAY), ["R2.6 (#15) since 2026-10-05, 2 d"])
        undated = board.to_items(project(node(16, "R2.7 — A wait nobody dated", "Idea", waiting="the PO")))
        self.assertEqual(board.all_waiting([("spark", undated)], TODAY), ["R2.7 (#16)"])

    def test_waits_are_listed_oldest_first_and_an_undated_one_last(self):
        items = board.to_items(project(node(1, "A — x", "Discovery", waiting="the PO", since="2026-10-07"),
                                       node(2, "B — y", "Idea", waiting="the PO", since="2026-10-01"),
                                       node(3, "C — z", "Idea", waiting="the PO")))
        self.assertEqual(board.all_waiting([("spark", items)], dt.date(2026, 10, 9)),
                         ["B (#2) since 2026-10-01, 8 d !", "A (#1) since 2026-10-07, 2 d", "C (#3)"])

    def test_a_wait_on_anyone_is_listed_and_a_finished_card_s_is_not(self):
        # Task 4's rule: a card that waits on someone (any name) is asked since when; the list shows every open one.
        items = board.to_items(project(node(1, "A — x", "Idea", waiting="Anna", since="2026-10-07"),
                                       node(2, "B — y", "Done", waiting="the PO", since="2026-10-01"),
                                       node(3, "C — z", "Idea")))
        self.assertEqual(board.all_waiting([("spark", items)], dt.date(2026, 10, 9)), ["A (#1) on Anna since 2026-10-07, 2 d"])

    def test_a_wait_on_someone_other_than_the_po_says_who_dated_or_not(self):
        # The line is headed "waits on the PO:" and lists every open wait; a wait on Anna must not read as the PO's.
        items = board.to_items(project(node(1, "A — x", "Idea", waiting="Anna", since="2026-10-01"),
                                       node(2, "B — y", "Idea", waiting="the PO", since="2026-10-01"),
                                       node(16, "R2.7 — A wait nobody dated", "Idea", waiting="Anna")))
        self.assertEqual(board.all_waiting([("spark", items)], dt.date(2026, 10, 9)),
                         ["A (#1) on Anna since 2026-10-01, 8 d !", "B (#2) since 2026-10-01, 8 d !", "R2.7 (#16) on Anna"])

    def test_ready_down_to_two_is_said_and_three_is_not(self):
        two = board.to_items(project(node(1, "A — x", "Ready"), node(2, "B — y", "Ready")))
        three = board.to_items(project(node(1, "A — x", "Ready"), node(2, "B — y", "Ready"), node(3, "C — z", "Ready")))
        lines_two = board.status_lines([("spark", two), ("bin", [])], [], [], set(), dt.date(2026, 10, 9))
        lines_three = board.status_lines([("spark", three), ("bin", [])], [], [], set(), dt.date(2026, 10, 9))
        self.assertIn("  ! Ready is down to 2 — nothing to pull before it — file an Idea", lines_two)
        self.assertFalse(any("Ready is down" in line for line in lines_three))

    def test_an_empty_ready_keeps_its_own_line(self):
        lines = board.status_lines([("spark", []), ("bin", [])], [], [], set(), dt.date(2026, 10, 9))
        self.assertIn("  Ready: empty", lines)
        # Every stage is empty: the one pull, nothing, is named once, on the line nearest Build.
        self.assertIn("  ! Build is empty — nothing to pull before it — file an Idea", lines)
        self.assertFalse(any("Ready is down" in line for line in lines))
        self.assertFalse(any("PO refills" in line or "propose an order" in line for line in lines))

    def test_an_empty_column_pulls_the_top_card_of_the_nearest_stage_before_it(self):
        # Kanban pull (the PO, 2026-12-08, P1787): an empty column names its pull, and the pull goes on upstream
        # past an empty stage; the board's order picks the top card, and a full column says nothing.
        items = board.to_items(project(node(1, "I1 — a", "Idea"), node(2, "I2 — b", "Idea"),
                                       node(3, "D1 — c", "Design"), node(4, "D2 — d", "Design"),
                                       node(5, "B1 — e", "Build")))
        self.assertEqual(board.pulls(items), [
            "  ! Discovery is empty — pull the top of Idea: I1 (#1)",
            "  ! Ready is empty — pull the top of Design: D1 (#3)"])
        ready = board.to_items(project(node(3, "D1 — c", "Design"), node(6, "R1 — f", "Ready")))
        self.assertEqual(board.pulls(ready), [
            "  ! Discovery is empty — nothing to pull before it — file an Idea",
            "  ! Ready is down to 1 — pull the top of Design: D1 (#3)",
            "  ! Build is empty — pull the top of Ready: R1 (#6)"])

    def test_a_closed_card_in_idea_is_not_open_not_a_wait_and_not_pulled(self):
        # P1977: closed, in Idea, waiting, expedite and at the top: none of the five places reads it.
        items = board.to_items(project(
            node(9, "C1 — closed", "Idea", labels=("story", "expedite"), waiting="the PO", since="2026-10-05", closed=True),
            node(8, "C2 — closed", "Idea", closed=True),  # waits on nobody, so only the closed check keeps it from the pull
            node(1, "I1 — a", "Idea"), node(2, "B1 — b", "Build"), node(7, "R7 — closed in review", "Review", closed=True)))
        self.assertEqual(board.all_waiting([("spark", items)], dt.date(2026, 10, 9)), [])
        self.assertEqual(board.pulls(items), ["  ! Ready is empty — pull the top of Idea: I1 (#1)"])  # not C2, which is closed
        self.assertEqual(board.in_flight(items, dt.date(2026, 10, 9))[0].split(" ")[:2], ["Build", "B1"])
        self.assertEqual(len(board.in_flight(items, dt.date(2026, 10, 9))), 1)  # the card closed in Review is not in flight
        lines = board.status_lines([("spark", items), ("bin", [])], [], [], set(), dt.date(2026, 10, 9))
        self.assertTrue(lines[0].startswith("spark — 2 open, the limits hold ·"), lines[0])

    def test_the_pull_skips_what_the_gate_does_not_count_and_names_a_card_once(self):
        # P1787's review: an epic, a sound-lane card and a card that waits are never pulled, an epic does not fill a
        # stage, and a card that two empty stages would pull is named once, on the line nearest Build.
        items = board.to_items(project(node(1, "E1 — epic", "Design", labels=("epic",)),
                                       node(2, "W1 — waits", "Idea", waiting="the PO", since="2026-10-05"),
                                       node(3, "I1 — a", "Idea"), node(4, "B1 — b", "Build"),
                                       node(5, "S1 — sound", "Design", slice_="pixel-games")))
        self.assertEqual(board.pulls(items), ["  ! Ready is empty — pull the top of Idea: I1 (#3)"])

    def test_an_undated_wait_reaches_the_status_and_puts_the_close_at_risk(self):
        items = board.to_items(project(node(16, "R2.7 — A wait nobody dated", "Idea", waiting="the PO")))
        lines = board.status_lines([("spark", items), ("bin", [])], [], [], set(), dt.date(2026, 10, 9))
        self.assertIn("spark — 1 open, 1 problem(s) · trial check 2026-11-02", lines)
        self.assertIn("  ! #16 R2.7 — A wait nobody dated: waits on the PO since nobody knows — set Waiting since", lines)
        status, _ = board.close_update("x", [("spark", items), ("bin", [])], set(), dt.date(2026, 10, 9), dt.date(2026, 10, 9))
        self.assertEqual(status, "AT_RISK")

    def test_the_flight_line_names_the_card_that_holds_the_expedite_lane(self):
        spark = board.to_items(project(node(1, "P1 — a", "Build", labels=("story", "expedite")), node(2, "P2 — b", "Design")))
        self.assertEqual(board.in_flight(spark, TODAY), ["Build P1 (#1) 2 d (expedite)", "Design P2 (#2) 2 d"])
        lines = board.status_lines([("spark", spark), ("bin", [])], [], [], set(), TODAY)
        self.assertIn("  in flight: Build P1 (#1) 2 d (expedite), Design P2 (#2) 2 d", lines)

    def test_a_bench_session_is_listed_and_marked_though_the_flight_total_leaves_it_out(self):
        # Eight cards are the cap; the bin's bench card is a ninth in the list and not in the count, on purpose
        # (check_backlog.BENCH: the PO's own hands sit outside the limits), so the line says why the two differ.
        bench = board.to_items(project(node(7, "B7 — c", "Build", labels=("bench",))))
        lines = board.status_lines([("spark", SPARK_AT_THE_CAP), ("bin", bench)], [], [], set(), TODAY)
        self.assertEqual(lines[:2], [
            "spark — 8 open, the limits hold · trial check 2026-11-02",
            "  in flight: Discovery P1 (#1) 2 d, Design P2 (#2) 2 d, Build P3 (#3) 2 d, Review P4 (#4) 2 d, Build P5 (#5) 2 d, "
            "Build P6 (#6) 2 d, Review P7 (#7) 2 d, Build P8 (#8) 2 d, bin Build B7 (#7) 2 d (bench)"])

    def test_a_card_in_flight_that_waits_on_the_po_is_marked_and_one_that_waits_on_hardware_is_not(self):
        # P928's first slice: the gate counts such a card apart (check_backlog.waits_apart), so the line says which they are.
        spark = board.to_items(project(node(1, "P1 — a", "Review", waiting="the PO", since="2026-10-06"),
                                       node(2, "P2 — b", "Build", waiting="hardware", since="2026-10-06"),
                                       node(3, "P3 — c", "Ready", waiting="the PO", since="2026-10-06")))
        self.assertEqual(board.in_flight(spark, TODAY), ["Review P1 (#1) 2 d (waits on the PO)", "Build P2 (#2) 2 d"])
        # The mark says a fact about the card: the bin's bench session that waits carries it, though no total counts it.
        bench = board.to_items(project(node(7, "B7 — c", "Build", labels=("bench",), waiting="the PO", since="2026-10-06")))
        self.assertEqual(board.in_flight(bench, TODAY), ["Build B7 (#7) 2 d (bench) (waits on the PO)"])

    def test_the_close_carries_the_mark_of_a_card_that_waits_on_the_po(self):
        spark = board.to_items(project(node(1, "P1 — a", "Review", waiting="the PO", since="2026-10-06")))
        _, body = board.close_update("x", [("spark", spark), ("bin", [])], set(), TODAY, TODAY)
        self.assertIn("in flight: Review P1 (#1) 2 d (waits on the PO)", body)

    def test_a_card_that_is_the_expedite_and_a_bench_session_shows_both_marks(self):
        both = board.to_items(project(node(1, "P1 — a", "Build", labels=("story", "expedite", "bench"))))
        self.assertEqual(board.in_flight(both, TODAY), ["Build P1 (#1) 2 d (expedite) (bench)"])

    def test_the_waits_of_both_boards_are_listed_together_oldest_first_and_an_undated_one_last(self):
        # The spec: the status prints every wait, oldest first — not each board's own list one after the other.
        undated = board.to_items(project(node(16, "B16 — A wait nobody dated", "Idea", waiting="the PO")))
        self.assertEqual(board.all_waiting([("spark", SPARK), ("bin", undated + BIN)], TODAY),
                         ["bin B1 (#1) since 2026-09-25, 12 d !", "R2.6 (#15) since 2026-10-05, 2 d", "bin B16 (#16)"])

    def test_the_close_lists_the_waits_of_both_boards_oldest_first_too(self):
        _, body = board.close_update("x", [("spark", SPARK), ("bin", BIN)], set(), TODAY, TODAY)
        self.assertEqual(body.split("\n\n")[2],
                         "waits on the PO: bin B1 (#1) since 2026-09-25, 12 d !, R2.6 (#15) since 2026-10-05, 2 d")

    def status_from_main(self, items, closes, days, inflow=(0, 0)):
        """
        What `status` prints on 2026-10-09 for spark's `items`, and the work_days mock; `days` are the days with a commit,
        `inflow` what gather() hands over as the inflow (P1020).
        """
        out = io.StringIO()
        shown = types.SimpleNamespace(date=FixedToday, timedelta=dt.timedelta)
        with mock.patch.object(board, "dt", shown), \
                mock.patch.object(board, "gather", return_value=([("spark", items), ("bin", [])], [], closes, "P", None, inflow)), \
                mock.patch.object(board, "work_days", side_effect=lambda dirs, since: {d for d in days if d >= since}) as git, \
                contextlib.redirect_stdout(out):
            self.assertEqual(board.main(["status"]), 0)
        return without_disk(out.getvalue()).splitlines(), git

    def epic_with_an_appetite(self, changed):
        """A card in Discovery that carries an Appetite of 3 — a number field the board holds as process data."""
        epic = node(5, "E — x", "Discovery", changed=changed)
        epic["appetite"] = {"number": 3}
        return board.to_items(project(epic))

    def test_the_status_says_nothing_of_an_appetite(self):
        # The PO, 2026-10-09 (Q5 on #80): the appetite is process data he sets and reads on the board — spark does not
        # read it. Five working days since the epic's stage began, against an Appetite of 3, and no line names it.
        days = {dt.date(2026, 10, 1), dt.date(2026, 10, 2), dt.date(2026, 10, 6), dt.date(2026, 10, 8), dt.date(2026, 10, 9)}
        lines, _ = self.status_from_main(self.epic_with_an_appetite("2026-10-01T09:00:00Z"), [(dt.date(2026, 10, 8), "closed")], days)
        self.assertIn("  in flight: Discovery E (#5) 8 d", lines)
        self.assertEqual([line for line in lines if "appetite" in line.lower()], [])

    def test_the_working_days_are_read_from_the_last_close(self):
        # Only a day with no close needs the working days, and it lies after the newest close: an epic's stage that began
        # before it, Appetite or not, does not widen the read; with no close yet, two weeks are read.
        epic = self.epic_with_an_appetite("2026-10-01T09:00:00Z")
        closes = [(dt.date(2026, 10, 1), "older"), (dt.date(2026, 10, 5), "closed")]
        lines, git = self.status_from_main(epic, closes, {dt.date(2026, 10, 2), dt.date(2026, 10, 6), dt.date(2026, 10, 9)})
        self.assertIn("  ! the day of 2026-10-06 has no close — write it first", lines)
        self.assertEqual(git.call_args.args[1], dt.date(2026, 10, 5))
        _, git = self.status_from_main(epic, [], set())
        self.assertEqual(git.call_args.args[1], dt.date(2026, 9, 25))

    def test_ready_keeps_the_board_s_order(self):
        self.assertEqual(board.ready(SPARK), ["P103 (#32)", "P97 (#18)"])

    def test_a_missing_close_is_the_last_working_day_before_today_only(self):
        days = {dt.date(2026, 10, 1), dt.date(2026, 10, 5), dt.date(2026, 10, 7)}
        self.assertEqual(board.missing_close(days, set(), TODAY), dt.date(2026, 10, 5))
        self.assertIsNone(board.missing_close(days, {dt.date(2026, 10, 5)}, TODAY))
        self.assertIsNone(board.missing_close({dt.date(2026, 10, 7)}, set(), TODAY), "today's work is not closed yet")

    def test_inside_is_true_only_within_the_named_folders(self):
        root = Path(tempfile.mkdtemp())
        (root / "spark" / "docs").mkdir(parents=True)
        (root / "other").mkdir()
        self.assertTrue(board.inside(root / "spark" / "docs", [str(root / "spark")]))
        self.assertFalse(board.inside(root / "other", [str(root / "spark")]))

    def test_the_status_lines(self):
        lines = board.status_lines([("spark", SPARK), ("bin", BIN)], [("spark", 34, "P102c: the state in view", True)],
                                   [(dt.date(2026, 10, 5), "P102a merged; P102c designed")], {dt.date(2026, 10, 6)}, TODAY)
        self.assertEqual(lines, [
            "spark — 5 open, the limits hold · trial check 2026-11-02",
            "  in flight: Build P102c (#26) 2 d",
            "  waits on the PO: bin B1 (#1) since 2026-09-25, 12 d !, R2.6 (#15) since 2026-10-05, 2 d",
            "  Ready: P103 (#32), P97 (#18)",
            "  ! Ready is down to 2 — nothing to pull before it — file an Idea",
            "  open PRs: spark #34 P102c: the state in view (draft)",
            "  last close 2026-10-05: P102a merged; P102c designed",
            "  ! the day of 2026-10-06 has no close — write it first"])

    def test_the_status_counts_the_bin_s_cards_in_the_same_flight_total(self):
        lines = board.status_lines([("spark", SPARK_AT_THE_CAP), ("bin", BIN_NINTH)], [], [], set(), TODAY)
        self.assertEqual(lines[:3], [
            "spark — 8 open, 1 problem(s) · trial check 2026-11-02",
            "  ! In flight (spark) holds 9 (#1, #2, #3, #4, #5, #6, #7, #8, bin #19) — its limit is 8: the spark lane finishes one before starting another",
            "  in flight: Discovery P1 (#1) 2 d, Design P2 (#2) 2 d, Build P3 (#3) 2 d, Review P4 (#4) 2 d, Build P5 (#5) 2 d, "
            "Build P6 (#6) 2 d, Review P7 (#7) 2 d, Build P8 (#8) 2 d, bin Build B19 (#19) 2 d"])

    def test_the_status_says_when_the_bin_board_was_not_given(self):
        lines = board.status_lines([("spark", SPARK)], [], [], set(), TODAY)
        self.assertIn("  ! the bin's board could not be read (no bin board was given) — its cards were not counted or checked", lines)
        # gather() says why it set the bin's board aside, and the line carries that cause instead.
        lines = board.status_lines([("spark", SPARK)], [], [], set(), TODAY, bin_why="it holds 25 items, 2 were read")
        self.assertIn("  ! the bin's board could not be read (it holds 25 items, 2 were read) — its cards were not counted or checked", lines)
        both = board.status_lines([("spark", SPARK), ("bin", BIN)], [], [], set(), TODAY)
        self.assertFalse(any("could not be read" in line for line in both))

    def test_the_bin_s_undated_wait_reaches_the_status_and_puts_the_close_at_risk(self):
        undated = board.to_items(project(node(16, "B16 — A wait nobody dated", "Idea", waiting="the PO")))
        lines = board.status_lines([("spark", SPARK), ("bin", undated)], [], [], set(), TODAY)
        self.assertEqual(lines[0], "spark — 5 open, 1 problem(s) · trial check 2026-11-02")
        self.assertIn("  ! bin #16 B16 — A wait nobody dated: waits on the PO since nobody knows — set Waiting since", lines)
        state, _ = board.close_update("x", [("spark", SPARK), ("bin", undated)], set(), TODAY, TODAY)
        self.assertEqual(state, "AT_RISK")

    def test_closes_skip_an_update_made_by_hand_with_no_start_date(self):
        made = {"statusUpdates": {"nodes": [{"startDate": "2026-10-05", "status": "ON_TRACK", "body": "P102a merged\n\nin flight: …"},
                                           {"startDate": None, "status": "AT_RISK", "body": "by hand"}]}}
        self.assertEqual(board.closes_from(made), [(dt.date(2026, 10, 5), "P102a merged")])

    def test_a_day_closed_already_is_refused_with_its_date(self):
        with self.assertRaisesRegex(ValueError, "2026-10-06 is closed already"):
            board.close_update("x", [("spark", SPARK), ("bin", BIN)], {dt.date(2026, 10, 6)}, dt.date(2026, 10, 6), TODAY)

    def test_a_close_is_at_risk_when_the_po_is_waited_on_too_long_or_a_limit_breaks(self):
        state, body = board.close_update("P102c built", [("spark", SPARK), ("bin", BIN)], set(), TODAY, TODAY)
        self.assertEqual(state, "AT_RISK", "B1 has waited 12 days")
        self.assertEqual(body.split("\n\n")[0], "P102c built")
        state, _ = board.close_update("P102c built", [("spark", SPARK)], set(), TODAY, TODAY)
        self.assertEqual(state, "ON_TRACK")

    def test_a_close_is_at_risk_when_a_limit_breaks_even_with_no_one_waiting(self):
        # Build's limit is 5 for spark's session (P730, the PO, 2026-11-09; P978, 2026-11-21; P1037, 2026-11-23): SPARK holds
        # one card in Build, so a fifth is the limit and a sixth breaks it.
        at_the_limit = SPARK + board.to_items(project(*(node(n, "P%d — Proofs" % n, "Build") for n in (27, 29, 30, 33))))
        state, _ = board.close_update("five in Build", [("spark", at_the_limit)], set(), TODAY, TODAY)
        self.assertEqual(state, "ON_TRACK")
        crowded = at_the_limit + board.to_items(project(node(28, "P102e — A discovery skill", "Build")))
        state, _ = board.close_update("six in Build", [("spark", crowded)], set(), TODAY, TODAY)
        self.assertEqual(state, "AT_RISK")

    def test_a_close_is_at_risk_when_the_bin_s_cards_break_the_flight_total(self):
        # The close reads the verdict the status prints (the session-status design: no second rule).
        state, _ = board.close_update("nine in flight", [("spark", SPARK_AT_THE_CAP), ("bin", BIN_NINTH)], set(), TODAY, TODAY)
        self.assertEqual(state, "AT_RISK")
        state, _ = board.close_update("eight in flight", [("spark", SPARK_AT_THE_CAP), ("bin", [])], set(), TODAY, TODAY)
        self.assertEqual(state, "ON_TRACK")

    def test_status_offline_says_why_and_exits_zero(self):
        out = io.StringIO()
        with mock.patch.object(board, "gather", side_effect=RuntimeError("could not resolve host")), contextlib.redirect_stdout(out):
            self.assertEqual(board.main(["status"]), 0)
        # W1: a look that could not be made is could-not-run; `skipped` is a check nobody asked for (P146 council, C4).
        self.assertEqual(without_disk(out.getvalue()), "board: could-not-run — could not resolve host\n")

    def test_the_disk_line_is_there_below_the_limit_and_not_at_it(self):
        self.assertEqual(board.LOW_DISK_BYTES, 10 * 10**9)
        self.assertEqual(board.disk_line(board.LOW_DISK_BYTES - 1).split(" — ")[:2], ["disk: " + board.DISK_LOW, "9.9 GB free, under 10 GB"])
        self.assertEqual(board.disk_line(9_960_000_000).split(" — ")[1], "9.9 GB free, under 10 GB")
        self.assertEqual(board.disk_line(7_900_000_000).split(" — ")[1], "7.9 GB free, under 10 GB")
        self.assertEqual(board.disk_line(0).split(" — ")[1], "0.0 GB free, under 10 GB")
        self.assertIsNone(board.disk_line(board.LOW_DISK_BYTES))
        self.assertEqual(board.DISK_LOW, "low")

    def test_status_lines_end_with_the_disk_line_once_and_without_it_when_there_is_none(self):
        items = [("spark", []), ("bin", [])]
        low = board.disk_line(7_900_000_000)
        with_disk = board.status_lines(items, [], [], set(), TODAY, disk=low)
        self.assertEqual(with_disk[-1], low)
        self.assertEqual([line for line in with_disk if line.startswith("disk:")], [low])
        without = board.status_lines(items, [], [], set(), TODAY)
        self.assertEqual(without, with_disk[:-1])

    def test_a_disk_that_cannot_be_read_is_could_not_run_and_a_real_one_is_not_an_error(self):
        self.assertEqual(board.disk_status(tempfile.mkdtemp() + "/none").split(" — ")[0], "disk: could-not-run")
        line = board.disk_status(tempfile.gettempdir())
        self.assertTrue(line is None or line.split(" — ")[0] == "disk: low", line)

    def test_status_ends_with_the_disk_line_when_the_disk_cannot_be_read_and_still_exits_zero(self):
        out, kept_tempdir, kept_path = io.StringIO(), tempfile.tempdir, os.environ["PATH"]
        no_gh, gone = tempfile.mkdtemp(), tempfile.mkdtemp() + "/none"
        tempfile.tempdir = gone  # a temp folder that is not there: the read fails
        os.environ["PATH"] = no_gh  # no gh: the board lines say could-not-run and the disk line still comes
        try:
            with contextlib.redirect_stdout(out):
                self.assertEqual(board.main(["status"]), 0)
        finally:
            tempfile.tempdir, os.environ["PATH"] = kept_tempdir, kept_path
        lines = out.getvalue().splitlines()
        self.assertEqual([line.split(" — ")[0] for line in lines], ["board: could-not-run", "disk: could-not-run"])

    def test_status_outside_the_named_folders_prints_nothing(self):
        out = io.StringIO()
        with mock.patch.object(board, "gather") as gather, contextlib.redirect_stdout(out):
            self.assertEqual(board.main(["status", "--when-in", tempfile.mkdtemp()]), 0)
        self.assertEqual((out.getvalue(), gather.called), ("", False))

    def test_a_close_that_cannot_read_the_boards_says_could_not_run_posts_nothing_and_fails(self):
        out = io.StringIO()
        logged_out = RuntimeError("gh: To get started with GitHub CLI, please run: gh auth login")
        with mock.patch.object(board, "gather", side_effect=logged_out), mock.patch.object(board, "_gh") as gh, \
                contextlib.redirect_stdout(out):
            self.assertEqual(board.main(["close", "P102c built"]), 1)
        self.assertFalse(gh.called)
        self.assertEqual(out.getvalue(), "board: could-not-run — gh: To get started with GitHub CLI, please run: gh auth login\n")

    def close_from_main(self, inflow, *argv):
        """(exit code, what `close` prints, whether it called gh) over SPARK, gather() handing over `inflow` (P1020)."""
        out = io.StringIO()
        with mock.patch.object(board, "gather", return_value=([("spark", SPARK)], [], [], "P", None, inflow)), \
                mock.patch.object(board, "_gh") as gh, contextlib.redirect_stdout(out):
            done = board.main(["close", *argv])
        return done, out.getvalue(), gh.called

    def test_close_dry_run_posts_nothing(self):
        done, out, posted = self.close_from_main((0, 0), "P102c built", "--dry-run")
        self.assertEqual(done, 0)
        self.assertFalse(posted)
        self.assertIn("dry run", out)

    def test_the_close_ends_with_the_time_it_was_written_stamped_by_the_clock(self):
        done, out, _ = self.close_from_main((0, 0), "P102c built", "--dry-run")  # the printed body is the posted one
        self.assertEqual(done, 0)
        self.assertRegex(out, r"\n\nstamped \d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+0[12]:00\n\(dry run")


class TheFinalReviewTest(unittest.TestCase):
    """The P102c final review: the newest closes, a short read said, offline in seconds, any branch, never a traceback."""

    def test_the_query_reads_the_newest_status_updates(self):
        # GitHub lists status updates newest first, so last:N would read the oldest N (C1).
        self.assertIn("statusUpdates(first:20,orderBy:{field:CREATED_AT,direction:DESC})", board_read.QUERY)

    def test_the_query_reads_each_issue_s_parent_story(self):
        # A task with no parent story is a card of its own (P146): the status must be told whose sub-issue each one is.
        self.assertIn("parent{number closed}", board_read.QUERY)

    def test_a_board_read_short_says_how_many_it_holds(self):
        held = project(node(1, "P1 — x", "Ready"))
        held["items"]["totalCount"] = 130
        self.assertEqual(board.unread("the spark board", held), "the spark board holds 130 items, 1 were read")
        self.assertEqual(board.unread("it", held), "it holds 130 items, 1 were read")
        self.assertIsNone(board.unread("the spark board", project(node(1, "P1 — x", "Ready"))))

    def test_a_silent_network_gives_up_on_the_status_in_seconds(self):
        out = io.StringIO()
        stalled = subprocess.TimeoutExpired(["gh"], board.STATUS_TIMEOUT)
        with mock.patch.object(board.subprocess, "run", side_effect=stalled) as run, contextlib.redirect_stdout(out):
            self.assertEqual(board.main(["status"]), 0)
        self.assertEqual(run.call_args.kwargs["timeout"], board.STATUS_TIMEOUT)
        self.assertLessEqual(board.STATUS_TIMEOUT, 10)
        self.assertEqual(without_disk(out.getvalue()),
                         "board: could-not-run — gh did not answer in %d s\n" % board.STATUS_TIMEOUT)

    def test_working_days_are_commits_on_any_branch_in_the_named_folders(self):
        root = Path(tempfile.mkdtemp())
        own = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}

        def git(*args, when=None):
            dated = {"GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when} if when else {}
            subprocess.run(["git", "-C", str(root), "-c", "user.email=t@t", "-c", "user.name=t", *args],
                           check=True, capture_output=True, env=dict(own, **dated))
        git("init", "-q")
        git("commit", "-q", "--allow-empty", "-m", "before", when="2026-09-20T12:00:00")
        # A date alone means "this time of day" to git, so a commit in the first minute of the first day was lost.
        git("commit", "-q", "--allow-empty", "-m", "first minute of the first day", when="2026-10-01T00:00:30")
        git("commit", "-q", "--allow-empty", "-m", "on main", when="2026-10-03T12:00:00")
        git("checkout", "-q", "-b", "work")
        git("commit", "-q", "--allow-empty", "-m", "on a branch only", when="2026-10-05T12:00:00")
        git("checkout", "-q", "-")
        # A hook's GIT_DIR must not steer the read to another repository (the P105 leak).
        with mock.patch.dict(os.environ, {"GIT_DIR": tempfile.mkdtemp()}):
            days = board.work_days([str(root), tempfile.mkdtemp()], dt.date(2026, 10, 1))
        self.assertEqual(days, {dt.date(2026, 10, 1), dt.date(2026, 10, 3), dt.date(2026, 10, 5)})

    def test_status_says_could_not_run_whatever_breaks(self):
        out = io.StringIO()
        with mock.patch.object(board, "gather", return_value=([("spark", SPARK)], [], [], "P", None, (0, 0))), \
                mock.patch.object(board, "status_lines", side_effect=AttributeError("'NoneType' object has no attribute 'get'")), \
                contextlib.redirect_stdout(out):
            self.assertEqual(board.main(["status"]), 0)
        self.assertEqual(without_disk(out.getvalue()), "board: could-not-run — 'NoneType' object has no attribute 'get'\n")


class TheWholeBoardTest(unittest.TestCase):
    """
    P168 (#106): the status reads the whole board. GitHub hands a project's items over 100 a page, so the query pages
    with `after` until the last page, and a board whose pages held fewer items than it says it holds is could-not-run —
    the verdict line, never "the limits hold" over part of a board (W1). The numbers are written out here (W2).
    """

    def paged_gh(self, held, says=None, bin_cards=(), bin_says=None):
        """
        A gh whose spark board (number 2) holds `held` cards in Idea and the bin's (number 1) `bin_cards`, handed over
        100 a page with the cursor the next page is asked `after`; `says` and `bin_says` are the totalCounts it claims
        when those are not the cards it holds. Returns it with every (project number, after) it was asked. Pull
        requests: none.
        """
        asked = []
        boards = {2: ([node(n, "P%d — x" % n, "Idea") for n in range(1, held + 1)], says), 1: (list(bin_cards), bin_says)}

        def gh(*args, timeout=None):
            if "graphql" not in args:
                return []
            number = int(next(a for a in args if a.startswith("number=")).split("=")[1])
            after = next((a.split("=", 1)[1] for a in args if a.startswith("after=")), None)
            asked.append((number, after))
            held_here, claimed = boards[number]
            start = int(after) if after else 0
            items = {"totalCount": len(held_here) if claimed is None else claimed, "nodes": held_here[start:start + 100],
                     "pageInfo": {"hasNextPage": start + 100 < len(held_here), "endCursor": str(start + 100)}}
            return {"data": {"user": {"projectV2": {"id": "P", "items": items, "statusUpdates": {"nodes": []}}}}}
        return gh, asked

    def test_a_page_that_never_ends_is_turned_fifty_times_and_the_board_is_said_short(self):
        # GitHub could answer an empty page whose hasNextPage stays true: the status turns 50 pages, no more, and says
        # the two numbers — a session start never hangs on it.
        asked = []

        def gh(*args, timeout=None):
            if "graphql" not in args:
                return []
            asked.append(args)
            if len(asked) > 60:
                raise AssertionError("the page loop did not stop")
            items = {"totalCount": 130, "nodes": [], "pageInfo": {"hasNextPage": True, "endCursor": "x"}}
            return {"data": {"user": {"projectV2": {"id": "P", "items": items, "statusUpdates": {"nodes": []}}}}}
        out = io.StringIO()
        with mock.patch.object(board, "_gh", gh), contextlib.redirect_stdout(out):
            self.assertEqual(board.main(["status"]), 0)
        self.assertEqual(without_disk(out.getvalue()), "board: could-not-run — the spark board holds 130 items, 0 were read\n")
        self.assertEqual(len(asked), 50)

    def test_the_bin_s_board_read_in_part_is_set_aside_with_its_cause_and_spark_is_judged_alone(self):
        # The gate's convention for the bin's failing (check_backlog.fetch), read by the status too: spark's cards are
        # counted alone and the bin's unread line says why, in the gate's words.
        gh, asked = self.paged_gh(101, bin_cards=[node(19, "B19 — e", "Build"), node(20, "B20 — f", "Build")], bin_says=25)
        with mock.patch.object(board, "_gh", gh):
            boards, _, _, _, bin_why, _ = board.gather()
        self.assertEqual(([name for name, _ in boards], bin_why), (["spark"], "it holds 25 items, 2 were read"))
        code, printed = self.run_main(gh, "status")
        self.assertEqual(code, 0)
        lines = printed.splitlines()
        self.assertEqual(lines[:2], [
            "spark — 101 open, the limits hold · trial check 2026-11-02",
            "  ! the bin's board could not be read (it holds 25 items, 2 were read) — its cards were not counted or checked"])
        self.assertIn("  in flight: nothing", lines)  # P1838: the status view's lines (new, last walked) come before it

    def test_the_query_pages_the_items(self):
        self.assertIn("items(first:100,after:$after){totalCount pageInfo{hasNextPage endCursor}", board_read.QUERY)
        self.assertIn("$after:String", board_read.QUERY)

    def test_a_board_of_101_items_is_read_whole_in_two_pages(self):
        gh, asked = self.paged_gh(101)
        with mock.patch.object(board, "_gh", gh):
            boards, _, _, _, _, _ = board.gather()
        self.assertEqual(len(dict(boards)["spark"]), 101)
        self.assertEqual([after for number, after in asked if number == 2], [None, "100"])

    def test_a_board_of_501_items_is_read_whole_in_six_pages_and_the_bin_s_in_one(self):
        gh, asked = self.paged_gh(501)
        with mock.patch.object(board, "_gh", gh):
            boards, _, _, _, _, _ = board.gather()
        self.assertEqual(len(dict(boards)["spark"]), 501)
        self.assertEqual([after for number, after in asked if number == 2], [None, "100", "200", "300", "400", "500"])
        self.assertEqual([after for number, after in asked if number == 1], [None])

    def test_the_status_counts_the_whole_board_as_open(self):
        gh, _ = self.paged_gh(101)
        code, printed = self.run_main(gh, "status")
        self.assertEqual((code, printed.splitlines()[0]), (0, "spark — 101 open, the limits hold · trial check 2026-11-02"))

    def test_a_board_whose_pages_held_fewer_than_it_holds_is_could_not_run_not_the_limits(self):
        # The last page came and 130 were promised: nothing of what was read is judged, and the status says the two numbers.
        gh, _ = self.paged_gh(1, says=130)
        self.assertEqual(self.run_main(gh, "status"),
                         (0, "board: could-not-run — the spark board holds 130 items, 1 were read\n"))

    def test_a_close_over_a_board_read_in_part_is_could_not_run_and_posts_nothing(self):
        gh, asked = self.paged_gh(1, says=130)
        self.assertEqual(self.run_main(gh, "close", "x"),
                         (1, "board: could-not-run — the spark board holds 130 items, 1 were read\n"))
        self.assertEqual(len(asked), 1)

    @staticmethod
    def costing(gh, cost=1):
        """
        `gh`'s answers as GitHub gives them: a copy with rateLimit (the `cost` of the call, 3,997 of 5,000 left) added
        only when the query asked for it, as GitHub answers it.
        """
        def ask(*args, **kwargs):
            answer = gh(*args, **kwargs)
            if "graphql" in args and isinstance(answer, dict) and any("rateLimit" in a for a in args):
                answer = {**answer, "data": {**answer["data"], "rateLimit": {"cost": cost, "remaining": 3997, "limit": 5000}}}
            return answer
        return ask

    def run_main(self, ask, *argv):
        """(exit code, what board.main(argv) printed without the disk line), the boards read through `ask`."""
        out = io.StringIO()
        with mock.patch.object(board, "_gh", ask), mock.patch.object(board, "work_days", return_value=set()), \
                contextlib.redirect_stdout(out):
            return board.main(list(argv)), without_disk(out.getvalue())

    def test_the_status_says_what_the_read_cost_and_says_nothing_when_no_answer_carried_a_cost(self):
        gh, _ = self.paged_gh(101)
        for ask, said in ((self.costing(gh), ["  board: the board read cost 3 GraphQL points in 3 calls; 3,997 of 5,000 left this hour"]),
                          (gh, [])):
            code, printed = self.run_main(ask, "status")
            self.assertEqual((code, [line for line in printed.splitlines() if "GraphQL points" in line]), (0, said))

    def test_a_status_appends_one_line_to_the_read_log(self):
        # P2031: the log says who spends the points; a run that asked nothing with a cost writes none.
        log = board_read.cache_home() / board_read.READ_LOG
        before = len(log.read_text().splitlines()) if log.exists() else 0
        gh, _ = self.paged_gh(101)
        self.run_main(self.costing(gh), "status")
        lines = log.read_text().splitlines()
        self.assertEqual((len(lines) - before, json.loads(lines[-1])["calls"]), (1, 3))

    def test_the_status_counts_the_inflow_s_query_in_its_cost(self):
        gh, _ = self.paged_gh(101)
        ask = self.costing(lambda *args, **kwargs: INFLOW_ANSWER if "query=" + board.INFLOW in args else gh(*args, **kwargs))
        code, printed = self.run_main(ask, "status")
        self.assertEqual(code, 0)
        self.assertIn("  board: the board read cost 4 GraphQL points in 4 calls; 3,997 of 5,000 left this hour", printed)

    def test_a_status_that_could_not_run_and_a_close_that_could_not_run_say_their_cost_too(self):
        gh, _ = self.paged_gh(1, says=130)
        for argv in (["status"], ["close", "x"]):
            self.assertEqual(self.run_main(self.costing(gh), *argv)[1],
                             "board: could-not-run — the spark board holds 130 items, 1 were read\n"
                             "  board: the board read cost 1 GraphQL points in 1 calls; 3,997 of 5,000 left this hour\n")


def unstaged(number, title):
    """A board item in GitHub's "No status" column: a new item, whose field values carry no Status at all."""
    card = node(number, title, "Idea")
    card["status"] = None
    return card


class TheSavedBoardTest(unittest.TestCase):
    """
    P2031: board.py reads a board through the saved read, and the push gate never does (W6). Each test has its own cache folder
    and the setting on, 120 s; the other tests of this module have it off (setUpModule).
    """

    def setUp(self):
        env = mock.patch.dict(os.environ, {"XDG_CACHE_HOME": tempfile.mkdtemp(), board_read.SETTING: "120"})
        env.start()
        self.addCleanup(env.stop)
        self.whole = TheWholeBoardTest()
        gh, self.asked = self.whole.paged_gh(3)
        self.gh = TheWholeBoardTest.costing(lambda *a, **k: INFLOW_ANSWER if "query=" + board.INFLOW in a else gh(*a, **k))

    def status(self):
        return self.whole.run_main(self.gh, "status")

    def test_a_second_status_within_the_time_asks_each_board_once_and_says_it_is_from_the_saved_read(self):
        first = self.status()
        second = self.status()
        self.assertEqual(self.asked, [(2, None), (1, None)])
        self.assertEqual(first[1].splitlines()[-1], "  board: the board read cost 3 GraphQL points in 3 calls; 3,997 of 5,000 left this hour")
        self.assertRegex(second[1].splitlines()[-1], r"^  board: the board read cost 1 GraphQL points in 1 calls; 3,997 of 5,000 "
                                                     r"left this hour; spark's board from the saved read, \d+ s old$")

    def test_the_push_gate_asks_every_page_fresh_after_a_status_saved_it(self):
        self.status()
        gate, gate_asked = self.whole.paged_gh(3)

        def gate_gh(*args):
            if "query=" + board_read.PROJECTS in args:
                return {"data": {"user": {"projectsV2": {"nodes": [{"number": 2, "title": "spark"}, {"number": 1, "title": "the bin"}]}}}}
            return gate(*args)
        kept = board.check_backlog._gh
        board.check_backlog._gh = gate_gh
        self.addCleanup(setattr, board.check_backlog, "_gh", kept)
        self.assertEqual(board.check_backlog._gate()[0], 0)
        self.assertEqual(gate_asked, [(2, None), (1, None)])  # the gate read both boards though a saved read was there
        self.assertEqual(len(list((board_read.cache_home() / board_read.FOLDER).glob("board-*.json"))), 2)

    def test_a_status_whose_saved_read_is_stale_reads_fresh(self):
        self.status()
        saved = board_read.cache_home() / board_read.FOLDER / "board-2.json"
        old = json.loads(saved.read_text())
        saved.write_text(json.dumps(dict(old, started=old["started"] - 500)))
        self.status()
        self.assertEqual(self.asked, [(2, None), (1, None), (2, None)])

    def test_a_posted_close_drops_the_saved_read_and_a_dry_run_one_keeps_it(self):
        posts = []
        base = self.gh
        self.gh = lambda *a, **k: (posts.append(a) or {"data": {}}) if "query=" + board.POST in a else base(*a, **k)
        self.status()
        self.assertEqual(self.whole.run_main(self.gh, "close", "x", "--dry-run")[0], 0)
        self.assertEqual((len(self.asked), posts), (2, []))  # the dry run read the saved board and kept it
        self.assertEqual(self.whole.run_main(self.gh, "close", "x")[0], 0)
        self.assertEqual(len(posts), 1)
        self.status()
        self.assertEqual(len(self.asked), 4)  # the post dropped it: both boards read again


    def test_a_close_whose_post_raised_still_drops_the_saved_read(self):
        # R3: a POST that landed and timed out raises; a retry within the time must read the posted close, not the saved one.
        def timing_out(*args, **kwargs):
            if "query=" + board.POST in args:
                raise RuntimeError("timed out")
            return self.gh(*args, **kwargs)
        self.status()
        self.assertTrue(list((board_read.cache_home() / board_read.FOLDER).glob("board-*.json")))
        with self.assertRaises(RuntimeError):
            self.whole.run_main(timing_out, "close", "x")
        self.assertEqual(list((board_read.cache_home() / board_read.FOLDER).glob("board-*.json")), [])

    def test_the_saved_board_and_the_read_log_are_private_files(self):
        # R5: they hold issue bodies and the command line: 0600, in folders only the person enters.
        self.status()
        saved = board_read.cache_home() / board_read.FOLDER / "board-2.json"
        log = board_read.cache_home() / board_read.READ_LOG
        self.assertEqual([oct(path.stat().st_mode & 0o777) for path in (saved, log)], ["0o600", "0o600"])

    def listed(self, ask=None):
        """(exit code, stdout, stderr) of `board.py list --json`, the boards read through `ask` (default: this test's gh)."""
        err, out, kept = io.StringIO(), io.StringIO(), board._gh
        board._gh = ask or self.gh  # T2: a test file adds no mock.patch
        self.addCleanup(setattr, board, "_gh", kept)
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
            return board.main(["list", "--json"]), out.getvalue(), err.getvalue()

    def test_a_list_after_a_status_asks_no_board_and_says_on_stderr_that_it_is_from_the_saved_read(self):
        self.status()
        code, out, err = self.listed()
        self.assertEqual((code, self.asked), (0, [(2, None), (1, None)]))  # the boards were asked once, by the status
        self.assertRegex(err, r"^board: spark's board from the saved read, \d+ s old\n$")
        self.assertEqual(sorted(json.loads(out)), ["bin", "spark"])

    def test_the_list_prints_the_json_alone_with_each_card_s_fields_and_no_body(self):
        code, out, err = self.listed()
        cards = json.loads(out)["spark"]
        self.assertEqual((code, [c["content"]["number"] for c in cards], cards[0]["status"], cards[0]["slice"]), (0, [1, 2, 3], "Idea", "team tools"))
        self.assertEqual(sorted(cards[0]["content"]), ["closed", "created", "number", "repo", "state_reason", "title"])
        self.assertRegex(err, r"^  board: the board read cost 2 GraphQL points in 2 calls; 3,997 of 5,000 left this hour\n$")
        self.assertEqual(json.loads(out)["bin"], [])

    def test_a_spark_board_read_in_part_is_could_not_run_on_stderr_with_no_json(self):
        gh, _ = self.whole.paged_gh(3, says=130)
        code, out, err = self.listed(gh)
        self.assertEqual((code, out, err), (1, "", "board: could-not-run — the spark board holds 130 items, 3 were read\n"))

    def test_the_bin_read_in_part_is_left_out_with_its_reason_on_stderr(self):
        gh, _ = self.whole.paged_gh(2, bin_cards=[node(19, "B19 — e", "Build")], bin_says=25)
        code, out, err = self.listed(gh)
        self.assertEqual((code, sorted(json.loads(out)), err), (0, ["spark"], "board: the bin board is left out — it holds 25 items, 1 were read\n"))

    def test_a_bin_with_no_status_on_any_card_is_left_out_with_its_reason(self):
        gh, _ = self.whole.paged_gh(2, bin_cards=[unstaged(19, "B19 — e")])
        code, out, err = self.listed(gh)
        self.assertEqual((code, sorted(json.loads(out)), err), (0, ["spark"], "board: the bin board is left out — no card of its 1 has a Status\n"))


class TheStageTest(unittest.TestCase):
    """
    P167 (#105): the status reads where a card stands by the gate's one rule (check_backlog.stage_of). A card in a stage
    the gate does not know makes the status, and the close, could-not-run naming it — the verdict is never "the limits
    hold" over a board whose shape was not understood. A card with no Status is Idea: open, in no stage, and said in a line.
    """

    def test_a_card_in_a_stage_the_gate_does_not_know_makes_the_status_could_not_run_naming_it(self):
        items = board.to_items(project(node(1, "P1 — a", "Build"), node(7, "P7 — b", "Doing")))
        out = io.StringIO()
        with mock.patch.object(board, "gather", return_value=([("spark", items), ("bin", [])], [], [], "P", None, (0, 0))), \
                contextlib.redirect_stdout(out):
            self.assertEqual(board.main(["status"]), 0)
        self.assertEqual(without_disk(out.getvalue()), 'board: could-not-run — #7 P7 — b is in a stage the gate does not know: "Doing"\n')

    def test_a_bin_card_in_an_unknown_stage_is_named_by_its_board(self):
        bin_items = board.to_items(project(node(19, "B19 — e", "Doing")))
        with self.assertRaisesRegex(board.check_backlog.UnknownStage, '^bin #19 B19 — e is in a stage the gate does not know: "Doing"$'):
            board.status_lines([("spark", SPARK), ("bin", bin_items)], [], [], set(), TODAY)

    def test_a_close_over_a_card_in_an_unknown_stage_is_could_not_run_and_posts_nothing(self):
        items = board.to_items(project(node(7, "P7 — b", "Doing")))
        out = io.StringIO()
        with mock.patch.object(board, "gather", return_value=([("spark", items), ("bin", [])], [], [], "P", None, (0, 0))), \
                mock.patch.object(board, "_gh") as gh, contextlib.redirect_stdout(out):
            self.assertEqual(board.main(["close", "x"]), 1)
        self.assertFalse(gh.called)
        self.assertEqual(out.getvalue(), 'board: could-not-run — #7 P7 — b is in a stage the gate does not know: "Doing"\n')

    def test_cards_with_no_stage_are_open_in_no_stage_and_said(self):
        items = board.to_items(project(node(1, "P1 — a", "Build"), unstaged(2, "P2 — b"), unstaged(5, "P5 — c")))
        self.assertEqual([i.get("status") for i in items], ["Build", None, None])
        lines = board.status_lines([("spark", items), ("bin", board.to_items(project(unstaged(20, "B20 — d"), node(21, "B21 — e", "Idea"))))],
                                   [], [], set(), TODAY)
        self.assertEqual(lines[:3], ["spark — 3 open, the limits hold · trial check 2026-11-02",
                                     "  ! 3 card(s) have no stage: #2, #5, bin #20",
                                     "  in flight: Build P1 (#1) 2 d"])

    def test_a_board_whose_every_card_has_no_stage_is_could_not_run_naming_the_shape(self):
        items = board.to_items(project(unstaged(2, "P2 — b"), unstaged(5, "P5 — c")))
        out = io.StringIO()
        with mock.patch.object(board, "gather", return_value=([("spark", items), ("bin", [])], [], [], "P", None, (0, 0))), \
                contextlib.redirect_stdout(out):
            self.assertEqual(board.main(["status"]), 0)
        self.assertEqual(without_disk(out.getvalue()), "board: could-not-run — no card of the 2 on the spark board has a Status — the field's keys may "
                                         "have changed, or every card is new\n")

    def test_the_bin_s_board_with_no_status_on_any_card_is_set_aside_by_gather_and_said(self):
        # The gate's convention for the bin's failing, read by the status too: the bin's unread line with its cause.
        gh, _ = TheWholeBoardTest.paged_gh(self, 1, bin_cards=[unstaged(20, "B20 — d"), unstaged(21, "B21 — e")])
        with mock.patch.object(board, "_gh", gh):
            boards, _, _, _, bin_why, _ = board.gather()
        self.assertEqual(([name for name, _ in boards], bin_why), (["spark"], "no card of its 2 has a Status"))
        out = io.StringIO()
        with mock.patch.object(board, "_gh", gh), mock.patch.object(board, "work_days", return_value=set()), \
                contextlib.redirect_stdout(out):
            self.assertEqual(board.main(["status"]), 0)
        self.assertEqual(without_disk(out.getvalue()).splitlines()[:2], [
            "spark — 1 open, the limits hold · trial check 2026-11-02",
            "  ! the bin's board could not be read (no card of its 2 has a Status) — its cards were not counted or checked"])

    def test_a_board_with_every_card_staged_says_nothing_of_stages(self):
        lines = board.status_lines([("spark", SPARK), ("bin", BIN)], [], [], set(), TODAY)
        self.assertEqual([line for line in lines if "no stage" in line], [])


# The real file's order (the refuter, round 2): R1, then R2 to R4 on one date with R4 before R3, as the real file puts
# R8 before R7, then the newest, R11, before R10.
RETROS = """# Retrospectives

## R1 — 2026-09-25, on the two days before the team existed

## R2 — 2026-09-29, on the cold test

## R4 — 2026-09-29, night, on Sprint 4

## R3 — 2026-09-29, evening, on the audit sprint

## R11 — 2026-11-22, on 33 days after R10

## R10 — 2026-10-20, on two days after R9
"""
INFLOW_ANSWER = {"data": {"filed": {"issueCount": 192}, "closed": {"issueCount": 100}}}
#: 00:30 in Prague on New Year's Day is still the old year in UTC.
PRAGUE_NEW_YEAR = dt.datetime(2026, 1, 1, 0, 30, tzinfo=dt.timezone(dt.timedelta(hours=1)))


class TheInflowAndRetroTest(unittest.TestCase):
    """
    P1020 (#1487): the status and the day close print the inflow ("filed in 7 days: N, closed: M") and the retro's age
    ("last retro: R11, D days ago"). The close is at risk when N is larger than M or D is larger than 7. A look not made
    is could-not-run and slips (W1). No test calls the real gh: gather() and inflow_counts() take the gh to ask, and
    the tests that drive main() reuse the helpers that patch gather() (T2: a test file adds no mock.patch).
    """

    def boards_gh(self, inflow_answer, says=None):
        """A gh with spark's board of one card and an empty bin, which answers the inflow's query with `inflow_answer`."""
        gh, pages = TheWholeBoardTest.paged_gh(self, 1, says=says)
        inflows = []

        def ask(*args, timeout=None):
            if "query=" + board.INFLOW in args:
                inflows.append((len(pages), args))
                if isinstance(inflow_answer, Exception):
                    raise inflow_answer
                return inflow_answer
            return gh(*args)
        return ask, inflows

    def test_more_filed_than_closed_slips_and_as_many_or_fewer_does_not(self):
        retro = ("R11", TODAY)
        self.assertEqual(board.inflow_and_retro_lines((192, 100), retro, TODAY)[0], ("filed in 7 days: 192, closed: 100", True))
        self.assertEqual(board.inflow_and_retro_lines((100, 100), retro, TODAY)[0], ("filed in 7 days: 100, closed: 100", False))
        self.assertEqual(board.inflow_and_retro_lines((100, 192), retro, TODAY)[0], ("filed in 7 days: 100, closed: 192", False))

    def test_a_retro_seven_days_old_does_not_slip_eight_does_and_one_dated_tomorrow_does_not(self):
        def said(days):
            return board.inflow_and_retro_lines((0, 0), ("R11", TODAY - dt.timedelta(days=days)), TODAY)[1]
        self.assertEqual(said(7), ("last retro: R11, 7 days ago", False))
        self.assertEqual(said(8), ("last retro: R11, 8 days ago", True))
        self.assertEqual(said(-1), ("last retro: R11, -1 days ago", False))
        self.assertEqual(board.RETRO_DAYS, 7)

    def test_an_inflow_or_a_retro_not_read_is_could_not_run_with_its_cause_and_slips(self):
        said = board.inflow_and_retro_lines("gh did not answer in 8 s", "no retro heading", TODAY)
        self.assertEqual(said, [("filed in 7 days: could-not-run — gh did not answer in 8 s", True),
                                ("last retro: could-not-run — no retro heading", True)])

    def test_the_newest_retro_is_found_by_its_date_and_a_tie_by_its_number(self):
        self.assertEqual(board.last_retro(RETROS), ("R11", dt.date(2026, 11, 22)))
        # R2 to R4 share a date: the highest number wins, wherever it stands in the file.
        early = RETROS.split("## R11")[0]
        self.assertEqual(board.last_retro(early), ("R4", dt.date(2026, 9, 29)))
        self.assertIsNone(board.last_retro("# Retrospectives\n\nNo retro yet.\n"))

    def test_the_shipped_retrospectives_give_r11_or_a_later_retro(self):
        name, date = board.read_retro()
        self.assertGreaterEqual((date, int(name[1:])), (dt.date(2026, 11, 22), 11))

    def test_a_retro_file_missing_or_with_no_heading_gives_its_cause(self):
        folder = Path(tempfile.mkdtemp())
        self.assertEqual(board.read_retro(folder / "RETROS.md"), "RETROS.md: No such file or directory")
        (folder / "RETROS.md").write_text("# Retrospectives\n", encoding="utf-8")
        self.assertEqual(board.read_retro(folder / "RETROS.md"), "no heading '## R<n> — <date>' in RETROS.md")

    def test_a_retro_heading_with_no_real_date_or_a_file_that_is_no_utf_8_gives_its_cause(self):
        # The PR review (P1020): a typo in one heading must not lose the board's lines or end the close in a traceback.
        folder = Path(tempfile.mkdtemp())
        (folder / "RETROS.md").write_text("## R12 — 2026-11-31, on a typo\n", encoding="utf-8")
        self.assertEqual(board.read_retro(folder / "RETROS.md"), "RETROS.md: day is out of range for month")
        (folder / "RETROS.md").write_bytes(b"## R12 \xff\n")
        self.assertTrue(board.read_retro(folder / "RETROS.md").startswith("RETROS.md: 'utf-8' codec can't decode"))

    def test_the_close_refuses_over_a_retro_not_read_alone_and_over_an_inflow_not_read_alone(self):
        self.assertEqual(board.not_made(board.inflow_and_retro_lines((1, 2), "no heading", TODAY)),
                         ["last retro: could-not-run — no heading"])
        self.assertEqual(board.not_made(board.inflow_and_retro_lines("gh failed", ("R11", TODAY), TODAY)),
                         ["filed in 7 days: could-not-run — gh failed"])
        self.assertEqual(board.not_made(board.inflow_and_retro_lines((1, 2), ("R11", TODAY), TODAY)), [])

    def test_the_inflow_asks_one_query_with_both_searches_over_seven_days(self):
        asked = []

        def ask(*args):
            asked.append(args)
            return INFLOW_ANSWER
        self.assertEqual(board.inflow_counts(dt.date(2026, 11, 22), ask), (192, 100))
        self.assertEqual(len(asked), 1)
        self.assertIn("filed=repo:xmejkal/spark is:issue created:2026-11-16..2026-11-22", asked[0])
        self.assertIn("closed=repo:xmejkal/spark is:issue closed:2026-11-16..2026-11-22", asked[0])

    def test_an_inflow_that_cannot_be_read_is_unreadable_with_its_cause(self):
        def refused(*args):
            raise RuntimeError("gh: HTTP 502")
        with self.assertRaisesRegex(board_read.Unreadable, "^gh: HTTP 502$"):
            board.inflow_counts(TODAY, refused)
        with self.assertRaisesRegex(board_read.Unreadable, "^TypeError$"):
            board.inflow_counts(TODAY, lambda *args: {"data": {"filed": None}})

    def test_the_utc_date_of_a_prague_time_after_midnight_is_the_day_before(self):
        self.assertEqual(board.utc_today(PRAGUE_NEW_YEAR), dt.date(2025, 12, 31))

    def test_gather_asks_the_inflow_last_over_the_utc_date_and_hands_it_over(self):
        ask, inflows = self.boards_gh(INFLOW_ANSWER)
        gathered = board.gather(ask=ask, now=PRAGUE_NEW_YEAR)
        self.assertEqual(gathered[5], (192, 100))
        self.assertEqual(len(inflows), 1)
        pages_before, args = inflows[0]
        self.assertEqual(pages_before, 2, "both boards were read before the inflow was asked")
        self.assertIn("closed=repo:xmejkal/spark is:issue closed:2025-12-25..2025-12-31", args)

    def test_gather_hands_over_the_cause_of_an_inflow_not_read_and_still_the_boards(self):
        ask, _ = self.boards_gh(StopIteration())
        gathered = board.gather(ask=ask)
        self.assertEqual((len(dict(gathered[0])["spark"]), gathered[5]), (1, "StopIteration"))

    def test_a_board_not_read_asks_no_inflow(self):
        ask, inflows = self.boards_gh(INFLOW_ANSWER, says=130)
        with self.assertRaisesRegex(RuntimeError, "holds 130 items, 1 were read"):
            board.gather(ask=ask)
        self.assertEqual(inflows, [])

    def test_the_two_lines_come_after_the_missing_close_and_before_the_disk_line_marked_when_they_slip(self):
        said = board.inflow_and_retro_lines((192, 100), ("R11", TODAY), TODAY)
        low = board.disk_line(7_900_000_000)
        lines = board.status_lines([("spark", SPARK), ("bin", BIN)], [], [(dt.date(2026, 10, 5), "closed")],
                                   {dt.date(2026, 10, 6)}, TODAY, disk=low, inflow_and_retro=said)
        self.assertEqual(lines[-4:], ["  ! the day of 2026-10-06 has no close — write it first",
                                      "  ! filed in 7 days: 192, closed: 100", "  last retro: R11, 0 days ago", low])

    def test_the_two_lines_print_with_no_close_on_the_board(self):
        said = board.inflow_and_retro_lines((1, 2), ("R11", TODAY), TODAY)
        lines = board.status_lines([("spark", SPARK), ("bin", BIN)], [], [], set(), TODAY, inflow_and_retro=said)
        self.assertEqual(lines[-2:], ["  filed in 7 days: 1, closed: 2", "  last retro: R11, 0 days ago"])

    def test_the_close_is_at_risk_on_either_slip_alone_and_on_track_on_neither(self):
        def close(inflow, retro_days):
            said = board.inflow_and_retro_lines(inflow, ("R11", TODAY - dt.timedelta(days=retro_days)), TODAY)
            return board.close_update("x", [("spark", SPARK)], set(), TODAY, TODAY, inflow_and_retro=said)
        self.assertEqual(close((192, 100), 0)[0], "AT_RISK")
        self.assertEqual(close((100, 192), 8)[0], "AT_RISK")
        state, body = close((100, 192), 7)
        self.assertEqual(state, "ON_TRACK")
        self.assertEqual(body.split("\n\n")[3:], ["filed in 7 days: 100, closed: 192", "last retro: R11, 7 days ago"])

    def test_the_status_prints_the_inflow_and_the_shipped_retro(self):
        lines, _ = TheCoreTest.status_from_main(self, SPARK, [], set(), inflow=(3, 4))
        self.assertIn("  filed in 7 days: 3, closed: 4", lines)
        self.assertTrue(any(line.lstrip(" !").startswith("last retro: R") for line in lines))

    def test_an_inflow_not_read_still_prints_the_board_and_says_could_not_run_marked(self):
        lines, _ = TheCoreTest.status_from_main(self, SPARK, [], set(), inflow="gh did not answer in 8 s")
        self.assertEqual(lines[0], "spark — 5 open, the limits hold · trial check 2026-11-02")
        self.assertIn("  ! filed in 7 days: could-not-run — gh did not answer in 8 s", lines)

    def test_a_close_over_an_inflow_not_read_says_could_not_run_posts_nothing_and_fails(self):
        done, out, posted = TheCoreTest.close_from_main(self, "gh: HTTP 502", "P1020 built")
        self.assertEqual((done, out, posted), (1, "filed in 7 days: could-not-run — gh: HTTP 502\n", False))

    def test_a_close_carries_the_two_lines_and_is_at_risk_on_their_slip(self):
        done, out, posted = TheCoreTest.close_from_main(self, (192, 100), "P1020 built", "--dry-run")
        self.assertEqual((done, posted), (0, False))
        self.assertIn("(AT_RISK)", out)
        self.assertIn("filed in 7 days: 192, closed: 100", out)


def card(number, status, waiting=None, since=None, slice_="team tools", needed=True, repo="spark"):
    """A board item with its own item id, PVTI_<number>, as board_read.QUERY answers it (P1021)."""
    item = node(number, "P%d — c%d" % (number, number), status, waiting=waiting, since=since, slice_=slice_)
    item["id"] = "PVTI_%d" % number
    item["content"]["repository"]["name"] = repo
    if not needed:
        item["content"]["body"] = "### Value proven by\n\nx\n"
    return item


def boards_of(*spark_cards, bin_cards=()):
    return [("spark", board.to_items(project(*spark_cards))), ("bin", board.to_items(project(*bin_cards)))]


#: The project's fields as read_fields() gives them: each by its name, with its id and its options by name.
MOVE_FIELDS = {"Status": {"id": "F_STATUS", "options": {stage: "O_" + stage for stage in board.check_backlog.STAGES}},
               "Waiting on": {"id": "F_ON", "options": {"the PO": "O_PO", "hardware": "O_HW", "outside": "O_OUT"}},
               "Waiting since": {"id": "F_SINCE", "options": {}}}
MOVE_DAY = dt.date(2026, 11, 23)


class FakeWrites:
    """A gh that takes the move's writes: each call is kept, and each answer is the next of `answers` (default: no errors)."""

    def __init__(self, *answers):
        self.calls, self.answers = [], list(answers)

    def __call__(self, *args):
        self.calls.append(" ".join(args))
        answer = self.answers.pop(0) if self.answers else {"data": {}}
        if isinstance(answer, Exception):
            raise answer
        return answer


class TheStageAgeTest(unittest.TestCase):
    """P1750 (R12.3): a Discovery or Design card more than 7 days in its stage is named in one line marked '!'."""

    def aged(self, number, title, status, days, **kwargs):
        changed = (TODAY - dt.timedelta(days=days)).isoformat() + "T10:00:00Z"
        return node(number, title, status, changed=changed, **kwargs)

    def test_a_discovery_or_design_card_over_seven_days_is_named_and_one_at_seven_is_not(self):
        items = board.to_items(project(
            self.aged(1, "P1 — a", "Discovery", 8), self.aged(2, "P2 — b", "Design", 7),
            self.aged(3, "P3 — c", "Build", 30), self.aged(4, "P4 — d", "Discovery", 30, labels=("epic",)),
            self.aged(5, "P5 — e", "Design", 8)))
        self.assertEqual(board.too_long_in_stage(items, TODAY), ["Discovery P1 (#1) 8 d", "Design P5 (#5) 8 d"])

    def test_the_status_warns_in_one_line_after_the_flight_and_not_at_all_when_none_is_old(self):
        spark = board.to_items(project(self.aged(1, "P1 — a", "Discovery", 9, waiting="the PO", since="2026-10-06"),
                                       self.aged(2, "P2 — b", "Design", 3)))
        binned = board.to_items(project(self.aged(7, "B7 — x", "Design", 8)))
        lines = board.status_lines([("spark", spark), ("bin", binned)], [], [], set(), TODAY)
        at = next(n for n, line in enumerate(lines) if line.startswith("  in flight: "))
        self.assertEqual(lines[at + 1], "  ! over 7 days in Discovery or Design — finish, split or send back with its why "
                                        "(R12.3): Discovery P1 (#1) 9 d (waits on the PO), bin Design B7 (#7) 8 d")
        fresh = board.to_items(project(self.aged(1, "P1 — a", "Discovery", 7)))
        lines = board.status_lines([("spark", fresh), ("bin", [])], [], [], set(), TODAY)
        self.assertFalse(any("over 7 days" in line for line in lines))


class TheMoveTest(unittest.TestCase):
    """
    P1021 (#1488): `board.py move <card> <stage>` checks the gate's limits on a copy of the board first. It refuses a move
    when a gate sentence is new after the move and names the card, and else writes the Status, and Waiting on and
    Waiting since with --waiting-on. No test calls the real gh: move() and main() take the gh to ask (T2).
    """

    def refusals(self, boards, number, stage, waiting_on=None):
        return board.move_problems(boards, number, stage, waiting_on, MOVE_DAY)

    def test_a_sixth_card_into_spark_s_build_is_refused_and_the_sentence_names_it(self):
        boards = boards_of(*(card(n, "Build") for n in range(1, 6)), card(6, "Ready"))
        said = self.refusals(boards, 6, "Build")
        self.assertEqual(len(said), 1)
        self.assertTrue(said[0].startswith("Build (spark) holds 6 (#1, #2, #3, #4, #5, #6) — its limit is 5"), said)

    def test_a_fifth_card_into_spark_s_build_is_not_refused(self):
        self.assertEqual(self.refusals(boards_of(*(card(n, "Build") for n in range(1, 5)), card(6, "Ready")), 6, "Build"), [])

    def test_a_ninth_card_into_spark_s_flight_is_refused(self):
        boards = boards_of(card(1, "Discovery"), card(2, "Design"), card(3, "Build"), card(4, "Review"),
                           card(5, "Build"), card(6, "Build"), card(7, "Review"), card(8, "Build"), card(9, "Ready"))
        said = self.refusals(boards, 9, "Build")
        self.assertEqual(len(said), 1)
        self.assertTrue(said[0].startswith("In flight (spark) holds 9"), said)

    def test_a_fourth_card_into_review_is_refused_across_both_lanes(self):
        boards = boards_of(card(1, "Review"), card(2, "Review", slice_="pixel-games"), card(3, "Review"), card(4, "Build"))
        said = self.refusals(boards, 4, "Review")
        self.assertEqual(len(said), 1)
        self.assertTrue(said[0].startswith("Review holds 4 (#1, #2, #3, #4) — its limit is 3"), said)

    def test_a_card_into_ready_with_no_needed_by_is_refused(self):
        said = self.refusals(boards_of(card(7, "Idea", needed=False)), 7, "Ready")
        self.assertEqual(len(said), 1)
        self.assertIn("#7 P7 — c7: no `Needed by`", said[0])

    def test_a_card_on_a_milestone_and_no_slice_moves_into_ready_and_one_on_neither_is_refused(self):
        # P2069: from Ready on, a milestone stands in for a slice.
        placed = card(7, "Idea", slice_=None)
        placed["content"]["milestone"] = {"title": "v0.11.1 No wrong board passes"}
        self.assertEqual(self.refusals(boards_of(placed), 7, "Ready"), [])
        said = self.refusals(boards_of(card(8, "Idea", slice_=None)), 8, "Ready")
        self.assertEqual(said, ["#8 P8 — c8: on no slice or milestone of the story map"])

    def test_a_move_to_idea_or_to_done_is_never_refused_for_a_limit(self):
        boards = boards_of(*(card(n, "Build") for n in range(1, 6)))
        self.assertEqual(self.refusals(boards, 5, "Idea"), [])
        self.assertEqual(self.refusals(boards, 1, "Done"), [])

    def test_a_move_out_of_a_stage_over_its_limit_is_not_refused(self):
        boards = boards_of(*(card(n, "Build") for n in range(1, 6)))
        self.assertEqual(self.refusals(boards, 5, "Review"), [])

    def test_an_old_broken_limit_that_does_not_name_the_card_does_not_refuse_it(self):
        boards = boards_of(card(1, "Build"), card(2, "Build"), card(3, "Build"), card(4, "Build"), card(5, "Idea"))
        self.assertEqual(self.refusals(boards, 5, "Discovery"), [])

    def test_a_card_that_waits_on_the_po_in_build_fills_no_build_place(self):
        boards = boards_of(card(1, "Build"), card(2, "Build"), card(3, "Build"), card(4, "Ready"))
        self.assertEqual(self.refusals(boards, 4, "Build", "the PO"), [])

    def test_a_third_card_that_waits_on_the_po_in_the_lane_is_refused_by_the_waiting_total(self):
        boards = boards_of(card(1, "Build", "the PO", "2026-11-01"), card(2, "Design", "the PO", "2026-11-02"),
                           card(3, "Ready"))
        said = self.refusals(boards, 3, "Build", "the PO")
        self.assertEqual(len(said), 1)
        self.assertTrue(said[0].startswith("Waiting on the PO (spark) holds 3 (#1, #2, #3) — its limit is 2"), said)

    def test_a_card_that_waits_with_no_date_is_not_refused_over_its_old_sentence(self):
        self.assertEqual(self.refusals(boards_of(card(8, "Design", "hardware")), 8, "Build"), [])

    def test_the_card_is_named_as_a_whole_token_never_inside_a_longer_number_or_as_a_bin_card(self):
        self.assertTrue(board.names_card(1488, "Build (spark) holds 2 (#1, #1488) — its limit is 5"))
        self.assertTrue(board.names_card(1488, "#1488 P1021 — x: on no slice or milestone of the story map"))
        self.assertFalse(board.names_card(1488, "Build (spark) holds 2 (#1, #14880) — its limit is 5"))
        self.assertFalse(board.names_card(1488, "In flight (spark) holds 9 (#1, bin #1488) — its limit is 8"))
        self.assertFalse(board.names_card(148, "#1488 P1021 — x: on no slice or milestone of the story map"))

    def test_an_unpicked_card_already_on_the_release_slice_does_not_stop_a_picked_card(self):
        # P1837: the guard names the unpicked #3001 on the board, but that old sentence never refuses a picked card's move.
        slice_, picked = board.check_backlog.RELEASE_SLICE, sorted(board.check_backlog.RELEASE_CARDS)[0]
        boards = boards_of(card(3001, "Idea", slice_=slice_), card(picked, "Ready", slice_=slice_))
        self.assertTrue(any("#3001" in said and "the PO did not pick" in said for said in board.check_backlog.problems(boards[0][1])))
        self.assertEqual(self.refusals(boards, picked, "Build"), [])

    def test_the_release_guard_refuses_an_unpicked_card_that_joins_the_slice(self):
        # P1837: an unpicked card that moves onto the release's slice is refused by name.
        boards = boards_of(card(3001, "Done", slice_=board.check_backlog.RELEASE_SLICE))
        said = self.refusals(boards, 3001, "Idea")
        self.assertEqual(len(said), 1)
        self.assertIn("#3001", said[0])
        self.assertIn("the PO did not pick", said[0])

    def test_a_card_of_another_repository_with_the_same_number_or_none_is_not_found(self):
        boards = boards_of(card(9, "Idea", repo="sisuo-brain-transplant"))
        with self.assertRaisesRegex(ValueError, "#9 is not a card of spark's board"):
            self.refusals(boards, 9, "Ready")
        with self.assertRaisesRegex(ValueError, "#10 is not a card of spark's board"):
            self.refusals(boards, 10, "Ready")
        with self.assertRaisesRegex(ValueError, "Shipped"):
            self.refusals(boards_of(card(9, "Idea")), 9, "Shipped")

    def test_the_copy_is_a_copy_and_the_board_keeps_its_cards(self):
        boards = boards_of(card(1, "Build"), card(2, "Build"), card(3, "Build"), card(4, "Ready"))
        self.refusals(boards, 4, "Build", "the PO")
        self.assertEqual([(i["status"], i["waiting on"]) for i in dict(boards)["spark"]][3], ("Ready", None))

    # The writes, through move() and a fake gh.

    def move(self, boards, number, stage, waiting_on=None, gh=None, dry_run=False):
        gh = gh or FakeWrites()
        code, lines = board.move(boards, "PROJECT", MOVE_FIELDS, number, stage, waiting_on, MOVE_DAY, gh, dry_run=dry_run)
        return code, lines, gh.calls

    def test_a_move_that_fits_writes_the_status_in_one_call_with_the_item_s_id(self):
        code, lines, calls = self.move(boards_of(card(4, "Ready")), 4, "Build")
        self.assertEqual((code, lines, len(calls)), (0, ["moved #4 to Build"], 1))
        for said in ("updateProjectV2ItemFieldValue", '"PROJECT"', '"PVTI_4"', '"F_STATUS"', '"O_Build"'):
            self.assertIn(said, calls[0])

    def test_a_refused_move_writes_nothing_and_says_each_sentence(self):
        boards = boards_of(*(card(n, "Build") for n in range(1, 6)), card(6, "Ready"))
        code, lines, calls = self.move(boards, 6, "Build")
        self.assertEqual((code, calls), (1, []))
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith("move: refused — Build (spark) holds 6"), lines)

    def test_a_wait_is_written_first_with_today_s_date_and_the_status_in_a_second_call(self):
        code, lines, calls = self.move(boards_of(card(4, "Ready")), 4, "Build", "the PO")
        self.assertEqual((code, lines), (0, ["moved #4 to Build, waiting on the PO since 2026-11-23"]))
        self.assertEqual(len(calls), 2)
        for said in ('"F_ON"', '"O_PO"', '"F_SINCE"', '"2026-11-23"', '"PVTI_4"', "waitOn:updateProjectV2ItemFieldValue",
                     "waitSince:updateProjectV2ItemFieldValue"):
            self.assertIn(said, calls[0])
        self.assertNotIn('"F_STATUS"', calls[0])
        self.assertIn('"O_Build"', calls[1])
        self.assertIn("status:updateProjectV2ItemFieldValue", calls[1])

    def test_a_wait_on_the_same_one_keeps_its_date_and_a_changed_one_gets_today_s(self):
        boards = boards_of(card(4, "Build", "the PO", "2026-11-01"))
        code, lines, calls = self.move(boards, 4, "Review", "the PO")
        self.assertEqual(lines, ["moved #4 to Review, waiting on the PO since 2026-11-01"])
        self.assertIn('"2026-11-01"', calls[0])
        code, lines, calls = self.move(boards, 4, "Review", "hardware")
        self.assertEqual(lines, ["moved #4 to Review, waiting on hardware since 2026-11-23"])
        self.assertIn('"2026-11-23"', calls[0])

    def test_a_wait_on_the_same_one_with_no_date_gets_today_s(self):
        code, lines, calls = self.move(boards_of(card(4, "Build", "the PO")), 4, "Review", "the PO")
        self.assertEqual((code, lines), (0, ["moved #4 to Review, waiting on the PO since 2026-11-23"]))
        self.assertIn('"2026-11-23"', calls[0])

    def test_a_move_to_the_stage_the_card_is_in_writes_no_status_so_its_age_stays(self):
        code, lines, calls = self.move(boards_of(card(4, "Build")), 4, "Build", "the PO")
        self.assertEqual((code, len(calls), lines), (0, 1, ["#4 stays in Build, waiting on the PO since 2026-11-23"]))
        self.assertIn("waitOn:updateProjectV2ItemFieldValue", calls[0])
        self.assertNotIn("status:updateProjectV2ItemFieldValue", calls[0])
        code, lines, calls = self.move(boards_of(card(4, "Build")), 4, "Build")
        self.assertEqual((code, calls, lines), (0, [], ["#4 is already in Build, its Status was not written"]))

    def test_a_wait_that_fails_to_write_writes_no_status(self):
        gh = FakeWrites({"errors": [{"message": "Could not resolve to a node"}]})
        code, lines, calls = self.move(boards_of(card(4, "Ready")), 4, "Build", "the PO", gh=gh)
        self.assertEqual((code, len(calls)), (1, 1))
        self.assertEqual(lines, ["move: could-not-run — Could not resolve to a node: Waiting on and Waiting since may "
                                 "not have been written, the Status was not"])
        gh = FakeWrites(RuntimeError("gh did not answer in 60 s"))
        code, lines, calls = self.move(boards_of(card(4, "Ready")), 4, "Build", "the PO", gh=gh)
        self.assertEqual((code, len(calls)), (1, 1))
        self.assertTrue(lines[0].startswith("move: could-not-run — gh did not answer in 60 s: Waiting on and Waiting since "
                                            "may not have been written"))

    def test_a_status_that_fails_after_its_wait_says_what_was_written(self):
        gh = FakeWrites({"data": {}}, {"errors": [{"message": "HTTP 502"}]})
        code, lines, calls = self.move(boards_of(card(4, "Ready")), 4, "Build", "the PO", gh=gh)
        self.assertEqual((code, len(calls)), (1, 2))
        self.assertEqual(lines, ["move: could-not-run — HTTP 502: Waiting on and Waiting since were written, "
                                 "the Status may not have been"])

    def test_a_move_to_done_writes_its_status_first_then_clears_both_waits(self):
        boards = boards_of(card(4, "Review", "the PO", "2026-11-01"))
        code, lines, calls = self.move(boards, 4, "Done")
        self.assertEqual((code, lines), (0, ["moved #4 to Done, its wait cleared"]))
        self.assertEqual(len(calls), 2)
        self.assertIn('"O_Done"', calls[0])
        self.assertNotIn("clearProjectV2ItemFieldValue", calls[0])
        for said in ("waitOn:clearProjectV2ItemFieldValue", "waitSince:clearProjectV2ItemFieldValue", '"F_ON"', '"F_SINCE"',
                     '"PVTI_4"'):
            self.assertIn(said, calls[1])

    def test_a_move_to_done_whose_clear_fails_says_the_status_was_written(self):
        boards = boards_of(card(4, "Review", "the PO", "2026-11-01"))
        gh = FakeWrites({"data": {}}, {"errors": [{"message": "HTTP 502"}]})
        code, lines, calls = self.move(boards, 4, "Done", gh=gh)
        self.assertEqual((code, len(calls)), (1, 2))
        self.assertEqual(lines, ["move: could-not-run — HTTP 502: the Status was written (Done), its wait may not have "
                                 "been cleared"])
        gh = FakeWrites({"errors": [{"message": "HTTP 502"}]})
        code, lines, calls = self.move(boards, 4, "Done", gh=gh)
        self.assertEqual((code, len(calls), lines), (1, 1, ["move: could-not-run — HTTP 502: the Status may not have been "
                                                            "written, its wait was not cleared"]))
        gh = FakeWrites(RuntimeError("gh did not answer in 60 s"))
        code, lines, calls = self.move(boards_of(card(4, "Ready")), 4, "Build", gh=gh)
        self.assertEqual((code, len(calls), lines), (1, 1, ["move: could-not-run — gh did not answer in 60 s: the Status "
                                                            "may not have been written"]))

    def test_a_dry_run_writes_nothing(self):
        code, lines, calls = self.move(boards_of(card(4, "Ready")), 4, "Build", "the PO", dry_run=True)
        self.assertEqual((code, calls), (0, []))
        self.assertEqual(lines, ["would move #4 to Build, waiting on the PO since 2026-11-23 (dry run — nothing written)"])

    def test_a_wait_name_or_a_field_the_board_does_not_have_writes_nothing(self):
        code, lines, calls = self.move(boards_of(card(4, "Ready")), 4, "Build", "Anna")
        self.assertEqual((code, calls), (1, []))
        self.assertEqual(lines, ["move: refused — 'Anna' is no option of Waiting on: the PO, hardware, outside"])
        fields = dict(MOVE_FIELDS)
        del fields["Waiting since"]
        gh = FakeWrites()
        code, lines = board.move(boards_of(card(4, "Ready")), "P", fields, 4, "Build", None, MOVE_DAY, gh)
        self.assertEqual((code, gh.calls), (1, []))
        self.assertEqual(lines, ["move: could-not-run — the board has no field 'Waiting since'"])

    def test_a_stage_the_board_s_status_lacks_writes_nothing(self):
        fields = dict(MOVE_FIELDS, Status={"id": "F_STATUS", "options": {"Idea": "O_Idea", "Build": "O_Build"}})
        gh = FakeWrites()
        code, lines = board.move(boards_of(card(4, "Ready")), "P", fields, 4, "Review", None, MOVE_DAY, gh)
        self.assertEqual((code, gh.calls), (1, []))
        self.assertEqual(lines, ["move: could-not-run — the board's Status has no option 'Review'"])

    def test_a_card_in_a_stage_the_gate_does_not_know_is_could_not_run_and_writes_nothing(self):
        gh = FakeWrites()
        code, lines = board.move(boards_of(card(3, "Shipped"), card(4, "Ready")), "P", MOVE_FIELDS, 4, "Build", None,
                                 MOVE_DAY, gh)
        self.assertEqual((code, gh.calls), (1, []))
        self.assertEqual(lines, ['move: could-not-run — #3 P3 — c3 is in a stage the gate does not know: "Shipped"'])

    def test_the_bin_s_cards_fill_spark_s_flight_for_the_move(self):
        spark = (card(1, "Discovery"), card(2, "Design"), card(3, "Build"), card(4, "Review"), card(5, "Build"),
                 card(7, "Review"), card(8, "Build"), card(6, "Ready"))
        said = self.refusals(boards_of(*spark, bin_cards=[card(19, "Build")]), 6, "Build")
        self.assertEqual(len(said), 1)
        self.assertTrue(said[0].startswith("In flight (spark) holds 9 (#1, #2, #3, #4, #5, #7, #8, #6, bin #19)"), said)

    def test_a_flight_over_its_limit_with_the_bin_s_cards_does_not_refuse_a_move_inside_it(self):
        spark = (card(1, "Discovery"), card(2, "Design"), card(3, "Build"), card(4, "Review"), card(5, "Build"),
                 card(6, "Build"), card(7, "Review"))
        self.assertEqual(self.refusals(boards_of(*spark, bin_cards=[card(19, "Build")]), 5, "Review"), [])

    # main(), with a fake gh for the reads and the writes.

    def main_gh(self, spark_cards, bin_answer=None, fields=None, updates=(), fresh=None):
        """
        A gh that serves both boards, no PRs, the inflow, the fields (`fields`, or the board's three) and every write;
        spark's board carries the status updates `updates`. A board item asked by its id (P2031) answers the node `fresh`
        holds under that id, else null. Returns it and its writes.
        """
        writes = []
        fields = fields or {"data": {"node": {"fields": {"nodes": [
            {"id": "F_STATUS", "name": "Status", "options": [{"id": "O_" + s, "name": s} for s in board.check_backlog.STAGES]},
            {"id": "F_ON", "name": "Waiting on", "options": [{"id": "O_PO", "name": "the PO"}]},
            {"id": "F_SINCE", "name": "Waiting since"}, {"id": "F_T", "name": "Title"}]}}}}

        def gh(*args):
            if "graphql" not in args:
                return []
            if "query=" + board.INFLOW in args:
                return INFLOW_ANSWER
            if "query=" + board.FIELDS_QUERY in args:
                return fields
            if "query=" + board_read.ITEM_QUERY in args:
                return {"data": {"node": (fresh or {}).get(next(a for a in args if a.startswith("id=")).split("=")[1])}}
            if "query=" + board_read.QUERY in args:
                number = int(next(a for a in args if a.startswith("number=")).split("=")[1])
                if number == 1 and bin_answer is not None:
                    return bin_answer
                cards = list(spark_cards) if number == 2 else []
                return {"data": {"user": {"projectV2": {"id": "PROJECT", "statusUpdates": {"nodes": list(updates)}, "items": {
                    "totalCount": len(cards), "nodes": cards, "pageInfo": {"hasNextPage": False, "endCursor": None}}}}}}
            writes.append(args)
            return {"data": {}}
        return gh, writes

    def run_main(self, gh, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            done = board.main(["move", *argv], ask=gh)
        return done, out.getvalue()

    def test_main_moves_a_card_that_fits_and_refuses_one_over_a_limit(self):
        gh, writes = self.main_gh([*(card(n, "Build") for n in range(1, 6)), card(6, "Ready")])
        self.assertEqual(self.run_main(gh, "6", "Review"), (0, "moved #6 to Review\n"))
        self.assertEqual(len(writes), 1)
        done, out = self.run_main(gh, "6", "Build")
        self.assertEqual((done, len(writes)), (1, 1))
        self.assertTrue(out.startswith("move: refused — Build (spark) holds 6"), out)
        self.assertEqual(self.run_main(gh, "6", "Review", "--dry-run"),
                         (0, "would move #6 to Review (dry run — nothing written)\n"))
        self.assertEqual(len(writes), 1)

    def test_a_move_says_what_its_reads_cost_and_asks_no_inflow(self):
        gh, writes = self.main_gh([card(6, "Ready")])
        asked = []

        def counting(*args, **kwargs):
            asked.append(args)
            return gh(*args)
        ask = TheWholeBoardTest.costing(counting)
        for argv in (("6", "Review"), ("6", "Build", "--dry-run")):
            asked.clear()
            done, out = self.run_main(ask, *argv)
            self.assertEqual(done, 0)
            self.assertEqual(out.splitlines()[-1], "  board: the board read cost 3 GraphQL points in 3 calls; 3,997 of 5,000 left this hour")
            self.assertNotIn("query=" + board.INFLOW, [a for args in asked for a in args])
        self.assertEqual(len(writes), 1)

    def test_a_move_appends_one_line_to_the_read_log(self):
        log = board_read.cache_home() / board_read.READ_LOG
        before = len(log.read_text().splitlines()) if log.exists() else 0
        gh, _ = self.main_gh([card(6, "Ready")])
        self.run_main(TheWholeBoardTest.costing(gh), "6", "Review", "--dry-run")
        lines = log.read_text().splitlines()
        self.assertEqual((len(lines) - before, json.loads(lines[-1])["points"]), (1, 3))

    def test_main_writes_nothing_when_the_bin_s_board_or_spark_s_was_not_read(self):
        unread = {"data": {"user": {"projectV2": {"id": "B", "statusUpdates": {"nodes": []}, "items": {
            "totalCount": 9, "nodes": [], "pageInfo": {"hasNextPage": False, "endCursor": None}}}}}}
        gh, writes = self.main_gh([card(4, "Ready")], bin_answer=unread)
        done, out = self.run_main(gh, "4", "Build")
        self.assertEqual((done, writes), (1, []))
        self.assertEqual(out, "move: could-not-run — %s\n" % (board.check_backlog.BIN_UNREAD % "it holds 9 items, 0 were read"))

        def offline(*args):
            raise RuntimeError("could not resolve host")
        self.assertEqual(self.run_main(offline, "4", "Build"), (1, "board: could-not-run — could not resolve host\n"))

    def test_main_refuses_a_stage_it_does_not_know_and_a_wait_into_done_by_argparse(self):
        gh, writes = self.main_gh([card(4, "Ready")])
        for argv in (("4", "Shipped"), ("4", "Done", "--waiting-on", "the PO")):
            with self.subTest(argv=argv), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as done:
                board.main(["move", *argv], ask=gh)
            self.assertEqual(done.exception.code, 2)
        self.assertEqual(writes, [])

    def test_main_writes_nothing_when_the_fields_or_a_node_of_the_board_cannot_be_read(self):
        gh, writes = self.main_gh([card(4, "Ready")], fields={"data": {"node": None}})
        self.assertEqual(self.run_main(gh, "4", "Build"), (1, "move: could-not-run — the board's fields: TypeError\n"))
        self.assertEqual(writes, [])
        gh, writes = self.main_gh([card(4, "Ready")], updates=["not an update"])
        self.assertEqual(self.run_main(gh, "4", "Build"),
                         (1, "board: could-not-run — 'str' object has no attribute 'get'\n"))
        self.assertEqual(writes, [])

    def test_main_says_a_card_that_is_not_on_spark_s_board(self):
        gh, writes = self.main_gh([card(4, "Ready")])
        self.assertEqual(self.run_main(gh, "5", "Build"), (1, "move: refused — #5 is not a card of spark's board\n"))
        self.assertEqual(writes, [])


class TheSavedMoveTest(unittest.TestCase):
    """
    P2031 Steps 4 and 5: a move checks the limits on a saved read and reads its own card fresh, and a move that wrote
    drops the saved read. Each test has its own cache folder and the setting on; a first dry run saves the boards.
    """

    def setUp(self):
        env = mock.patch.dict(os.environ, {"XDG_CACHE_HOME": tempfile.mkdtemp(), board_read.SETTING: "120"})
        env.start()
        self.addCleanup(env.stop)
        self.moves = TheMoveTest()
        self.saved = board_read.cache_home() / board_read.FOLDER

    def move(self, cards, *argv, fresh=None):
        """(exit code, what it printed, the writes, the board pages asked) of `board.py move ARGV` over `cards`."""
        gh, writes = self.moves.main_gh(cards, fresh=fresh)
        pages = []

        def counting(*args, **kwargs):
            if "query=" + board_read.QUERY in args:
                pages.append(next(a for a in args if a.startswith("number=")))
            return gh(*args, **kwargs)
        done, out = self.moves.run_main(TheWholeBoardTest.costing(counting), *argv)
        return done, out, writes, pages

    def saved_boards(self, cards):
        """A dry-run move that reads both boards and saves them."""
        self.assertEqual(self.move(cards, "9", "Review", "--dry-run")[0], 1)  # card 9 is on no board: refused, read whole

    def test_a_saved_read_shows_a_card_in_ready_and_the_fresh_item_says_build_so_nothing_is_written(self):
        self.saved_boards([card(6, "Ready")])
        done, out, writes, pages = self.move([card(6, "Ready")], "6", "Build", fresh={"PVTI_6": card(6, "Build")})
        self.assertEqual((done, writes, pages), (0, [], []))
        self.assertTrue(out.startswith("#6 is already in Build, its Status was not written"), out)

    def test_with_a_saved_read_the_cost_line_says_two_calls_and_that_the_board_came_from_it(self):
        self.saved_boards([card(6, "Ready")])
        done, out, _, pages = self.move([card(6, "Ready")], "6", "Review", "--dry-run", fresh={"PVTI_6": card(6, "Ready")})
        self.assertEqual((done, pages), (0, []))
        self.assertRegex(out.splitlines()[-1], r"^  board: the board read cost 2 GraphQL points in 2 calls; 3,997 of 5,000 left "
                                               r"this hour; spark's board from the saved read, \d+ s old$")

    def test_a_card_missing_from_the_saved_read_is_moved_after_a_fresh_read(self):
        self.saved_boards([card(6, "Ready")])
        done, out, writes, pages = self.move([card(6, "Ready"), card(7, "Ready")], "7", "Review")
        self.assertEqual((done, len(writes), pages), (0, 1, ["number=2", "number=1"]))

    def test_a_null_node_reads_both_boards_fresh(self):
        self.saved_boards([card(6, "Ready")])
        done, out, writes, pages = self.move([card(6, "Ready")], "6", "Review", fresh={})
        self.assertEqual((done, len(writes), pages), (0, 1, ["number=2", "number=1"]))

    def test_a_node_of_another_card_reads_both_boards_fresh(self):
        self.saved_boards([card(6, "Ready")])
        done, out, writes, pages = self.move([card(6, "Ready")], "6", "Review", fresh={"PVTI_6": card(5, "Ready")})
        self.assertEqual((done, len(writes), pages), (0, 1, ["number=2", "number=1"]))
        self.assertNotIn("saved read", out)  # the saved read was left: the cost line does not claim it

    def test_the_fresh_item_keeps_its_parent_so_a_task_that_rides_is_not_counted(self):
        # Build holds five, over its limit already: a move of a task that rides on an open story into it adds nothing.
        built = [card(n, "Build") for n in range(1, 6)]
        task = card(6, "Ready")
        task["content"]["labels"] = {"nodes": [{"name": "task"}]}
        self.saved_boards(built + [task])
        riding = card(6, "Ready")
        riding["content"].update(labels={"nodes": [{"name": "task"}]}, parent={"number": 3, "closed": False})
        done, out, writes, pages = self.move(built + [task], "6", "Build", fresh={"PVTI_6": riding})
        self.assertEqual((done, len(writes), pages, out.splitlines()[0]), (0, 1, [], "moved #6 to Build"))

    def test_a_move_that_is_not_a_dry_run_drops_the_saved_read_and_a_dry_run_keeps_it(self):
        self.saved_boards([card(6, "Ready")])
        self.assertTrue(list(self.saved.glob("board-*.json")))
        self.move([card(6, "Ready")], "6", "Review", "--dry-run", fresh={"PVTI_6": card(6, "Ready")})
        self.assertEqual(len(list(self.saved.glob("board-*.json"))), 2)
        self.assertEqual(self.move([card(6, "Ready")], "6", "Review", fresh={"PVTI_6": card(6, "Ready")})[0], 0)
        self.assertEqual(list(self.saved.glob("board-*.json")), [])
        self.assertEqual(self.move([card(6, "Ready")], "6", "Review", "--dry-run")[3], ["number=2", "number=1"])


class TheHelpTest(unittest.TestCase):
    """
    P146 council (C3): each verb's --help says what it prints or posts and how it exits — each claim read off the code:
    status prints the gate's verdict, the flight with its marks, the waits oldest first, Ready, the open PRs and the
    last close, and exits 0 whatever happens; close posts the day's one update, at risk on a problem or
    a wait past three days, and refuses a day already closed with exit 1.
    """

    def help_of(self, *verb):
        """What `board.py <verb> --help` prints, its whitespace folded — argparse wraps to the terminal's width."""
        fake_bin = Path(tempfile.mkdtemp())  # a gh that fails, first on PATH: a help that read a board would show it
        (fake_bin / "gh").write_text("#!/bin/sh\necho 'a help read a board' >&2\nexit 1\n")
        (fake_bin / "gh").chmod(0o755)
        done = subprocess.run([sys.executable, str(ROOT / "tools" / "board.py"), *verb, "--help"], capture_output=True,
                              text=True, timeout=60, env=dict(os.environ, PATH=str(fake_bin) + os.pathsep + os.environ.get("PATH", "")))
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return " ".join(done.stdout.split())

    def assert_says(self, said, phrases):
        for phrase in phrases:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, said)

    def test_the_status_help_says_what_it_prints_and_that_it_always_exits_zero(self):
        self.assert_says(self.help_of("status"), (
            "print the state of both boards: the gate's verdict, the cards in flight (expedite and bench marked), every "
            "wait oldest first ('!' past three days), Ready", "open PRs, the last close",
            "always exits 0", "could-not-run", "a card in a stage the gate does not know", "cards with no Status are said",
            "the bin's board read in part, or with no Status on any card, is set aside and said", "--when-in"))

    def test_the_close_help_says_what_it_posts_when_it_is_at_risk_and_what_it_refuses(self):
        self.assert_says(self.help_of("close"), (
            "post the day's one status update to spark's board", "at risk when the gate finds a problem or a wait is older "
            "than three days", "refuses a day already closed (exit 1)", "or a card is in a stage the gate does not know",
            "--dry-run print the update and post nothing",
            "--date DATE the day to close, YYYY-MM-DD", "(default: today)"))

    def test_the_helps_say_the_two_lines_of_p1020_and_when_they_put_the_close_at_risk(self):
        self.assert_says(self.help_of("status"), (
            "'filed in 7 days: N, closed: M'", "'last retro: R11, D days ago'", "7 days in UTC", "always exits 0"))
        self.assert_says(self.help_of("close"), (
            "It is at risk too when more cards were filed than closed in 7 days or the last retro is more than 7 days old",
            "or the inflow or the last retro could not be read",
            "the inflow and the retro's age still count from today"))

    def test_the_status_help_names_the_stage_age_line(self):
        self.assert_says(self.help_of("status"), (
            "A card more than 7 days in Discovery or Design since its Status changed is named in one line marked '!' (R12.3)",))

    def test_the_move_help_says_what_it_checks_writes_and_refuses(self):
        self.assert_says(self.help_of("move"), (
            "move a card of spark's board to a stage", "checks the gate's limits on a copy of the board first",
            "refuses the move (exit 1)", "names the card", "--waiting-on WHO", "Waiting since", "today's date",
            "A move to Done clears both", "--dry-run", "writes nothing", "could-not-run",
            "keeps the card's own date only when it already waits on the same one and has a date",
            "A card that is not on spark's board, or a WHO that is no option of Waiting on, is refused (exit 1)",
            "A stage that is not one of the seven, or --waiting-on with Done, exits 2",
            "A card already in that stage gets no Status write, in case a write of the same Status resets its days in the stage"))

    def test_the_top_help_names_both_verbs_with_what_they_do(self):
        self.assert_says(self.help_of(), ("both boards", "status print the state of both boards",
                                          "list print every card of both boards as {",
                                          "close post the day's one status update to spark's board"))


if __name__ == "__main__":
    unittest.main()
