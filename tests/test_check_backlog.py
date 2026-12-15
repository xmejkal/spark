"""
P102a: the spark project's open items name what needs them, sit on a slice, and respect the WIP limits.

P146 (the PO, 2026-10-06 evening, after the first day at the cap of 3): every working stage takes 2 — Discovery 2,
Design 2 (4 since P1806) and Review 2, and Ready, Build and the flight are held per lane, by the card's slice (P730, the PO, 2026-11-09: spark Ready 4 and Build 2, sound Ready 1 and Build 1;
P918, the PO, 2026-11-18: at most 4 in flight for spark and 2 for sound, and a bin card flies in the spark lane;
P978, the PO, 2026-11-21: now spark Build 3 and 5 in flight, the rest as before); an epic counts in no stage (R9's
experiment A, 2026-10-18; it counted in Discovery and Design before), and its stories carry the limit; a task under its story never counts,
and a task with no parent story is a card of its own. Each limit is pinned from both sides: a board at the limit
passes, and one card over it is named. The numbers are written out here, never read from the module (W2,
test_self_confirmation).

P146 (docs/2026-10-06-process-design.md, the skeptic pass's item 6): a card is asked for its Needed by and its slice
from Ready on — the commitment — not in Idea, Discovery or Design, which decide whether to build. Pinned from both
sides, with the stages written out: a card in Idea, Discovery or Design with neither passes, and a card in Ready, Build
or Review without one is named — an epic that holds no place in a limit (counts()) among them. A card with no Status is
treated like Idea and said; a stage the gate does not know is could-not-run (P167, TheStageTest).

P146 (docs/2026-10-06-process-design.md, "Asks to you"): a card that waits on someone carries Waiting on and Waiting
since, and a Waiting on with no Waiting since is named — in any open stage, Idea included, since a wait is no
commitment-stage question, and whoever is waited on (the PO, Petr). A Done card's stale wait is not judged.

P146 (docs/2026-10-06-process-design.md, decision 4): the expedite lane — on the PO's word only, one card at a time,
labelled `expedite`. It lets a working stage, and the flight, hold one over their limit — Ready never, the expedite enters
Build — and the gate fails on two. Pinned from both sides: one over passes and two over is named; two labelled cards are
named and get no extra place; a Done card keeps its label and is not counted; the extra place is its own stage's alone;
a card with no labels key is no lane and no crash; an expedite epic in Build, which holds no place there (counts()),
lends nothing; and a Ready that holds one over its limit is named, expedite or not.

P146 (docs/2026-10-06-process-design.md, §1: "The bin's desk cards count in the same three. A bench session is your
hands, so it sits outside them"): the bin's board is read for three things. Its cards in a working stage fly in the spark
lane's flight — a task under its story rides on it, an epic counts nowhere, a Done card is out,
and a card labelled `bench` sits outside — the expedite lane is one lane across both boards, and a card that waits on
someone is asked since when there too, as on spark's. They fill none of spark's stages and are asked for no Needed by or
slice, and a sentence names them `bin #12`, apart from spark's #12. A bin board that could not be read is said, with its
cause, and spark's cards are counted alone: never a silent pass and never a failed push. One that was read is said too,
in the summary line, with its open count.

P146 council (C1): `check_backlog.py --help` ran the gate — main() parsed no arguments. It now says what the gate checks
and what each exit code means, and asks gh nothing: the test runs the module with a gh on PATH that writes down every
call. main() called with no arguments (check_commit's way) reads none of its caller's.

P146 council (C2): a look that could not run named the exception's class ("CalledProcessError") where gh had said why
("please run: gh auth login"). The cause is now the first line gh wrote on stderr — at every place a look can fail: the
project list, spark's items, the bin's items — and the exception's name only when gh wrote nothing.

P811 (#1153): the boards are read by board_read.py, one GraphQL query per 100 items that asks each field by its name and
each task's parent story in the same answer, so a push costs about 9 points, not 1,300. The fake gh here (gh_pages)
answers that query from cards in the gate's shape, keyed on its variables (number=, after=) and on board_read.PROJECTS.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import board_read  # noqa: E402
import check_backlog  # noqa: E402

BODY = "### Needed by\n\n%s\n\n### Value proven by\n\nx\n\n### Proof\n\n_No response_\n"
IN_FLIGHT_SAYS = "its limit is 8: the spark lane finishes one before starting another"
#: A draft on a board, as board_read.QUERY answers it: no issue content, a Status all the same.
DRAFT = {"content": {}, "status": {"name": "Build", "updatedAt": "2026-11-13T10:00:00Z"}, "slice": None, "waitingOn": None,
         "waitingSince": None}


def item(number, status="Ready", slice_="10 The store", needed="the PO's walking skeleton", labels=("story",), parent=None,
         repository="xmejkal/spark", waiting=None, since=None, closed=False, milestone=None):
    return {"status": status, "slice": slice_, "milestone": milestone, "labels": list(labels), "parent": parent,
            "waiting on": waiting, "waiting since": since,
            "content": {"number": number, "title": "P%d — x" % number, "body": BODY % needed, "repository": repository,
                        "repo": repository.split("/")[-1], "closed": closed}}


def eight():
    """Spark's flight at its limit of 8 (P1037; the PO, 2026-11-30: 8), each stage within its own, with room left for the sound lane's: 1 in Discovery, 1 in Design, 4 in Build, 2 in Review."""
    return [item(1, "Discovery"), item(2, "Design"), item(3, "Build"), item(4, "Build"), item(5, "Build"),
            item(6, "Build"), item(7, "Review"), item(8, "Review")]


def as_node(entry):
    """A card of the gate's shape (item()) as board_read.QUERY answers it; a node already (it has "waitingOn") as it is."""
    if "waitingOn" in entry:
        return entry
    content, parent = entry["content"], entry.get("parent")

    def named(value, key="name"):
        return {key: value} if value else None
    return {"content": {"number": content["number"], "title": content["title"], "body": content["body"],
                        "closed": content.get("closed"), "repository": {"name": content["repository"].split("/")[-1]},
                        "labels": {"nodes": [{"name": label} for label in entry.get("labels") or []]},
                        "parent": {"number": parent, "closed": False} if parent else None},
            "status": dict(named(entry.get("status")) or {}, updatedAt="2026-11-13T10:00:00Z") if entry.get("status") else None,
            "slice": named(entry.get("slice")), "waitingOn": named(entry.get("waiting on")),
            "waitingSince": named(entry.get("waiting since"), "date")}


def gh_pages(spark=(), bin_cards=(), says=None, titles=("spark", "the bin"), cost=1, endless=False, remaining=None):
    """
    A gh answering board_read's queries: the project list (board_read.PROJECTS) with the projects titled `titles` —
    spark's numbered 2, the bin's 1 — and each board's pages, 100 cards a page after the cursor asked, from `spark` and
    `bin_cards` (cards of item()'s shape or nodes; an exception is raised). `says` {number: totalCount} makes a board claim
    more than it holds; `endless` keeps hasNextPage true on spark's board. Every answer costs `cost` and leaves 4,000 less
    the calls asked, or `remaining(n)` for the nth call. Returns it with the arguments of every call.
    """
    asked = []

    def run(args, **kwargs):
        asked.append(args)
        if "query=" + board_read.PROJECTS in args:
            answer = {"user": {"projectsV2": {"nodes": [{"number": number, "title": title} for number, title
                                                        in ((2, "spark"), (1, "the bin")) if title in titles]}}}
        else:
            number = int(next(a for a in args if a.startswith("number=")).split("=")[1])
            after = int(next((a.split("=", 1)[1] for a in args if a.startswith("after=")), "0"))
            cards = spark if number == 2 else bin_cards
            if isinstance(cards, Exception):
                raise cards
            held = (says or {}).get(number, len(cards))
            items = {"totalCount": held, "nodes": [as_node(e) for e in list(cards)[after:after + 100]],
                     "pageInfo": {"hasNextPage": after + 100 < len(cards) or (endless and number == 2),
                                  "endCursor": str(after + 100)}}
            answer = {"user": {"projectV2": {"id": "P", "items": items, "statusUpdates": {"nodes": []}}}}
        left = remaining(len(asked)) if remaining else 4000 - len(asked)
        answer["rateLimit"] = {"cost": cost, "remaining": left, "limit": 5000}
        return mock.Mock(stdout=json.dumps({"data": answer}))
    return run, asked


def boards_asked(asked):
    """(project number, after) of each board page asked, in order; the project list is not one."""
    return [(int(next(a for a in args if a.startswith("number=")).split("=")[1]),
             next((a.split("=", 1)[1] for a in args if a.startswith("after=")), None))
            for args in asked if "query=" + board_read.PROJECTS not in args]


