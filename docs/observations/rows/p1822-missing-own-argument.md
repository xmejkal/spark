# P1822: an Operation's own argument left out is refused in the core: rows

Card: [P1822 #2597](https://github.com/xmejkal/spark/issues/2597). Plan: the store's `plans/p1822-missing-list-values.md`
(2026-12-10); the card's title names seven Operations, and the fix covers the 29 with an own argument.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the `--web` sentences were wrong: `WebRunPolicy.values_for` fills the project places, so `pick` on `--web` does not crash today, and `project` is filled there, not preset | plan refuter, 1 | acted | the plan's text corrected; the fix is in `checked_values` for every frontend |
| 2 | on stdio and preview, `needs-set` and `pick` also get the core sentence (`needs-set` loses its "absolute path" hint); `offer` and `drawer-set` name `key` or `items` before the missing `project` | plan refuter, 2 | acted | accepted as the plan's choice 3 (the core sentence, `project` is listed as required); no new guard |
| 3 | the `why_not` test alone passes with the bug in place | plan refuter, 3 | acted | `test_a_requirements_call_with_no_values_is_a_refusal_with_a_sentence_is_P1822` runs `calls.result_of("requirements", {})` |
| 4 | the round-trip's added assertion leaves out make-picture (`nargs="?"`), and the PR says it is a spec change | plan refuter, 4 | acted | `TheCheckedValuesRoundTripTest` and `TheRunnerRoundTripTest` give the own argument now: a spec change of those tests, since the core now requires it, not a test bent to pass |
