"""
P811 (#1153): one board reader, board_read.py, shared by the gate and the status. Its query asks what the limits and
the status need and nothing more — each field by its name, 100 items and 10 labels a page, the parent story with the
item — so a page costs 1 GraphQL point (a dry run, 2026-11-13), not 101 as `gh project item-list` asked. The numbers
and the field names are written out here (W2).
"""

import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import board_read  # noqa: E402

NODE = {"content": {"number": 7, "title": "P7 — x", "body": "b", "repository": {"name": "spark"},
                    "labels": {"nodes": [{"name": "task"}]}, "parent": {"number": 3, "closed": False},
                    "createdAt": "2026-12-09T08:00:00Z", "closed": False, "stateReason": None,
                    "milestone": {"title": "v0.11.1 No wrong board passes"}},
        "status": {"name": "Build", "updatedAt": "2026-11-13T10:00:00Z"}, "slice": {"name": "10 The store"},
        "waitingOn": {"name": "the PO"}, "waitingSince": {"date": "2026-11-12"}}


def project(*nodes, held=None):
    return {"id": "P", "items": {"totalCount": len(nodes) if held is None else held, "nodes": list(nodes)},
            "statusUpdates": {"nodes": []}}


class TheReaderTest(unittest.TestCase):
    def test_the_query_asks_four_fields_by_name_and_no_list_of_field_values(self):
        self.assertEqual(re.findall(r"first:(\d+)", board_read.QUERY), ["100", "10", "20"])
        self.assertNotIn("fieldValues(", board_read.QUERY)
        for field in ('status:fieldValueByName(name:"Status")', 'slice:fieldValueByName(name:"Slice")',
                      'waitingOn:fieldValueByName(name:"Waiting on")', 'waitingSince:fieldValueByName(name:"Waiting since")',
                      "parent{number closed}", "milestone{title}", "repository{name}", "rateLimit{cost remaining limit}"):
            with self.subTest(field=field):
                self.assertIn(field, board_read.QUERY)

    def test_a_full_node_is_a_card_with_every_key(self):
        self.assertEqual(board_read.to_items(project(NODE)), [
            {"labels": ["task"], "parent": 3, "status": "Build", "slice": "10 The store", "waiting on": "the PO",
             "waiting since": "2026-11-12", "milestone": "v0.11.1 No wrong board passes", "status_changed": "2026-11-13T10:00:00Z", "item_id": None,
             "content": {"number": 7, "title": "P7 — x", "body": "b", "repo": "spark", "created": "2026-12-09T08:00:00Z",
                         "closed": False, "state_reason": None}}])

    def test_a_card_with_no_milestone_carries_none(self):
        bare = {k: v for k, v in NODE["content"].items() if k != "milestone"}
        self.assertIsNone(board_read.to_items(project(dict(NODE, content=bare)))[0]["milestone"])
        self.assertIsNone(board_read.to_items(project(dict(NODE, content=dict(bare, milestone=None))))[0]["milestone"])

    def test_a_closed_card_says_how_it_closed_and_a_node_without_the_scalars_gives_none(self):
        # P1838: the status reads createdAt, closed and stateReason from the one board read; P1837 reuses them.
        done = dict(NODE, content=dict(NODE["content"], closed=True, stateReason="NOT_PLANNED"))
        content = board_read.to_items(project(done))[0]["content"]
        self.assertEqual((content["closed"], content["state_reason"]), (True, "NOT_PLANNED"))
        bare = {k: v for k, v in NODE["content"].items() if k not in ("createdAt", "closed", "stateReason")}
        content = board_read.to_items(project(dict(NODE, content=bare)))[0]["content"]
        self.assertEqual((content["created"], content["closed"], content["state_reason"]), (None, None, None))

    def test_each_card_keeps_its_board_item_s_id_and_the_query_asks_it_at_the_item_s_level(self):
        # P1021: board.py move writes a card's fields through the board item's id, never the issue's.
        self.assertIn("nodes{id content{", board_read.QUERY)
        self.assertEqual(board_read.to_items(project(dict(NODE, id="PVTI_7")))[0]["item_id"], "PVTI_7")

    def test_a_draft_is_no_card_and_a_board_of_drafts_alone_is_short(self):
        draft = {"content": {}, "status": {"name": "Build"}}
        self.assertEqual(len(board_read.to_items(project(NODE, draft))), 1)
        self.assertIsNone(board_read.unread("it", project(NODE, draft)))
        self.assertEqual(board_read.unread("it", project(draft, draft)), "it holds 2 items and none of them was read as an issue")
        self.assertIsNone(board_read.unread("it", project()))

    def test_a_board_read_short_says_both_numbers(self):
        self.assertEqual(board_read.unread("the spark board", project(NODE, held=130)),
                         "the spark board holds 130 items, 1 were read")

    def test_each_page_s_cost_is_kept_and_a_failure_is_one_error_with_its_cause(self):
        def ask(*args):
            return {"data": {"rateLimit": {"cost": 1, "remaining": 9, "limit": 5000},
                             "user": {"projectV2": dict(project(NODE), items=dict(project(NODE)["items"],
                                                        pageInfo={"hasNextPage": False, "endCursor": None}))}}}
        spent = []
        board_read.read_board(2, ask, spent)
        self.assertEqual(spent, [{"cost": 1, "remaining": 9, "limit": 5000}])

        def null(*args):
            return {"data": {"user": {"projectV2": None}}}
        with self.assertRaisesRegex(board_read.Unreadable, "^no project numbered 2 under xmejkal$"):
            board_read.read_board(2, null)

        def no_user(*args):
            return {"data": {"user": None}}
        with self.assertRaisesRegex(board_read.Unreadable, "^TypeError$"):
            board_read.projects(no_user)

        def refused(*args):
            raise RuntimeError("HTTP 502: Bad Gateway")
        with self.assertRaisesRegex(board_read.Unreadable, "^HTTP 502: Bad Gateway$"):
            board_read.projects(refused)