class TheBacklogCheckTest(unittest.TestCase):
    def test_a_closed_card_in_idea_is_not_open_not_a_wait_and_not_rushed(self):
        # P1977: the issue's close counts as much as the Done stage; a closed card is judged for nothing.
        closed = item(2, "Idea", labels=("story", "expedite"), waiting="the PO", closed=True)
        self.assertFalse(check_backlog.is_open(closed))
        self.assertTrue(check_backlog.is_open(item(3, "Idea")))
        self.assertFalse(check_backlog.is_open(item(4, "Done")))
        self.assertEqual(check_backlog.problems([closed, item(1, "Build", labels=("story", "expedite"))]), [])

    def test_a_well_formed_board_has_no_problems(self):
        self.assertEqual(check_backlog.problems([item(1, "Build"), item(2, "Review"), item(3), item(4, "Done")]), [])

    def test_a_board_at_the_flight_cap_with_a_full_ready_passes(self):
        # Two in Discovery (its limit) and one in Design, two in Build — 5 in flight, the cap — and Ready at 4 (spark's
        # places): three limits reached at once, none broken. One more card in any working stage would be a sixth in flight.
        in_flight = [item(1, "Discovery"), item(2, "Discovery"), item(3, "Design"), item(4, "Build"), item(9, "Build")]
        ready = [item(n) for n in (5, 6, 7, 8)]
        self.assertEqual(check_backlog.problems(in_flight + ready), [])

    def test_an_item_with_no_needed_by_is_named(self):
        for empty in ("", "_No response_", "   "):
            with self.subTest(empty=empty):
                self.assertEqual(check_backlog.problems([item(7, needed=empty)]),
                                 ["#7 P7 — x: no `Needed by` — W14: an item names the design that needs it"])

    def test_an_item_on_no_slice_is_named(self):
        self.assertEqual(check_backlog.problems([item(8, slice_=None)]), ["#8 P8 — x: on no slice or milestone of the story map"])

    def test_a_milestone_stands_in_for_a_slice_from_ready_on(self):
        # P2069: a Ready card on a milestone and no slice passes, and one on neither is still named.
        for stage in ("Ready", "Build", "Review"):
            with self.subTest(stage=stage):
                self.assertEqual(check_backlog.problems([item(8, stage, slice_=None, milestone="v0.11.1 No wrong board passes")]), [])
        self.assertEqual(check_backlog.problems([item(8, slice_=None, milestone=None)]),
                         ["#8 P8 — x: on no slice or milestone of the story map"])

    def test_an_idea_card_needs_no_slice_and_no_needed_by_yet(self):
        self.assertEqual(check_backlog.problems([item(3, "Idea", slice_="", needed="")]), [])

    def test_a_card_in_discovery_or_design_needs_no_slice_and_no_needed_by_yet(self):
        # Idea, Discovery and Design decide whether to build; the PO's order into Ready is what commits (the spec).
        for stage in ("Discovery", "Design"):
            with self.subTest(stage=stage):
                self.assertEqual(check_backlog.problems([item(3, stage, slice_="", needed="")]), [])

    def test_a_card_with_no_status_is_not_judged_like_an_idea_card(self):
        # Only a stage from the commitment on is asked; a card GitHub's "No status" column holds is a new item, not a commitment.
        self.assertEqual(check_backlog.problems([item(1, "Idea"), item(3, None, slice_="", needed="")]), [])

    def test_a_ready_card_with_no_slice_is_named(self):
        self.assertEqual(check_backlog.problems([item(3, "Ready", slice_="")]), ["#3 P3 — x: on no slice or milestone of the story map"])

    def test_a_card_in_build_or_review_is_judged(self):
        for stage in ("Build", "Review"):
            with self.subTest(stage=stage):
                self.assertEqual(check_backlog.problems([item(3, stage, needed="")]),
                                 ["#3 P3 — x: no `Needed by` — W14: an item names the design that needs it"])

    def test_an_epic_that_holds_no_place_in_a_limit_is_still_asked_for_a_needed_by_and_a_slice(self):
        # counts() says what a limit holds, not whom the two sentences are asked of: an epic in Ready, Build or Review
        # holds no place, and is asked for both like every card from Ready on.
        for stage in ("Ready", "Build", "Review"):
            with self.subTest(stage=stage):
                self.assertEqual(check_backlog.problems([item(6, stage, labels=("epic",), slice_="", needed="")]),
                                 ["#6 P6 — x: no `Needed by` — W14: an item names the design that needs it",
                                  "#6 P6 — x: on no slice or milestone of the story map"])

    def test_a_fifth_item_in_build_passes_and_a_sixth_is_named_with_all_six(self):
        self.assertEqual(check_backlog.problems([item(n, "Build") for n in range(1, 6)]), [])
        self.assertEqual(check_backlog.problems([item(n, "Build") for n in range(1, 7)]), ["Build (spark) holds 6 (#1, #2, #3, #4, #5, #6) — its limit is 5: finish one before starting another"])

    def test_a_third_item_in_review_passes_and_a_fourth_is_named(self):
        self.assertEqual(check_backlog.problems([item(1, "Review"), item(2, "Review"), item(3, "Review")]), [])
        self.assertEqual(check_backlog.problems([item(n, "Review") for n in range(1, 5)]),
                         ["Review holds 4 (#1, #2, #3, #4) — its limit is 3: finish one before starting another"])

    def test_a_second_item_in_discovery_passes_and_a_third_is_named(self):
        self.assertEqual(check_backlog.problems([item(1, "Discovery"), item(2, "Discovery")]), [])
        self.assertEqual(check_backlog.problems([item(1, "Discovery"), item(2, "Discovery"), item(3, "Discovery")]),
                         ["Discovery holds 3 (#1, #2, #3) — its limit is 2: finish one before starting another"])

    def test_a_fourth_item_in_design_passes_and_a_fifth_is_named(self):  # P1806: the PO, 2026-12-09, Design holds 4
        self.assertEqual(check_backlog.problems([item(n, "Design") for n in (1, 2, 3, 4)]), [])
        self.assertEqual(check_backlog.problems([item(n, "Design") for n in (1, 2, 3, 4, 5)]),
                         ["Design holds 5 (#1, #2, #3, #4, #5) — its limit is 4: finish one before starting another"])

    def test_a_full_ready_column_says_the_po_moves_one_back(self):
        self.assertEqual(check_backlog.problems([item(n) for n in (1, 2, 3, 4, 5, 6)]),
                         ["Ready (spark) holds 6 (#1, #2, #3, #4, #5, #6) — its limit is 4: the PO moves one back to Idea"])

    def test_a_spark_card_and_a_sound_card_do_not_share_a_place(self):
        # P730 (the PO, 2026-11-09): the slices "pixel-games" and "graphics library" own 1 place in Ready and 1 in Build, and
        # the spark cards stay within 4 and 5 (P1037). Each lane is full on its own, and the board holds both.
        sound = item(10, "Build", slice_="pixel-games"), item(11, slice_="graphics library")
        spark = [item(n, "Build") for n in (1, 2, 7, 8, 9)] + [item(3), item(4), item(5), item(6)]
        self.assertEqual(check_backlog.problems(spark + list(sound)), [])

    def test_a_sixth_spark_card_in_build_is_named_with_its_lane(self):
        self.assertEqual(check_backlog.problems([item(n, "Build") for n in range(1, 7)]), ["Build (spark) holds 6 (#1, #2, #3, #4, #5, #6) — its limit is 5: finish one before starting another"])

    def test_a_fifth_spark_card_in_ready_is_named_with_its_lane(self):
        self.assertEqual(check_backlog.problems([item(n) for n in (1, 2, 3, 4, 5)]),
                         ["Ready (spark) holds 5 (#1, #2, #3, #4, #5) — its limit is 4: the PO moves one back to Idea"])

    def test_a_second_sound_card_in_ready_or_build_is_named_with_its_lane(self):
        for stage, ends in (("Ready", "the PO moves one back to Idea"), ("Build", "finish one before starting another")):
            with self.subTest(stage=stage):
                said = check_backlog.problems([item(1, stage, slice_="pixel-games"), item(2, stage, slice_="graphics library")])
                self.assertEqual(said, ["%s (sound) holds 2 (#1, #2) — its limit is 1: %s" % (stage, ends)])

    def test_a_card_with_no_slice_counts_as_spark_s(self):
        # The gate names a card on no slice apart; it fills spark's places, never the sound lane's.
        cards = [item(1, "Build", slice_=""), item(2, "Build", slice_=None), item(3, "Build", slice_="pixel-games"),
                 item(5, "Build", slice_=""), item(6, "Build", slice_=""), item(7, "Build", slice_=None)]
        said = check_backlog.problems(cards)
        self.assertEqual([line for line in said if "holds" in line], [])
        self.assertEqual(len(said), 5, said)
        self.assertEqual(check_backlog.lane_of(cards[0]).name, "spark")
        self.assertEqual(check_backlog.lane_of(cards[1]).name, "spark")
        self.assertEqual(check_backlog.lane_of(cards[2]).name, "sound")
        self.assertEqual([line for line in check_backlog.problems(cards + [item(4, "Build", slice_="")]) if "holds" in line],
                         ["Build (spark) holds 6 (#1, #2, #5, #6, #7, #4) — its limit is 5: finish one before starting another"])

    def test_an_expedite_lends_its_own_lane_one_place_and_the_other_none(self):
        rushed = item(9, "Build", slice_="pixel-games", labels=("story", "expedite"))
        self.assertEqual(check_backlog.problems([item(1, "Build", slice_="pixel-games"), rushed]), [])
        said = check_backlog.problems([item(n, "Build") for n in range(1, 7)] + [rushed])
        self.assertEqual(said, ["Build (spark) holds 6 (#1, #2, #3, #4, #5, #6) — its limit is 5: finish one before starting another"])

    def test_each_lane_has_its_own_flight_and_both_full_pass(self):
        # P918 (the PO, 2026-11-18: "A flight total per lane"): spark flies 8 (the PO, 2026-11-30) and sound 2. On one total of 8 this board failed.
        spark = eight()
        sound = [item(10, "Discovery", slice_="pixel-games"), item(11, "Build", slice_="graphics library")]
        self.assertEqual(check_backlog.problems(spark + sound), [])

    def test_a_full_sound_lane_does_not_fail_beside_eight_spark_cards(self):
        sound = [item(10, "Discovery", slice_="pixel-games"), item(11, "Build", slice_="graphics library")]
        self.assertEqual(check_backlog.problems(eight() + sound), [])

    def test_a_third_sound_card_in_flight_is_named_with_its_lane(self):
        sound = [item(10, "Discovery", slice_="pixel-games"), item(11, "Design", slice_="pixel-games"),
                 item(12, "Build", slice_="graphics library")]
        self.assertEqual(check_backlog.problems([item(1, "Build")] + sound),
                         ["In flight (sound) holds 3 (#10, #11, #12) — its limit is 2: the sound lane finishes one before "
                          "starting another"])

    def test_a_ninth_spark_card_in_flight_is_named_with_its_lane_and_sound_s_cards_are_not_in_it(self):
        spark = eight()
        self.assertEqual(check_backlog.problems(spark + [item(10, "Review", slice_="pixel-games")]), [])
        spark.append(item(9, "Build"))
        self.assertEqual(check_backlog.problems(spark + [item(10, "Review", slice_="pixel-games")]),
                         ["In flight (spark) holds 9 (#1, #2, #3, #4, #5, #6, #7, #8, #9) — " + IN_FLIGHT_SAYS])

    def test_a_card_with_no_slice_flies_in_the_spark_lane(self):
        spark = [item(1, "Discovery"), item(2, "Design"), item(3, "Build"), item(7, "Build"), item(8, "Review"),
                 item(9, "Design"), item(4, "Review", slice_="pixel-games"), item(10, "Build")]
        self.assertEqual(check_backlog.problems(spark + [item(5, "Discovery", slice_=None)]), [])
        self.assertEqual(check_backlog.problems(spark + [item(5, "Discovery", slice_=None), item(6, "Build")]),
                         ["In flight (spark) holds 9 (#1, #2, #3, #7, #8, #9, #10, #5, #6) — " + IN_FLIGHT_SAYS])

    def test_a_bin_card_flies_in_the_spark_lane_whatever_its_slice(self):
        # The bin's board has no sound slice today; the rule does not lean on that (P918: a bin card is spark's).
        sound = [item(10, "Discovery", slice_="pixel-games"), item(11, "Build", slice_="graphics library")]
        on_a_sound_slice = item(19, "Build", slice_="pixel-games")
        self.assertEqual(check_backlog.lane_of(dict(on_a_sound_slice, board=check_backlog.BIN_BOARD)).name, "spark")
        self.assertEqual(check_backlog.problems(sound, bin_items=[on_a_sound_slice]), [])
        self.assertEqual(check_backlog.problems(eight(), bin_items=[on_a_sound_slice]),
                         ["In flight (spark) holds 9 (#1, #2, #3, #4, #5, #6, #7, #8, bin #19) — " + IN_FLIGHT_SAYS])

    def test_an_expedite_lends_its_own_lane_s_flight_one_place_and_the_other_none(self):
        rushed = item(12, "Review", slice_="pixel-games", labels=("story", "expedite"))
        sound = [item(10, "Discovery", slice_="pixel-games"), item(11, "Build", slice_="graphics library")]
        self.assertEqual(check_backlog.problems(sound + [rushed]), [])
        spark = eight() + [item(9, "Build")]
        self.assertEqual(check_backlog.problems(spark + [rushed]),
                         ["In flight (spark) holds 9 (#1, #2, #3, #4, #5, #6, #7, #8, #9) — " + IN_FLIGHT_SAYS])

    # P928's first slice (the PO, 2026-11-19: "optimize the board and lets go"): a card in a working stage that waits on
    # the PO leaves its stage limit and its lane's flight, and counts in its lane's waiting total, 2 for each lane.

    def test_two_cards_that_wait_on_the_po_leave_review_free_for_three_in_work(self):
        waiting = [item(1, "Review", waiting="the PO", since="2026-11-17"), item(2, "Review", waiting="the PO", since="2026-11-19")]
        self.assertEqual(check_backlog.problems(waiting + [item(3, "Review"), item(4, "Review"), item(5, "Review")]), [])
        # The other side: a fourth card in work there is named, and the sentence holds the cards in work alone.
        self.assertEqual(check_backlog.problems(waiting + [item(n, "Review") for n in (3, 4, 5, 6)]),
                         ["Review holds 4 (#3, #4, #5, #6) — its limit is 3: finish one before starting another"])

    def test_a_card_that_waits_on_the_po_is_not_in_its_lane_s_flight(self):
        in_work = [item(1, "Discovery"), item(2, "Design"), item(3, "Build"), item(4, "Review")]
        self.assertEqual(check_backlog.problems(in_work + [item(5, "Review", waiting="the PO", since="2026-11-17")]), [])

    def test_the_board_that_only_the_waiting_total_passes(self):
        # Four cards wait on the PO, two in each lane, and each lane builds one card. On one total this was 6 in flight,
        # and with a flight per lane alone the sound lane held 3 of its 2 (the plan council's second round ran all three).
        board = [item(1, "Discovery", waiting="the PO", since="2026-11-15"), item(2, "Review", waiting="the PO", since="2026-11-17"),
                 item(3, "Discovery", slice_="pixel-games", waiting="the PO", since="2026-11-19"),
                 item(4, "Review", slice_="pixel-games", waiting="the PO", since="2026-11-19"),
                 item(5, "Build"), item(6, "Build", slice_="graphics library")]
        self.assertEqual(check_backlog.problems(board), [])

    def test_a_third_card_that_waits_on_the_po_in_a_lane_is_named_oldest_wait_first_with_the_newest(self):
        sound = [item(7, "Review", slice_="pixel-games", waiting="the PO", since="2026-11-19"),
                 item(5, "Discovery", slice_="pixel-games", waiting="the PO", since="2026-11-15"),
                 item(6, "Design", slice_="graphics library", waiting="the PO", since="2026-11-17")]
        spark = [item(1, "Review", waiting="the PO", since="2026-11-10"), item(2, "Build", waiting="the PO", since="2026-11-11")]
        self.assertEqual(check_backlog.problems(spark + sound),
                         ["Waiting on the PO (sound) holds 3 (#5, #6, #7) — its limit is 2: the newest (#7) goes back to Idea "
                          "with its wait kept and a comment that names its stage, until the PO answers one"])
        self.assertEqual(check_backlog.problems(spark + sound[:2]), [])

    def test_a_wait_on_hardware_or_outside_counts_as_work(self):
        for who in ("hardware", "outside"):
            with self.subTest(who=who):
                cards = [item(1, "Review"), item(2, "Review"), item(3, "Review"),
                         item(4, "Review", waiting=who, since="2026-11-17")]
                self.assertEqual(check_backlog.problems(cards),
                                 ["Review holds 4 (#1, #2, #3, #4) — its limit is 3: finish one before starting another"])

    def test_a_card_in_ready_that_waits_on_the_po_keeps_its_place_in_ready(self):
        cards = [item(n) for n in (1, 2, 3, 4)] + [item(5, waiting="the PO", since="2026-11-17")]
        self.assertEqual(check_backlog.problems(cards),
                         ["Ready (spark) holds 5 (#1, #2, #3, #4, #5) — its limit is 4: the PO moves one back to Idea"])

    def test_cards_that_count_nowhere_are_in_no_waiting_total(self):
        # A lane at its waiting limit, and beside it a card that waits and counts nowhere: a task riding on its story, an
        # epic, the bin's bench session, a card with no Status (it stands in Idea).
        full = [item(1, "Review", waiting="the PO", since="2026-11-10"), item(2, "Build", waiting="the PO", since="2026-11-11")]
        wait = dict(waiting="the PO", since="2026-11-19")
        for name, spark, bin_cards in (
                ("a riding task", [item(3, "Build", labels=("task",), parent=1, **wait)], []),
                ("an epic", [item(3, "Review", labels=("epic",), **wait)], []),
                ("a bench session", [], [item(19, "Build", labels=("story", "bench"), **wait)]),
                ("no Status", [item(3, None, **wait)], [])):
            with self.subTest(card=name):
                self.assertEqual(check_backlog.problems(full + spark, bin_items=bin_cards), [])

    def test_a_task_with_no_parent_story_and_a_bin_card_are_in_the_spark_lane_s_waiting_total(self):
        full = [item(1, "Review", waiting="the PO", since="2026-11-10"), item(2, "Build", waiting="the PO", since="2026-11-11")]
        ends = "with its wait kept and a comment that names its stage, until the PO answers one"
        alone = item(3, "Build", labels=("task",), waiting="the PO", since="2026-11-19")
        self.assertEqual(check_backlog.problems(full + [alone]),
                         ["Waiting on the PO (spark) holds 3 (#1, #2, #3) — its limit is 2: the newest (#3) goes back to Idea " + ends])
        on_a_sound_slice = item(19, "Build", slice_="pixel-games", waiting="the PO", since="2026-11-19")
        self.assertEqual(check_backlog.problems(full, bin_items=[on_a_sound_slice]),
                         ["Waiting on the PO (spark) holds 3 (#1, #2, bin #19) — its limit is 2: the newest (bin #19) goes back "
                          "to Idea " + ends])

    def test_the_expedite_lends_the_waiting_total_no_place_and_a_waiting_expedite_lends_its_stage_none(self):
        full = [item(1, "Review", waiting="the PO", since="2026-11-10"), item(2, "Build", waiting="the PO", since="2026-11-11")]
        rushed = item(9, "Build", labels=("story", "expedite"), waiting="the PO", since="2026-11-19")
        said = check_backlog.problems(full + [rushed])
        self.assertEqual(len(said), 1, said)
        self.assertIn("Waiting on the PO (spark) holds 3 (#1, #2, #9) — its limit is 2", said[0])
        # The expedite that waits is not among Build's cards, so Build gets no extra place from it.
        self.assertEqual(check_backlog.problems([item(n, "Build") for n in range(3, 9)] + [rushed]),
                         ["Build (spark) holds 6 (#3, #4, #5, #6, #7, #8) — its limit is 5: finish one before starting another"])

    def test_an_undated_wait_on_the_po_is_still_named_and_counts_as_the_newest(self):
        cards = [item(1, "Review", waiting="the PO", since="2026-11-10"), item(2, "Build", waiting="the PO"),
                 item(3, "Design", waiting="the PO", since="2026-11-19")]
        said = check_backlog.problems(cards)
        self.assertEqual(said[0], "#2 P2 — x: waits on the PO since nobody knows — set Waiting since")
        self.assertIn("holds 3 (#1, #3, #2) — its limit is 2: the newest (#2) goes back to Idea", said[1])

    def test_waits_apart_is_a_wait_on_the_po_in_a_working_stage_and_nothing_else(self):
        for stage in ("Discovery", "Design", "Build", "Review"):
            self.assertTrue(check_backlog.waits_apart(item(1, stage, waiting="the PO")), stage)
        for stage in ("Idea", "Ready", "Done", None):
            self.assertFalse(check_backlog.waits_apart(item(1, stage, waiting="the PO")), stage)
        self.assertFalse(check_backlog.waits_apart(item(1, "Review", waiting="hardware")))
        self.assertFalse(check_backlog.waits_apart(item(1, "Review")))

    def test_discovery_design_and_review_are_held_across_both_lanes(self):
        # P918's Done-when: "The limits of 2 in Discovery, Design and Review stay shared across the board"; Review's is 3 since P1037.
        for stage, limit in (("Discovery", 2), ("Design", 4), ("Review", 3)):
            with self.subTest(stage=stage):
                cards = [item(1, stage), item(2, stage, slice_="graphics library"), item(3, stage, slice_="pixel-games"),
                         item(4, stage), item(5, stage)][:limit + 1]
                self.assertEqual(check_backlog.problems(cards[:limit]), [])
                self.assertEqual([line for line in check_backlog.problems(cards) if line.startswith(stage)],
                                 ["%s holds %d (%s) — its limit is %d: finish one before starting another"
                                  % (stage, limit + 1, ", ".join("#%d" % n for n in range(1, limit + 2)), limit)])

    def test_a_card_that_waits_on_the_po_in_review_is_still_asked_for_its_needed_by_and_its_slice(self):
        # Counted apart is not set aside: the commitment's questions (JUDGED) are asked of a card that waits, too.
        said = check_backlog.problems([item(8, "Review", needed="", slice_=None, waiting="the PO", since="2026-11-17")])
        self.assertEqual(said, ["#8 P8 — x: no `Needed by` — W14: an item names the design that needs it",
                                "#8 P8 — x: on no slice or milestone of the story map"])

    def test_eight_in_flight_is_the_cap_and_passes(self):
        self.assertEqual(check_backlog.problems(eight()), [])

    def test_a_closed_card_in_build_takes_no_place_in_the_flight_or_the_stage(self):
        # P1977's review: a PR that merges with "Closes #N" closes the card while it still stands in Build or Review.
        self.assertEqual(check_backlog.problems(eight() + [item(9, "Build", closed=True)]), [])

    def test_eight_in_flight_is_too_many_even_with_no_stage_over_its_limit(self):
        self.assertEqual(check_backlog.problems(eight() + [item(9, "Build")]),
                         ["In flight (spark) holds 9 (#1, #2, #3, #4, #5, #6, #7, #8, #9) — " + IN_FLIGHT_SAYS])

    def test_an_epic_in_discovery_or_design_rides_on_its_stories(self):
        # R9's experiment A (the PO, 2026-10-18, broad form): an epic takes no slot in any stage. An epic and two
        # stories: counted, the epic would be a third card and break the limit of 2.
        for stage, limit in (("Discovery", 2), ("Design", 4)):
            with self.subTest(stage=stage):
                stories = [item(n, stage) for n in range(2, limit + 2)]
                self.assertEqual(check_backlog.problems([item(1, stage, labels=("epic",))] + stories), [])
                # The other side: its stories still count, and one more is named.
                self.assertEqual(check_backlog.problems([item(1, stage, labels=("epic",))] + stories + [item(limit + 2, stage)]),
                                 ["%s holds %d (%s) — its limit is %d: finish one before starting another"
                                  % (stage, limit + 1, ", ".join("#%d" % n for n in range(2, limit + 3)), limit)])

    def test_an_epic_in_discovery_is_not_a_ninth_card_in_flight(self):
        # Eight stories fill the flight; the epic beside them is no ninth. Before R9 this board failed (P136 and P94).
        stories = [item(2, "Discovery"), item(3, "Discovery"), item(4, "Design"), item(5, "Design"), item(6, "Build"),
                   item(7, "Build"), item(8, "Review"), item(10, "Review")]
        self.assertEqual(check_backlog.problems([item(1, "Discovery", labels=("epic",))] + stories), [])
        # The other side: a ninth story beside the epic is still named.
        self.assertEqual(check_backlog.problems([item(1, "Discovery", labels=("epic",))] + stories + [item(9, "Build")]),
                         ["In flight (spark) holds 9 (#2, #3, #4, #5, #6, #7, #8, #10, #9) — " + IN_FLIGHT_SAYS])

    def test_an_epic_in_ready_is_not_counted_there(self):
        # An epic counts in no stage (R9's experiment A), and Ready is a queue, not work.
        self.assertEqual(check_backlog.problems([item(n) for n in (1, 2, 3, 4)] + [item(6, labels=("epic",))]), [])

    def test_an_epic_in_build_or_review_rides_on_its_stories(self):
        # An epic and two stories: counted, the epic would be a third card and break Build's limit of 2.
        self.assertEqual(check_backlog.problems([item(1, "Build", labels=("epic",)), item(2, "Build"),
                                                 item(7, "Build")]), [])
        self.assertEqual(check_backlog.problems([item(4, "Review", labels=("epic",)), item(5, "Review"),
                                                 item(6, "Review")]), [])

    def test_counts_is_the_one_rule_the_status_shares(self):
        self.assertEqual([check_backlog.counts(e) for e in (item(1, "Discovery", labels=("epic",)),
                                                            item(2, "Build", labels=("epic",)),
                                                            item(3, "Build", labels=("task",), parent=1), item(4, "Build"))],
                         [False, False, False, True])

    def test_one_expedite_may_take_a_stage_one_over_its_limit(self):
        rushed = item(9, "Build", labels=("story", "expedite"))
        self.assertEqual(check_backlog.problems([item(n, "Build") for n in range(1, 6)] + [rushed]), [])

    def test_a_stage_two_over_its_limit_fails_even_with_an_expedite(self):
        rushed = item(9, "Build", labels=("story", "expedite"))
        said = check_backlog.problems([item(n, "Build") for n in range(1, 7)] + [rushed])
        self.assertEqual(said, ["Build (spark) holds 7 (#1, #2, #3, #4, #5, #6, #9) — its limit is 5: finish one before starting another"])

    def test_two_expedites_are_named(self):
        said = check_backlog.problems([item(1, "Build", labels=("story", "expedite")), item(2, "Review", labels=("story", "expedite"))])
        self.assertEqual(said, ["2 cards labelled expedite (#1, #2) — one at a time, on the PO's word"])

    def test_a_story_and_the_task_riding_on_it_labelled_expedite_are_one_expedite(self):
        # A task rides on its story and is counted nowhere itself, so labelling both is one rush, not two. A task with no
        # parent story is a card of its own, and a second rush beside the story.
        story = item(1, "Build", labels=("story", "expedite"))
        task = item(2, "Build", labels=("task", "expedite"), parent=1)
        self.assertEqual(check_backlog.problems([story, task]), [])
        self.assertEqual(check_backlog.problems([], bin_items=[story, task]), [])
        orphan = item(3, "Build", labels=("task", "expedite"))
        self.assertEqual(check_backlog.problems([story, orphan]),
                         ["2 cards labelled expedite (#1, #3) — one at a time, on the PO's word"])

    def test_an_expedite_lets_eight_fly(self):
        cards = eight() + [item(9, "Build", labels=("story", "expedite"))]
        self.assertEqual(check_backlog.problems(cards), [])

    def test_an_expedite_epic_in_build_is_not_the_work_and_allows_nothing(self):
        epic = item(9, "Build", labels=("epic", "expedite"))
        said = check_backlog.problems([item(n, "Build") for n in range(1, 7)] + [epic])
        self.assertEqual(said, ["Build (spark) holds 6 (#1, #2, #3, #4, #5, #6) — its limit is 5: finish one before starting another"])

    def test_two_expedites_in_one_stage_get_no_extra_place(self):
        # The allowance is for exactly one: with two the gate names the lane AND holds the stage to its limit.
        said = check_backlog.problems([item(1, "Build"), item(2, "Build"), item(5, "Build"), item(6, "Build"), item(7, "Build"),
                                       item(3, "Build", labels=("story", "expedite")),
                                       item(4, "Build", labels=("story", "expedite"))])
        self.assertEqual(said, ["2 cards labelled expedite (#3, #4) — one at a time, on the PO's word",
                                "Build (spark) holds 7 (#1, #2, #5, #6, #7, #3, #4) — its limit is 5: finish one before starting another"])

    def test_an_expedite_lends_its_own_stage_the_extra_place_and_no_other(self):
        # The expedite sits in Build; Review, with four, is still over its limit of 3.
        said = check_backlog.problems([item(1, "Review"), item(2, "Review"), item(3, "Review"), item(4, "Review"),
                                       item(9, "Build", labels=("story", "expedite"))])
        self.assertEqual(said, ["Review holds 4 (#1, #2, #3, #4) — its limit is 3: finish one before starting another"])

    def test_a_done_card_keeps_its_label_and_is_not_counted_as_an_expedite(self):
        # A label stays on a card when it is Done: the lane must free up, or the second expedite would fail for good.
        finished = item(1, "Done", labels=("story", "expedite"))
        self.assertEqual(check_backlog.problems([finished, item(2, "Build", labels=("story", "expedite"))]), [])

    def test_a_card_with_no_labels_key_is_not_an_expedite_and_not_a_crash(self):
        # counts() reads a missing "labels" as none; the lane must too, or one unlabelled card stops every push.
        bare = item(1, "Build")
        del bare["labels"]
        self.assertEqual(check_backlog.problems([bare, item(2, "Build")]), [])

    def test_an_expedite_lends_ready_no_place(self):
        # The expedite enters Build (the spec's table): a working stage may hold it one over its limit, Ready never may.
        cards = [item(1), item(2), item(3), item(4), item(9, labels=("story", "expedite"))]
        self.assertEqual(check_backlog.problems(cards),
                         ["Ready (spark) holds 5 (#1, #2, #3, #4, #9) — its limit is 4: the PO moves one back to Idea"])

    def test_the_bin_s_cards_in_flight_count_in_the_same_total(self):
        bin_cards = [item(19, "Build")]
        said = check_backlog.problems(eight(), bin_items=bin_cards)
        self.assertEqual(said, ["In flight (spark) holds 9 (#1, #2, #3, #4, #5, #6, #7, #8, bin #19) — its limit is 8: the spark lane finishes one before starting another"])

    def test_the_bin_s_cards_do_not_fill_spark_s_stages(self):
        said = check_backlog.problems([item(n, "Build") for n in range(1, 6)], bin_items=[item(19, "Build")])
        self.assertEqual(said, [])

    def test_the_bin_s_board_unread_counts_spark_alone(self):
        self.assertEqual(check_backlog.problems([item(1, "Build")], bin_items=None), [])

    def test_the_bin_s_cards_outside_a_working_stage_or_riding_on_a_story_do_not_fly(self):
        # Spark's eight are the cap. Not one of the bin's six is a ninth: a card in Idea, Ready or Done is no work in flight,
        # neither is one with no Status, a task under its story rides on it, and an epic in Build is its stories' (counts()).
        spark = eight()
        bin_cards = [item(20, "Idea"), item(21, "Ready"), item(22, "Done"), item(23, None),
                     item(24, "Build", labels=("task",), parent=19), item(25, "Build", labels=("epic",))]
        self.assertEqual(check_backlog.problems(spark, bin_items=bin_cards), [])

    def test_the_bin_s_cards_are_asked_for_no_needed_by_and_no_slice(self):
        # Needed by and the slice are spark's: the gate asks them of spark's cards only.
        self.assertEqual(check_backlog.problems([], bin_items=[item(19, "Ready", slice_=None, needed="")]), [])

    def test_a_bin_expedite_lends_the_flight_its_one_extra_place(self):
        spark = eight()
        self.assertEqual(check_backlog.problems(spark, bin_items=[item(19, "Build", labels=("story", "expedite"))]), [])

    def test_a_bin_expedite_lends_none_of_spark_s_stages_a_place(self):
        said = check_backlog.problems([item(n, "Build") for n in range(1, 7)],
                                      bin_items=[item(19, "Build", labels=("story", "expedite"))])
        self.assertEqual(said, ["Build (spark) holds 6 (#1, #2, #3, #4, #5, #6) — its limit is 5: finish one before starting another"])

    def test_one_expedite_on_each_board_is_two_and_both_are_named(self):
        said = check_backlog.problems([item(1, "Build", labels=("story", "expedite"))],
                                      bin_items=[item(19, "Review", labels=("story", "expedite"))])
        self.assertEqual(said, ["2 cards labelled expedite (#1, bin #19) — one at a time, on the PO's word"])

    def test_two_expedites_in_the_flight_across_both_boards_get_no_extra_place(self):
        spark = eight()
        spark[4] = item(5, "Build", labels=("story", "expedite"))
        said = check_backlog.problems(spark, bin_items=[item(19, "Build", labels=("story", "expedite"))])
        self.assertEqual(said, ["2 cards labelled expedite (#5, bin #19) — one at a time, on the PO's word",
                                "In flight (spark) holds 9 (#1, #2, #3, #4, #5, #6, #7, #8, bin #19) — its limit is 8: the spark lane finishes one before starting another"])

    def test_a_done_bin_card_keeps_its_label_and_is_not_counted_as_an_expedite(self):
        finished = item(19, "Done", labels=("story", "expedite"))
        self.assertEqual(check_backlog.problems([item(1, "Build", labels=("story", "expedite"))], bin_items=[finished]), [])

    def test_the_bin_s_ninth_card_flies_in_every_working_stage_but_an_epic_does_not(self):
        spark = eight()
        for stage in ("Discovery", "Design", "Build", "Review"):
            with self.subTest(status=stage):
                self.assertEqual(check_backlog.problems(spark, bin_items=[item(19, stage)]),
                                 ["In flight (spark) holds 9 (#1, #2, #3, #4, #5, #6, #7, #8, bin #19) — its limit is 8: the spark lane finishes one before starting another"])
        # R9's experiment A: the bin's epic counts nowhere, as spark's does not.
        self.assertEqual(check_backlog.problems(spark, bin_items=[item(19, "Discovery", labels=("epic",))]), [])

    def test_a_bench_card_of_the_bin_sits_outside_the_flight_total(self):
        # The spec §1: "A bench session is your hands, so it sits outside them" — the labelled card alone, not the bin's others.
        spark = eight()
        bench = item(19, "Build", labels=("story", "bench"))
        self.assertEqual(check_backlog.problems(spark, bin_items=[bench]), [])
        self.assertEqual(check_backlog.problems(spark, bin_items=[bench, item(20, "Build")]),
                         ["In flight (spark) holds 9 (#1, #2, #3, #4, #5, #6, #7, #8, bin #20) — its limit is 8: the spark lane finishes one before starting another"])

    def test_the_bin_s_undated_wait_is_named_apart_from_spark_s(self):
        said = check_backlog.problems([item(3, "Discovery", waiting="the PO")], bin_items=[item(19, "Idea", waiting="the PO")])
        self.assertEqual(said, ["#3 P3 — x: waits on the PO since nobody knows — set Waiting since",
                                "bin #19 P19 — x: waits on the PO since nobody knows — set Waiting since"])

    def test_the_bin_s_undated_wait_is_named_in_every_open_stage(self):
        # As on spark's board a wait is no commitment-stage question: a card with no Status is named like the rest (a
        # staged card beside it, or the board would have no stage at all: TheStageTest).
        for status in (None, "Idea", "Discovery", "Design", "Ready", "Build", "Review"):
            with self.subTest(status=status):
                self.assertEqual(check_backlog.problems([], bin_items=[item(18, "Idea"), item(19, status, waiting="the PO")]),
                                 ["bin #19 P19 — x: waits on the PO since nobody knows — set Waiting since"])

    def test_a_dated_wait_on_the_bin_passes_and_a_done_card_s_wait_is_not_judged(self):
        bin_cards = [item(19, "Idea", waiting="the PO", since="2026-10-06"), item(20, "Done", waiting="the PO"),
                     item(21, "Build", labels=("task",), parent=19, waiting="the PO", since="2026-10-06")]
        self.assertEqual(check_backlog.problems([], bin_items=bin_cards), [])

    def test_a_riding_task_s_undated_wait_is_named_on_either_board(self):
        # The wait is asked of every open card, as the status lists it (board._waits skips only a Done card): a task that
        # rides on its story is not counted or asked for a Needed by, but whoever it waits on is still owed a date.
        task = item(2, "Build", needed="", slice_=None, labels=("task",), parent=1, waiting="the PO")
        self.assertEqual(check_backlog.problems([item(1, "Build"), task]),
                         ["#2 P2 — x: waits on the PO since nobody knows — set Waiting since"])
        self.assertEqual(check_backlog.problems([], bin_items=[item(19, "Build"), dict(task, parent=19)]),
                         ["bin #2 P2 — x: waits on the PO since nobody knows — set Waiting since"])
        self.assertEqual(check_backlog.problems([item(1, "Build"), dict(task, status="Done")]), [])
        self.assertEqual(check_backlog.problems([item(1, "Build"), dict(task, **{"waiting since": "2026-10-06"})]), [])

    def test_a_done_item_is_not_judged_again(self):
        self.assertEqual(check_backlog.problems([item(5, "Done", needed="", slice_=None)]), [])

    def test_done_and_idea_carry_no_limit(self):
        self.assertEqual(check_backlog.problems([item(n, "Done") for n in range(9)] + [item(20 + n, "Idea") for n in range(9)]), [])

    def test_the_recorded_board_reads(self):
        # The answer gh printed when the board was migrated keeps every limit, and every card from Ready on has its Needed
        # by and slice. Its one wait — #15, on the PO — was never dated: the rule that names an undated wait (P146) is
        # newer than the recording, so the recording stays as gh printed it and the gate names that wait and nothing else.
        # (It is also real gh output, and `waiting on` is the key it prints.)
        items = json.loads((ROOT / "tests" / "data" / "p102a-items.json").read_text())["items"]
        self.assertTrue(items)
        self.assertEqual(check_backlog.problems(items),
                         ["#15 R2.6 — A fourth cold test: waits on the PO since nobody knows — set Waiting since"],
                         "the board as migrated keeps every limit; only its undated wait is named")

    def test_a_body_with_windows_line_endings_reads_as_filled(self):
        crlf = item(1)
        crlf["content"]["body"] = crlf["content"]["body"].replace("\n", "\r\n")
        self.assertEqual(check_backlog.problems([crlf]), [])

    def test_a_task_rides_on_its_story(self):
        task = item(2, "Build", needed="", slice_=None, labels=("task",), parent=1)
        self.assertEqual(check_backlog.problems([item(1, "Build"), task]), [])

    def test_a_task_with_no_parent_story_counts_as_a_card(self):
        orphan = item(9, "Build", labels=("task",), parent=None)
        self.assertTrue(check_backlog.counts(orphan))
        said = check_backlog.problems([item(n, "Build") for n in range(1, 6)] + [orphan])
        self.assertEqual(said, ["Build (spark) holds 6 (#1, #2, #3, #4, #5, #9) — its limit is 5: finish one before starting another"])

    def test_a_task_under_its_story_rides_on_it(self):
        self.assertFalse(check_backlog.counts(item(9, "Build", labels=("task",), parent=1)))
        self.assertEqual(check_backlog.problems([item(1, "Build"), item(2, "Build"),
                                                 item(9, "Build", labels=("task",), parent=1)]), [])

    def test_a_parent_matters_for_tasks_only_a_story_under_its_epic_still_counts(self):
        stories = [item(n, "Build", parent=24) for n in (1, 2, 3, 4, 5, 6)]
        self.assertEqual([check_backlog.counts(story) for story in stories], [True] * 6)
        self.assertEqual(check_backlog.problems(stories),
                         ["Build (spark) holds 6 (#1, #2, #3, #4, #5, #6) — its limit is 5: finish one before starting another"])

    def test_a_story_under_its_epic_is_still_judged_on_needed_by(self):
        self.assertEqual(check_backlog.problems([item(4, parent=24, needed="")]),
                         ["#4 P4 — x: no `Needed by` — W14: an item names the design that needs it"])

    def test_a_parentless_task_is_judged_on_needed_by_and_slice_like_a_card(self):
        said = check_backlog.problems([item(9, "Ready", labels=("task",), parent=None, slice_="", needed="")])
        self.assertEqual(said, ["#9 P9 — x: no `Needed by` — W14: an item names the design that needs it",
                                "#9 P9 — x: on no slice or milestone of the story map"])

    def test_a_wait_with_no_since_is_named(self):
        self.assertEqual(check_backlog.problems([item(3, "Discovery", waiting="the PO")]),
                         ["#3 P3 — x: waits on the PO since nobody knows — set Waiting since"])

    def test_a_dated_wait_passes_and_any_waited_on_name_is_checked(self):
        self.assertEqual(check_backlog.problems([item(3, "Discovery", waiting="the PO", since="2026-10-06")]), [])
        self.assertEqual(check_backlog.problems([item(3, "Discovery", waiting="Petr")]),
                         ["#3 P3 — x: waits on Petr since nobody knows — set Waiting since"])

    def test_a_done_card_s_stale_wait_is_not_judged(self):
        self.assertEqual(check_backlog.problems([item(3, "Done", waiting="the PO")]), [])

    def test_an_undated_wait_is_named_in_every_open_stage_not_only_from_ready_on(self):
        # Unlike Needed by and the slice, a wait is no commitment-stage question: the recorded board's one wait (#15)
        # sits in Idea. A card with no Status is named like the rest (a staged card beside it: TheStageTest).
        for status in (None, "Idea", "Discovery", "Design", "Ready", "Build", "Review"):
            with self.subTest(status=status):
                self.assertEqual(check_backlog.problems([item(1, "Idea"), item(3, status, waiting="the PO")]),
                                 ["#3 P3 — x: waits on the PO since nobody knows — set Waiting since"])

    def said(self, run):
        """main()'s exit code and what it printed, with gh answered by `run`."""
        with mock.patch.object(check_backlog.subprocess, "run", side_effect=run), mock.patch("sys.stdout") as out:
            code = check_backlog.main()
        return code, "".join(call.args[0] for call in out.write.call_args_list)

    def test_main_reads_each_task_s_parent_story_from_its_card_in_three_calls(self):
        # P811: the parent comes with the card, so the look is the project list and one page of each board — no
        # parents query after it.
        items = [item(1, "Build"), item(2, "Build"), item(9, "Build", labels=("task",), parent=1), item(8, "Done", labels=("task",))]
        run, asked = gh_pages(items)
        code, printed = self.said(run)
        self.assertEqual((code, printed), (0, "  backlog: 3 open, the limits hold; the bin: 0 open\n"
                                              "  backlog: the board read cost 3 GraphQL points in 3 calls; 3,997 of 5,000 left this hour\n"))
        self.assertEqual(len(asked), 3)
        self.assertEqual(boards_asked(asked), [(2, None), (1, None)])

    def test_main_appends_one_line_to_the_read_log(self):
        # P2031: the gate's reads are logged beside board.py's, so one file says who spends the points.
        log = board_read.cache_home() / board_read.READ_LOG
        before = len(log.read_text().splitlines()) if log.exists() else 0
        self.said(gh_pages([item(1, "Build")])[0])
        lines = log.read_text().splitlines()
        self.assertEqual((len(lines) - before, json.loads(lines[-1])["points"]), (1, 3))

    def test_main_counts_no_closed_card_as_open(self):
        items = [item(2, "Idea", closed=True), item(1, "Build"), item(3, "Idea", closed=True)]
        code, printed = self.said(gh_pages(items, bin_cards=[item(4, "Idea", closed=True)])[0])
        self.assertEqual((code, printed), (0, "  backlog: 1 open, the limits hold; the bin: 0 open\n"
                                              "  backlog: the board read cost 3 GraphQL points in 3 calls; 3,997 of 5,000 left this hour\n"))

    def test_main_counts_a_task_with_no_parent_story_as_a_card(self):
        items = [item(n, "Build") for n in range(1, 6)] + [item(9, "Build", labels=("task",))]
        code, printed = self.said(gh_pages(items)[0])
        self.assertEqual(code, 1)
        self.assertIn("    Build (spark) holds 6 (#1, #2, #3, #4, #5, #9) — its limit is 5: finish one before starting another", printed)

    def test_main_counts_a_task_under_a_closed_story_as_a_card(self):
        # The story was finished: its task is the work still open, and it counts where it stands — Build holds six.
        task = as_node(item(9, "Build", labels=("task",), parent=1))
        task["content"]["parent"]["closed"] = True
        fives = [item(n, "Build") for n in range(1, 6)]
        code, printed = self.said(gh_pages(fives + [task])[0])
        self.assertEqual(code, 1)
        self.assertIn("    Build (spark) holds 6 (#1, #2, #3, #4, #5, #9) — its limit is 5: finish one before starting another", printed)
        task["content"]["parent"]["closed"] = False
        self.assertEqual(self.said(gh_pages(fives + [task])[0])[0], 0)

    def test_fetch_reads_both_boards_with_each_task_s_parent_from_its_card(self):
        bin_repository = "xmejkal/sisuo-brain-transplant"
        spark_cards = [item(1, "Build"), item(2, "Build", labels=("task",), parent=1)]
        bin_cards = [item(19, "Build", repository=bin_repository), item(20, "Build", labels=("task",), parent=19, repository=bin_repository)]
        run, asked = gh_pages(spark_cards, bin_cards)
        with mock.patch.object(check_backlog.subprocess, "run", side_effect=run):
            items, bin_items, bin_why = check_backlog.fetch()
        self.assertIsNone(bin_why)
        self.assertEqual([(e["content"]["number"], e["parent"]) for e in items], [(1, None), (2, 1)])
        self.assertEqual([(e["content"]["number"], e["parent"], e["content"]["repo"]) for e in bin_items],
                         [(19, None, "sisuo-brain-transplant"), (20, 19, "sisuo-brain-transplant")])

    def test_fetch_keeps_spark_s_items_when_the_bin_s_board_cannot_be_listed(self):
        run, _ = gh_pages([item(1, "Build")], subprocess.TimeoutExpired("gh", 60))
        with mock.patch.object(check_backlog.subprocess, "run", side_effect=run):
            items, bin_items, bin_why = check_backlog.fetch()
        self.assertEqual(([e["content"]["number"] for e in items], bin_items, bin_why), ([1], None, "TimeoutExpired"))

    def test_fetch_says_when_the_project_list_has_no_bin_project(self):
        with mock.patch.object(check_backlog.subprocess, "run", side_effect=gh_pages([item(1, "Build")], titles=("spark",))[0]):
            items, bin_items, bin_why = check_backlog.fetch()
        self.assertEqual(([e["content"]["number"] for e in items], bin_items, bin_why),
                         ([1], None, "no project titled 'the bin' under xmejkal"))

    def test_main_says_when_the_bin_s_board_was_not_read(self):
        code, printed = self.said(gh_pages([item(1, "Build")], subprocess.TimeoutExpired("gh", 60))[0])
        self.assertEqual(code, 0)
        self.assertIn("  backlog: 1 open, the limits hold\n", printed)
        self.assertIn("  backlog: the bin's board could not be read (TimeoutExpired) — its cards were not counted or checked",
                      printed)

    def test_main_says_when_the_project_list_has_no_bin_project(self):
        code, printed = self.said(gh_pages([item(1, "Build")], titles=("spark",))[0])
        self.assertEqual(code, 0)
        self.assertIn("  backlog: 1 open, the limits hold\n", printed)
        self.assertIn("  backlog: the bin's board could not be read (no project titled 'the bin' under xmejkal) — "
                      "its cards were not counted or checked", printed)

    def test_the_summary_says_how_many_of_the_bin_s_cards_are_open(self):
        # Said when the bin was read, as the note is said when it was not: a Done card is no open card.
        code, printed = self.said(gh_pages([item(1, "Build")], [item(19, "Build"), item(20, "Idea"), item(21, "Done")])[0])
        self.assertEqual(code, 0)
        self.assertIn("  backlog: 1 open, the limits hold; the bin: 2 open\n", printed)

    def test_main_says_nothing_of_the_bin_when_its_board_was_read(self):
        code, printed = self.said(gh_pages([item(1, "Build")], [item(19, "Build")])[0])
        self.assertEqual(code, 0)
        self.assertIn("  backlog: 1 open, the limits hold; the bin: 1 open", printed)
        self.assertNotIn("could not be read", printed)

    def test_an_unread_bin_board_does_not_hide_a_broken_limit(self):
        code, printed = self.said(gh_pages([item(n, "Build") for n in range(1, 7)], subprocess.TimeoutExpired("gh", 60))[0])
        self.assertEqual(code, 1)
        self.assertIn("    Build (spark) holds 6 (#1, #2, #3, #4, #5, #6) — its limit is 5: finish one before starting another", printed)
        self.assertIn("the bin's board could not be read (TimeoutExpired)", printed)

    def test_main_counts_the_bin_s_cards_in_flight_and_a_bin_task_under_its_story_rides_on_it(self):
        bin_repository = "xmejkal/sisuo-brain-transplant"
        spark_cards = eight()
        bin_cards = [item(19, "Build", repository=bin_repository), item(20, "Build", labels=("task",), parent=19, repository=bin_repository)]
        code, printed = self.said(gh_pages(spark_cards, bin_cards)[0])
        self.assertEqual(code, 1)
        self.assertIn("  backlog: 8 open, 1 problem(s); the bin: 2 open", printed)
        self.assertIn("    In flight (spark) holds 9 (#1, #2, #3, #4, #5, #6, #7, #8, bin #19) — its limit is 8: the spark lane finishes one before starting another", printed)
        self.assertNotIn("could not be read", printed)

    def test_a_spark_board_that_cannot_be_listed_skips_the_look_and_passes(self):
        code, printed = self.said(gh_pages(subprocess.TimeoutExpired("gh", 60))[0])
        self.assertEqual(code, 0)
        self.assertIn("  backlog: could-not-run — gh or the network could not be reached (TimeoutExpired); the limits were not checked", printed)
        self.assertNotIn("skipped", printed)

    def test_offline_the_gate_says_could_not_run_and_passes(self):
        def run(*args, **kwargs):
            raise FileNotFoundError("gh")
        code, printed = self.said(run)
        self.assertEqual(code, 0)
        self.assertIn("backlog: could-not-run — gh or the network could not be reached (FileNotFoundError); the limits were not checked", printed)
        self.assertNotIn("skipped", printed)

    def test_a_missing_project_fails_the_gate_and_says_so(self):
        code, printed = self.said(gh_pages(titles=("the bin",))[0])
        self.assertEqual(code, 1)
        self.assertIn("no project titled 'spark'", printed)

    def test_main_called_by_check_commit_reads_none_of_its_caller_s_arguments(self):
        # check_commit.py imports the gate and calls main() while its own argv holds a commit: that is not the gate's.
        def run(*args, **kwargs):
            raise FileNotFoundError("gh")
        with mock.patch.object(sys, "argv", ["tools/check_commit.py", "fd25f15"]):
            code, printed = self.said(run)
        self.assertEqual(code, 0)
        self.assertIn("backlog: could-not-run", printed)

    #: gh's own line when nobody is logged in (seen 2026-10-09), behind a blank line this test adds on purpose: the cause
    #: is the first line that says anything.
    NOT_LOGGED_IN = "\nTo get started with GitHub CLI, please run:  gh auth login\nAlternatively, populate the GH_TOKEN env\n"

    def refused(self, stderr):
        return subprocess.CalledProcessError(4, ["gh"], output="", stderr=stderr)

    def test_a_look_gh_refused_says_gh_s_own_first_line(self):
        unread = ("  backlog: could-not-run — gh or the network could not be reached "
                  "(To get started with GitHub CLI, please run:  gh auth login); the limits were not checked\n")

        def refuse_everything(*args, **kwargs):
            raise self.refused(self.NOT_LOGGED_IN)
        listing_refused, _ = gh_pages(self.refused(self.NOT_LOGGED_IN))
        for where, run in (("the project list", refuse_everything), ("spark's items", listing_refused)):
            with self.subTest(where=where):
                code, printed = self.said(run)
                self.assertEqual(code, 0)
                self.assertIn(unread, printed)

    def test_the_bin_s_board_unread_says_gh_s_own_first_line(self):
        run, _ = gh_pages([item(1, "Build"), item(9, "Build", labels=("task",))],
                          self.refused("\nHTTP 502: Bad Gateway (https://api.github.com/graphql)\n"))
        code, printed = self.said(run)
        self.assertEqual(code, 0)
        self.assertIn("  backlog: the bin's board could not be read (HTTP 502: Bad Gateway (https://api.github.com/graphql))",
                      printed)

    def test_a_failure_gh_said_nothing_about_is_named_by_its_kind(self):
        # A missing gh, a timeout, gh silent on stderr, an answer that was no JSON: nothing but the kind to say.
        for error, named in ((FileNotFoundError("gh"), "FileNotFoundError"), (subprocess.TimeoutExpired("gh", 60), "TimeoutExpired"),
                             (self.refused(" \n\n"), "CalledProcessError"), (self.refused(None), "CalledProcessError"),
                             (ValueError("Expecting value"), "ValueError")):
            with self.subTest(named=named):
                self.assertEqual(board_read.cause(error), named)

    def test_a_timeout_s_stderr_in_bytes_is_read_as_text(self):
        # subprocess hands a timed-out run's output back as bytes whatever text= said.
        self.assertEqual(board_read.cause(subprocess.TimeoutExpired("gh", 60, stderr=b"gh: slow network\n")), "gh: slow network")


