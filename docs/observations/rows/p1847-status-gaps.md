# P1847: the status view's gaps and later lines, and v0.11 joins the release guard: rows

Card: [P1847 #2643](https://github.com/xmejkal/spark/issues/2643), built on `538671804` (origin/main) from the plan `p1847-status-gaps.md` (read on `95ff40ef9`) and its "Refuter's fixes".

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `_short` cuts a title at its colon only after a P-number, so `Later: ...` keeps its whole title | refuter 1 | acted | red first: `'P1610: three checks (#7)' != 'P1610 (#7)'`; `_P_TITLE`; two mutation rows |
| 2 | "walk", not "web walk", in the gaps line | plan choice 1 | acted | the recommendation, decided by spark-main's brief; the line never says `works` |
| 3 | an unread line with every phase passed says `gaps unknown: N lines unread`, never `none` | plan step 2 | acted | `TheGapsTest`; the plan left the exact words open |
| 4 | #159 is an epic, so the release counts 10 | refuter 2 | rejected | dropped because spark-main's list has P1870 #2679 (the #159 story) in its place: 13 cards then, 16 now on the PO's yes of 2026-12-11 (P1872 #2685, P1900 #2723, P1901 #2725), none an epic read here (labels read over REST: none carries `epic` or `task`) |
| 5 | the plan's sketch named P1784 (#2535) and counts of v0.12 and v0.13 nobody read | refuter 3 | rejected | dropped because the sketch is not in the docs; the docs give the line's shape, not counts |
| 6 | step 4 stops unless the chore ran (the slice options "v0.11 The LED on the breadboard", "v0.12 Architecture", "v0.13 Beyond one terminal") | refuter 4 | raised | read over REST on build day: the options are still "v0.10 The basic journey", "v0.11 Change it and put it on again", "v0.12 Another board", with no v0.13. The guard commit holds the new slice before it exists, as spark-main ordered; **destination: the PR does not merge before the after-tag chore** (the push hook's `check_backlog` is the proof). The chore ran: spark-main said at 08:44 on 2026-12-11 that all 16 cards carry the slice, and the PO's release map #2721 names v0.12 The board turns (3D), v0.13 Architecture, v0.14 Beyond one terminal |
| 7 | a comment on #2643 that `later:` shows v0.12 and v0.13 after the switch (D7 said three) | refuter 5 | raised | destination: spark-main, who owns the card's comments (the builder wrote none) |
| 8 | the P1837 row "a card joins without his yes" is re-anchored on the new set's tail | plan step 4 | acted | `find` is `2448, 2657, 2679})`; `--anchors` finds every row once |
| 9 | `TheMoveTest`'s two tests and `TheReleaseTest` pinned v0.10's literals | plan step 4 | acted | the move tests read `RELEASE_SLICE` and a number of `RELEASE_CARDS`; the pin test holds v0.11's slice and 13 numbers (the PO's new pick, not a test changed to pass); the help test and the all-Done sentence follow |
| 10 | the twelve new mutation rows | own build | acted | each planted by hand in `tools/board.py` against `test_status_view` and `test_board`: all 12 caught; `mutate.py --anchors tests/mutations/*.json` found every anchor once (7618 in 642 tables). A `mutate.py --copy` run of the table did not end in 560 s, so it proved nothing |
