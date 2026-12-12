# P1854: the needs and parts screens' words, PR A: rows

Card: [P1854 #2657](https://github.com/xmejkal/spark/issues/2657), built on `2e5baff43` (origin/main).

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the plan puts `why_on_page` on each candidate, with "the person's caveats" | build | rejected | dropped because `why` holds only match reasons, so the string would always be empty: the maker's view draws no `why`, and developer mode still does. The sha256 note is in `limits` |
| 2 | a `*_on_page` sibling for `limits` in the core's answer | build | rejected | dropped because the second key made `--match` six pages where it was three (`test_the_sentences_cost_the_page_of_match_what_they_weigh_and_no_need_is_lost`); `--web` applies `match_needs.limits_for_page` to its own answer |
| 3 | dry 12: the pill "0 of 0 free" | plan | rejected | dropped because P1869 fixed it on main (`freePill` needs `owned > 0`) |
| 4 | two tests asserted the Parts station's needs step on a project with no need | own change | acted | changed on purpose (plan, PR A item 2): `test_the_parts_station_holds_the_step_of_needs_on_every_project_P1823` is now `..._once_there_is_a_need_P1823_P1854` and expects `None` for the empty project; `stations_said` takes `has_needs=False` in three guide goldens |
| 5 | the P1733 mutation row quoted the old `for_host` line | own change | acted | its `find` and `replace` hold the new line; anchors present once |
| 6 | `WebRunPolicy` picks a rewrite by Operation name: logic in a frontend | refuter | acted | the hook `Operation.for_page`; `match` and `show-flow` override it, the policy asks the catalogue and names none |
| 7 | Claude Desktop drifts from `--web`: `parts_grow_on_page` is never renamed there, so the parts list draws no sentence | refuter | rejected | dropped because the App in Claude Desktop draws no journey screen: `openJourney` (`screens/src/app.ts`) returns when the bridge has no `listTools`, which only `WebBridge` has, and `APP_FOR` holds the layout tools only; stdio's answer is what Claude reads, with its ids and argv |
| 8 | the Parts station of a project with no need has no press and no reason (P1823) | refuter | acted | `page_words.NO_NEEDS_PARTS_SAYS`, unless the station has a note of its own ("not started") |
| 9 | a rewrite of finished sentences by id changes an id inside a path or inside a name | refuter | acted | fixed by row 11: nothing rewrites a finished sentence |
| 10 | the ownership question P1900 added says the part's id on the page | screen look | acted | `to_get.question` writes `sentence_on_page`, the part by its name; the command keeps the id |
| 11 | `PickParts.for_screen` and `names_for_page` were a second way to give the page its words: a regex over finished sentences that depended on `to_get.py`'s layout, and a read of the project outside `seen` | architecture | acted | the core's `_on_page` siblings, written where the words are made (`to_get.question`, `needs.PickNote`); `for_screen`, `names_for_page` and the whole-token test are gone, and the hook is `for_page`, beside `on_page` |
| 12 | five tests asserted a pick's note as a whole dict, and each note about a part now carries `subject_on_page` | own change | acted | changed on purpose: each expected dict holds the new key with the part's name, and stays exact |