class TheWholeBoardTest(unittest.TestCase):
    """
    P168 (#106), P811 (#1153): the gate reads the whole board, or says it could not. board_read asks 100 items a page,
    `after` the last page's cursor, until hasNextPage is false — 50 pages at most — and a board whose pages held fewer
    items than its totalCount, or whose items held no issue, is a partial read: could-not-run, said with the numbers,
    never "the limits hold". The bin's board the same way, as the bin's unread line. A draft or a pull request is no
    card. What the read cost is said on every run (P1987). The numbers here are
    written out, never read from the module (W2).
    """

    def said(self, run):
        with mock.patch.object(check_backlog.subprocess, "run", side_effect=run), mock.patch("sys.stdout") as out:
            code = check_backlog.main()
        return code, "".join(call.args[0] for call in out.write.call_args_list)

    def test_a_board_of_101_items_is_read_whole_in_two_pages(self):
        run, asked = gh_pages([item(n, "Idea") for n in range(1, 102)])
        code, printed = self.said(run)
        self.assertEqual((code, printed), (0, "  backlog: 101 open, the limits hold; the bin: 0 open\n"
                                              "  backlog: the board read cost 4 GraphQL points in 4 calls; 3,996 of 5,000 left this hour\n"))
        self.assertEqual(boards_asked(asked), [(2, None), (2, "100"), (1, None)])

    def test_a_board_of_692_items_is_read_whole_in_seven_pages_and_the_bin_s_of_101_in_two(self):
        run, asked = gh_pages([item(n, "Idea") for n in range(1, 693)], [item(n, "Idea") for n in range(1, 102)])
        code, printed = self.said(run)
        self.assertEqual((code, printed), (0, "  backlog: 692 open, the limits hold; the bin: 101 open\n"
                                              "  backlog: the board read cost 10 GraphQL points in 10 calls; 3,990 of 5,000 left this hour\n"))
        self.assertEqual(boards_asked(asked), [(2, None), (2, "100"), (2, "200"), (2, "300"), (2, "400"), (2, "500"),
                                               (2, "600"), (1, None), (1, "100")])

    def test_a_spark_board_read_short_is_could_not_run_naming_both_numbers_and_its_cost(self):
        # Four cards in Build would be named — but the gate never saw the whole board, so it says that instead (W1).
        cards = [item(1, "Build"), item(2, "Build"), item(3, "Build"), item(4, "Build")] + [item(n, "Idea") for n in range(5, 11)]
        code, printed = self.said(gh_pages(cards, says={2: 12})[0])
        self.assertEqual((code, printed), (0, "  backlog: could-not-run — the spark board holds 12 items, 10 were read; the "
                                              "limits were not checked\n  backlog: the board read cost 2 GraphQL points in 2 "
                                              "calls; 3,998 of 5,000 left this hour\n"))

    def test_a_next_page_that_never_ends_stops_at_fifty_pages_and_is_said_short(self):
        run, asked = gh_pages([item(n, "Idea") for n in range(1, 11)], says={2: 130}, endless=True)
        code, printed = self.said(run)
        self.assertEqual(code, 0)
        self.assertIn("  backlog: could-not-run — the spark board holds 130 items, 10 were read; the limits were not checked\n",
                      printed)
        self.assertEqual(len([number for number, _ in boards_asked(asked) if number == 2]), 50)

    def test_a_bin_board_read_in_part_is_the_bin_s_unread_line_and_spark_is_judged_alone(self):
        spark = [item(n, "Build") for n in range(1, 7)]
        code, printed = self.said(gh_pages(spark, [item(19, "Build"), item(20, "Build")], says={1: 25})[0])
        self.assertEqual(code, 1)
        self.assertEqual(printed, "  backlog: 6 open, 1 problem(s)\n"
                                  "    Build (spark) holds 6 (#1, #2, #3, #4, #5, #6) — its limit is 5: finish one before starting another\n"
                                  "  backlog: the bin's board could not be read (it holds 25 items, 2 were read) — its cards were "
                                  "not counted or checked\n"
                                  "  backlog: the board read cost 3 GraphQL points in 3 calls; 3,997 of 5,000 left this hour\n")

    def test_a_draft_or_a_pull_request_is_no_card_and_no_short_read(self):
        # A draft in Build would make Build hold six; it is no backlog item, so the limits hold (P811).
        code, printed = self.said(gh_pages([item(n, "Build") for n in range(1, 6)] + [DRAFT])[0])
        self.assertEqual((code, printed), (0, "  backlog: 5 open, the limits hold; the bin: 0 open\n"
                                              "  backlog: the board read cost 3 GraphQL points in 3 calls; 3,997 of 5,000 left this hour\n"))

    def test_a_board_whose_items_hold_no_issue_is_could_not_run_not_zero_open(self):
        # Else "0 open, the limits hold" would pass over a board nobody read (W1).
        code, printed = self.said(gh_pages([DRAFT, DRAFT])[0])
        self.assertEqual(code, 0)
        self.assertIn("  backlog: could-not-run — the spark board holds 2 items and none of them was read as an issue; the "
                      "limits were not checked\n", printed)

    def test_a_null_project_is_could_not_run_naming_its_number(self):
        # GitHub answers a number with no project as null: a look it could not make, named — never a traceback.
        def run(args, **kwargs):
            if "query=" + board_read.PROJECTS in args:
                return mock.Mock(stdout=json.dumps({"data": {"user": {"projectsV2": {"nodes": [{"number": 2, "title": "spark"}]}}}}))
            return mock.Mock(stdout=json.dumps({"data": {"user": {"projectV2": None}}}))
        code, printed = self.said(run)
        self.assertEqual((code, printed), (0, "  backlog: could-not-run — gh or the network could not be reached (no project "
                                              "numbered 2 under xmejkal); the limits were not checked\n"))

    def test_a_project_list_answering_no_user_is_could_not_run_not_a_traceback(self):
        def run(args, **kwargs):
            return mock.Mock(stdout=json.dumps({"data": {"user": None}}))
        code, printed = self.said(run)
        self.assertEqual((code, printed), (0, "  backlog: could-not-run — gh or the network could not be reached (TypeError); the "
                                              "limits were not checked\n"))

    def test_the_cost_line_sums_every_call_and_gives_the_last_remaining(self):
        code, printed = self.said(gh_pages([item(1, "Idea")], cost=20)[0])
        self.assertEqual((code, printed), (0, "  backlog: 1 open, the limits hold; the bin: 0 open\n"
                                              "  backlog: the board read cost 60 GraphQL points in 3 calls; 3,997 of 5,000 left "
                                              "this hour\n"))
        code, printed = self.said(gh_pages([item(1, "Idea")], cost=17)[0])  # 51
        self.assertIn("the board read cost 51 GraphQL points in 3 calls", printed)
        code, printed = self.said(gh_pages([item(1, "Idea")], cost=16)[0])  # 48: a whole look says its cost too (P1987)
        self.assertIn("the board read cost 48 GraphQL points in 3 calls", printed)

    def test_the_cost_line_gives_the_lowest_remaining_when_the_answers_come_out_of_order(self):
        # Seen on 2026-11-13: GitHub's answers carried 4377, 4284, 4376 — the last one is not the latest.
        left = {1: 4377, 2: 4284, 3: 4376}
        code, printed = self.said(gh_pages([item(1, "Idea")], cost=20, remaining=left.get)[0])
        self.assertIn("  backlog: the board read cost 60 GraphQL points in 3 calls; 4,284 of 5,000 left this hour\n", printed)

    def test_no_cost_line_when_no_call_answered(self):
        def run(*args, **kwargs):
            raise FileNotFoundError("gh")
        code, printed = self.said(run)
        self.assertEqual((code, printed), (0, "  backlog: could-not-run — gh or the network could not be reached "
                                              "(FileNotFoundError); the limits were not checked\n"))