class TheSeamTest(unittest.TestCase):
    """P2031 Step 1: GhBacklogReader is today's read through one seam; its item() reads one board item for 1 point."""

    def test_item_asks_the_item_query_with_its_id_and_keeps_the_cost(self):
        asks, spent = [], []

        def ask(*args):
            asks.append(args)
            return {"data": {"rateLimit": {"cost": 1, "remaining": 9, "limit": 5000}, "node": NODE}}
        reader = board_read.GhBacklogReader(ask, spent)
        self.assertEqual(reader.item("PVTI_7"), NODE)
        self.assertEqual(asks, [("api", "graphql", "-f", "query=" + board_read.ITEM_QUERY, "-f", "id=PVTI_7")])
        self.assertEqual(len(spent), 1)

    def test_the_plain_reader_is_never_saved_and_is_its_own_fresh_reader(self):
        reader = board_read.GhBacklogReader(None)
        self.assertEqual((reader.saved(2), reader.age(2), reader.fresh() is reader), (False, None, True))
        reader.drop()


class TheReadLogTest(unittest.TestCase):
    """P2031 Step 0: each run that asked GitHub appends one line to the read log."""

    COST = {"cost": 1, "remaining": 9, "limit": 5000}

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / "board-reads.jsonl"

    def test_two_runs_give_two_lines_with_every_key_and_its_value(self):
        board_read.log_read([self.COST, self.COST], self.path, argv=["board.py", "status"])
        board_read.log_read([self.COST], self.path, argv=["check_backlog.py"], saved_s=7)
        first, second = [json.loads(line) for line in self.path.read_text().splitlines()]
        self.assertEqual(sorted(first), ["argv", "at", "calls", "points", "ppid", "saved_s"])
        self.assertRegex(first["at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d$")
        self.assertEqual((first["argv"], first["ppid"], first["points"], first["calls"], first["saved_s"]),
                         (["board.py", "status"], os.getppid(), 2, 2, None))
        self.assertEqual((second["argv"], second["points"], second["calls"], second["saved_s"]),
                         (["check_backlog.py"], 1, 1, 7))

    def test_a_log_that_cannot_be_written_raises_nothing(self):
        board_read.log_read([self.COST], Path(self.folder.name) / "no" / "such" / "log.jsonl")

    def test_a_run_that_asked_nothing_writes_no_line(self):
        board_read.log_read([], self.path)
        self.assertFalse(self.path.exists())


if __name__ == "__main__":
    unittest.main()
