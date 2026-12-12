# P1854: the needs and parts screens' words, PR A: rows

Card: [P1854 #2657](https://github.com/xmejkal/spark/issues/2657), built on `2e5baff43` (origin/main).

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the plan puts `why_on_page` on each candidate, with "the person's caveats" | build | rejected | dropped because `why` holds only match reasons, so the string would always be empty: the maker's view draws no `why`, and developer mode still does. The sha256 note is in `limits` |
| 2 | a `*_on_page` sibling for `limits` or for a pick's notes in the core's answer | build | rejected | dropped because the second key made `--match` six pages where it was three (`test_the_sentences_cost_the_page_of_match_what_they_weigh_and_no_need_is_lost`); `--web` applies `match_needs.limits_for_page` and `pick_parts.names_for_page` to its own answer, and the core's answers are as before |
| 3 | dry 12: the pill "0 of 0 free" | plan | rejected | dropped because P1869 fixed it on main (`freePill` needs `owned > 0`) |
| 4 | two tests asserted the Parts station's needs step on a project with no need | own change | acted | changed on purpose (plan, PR A item 2): `test_the_parts_station_holds_the_step_of_needs_on_every_project_P1823` is now `..._once_there_is_a_need_P1823_P1854` and expects `None` for the empty project; `stations_said` takes `has_needs=False` in three guide goldens |
| 5 | the P1733 mutation row quoted the old `for_host` line | own change | acted | its `find` and `replace` hold the new line; anchors present once |