#: The cost line of a look of three calls at 1 point each that was not whole (P1987: said on every run).
COST = "  backlog: the board read cost 3 GraphQL points in 3 calls; 3,997 of 5,000 left this hour\n"


class TheStageTest(unittest.TestCase):
    """
    P167 (#105): one rule for where a card stands, check_backlog.stage_of, read by the gate and the status. The stages
    the gate knows are written out here (W2): Idea, Discovery, Design, Ready, Build, Review, Done. A card in any other
    stage is could-not-run naming the card and the stage — a renamed stage is a decision, not a silent skip — and the
    gate judges nothing. A card with no Status (GitHub's "No status" column) is Idea: not counted, not judged, and said in
    one line. A board whose every card lacks a Status is not new items but a changed field: could-not-run naming the shape.
    """

    def test_stage_of_is_the_status_the_gate_knows_and_idea_for_none(self):
        for stage in ("Idea", "Discovery", "Design", "Ready", "Build", "Review", "Done"):
            with self.subTest(stage=stage):
                self.assertEqual(check_backlog.stage_of(item(1, stage)), stage)
        self.assertEqual(check_backlog.stage_of(item(1, None)), "Idea")
        self.assertEqual(check_backlog.stage_of(item(1, "")), "Idea")
        self.assertEqual(check_backlog.stage_of({"content": {"number": 1, "title": "x"}}), "Idea")

    def test_a_stage_the_gate_does_not_know_names_the_card_and_the_stage(self):
        with self.assertRaises(check_backlog.UnknownStage) as caught:
            check_backlog.stage_of(item(3, "Doing"))
        self.assertEqual(str(caught.exception), '#3 P3 — x is in a stage the gate does not know: "Doing"')

    def test_problems_judges_nothing_over_a_card_in_an_unknown_stage_on_either_board(self):
        # Build holds four — and the gate must not say so: it never saw the whole board's shape.
        crowded = [item(1, "Build"), item(2, "Build"), item(3, "Build"), item(4, "Build")]
        with self.assertRaisesRegex(check_backlog.UnknownStage, '^#5 P5 — x is in a stage the gate does not know: "Parked"$'):
            check_backlog.problems(crowded + [item(5, "Parked")])
        with self.assertRaisesRegex(check_backlog.UnknownStage, '^bin #19 P19 — x is in a stage the gate does not know: "Doing"$'):
            check_backlog.problems(crowded, bin_items=[item(19, "Doing")])

    def test_no_stage_names_the_cards_with_none_on_either_board_and_is_silent_when_every_card_has_one(self):
        self.assertEqual(check_backlog.no_stage([item(1, "Idea"), item(2, None), item(5, None)], bin_items=[item(20, None), item(21, "Ready")]),
                         "3 card(s) have no stage: #2, #5, bin #20")
        self.assertIsNone(check_backlog.no_stage([item(1, "Idea")], bin_items=[item(21, "Ready")]))
        self.assertIsNone(check_backlog.no_stage([], bin_items=None))

    def test_a_board_whose_every_card_has_no_stage_is_could_not_run_naming_the_shape(self):
        shape = "^no card of the 2 on the spark board has a Status — the field's keys may have changed, or every card is new$"
        with self.assertRaisesRegex(check_backlog.UnknownStage, shape):
            check_backlog.no_stage([item(1, None), item(2, None)])
        with self.assertRaisesRegex(check_backlog.UnknownStage, shape):
            check_backlog.problems([item(1, None), item(2, None)])
        # The bin's board in that shape is fetch()'s to set aside (the bin's unread line); here it is cards in no stage.
        self.assertEqual(check_backlog.no_stage([item(1, "Idea")], bin_items=[item(19, None)]), "1 card(s) have no stage: bin #19")
        self.assertEqual(check_backlog.problems([item(1, "Idea")], bin_items=[item(19, None)]), [])

    def test_no_status_on_is_a_board_with_cards_and_none_of_them_staged(self):
        self.assertTrue(check_backlog.no_status_on([item(1, None), item(2, "")]))
        self.assertFalse(check_backlog.no_status_on([item(1, None), item(2, "Idea")]))
        self.assertFalse(check_backlog.no_status_on([]))
        self.assertFalse(check_backlog.no_status_on(None))

    def test_a_bin_board_with_no_status_on_any_card_is_set_aside_and_spark_is_judged_alone(self):
        # One convention for the bin's failing: read in part or with no Status on any card, it is the bin's unread line
        # with its cause, and spark's board is judged alone — here Build holds six, so the gate still fails.
        code, printed = self.gate([item(n, "Build") for n in range(1, 7)], [item(19, None), item(20, None)])
        self.assertEqual(code, 1)
        self.assertEqual(printed, "  backlog: 6 open, 1 problem(s)\n"
                                  "    Build (spark) holds 6 (#1, #2, #3, #4, #5, #6) — its limit is 5: finish one before starting another\n"
                                  "  backlog: the bin's board could not be read (no card of its 2 has a Status) — its cards were "
                                  "not counted or checked\n" + COST)

    def gate(self, spark_cards, bin_cards=()):
        """main()'s exit code and what it printed over a gh reading both boards whole, each call costing 1 point."""
        with mock.patch.object(check_backlog.subprocess, "run", side_effect=gh_pages(spark_cards, bin_cards)[0]), \
                mock.patch("sys.stdout") as out:
            code = check_backlog.main()
        return code, "".join(call.args[0] for call in out.write.call_args_list)

    def test_the_gate_is_could_not_run_over_a_card_in_a_stage_it_does_not_know(self):
        code, printed = self.gate([item(1, "Build"), item(2, "Build"), item(3, "Build"), item(4, "Doing")])
        self.assertEqual(code, 0)
        self.assertEqual(printed, '  backlog: could-not-run — #4 P4 — x is in a stage the gate does not know: "Doing"; '
                                  "the limits were not checked\n" + COST)
        code, printed = self.gate([item(1, "Idea")], [item(19, "Doing")])
        self.assertEqual(code, 0)
        self.assertEqual(printed, '  backlog: could-not-run — bin #19 P19 — x is in a stage the gate does not know: "Doing"; '
                                  "the limits were not checked\n" + COST)

    def test_the_gate_says_which_cards_have_no_stage_and_counts_them_open_as_idea(self):
        # Two in Build and two with no stage: the limits hold (a card with no stage is in no stage), and the two are named.
        code, printed = self.gate([item(1, "Build"), item(2, "Build"), item(3, None), item(5, None)], [item(20, None), item(21, "Idea")])
        self.assertEqual(code, 0)
        self.assertEqual(printed, "  backlog: 4 open, the limits hold; the bin: 2 open\n"
                                  "  backlog: 3 card(s) have no stage: #3, #5, bin #20\n" + COST)

    def test_the_gate_is_could_not_run_when_no_card_has_a_stage(self):
        code, printed = self.gate([item(1, None), item(2, None), item(3, None)])
        self.assertEqual(code, 0)
        self.assertEqual(printed, "  backlog: could-not-run — no card of the 3 on the spark board has a Status — the field's keys "
                                  "may have changed, or every card is new; the limits were not checked\n" + COST)

    def test_a_board_with_every_card_staged_says_nothing_of_stages(self):
        code, printed = self.gate([item(1, "Build"), item(2, "Idea")], [item(19, "Ready")])
        self.assertEqual((code, printed), (0, "  backlog: 2 open, the limits hold; the bin: 1 open\n" + COST))


