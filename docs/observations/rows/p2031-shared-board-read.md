# P2031: one saved board read for board.py, a move that reads only its card, and a log of each read: rows

Card: [P2031 #2883](https://github.com/xmejkal/spark/issues/2883). The plan was amended after plan council round 1
(2026-12-13; the session lead decided, with the lens and the refuter). Rows 1 to 7 are that round's findings A to G;
rows 8 to 12 are the build's, rows 13 to 20 the review's. This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the read log: each run of `board.py` and of the gate appends one line to `board-reads.jsonl`, so the PR can show who spends the points | council A | acted | `board_read.log_read`, called by `board._say_cost` and `check_backlog.main`; `TheReadLogTest` and one test in each of `test_board` and `test_check_backlog` |
| 2 | only `board.py` reads through the saved read; the push gate and `_tag_gate` always read fresh, so W6 stays true | council B | acted | `check_backlog.fetch` defaults to `GhBacklogReader`; `TheSavedBoardTest.test_the_push_gate_asks_every_page_fresh_after_a_status_saved_it`; row "the gate reads through the saved read" |
| 3 | two sessions that drop at once: one append-only `drops` file, and a read takes the largest time | council C (refuter) | acted | `SavedBacklogReader.drop` and `_dropped`; tests for two drops out of order and for a drop with no folder; rows "the first drop wins" and "a drop with no folder fails" |
| 4 | the seam must not leak: `saved`, `age`, `fresh`, `drop`, per-instance ages | council D, E | acted | no caller reads a private field; `GhBacklogReader.fresh()` returns itself |
| 5 | `_gate()` returns `(code, lines, spent)`; the rows of p168 14 and 15 are re-anchored | council E | acted | `check_backlog._gate`; `--anchors` over all tables passes |
| 6 | `projects()` is not saved; the status's cost line has one short form for a saved read | council F | acted | `SavedBacklogReader.projects` goes to `inner`; `_say_cost` |
| 7 | `node(id:)` answers a `ProjectV2Item` with its field values, for 1 point: a miss falls back to a fresh read of both boards | council G (refuter) | acted | `ITEM_QUERY`, `_with_fresh_card`; `TheSavedMoveTest` (null node, another card's node, a card not in the saved read) |
| 8 | after a miss the cost line would still say "from the saved read", which is false | the builder | acted | `SavedBacklogReader.fresh()` clears the served ages; `test_a_node_of_another_card_reads_both_boards_fresh` and the row "the fresh reader leaves the saved read's age" |
| 9 | the plan asks `test_status_view` to pin `SPARK_BOARD_READ_SECONDS=0` | plan, Step 3 | rejected | `test_status_view` never calls `board.main` or `gather`, so no saved read can reach it; only `test_board` has the pin |
| 10 | the names table (`patterns-and-names.md`) gains `read`/`save`, `fresh`, `saved`, `age` and `drops` | plan, council E | rejected | the table's cells are held to 300 characters (`test_docs`); the words are in `board_read`'s docstring and in `developing.md`, and the Decorator row names `SavedBacklogReader` |
| 11 | `board-reads.jsonl` is never cut, and grows by one line a run | plan risk 5 | raised | P2118 [#2992](https://github.com/xmejkal/spark/issues/2992). The plan's wording that the files are "in the store, outside every git tree" was wrong, see row 14 |
| 12 | whether a subagent's start fires the PO's SessionStart hook is unchecked | plan risk 6 | rejected | dropped because the read log's parent-pid sums answer it after the merge |
| 13 | the saved status costs 1 point, not the plan's expected 0: the inflow search is a GraphQL call and is never saved | the builder's measure, refuter | acted | the docs and the measured line say 1 point; the zero-call branch of `_say_cost` was dead and is deleted |
| 14 | the store is synced to git every 5 minutes (`store-sync/save.sh`, `git add -A`), so the saved boards, `drops` and the log would be committed again and again | refuter R2 | acted | all three moved to `board_read.cache_home()`: `$XDG_CACHE_HOME/spark`, else `~/.cache/spark`, read at call time; `tests/suite_temp.py` points it at scratch; the docs and `--help` name the place. The files are 0600 in a 0700 folder, and the analysis of the log works from there |
| 15 | a close whose POST landed but timed out raised before `reader.drop()`, so a retry within 120 s could post again | refuter R3 | acted | the drop is in `finally` around the post; `test_a_close_whose_post_raised_still_drops_the_saved_read`; row "a close whose post raised keeps the saved read" |
| 16 | nothing pinned the 0600 of the saved board and the log, nor the move's `if not args.dry_run` | refuter R5, R6 | acted | `test_the_saved_board_and_the_read_log_are_private_files`; rows for `replace_file`'s private flag, the log's 0o600 and the dry-run guard |
| 17 | the docs name `BacklogReader`, but no class existed | lens L1 | acted | `board_read.BacklogReader`, a `typing.Protocol` with the seam's methods; both members subclass it |
| 18 | "a move that wrote" is wrong: a refused move drops too | lens L2 | acted | the words are "a move that is not a dry run" in `board.py`, `MOVE_HELP`, `developing.md` and the test name |
| 19 | `check_backlog.fetch(reader=None)` has no caller that passes one | lens L4 | acted | the parameter is gone; `fetch` builds `GhBacklogReader` itself |
| 20 | `fresh()` clearing the served ages is not visible at its caller | lens L5 | acted | a comment at the call in `_move_lines` |
