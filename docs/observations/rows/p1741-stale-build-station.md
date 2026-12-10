# P1741: a station after a stale one is never shown as done: rows

Card: [P1741 #2477](https://github.com/xmejkal/spark/issues/2477). This file holds the findings of the plan's refuter (Opus)
and lens (Sonnet), 2026-12-10, as the build took them.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | test 3 must change a requirements value: a white-space change keeps the parsed JSON equal to `built-from.json`, so the sheet is not stale | plan refuter, item 1 | acted | `test_a_deploy_after_a_stale_build_is_never_shown_done_P1741` adds a part to `requirements.json` |
| 2 | `ShowFlow.details` and flow.md must say that an after-stale station's word differs from its phase's status on purpose | plan refuter, item 2; plan lens, item 3 | acted | `show_flow.py` details and flow.md say it in place, in the `word` and `shown_mark` definitions |
| 3 | the renderer fixture shows the bug (Board files done after a stale Parts list) | plan refuter, item 3 | acted | `tests/data/flow-page/sample-page.json` and `before-script.html` show `after-stale`, ↻ and the note |
| 4 | the after-stale note test is a separate case in the page tests | plan refuter, item 4 | rejected | the plan lens (item 2) overrides it: the renderer draws the guide's words as given, so the fixture change and the words test cover it |
| 5 | the scope is `stale` only; with the build record gone and a current sheet, the deploy keeps `may-change` | plan refuter, item 5 | acted | the limit is in `with_after_stale`'s docstring; no card needed, the card's words are "after a stale one" |
| 6 | the note reads "a step before it is out of date", not "changed" | plan lens, item 1 | acted | `flow_codes.STATION_NOTES` |
| 7 | no `STALE_SHOWN`: pick the status once in `with_words` and give it to `shown_phase` | plan lens, item 5 | acted | `with_words` swaps mark and status when the note is `after-stale` |
| 8 | the merge-order risk with #2616 and #2482 | plan refuter | rejected | no open PR touches the region |
| 9 | the Chrome look at 900 px and a phone width for the longer note | plan lens, item 1 | acted | spark-artifact's look on 3976df5b4 passed: the note wraps in two lines inside its cell at 900 px, the phone line shows the ↻ (frames in spark-looks/p1741-look-2026-12-10) |
| 10 | `mutate.py --anchors` refused the p1106 row "the note's words change" | builder | acted | the `flow_codes.py` line gained `AFTER_STALE_NOTE`; the row now anchors on `START_NOT_SEEN_NOTE: "written", AFTER_STALE_NOTE` and is still killed by hand, as are the five new rows |
| 11 | raised row 9 named no destination | branch lens, item 1 | acted | row 9 is acted: the look passed |
| 12 | the docstring limit reads as if a missing record were never stale | branch lens, item 2 | acted | it now says: with no build record and a current sheet, no phase is stale, so the deploy stays may-change |
| 13 | the local `stale` in `with_words` reads like a status | branch lens, item 3 | acted | renamed `after_stale`; the long line stays one line, because a split reads `phase.mark` before the `if phase` check; row 4's anchor follows |
| 14 | flow.md's `after-stale` entry does not say the flip is on purpose | branch lens, item 4 | acted | the entry adds "shown ↻ out of date, though its phase stays `ok`" |
| 15 | Firmware and Simulation keep the "·" after a stale step, the same mark as done stations | Chrome look | raised | they say "later, not checked by spark" and never claim done, so this card holds; the shared mark is a comment on P1831 [#2616](https://github.com/xmejkal/spark/issues/2616) |
| 16 | a deploy after a build that could not run still shows the tick, and so does one with no build record beside a current sheet | branch refuter | raised | outside this card's words; filed as P1841 [#2632](https://github.com/xmejkal/spark/issues/2632) |
| 17 | the logic, the rows, the fixtures, the docs' place, the shown words or a home path is wrong | branch refuter | rejected | each checked by a snippet on the branch or the cited line; no defect |
| 18 | the hook's story run failed `test_ledger.TheCriticalMarksTest` | hook | acted | the five rows said `"tier": "new"`; the tier key says `critical` or nothing, so the key is gone |