class TheReleaseTest(unittest.TestCase):
    """P1837 (#2628): the release's slice holds only the cards the PO picked. The slice is a literal here, never the constant."""

    SLICE = "v0.12 The board turns"
    PICKED = {2701, 2703, 2708, 2709, 2710, 2711, 2777, 2778, 2782, 2803, 2806, 2829, 2864, 2876, 2908, 2909,
              2863, 2865, 2885, 2886, 2894, 2895, 2896, 2905, 2911, 2914, 2915, 2917, 2919, 2961,
              2857, 2933, 2971, 2973, 3033, 3035, 3071}  # the PO, 2026-12-15: "prioritize them and lets do it"

    def on_slice(self, number, status="Idea", **kwargs):
        return item(number, status, slice_=self.SLICE, **kwargs)

    def test_a_card_he_did_not_pick_is_named(self):
        said = check_backlog.problems([self.on_slice(3001)])
        self.assertEqual(len(said), 1)
        for words in (self.SLICE, "holds 1 card(s)", "#3001", "the PO did not pick"):
            self.assertIn(words, said[0])

    def test_every_card_he_picked_passes(self):
        self.assertEqual(check_backlog.problems([self.on_slice(n) for n in sorted(self.PICKED)]), [])

    def test_his_pick_is_pinned(self):
        # v0.12, the PO's answer (d) of 2026-12-12 on #2802: the council's frozen list and the cards that joined it since,
        # by spark-coordinator's word (delegated); his merge of P2054 #2917 is his yes. 29 cards.
        self.assertEqual(check_backlog.RELEASE_CARDS, self.PICKED)
        self.assertEqual(check_backlog.RELEASE_SLICE, self.SLICE)

    def test_done_an_epic_a_riding_task_and_a_closed_card_pass(self):
        closed = self.on_slice(3004, "Build")
        closed["content"].update(closed=True, state_reason="NOT_PLANNED")
        cards = [self.on_slice(3001, "Done"), self.on_slice(3002, labels=("epic",)),
                 self.on_slice(3003, labels=("task",), parent=2643), closed]
        self.assertEqual(check_backlog.problems(cards), [])

    def test_another_slice_another_repository_and_the_bins_cards_pass(self):
        self.assertEqual(check_backlog.problems([item(3001, "Idea")]), [])
        self.assertEqual(check_backlog.problems([self.on_slice(3001, repository="xmejkal/other")]), [])
        self.assertEqual(check_backlog.problems([], bin_items=[self.on_slice(3001)]), [])

    def test_two_unpicked_cards_are_one_sentence(self):
        said = check_backlog.problems([self.on_slice(3001), self.on_slice(3002)])
        self.assertEqual(len(said), 1)
        for words in ("holds 2 card(s)", "#3001", "#3002"):
            self.assertIn(words, said[0])


