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
| 9 | the release must hold only the cards of the freeze: closed v0.9 cards still on the slice and cards outside it were counted | branch refuter, R1 | acted | `check_backlog.RELEASE_CARDS` (12 numbers, the lane's list, may be corrected) and `release_lines` filters by it; a test and a row |
| 10 | a card with Status Done counts as done even with its issue open, so the header and the release agree | branch refuter, R2 | acted | `_done`; a test and a row |
| 11 | only NOT_PLANNED and DUPLICATE are dropped; a closed card with no reason is done | branch refuter, R3 | acted | `NOT_DONE`, `_dropped`, `_done`; a test and two rows |
| 12 | git's exit 128 (an unknown sha, no origin/main) must not read as "not on main" | branch refuter, R4 | acted | `on_origin_main` gives True, False or None; None makes the line unread; a test and two rows |
| 13 | a walk line with a step that is no phase or an `at` that is no text crashed the block | branch refuter, R5 | acted | `last_walks` counts it unread; a test and two rows |
| 14 | the local `unread` shadows `board_read.unread` | branch lens, L1 | acted | renamed `unreadable` in `last_walks` and `walk_lines` |
| 15 | the docs and the help must say a walk counts once its commit is on origin/main, name the `! <block>: could-not-run` line and the moved `!` close line | branch lens, L2 | acted | `STATUS_HELP`, `docs/guide/developing.md`, `docs/guide/agents/scripts.md` |
| 16 | "new since D" hides that the close day is included; the all-waiting `next:` names nobody | branch lens, L3 | acted | "filed since D (the close day included)"; `next:` lists the open cards as the `open:` line does; two rows |
| 17 | git was asked for every line | branch lens, L4 | acted | `last_walks` reads the newest line first and asks git only for a line that would be its phase's last; a test and a row |
| 18 | the substring test of QUERY is weaker than the full-node test; the all-Done row named a test that may not assert the sentence | branch lens, L5 | acted | the substring test is dropped; the all-Done test compares the whole list, the sentence included, so row 7 stands |
| 19 | the pinned status test read the PO's store and ran git | branch lens, T1 | acted | `tests/test_board.py` sets a scratch SPARK_HOME and a fake `on_origin_main` for the whole module |
| 20 | the mutation anchors may be fragile | branch refuter | rejected | `mutate.py --anchors` finds every anchor once, and every row was killed by hand against its module |
| 21 | the `tests/test_board.py` change of row 6 weakened a test | branch refuter | rejected | it still pins the first two lines and adds that `in flight: nothing` is present; no assertion was dropped |
| 22 | the status output changed for existing callers | branch refuter | rejected | with no `since`, no `walked` and no release card `status_lines` gives the old lines, and the old full-list tests pass unchanged |
