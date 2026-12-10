# P1838: one generated status view: rows

Card: [P1838 #2629](https://github.com/xmejkal/spark/issues/2629). This file holds the findings of the plan's refuter (Opus), 2026-12-10, and of the build.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | closed cards: `createdAt closed stateReason` are read once, and done means `stateReason == COMPLETED` | plan refuter, item 1 | acted | `board_read.QUERY` and `to_items` give `created`, `closed`, `state_reason`; a card closed as not planned is neither done, open, new nor found (`test_status_view`) |
| 2 | `since` is a date and `created` can be None | plan refuter, item 2 | acted | `new_lines` compares `created[:10]` with `since.isoformat()`; a None sorts out; each block has its own guard (`_block`) |
| 3 | do not define `RELEASE` in board.py; read `check_backlog.RELEASE_SLICE` and `RELEASE_CARDS` | plan refuter, item 3 | acted | neither name exists on main (grep, 2026-12-10), so `check_backlog.RELEASE_SLICE` is added and the release is the cards on that slice that `counts()`; no card list, because P1837 owns the guard and may add one |
| 4 | a `!` line comes above `next:` | plan refuter, item 4 | acted | the verdict, the unread-bin and the missing-close lines come before the block; the header stays the first line |
| 5 | drop the `walked` verb: only read `walks.jsonl`; P1839 owns the writer | plan refuter, item 5 | acted | `last_walks` and `walk_lines` read; no verb and no writer, and no rows for one |
| 6 | the pinned test of the bin read in part took the first three lines of the status | builder | acted | the new view lines now come before `in flight`, so the test checks the first two lines and that `in flight: nothing` is present: the new shape, not a way to pass |
| 7 | the slice's exact text `v0.10 The basic journey` on the board, that the board does not archive Done items, and that `createdAt` costs 0 points were not checked | plan, "not checked"; builder (no GitHub call allowed) | raised | a comment on P1838 #2629: the first live `board.py status` after the GraphQL budget returns shows a `release` line, or the name is different |
| 8 | the reader of walk lines skips a walk line whose commit is not on origin/main; a line with no commit counts | P1839 plan, fix 2 (the coordinator) | acted | `last_walks(path, on_main=on_origin_main)` (`git merge-base --is-ancestor`, a seam a test fakes); the commit is the line's `commit` or the first word of its `note`; a test and mutation row 16 |