class TheGateSaysWhatItIsTest(unittest.TestCase):
    """P146 council (C1): `--help` explains the gate and its exit codes instead of running it."""

    def gate(self, *args):
        """
        (the finished run of check_backlog.py with `args`, what gh was asked) — with a gh first on PATH that writes down
        every call it gets and fails, so a run that reached the gate leaves a line and never reads a real board.
        """
        fake_bin = Path(tempfile.mkdtemp())
        calls = fake_bin / "gh-calls"
        gh = fake_bin / "gh"
        gh.write_text("#!/bin/sh\necho \"$@\" >> '%s'\nexit 1\n" % calls)
        gh.chmod(0o755)
        environment = dict(os.environ, PATH=str(fake_bin) + os.pathsep + os.environ.get("PATH", ""))
        done = subprocess.run([sys.executable, str(ROOT / "tools" / "check_backlog.py"), *args],
                              capture_output=True, text=True, env=environment, timeout=60)
        return done, (calls.read_text() if calls.exists() else "")

    def test_help_names_what_it_checks_and_its_exit_codes_and_asks_gh_nothing(self):
        done, asked = self.gate("--help")
        said = " ".join(done.stdout.split())  # argparse wraps to the terminal; the words are what is pinned
        self.assertEqual((done.returncode, asked), (0, ""), "--help ran the gate: " + done.stdout)
        for words in ("Discovery 2, Design 4, Review 3", "spark: Ready 4, Build 5; sound: Ready 1, Build 1",
                      "a lane with too many cards in flight, Discovery, Design, Build and Review together: spark 8, sound 2",
                      "sound is pixel-games, graphics library", "every card of the bin's are the spark lane's",
                      "a lane with too many cards that wait on the PO in a working stage: spark 2, sound 2",
                      "in neither its stage nor its lane's flight", "expedite",
                      "Waiting since", "Needed by", "a task with no parent story", "bench",
                      "v0.12 The board turns", "the PO did not pick",
                      "The stages it knows: Idea, Discovery, Design, Ready, Build, Review, Done",
                      "exit codes:", "0 the limits hold — or could-not-run", "1 a problem",
                      'no project titled "spark"', "--tag vX.Y.Z", "the map #2928", "is on no milestone",
                      "With --tag: 0 the tag may go; 1 it waits"):
            with self.subTest(words=words):
                self.assertIn(words, said)

    def test_the_gate_takes_no_arguments(self):
        done, asked = self.gate("HEAD")
        self.assertEqual((done.returncode, asked), (2, ""))
        self.assertIn("unrecognized arguments: HEAD", done.stderr)


