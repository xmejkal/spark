# P2054: the release moves to v0.12: rows

Card: [P2054 #2917](https://github.com/xmejkal/spark/issues/2917). No new code path: the release constants, two scrum pages, two test pins and one mutation anchor. One refuter on Opus. 2026-12-13.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | P2056 #2919, filed 2026-12-13 on the v0.12 slice, is not in `RELEASE_CARDS`, so the guard fails | PR refuter 1 | acted | added: 29 cards; it comes from P2039's build and is needed by the release walk P2018 #2865, like the other cards that joined; the live `check_backlog.py` run says "the limits hold" |
| 2 | STORY_MAP.md line 7 still says "after v0.14" and "v0.10 to v0.14 are next" | PR refuter 2 | acted | "after v0.16", and "v0.10 and v0.11 are done, v0.12 to v0.16 are next" |
| 3 | VISION.md says the council froze all the cards, but the council froze seven | PR refuter 3 | acted | the cell names the council's seven and the cards that joined on spark-coordinator's word (delegated) |
| 4 | the drawer row in STORY_MAP leaves out "one view interface draws the part in 2D and 3D" | PR refuter 4 | acted | added, as in VISION.md and #2866 |
| 5 | "its cards done 2026-12-12" is wrong | PR refuter 5 | rejected | the last card's PR, #2912, merged 2026-12-12 22:51 Prague; all 19 cards are closed |
| 6 | the status view test was changed to pass | PR refuter 6 | rejected | it pinned the release's cards but read the real slice; it now pins the slice too, and `board.later_lines` reads the constant at run time, so it proves the same order |
| 7 | the moved mutation anchor no longer catches a card joining without his yes | PR refuter 7 | rejected | the anchor occurs once; planted by hand, `test_his_pick_is_pinned` fails |
| 8 | the README table and `tools/journey.py` must change | PR refuter 8 | rejected | no step's status moves, and the table names no release |
| 9 | six open cards on the v0.12 slice are outside the frozen list | the build | acted | #425, #433, #2802, #2804, #2846, #2848 are off the slice, each with a comment; they go to the release-end reprioritization |
