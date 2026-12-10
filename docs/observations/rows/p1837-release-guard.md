# P1837: the release guard: rows

Card: [P1837 #2628](https://github.com/xmejkal/spark/issues/2628). The plan's refuter (Opus) gave rows 1 to 5; the build
gave rows 6 to 8. This file holds the acted, raised and rejected findings only. 2026-12-10.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a card closed as not planned whose Status is not Done would count as open | plan refuter | acted | the guard skips `content.closed`; P1838 had already added the field to `board_read`; `test_done_an_epic_a_riding_task_and_a_closed_card_pass` |
| 2 | a card of another repository with a picked number would pass, or be judged | plan refuter | acted | the guard counts only `content.repo == "spark"`; the shortcut comment is dropped; `test_another_slice_another_repository_and_the_bins_cards_pass` |
| 3 | the list in code proves his yes no better than a label does, since every write runs under one login | plan refuter | acted | the comment of `RELEASE_HOLDS` says a card joins by a commit that quotes his yes; the reason for code is the diff of a PR |
| 4 | the guard blocks every push until the other cards left the slice | plan refuter | acted | the branch is pushed only after the coordinator's move of the other cards off the slice ends (spark-main, 2026-12-10, on #2628) |
| 5 | the pick-pinning mutation rows 7 to 9 repeat test 3 | plan refuter | acted | the rows file has no such rows; `test_his_pick_is_pinned` pins the list |
| 6 | the plan's list of 13 changed: #1647 out, #2634 in, #2448 left (its fault is on another project) | the PO on #2628 | acted | P1838's `RELEASE_CARDS` of 12 is kept and its docstring cites #2628; the pinned test holds the 12 |
| 7 | the test fixture `item()` had no `repo` key, which the guard reads | build | acted | `item()` adds `repo` from its repository, as `board_read.to_items` does |
| 8 | a rename of the Slice option blinds the guard in silence | plan | raised | card [P1843 #2637](https://github.com/xmejkal/spark/issues/2637): `board.py status` warns when the release's slice holds none of its cards |
| 9 | the joined bullet of developing.md lost "the expedite lane takes one card at a time" | branch refuter | acted | the bullet says "(one card at a time)" again and names the release's slice in words |
| 10 | the first half of the board test passes with no guard at all | branch refuter and lens | acted | split into two tests; the first asserts that `problems()` names #3001 before the picked #2477 moves |
| 11 | the `--help` line that lists the picked cards is about 160 characters wide | branch refuter | acted | the list is wrapped in the help text |
| 12 | "the PO did not pick" reads as an accusation, and the sentence does not say why | branch lens | rejected | the sentence names the slice, the cards and both ways out; "pick" is the plan's one word for his choice, used in the docstring, the help and the tests |
| 13 | the guard sees nothing on the real board, because `repo` is a test-only key | branch refuter | rejected | `board_read.to_items` sets `repo` from `content.repository.name` and `closed` (board_read.py:150-151) |
| 14 | an offline gate (could-not-run) lets an unpicked card pass | branch refuter | rejected | that branch never reaches `problems()`; it prints that the limits were not checked, the gate's offline rule from before this change |