MAP_BODY = "Refactoring map.\n\n- [ ] #11 P11 first\n- [x] #12 with #13 and #14\n- [ ] #15 on v0.13\n\nNot yet filed: #99 and #98.\n"


def mapped(body=MAP_BODY):
    """The map card, #2928, as the board holds it."""
    card = item(2928, "Idea", slice_=None)
    card["content"]["body"] = body
    return card


def placed(number, milestone, status="Build", closed=False):
    return item(number, status, slice_=None, milestone=milestone, closed=closed)


def board_of(*cards, with_map=True, held=True):
    """The board of `cards` and the map. With `held`, each card the map lists and `cards` lack is on it too, closed, so a
    test names only the cards it is about."""
    given = {card["content"]["number"] for card in cards}
    rest = [item(n, "Done", slice_=None, closed=True) for n in (11, 15) if held and n not in given]
    return [*cards, *rest, *([mapped()] if with_map else [])]


class TheTagTest(unittest.TestCase):
    """P2069 #2933: `--tag vX.Y.Z` reads milestones only, never a slice, and refuses a tag while a map card holds it."""

    def said(self, tag, *cards, **kwargs):
        return check_backlog.tag_problems(board_of(*cards, **kwargs), tag)

    def test_an_open_map_card_on_the_tags_milestone_refuses_it(self):
        said = self.said("v0.11.1", placed(11, "v0.11.1 No wrong board passes"))
        self.assertEqual(said, ["refactor card #11 P11 — x of the map #2928 is open on v0.11.1"])

    def test_a_done_or_closed_map_card_does_not_refuse(self):
        self.assertEqual(self.said("v0.11.1", placed(11, "v0.11.1 A", status="Done"), placed(12, "v0.11.1 A", closed=True)), [])

    def test_a_card_that_is_not_on_the_map_or_on_another_milestone_does_not_refuse(self):
        self.assertEqual(self.said("v0.11.1", placed(50, "v0.11.1 A"), placed(15, "v0.13.0 B"), placed(11, "v0.11.1 A", "Done")), [])

    def test_an_earlier_milestone_refuses_a_later_tag_and_a_later_one_does_not(self):
        early, late = placed(11, "v0.11.1 A"), placed(15, "v0.13.0 B")
        tagged = placed(50, "v0.12.0 C")
        self.assertEqual(len(self.said("v0.12.0", early, late, tagged)), 1)
        self.assertEqual(self.said("v0.12.0", late, tagged), [])

    def test_versions_sort_as_numbers_so_v0_10_0_is_after_v0_9_0(self):
        self.assertEqual(check_backlog.version_of("v0.10.0"), (0, 10, 0))
        self.assertEqual(len(self.said("v0.10.0", placed(11, "v0.9.0 A"), placed(50, "v0.10.0 B"))), 1)
        self.assertEqual(self.said("v0.9.0", placed(11, "v0.10.0 A"), placed(50, "v0.9.0 B")), [])

    def test_the_tag_matches_the_first_word_exactly_never_a_prefix(self):
        self.assertEqual(self.said("v0.12.1", placed(11, "v0.12.10 A")), ["no milestone of the board starts with v0.12.1 — the tag names no release"])
        self.assertEqual(self.said("v0.12", placed(50, "v0.12.0 A")), ["no milestone of the board starts with v0.12 — the tag names no release"])
        self.assertEqual(self.said("v0.12.1", placed(50, "v0.12.0 A")), ["no milestone of the board starts with v0.12.1 — the tag names no release"])

    def test_an_open_map_card_on_no_milestone_refuses_every_tag_and_a_closed_one_does_not(self):
        base = placed(50, "v0.12.0 A")
        said = self.said("v0.12.0", base, item(15, "Build", slice_="v0.11 X"))
        self.assertEqual(said, ["refactor card #15 P15 — x of the map #2928 is on no milestone that starts with a version"])
        self.assertEqual(self.said("v0.12.0", base, item(15, "Build", slice_=None, closed=True), item(11, "Done", slice_=None)), [])

    def test_a_slice_is_never_read(self):
        # a card on a slice that looks like the tag, with no milestone, counts only by rule (b), never by rule (a)
        said = self.said("v0.12.0", placed(50, "v0.12.0 A"), item(11, "Build", slice_="v0.12.0 The board turns"))
        self.assertEqual(said, ["refactor card #11 P11 — x of the map #2928 is on no milestone that starts with a version"])

    def test_a_number_in_the_maps_prose_or_inside_a_line_is_no_map_card(self):
        # P2069 review: a ticked line (#12) is a card the map marks done, so only the open lines are read
        self.assertEqual(check_backlog.refactor_cards(board_of()), {11, 15})
        self.assertEqual(self.said("v0.12.0", placed(50, "v0.12.0 A"), placed(99, "v0.12.0 A"), placed(13, "v0.12.0 A")), [])

    def test_a_map_card_on_a_milestone_that_starts_with_no_version_refuses_every_tag(self):
        # the PR review: such a card would escape both rules, so it counts as a card on no milestone (rule b)
        said = self.said("v0.12.0", placed(50, "v0.12.0 A"), placed(11, "Later stuff"), placed(15, "v0.12.0: x"))
        self.assertEqual(said, ["refactor card #11 P11 — x of the map #2928 is on no milestone that starts with a version",
                                "refactor card #15 P15 — x of the map #2928 is on no milestone that starts with a version"])

    def test_a_map_card_the_board_does_not_hold_refuses_the_tag(self):
        # the PR review: a card the board does not hold cannot be read, so the tag waits until it is back or its line is ticked
        said = self.said("v0.12.0", placed(50, "v0.12.0 A"), placed(11, "v0.13.0 B"), held=False)
        self.assertEqual(said, ["refactor card #15 of the map #2928 is not on the board, so the tag cannot be checked — put it back on "
                                "the board, or tick its line in the map when it is done"])

    def test_no_map_on_the_board_is_unread(self):
        with self.assertRaises(check_backlog.MapUnread):
            self.said("v0.12.0", placed(50, "v0.12.0 A"), with_map=False)

    def test_a_tag_that_is_no_version_or_names_no_release_is_refused(self):
        for tag in ("v0.12", "0.12.0", "v0.12.0-rc1", "v9.9.9", ""):
            with self.subTest(tag=tag):
                self.assertEqual(self.said(tag, placed(50, "v0.12.0 A")), ["no milestone of the board starts with %s — the tag names no release" % tag])

    def test_the_gate_exits_with_the_verdict_and_an_unreadable_board_makes_the_tag_wait(self):
        def reader(*cards):
            return lambda spent: (board_of(*cards), None, None)

        def unreadable(spent):
            raise board_read.Unreadable("no gh")
        self.assertEqual(check_backlog._tag_gate("v0.11.1", reader(placed(11, "v0.11.1 A")))[:2],
                         (1, ["  release v0.11.1: refused — refactor card #11 P11 — x of the map #2928 is open on v0.11.1"]))
        self.assertEqual(check_backlog._tag_gate("v0.11.1", reader(placed(50, "v0.11.1 A")))[:2],
                         (0, ["  release v0.11.1: no refactor card of the map #2928 is open on it"]))
        self.assertEqual(check_backlog._tag_gate("v0.11.1", unreadable)[:2],
                         (1, ["  release v0.11.1: could-not-run — no gh; the tag waits"]))
        gone = check_backlog._tag_gate("v0.11.1", lambda spent: (board_of(placed(50, "v0.11.1 A"), with_map=False), None, None))
        self.assertEqual(gone[0], 1)
        self.assertIn("the tag waits", gone[1][0])


if __name__ == "__main__":
    unittest.main()
