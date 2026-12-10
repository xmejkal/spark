# P1822: an Operation's own argument left out is refused in the core: rows

Card: [P1822 #2597](https://github.com/xmejkal/spark/issues/2597). Plan: the store's `plans/p1822-missing-list-values.md`
(2026-12-10); the card's title names seven Operations, and the fix covers the 29 with an own argument.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the `--web` sentences were wrong: `WebRunPolicy.values_for` fills the project places, so `pick` on `--web` does not crash today, and `project` is filled there, not preset | plan refuter, 1 | acted | the plan's text corrected; the fix is in `checked_values` for every frontend |
| 2 | on stdio and preview, `needs-set` and `pick` also get the core sentence (`needs-set` loses its "absolute path" hint); `offer` and `drawer-set` name `key` or `items` before the missing `project` | plan refuter, 2 | acted | accepted as the plan's choice 3 (the core sentence, `project` is listed as required); no new guard |
| 3 | the `why_not` test alone passes with the bug in place | plan refuter, 3 | acted | `test_a_requirements_call_with_no_values_is_a_refusal_with_a_sentence_is_P1822` runs `calls.result_of("requirements", {})` |
| 4 | the round-trip's added assertion leaves out make-picture (`nargs="?"`), and the PR says it is a spec change | plan refuter, 4 | acted | `TheCheckedValuesRoundTripTest` and `TheRunnerRoundTripTest` give the own argument now: a spec change of those tests, since the core now requires it, not a test bent to pass |
| 5 | the refusal said what is missing, not what to give | lens, 1 | acted | the sentence is now "needs `<dest>`: give it and run again (<the Argument's help>)"; the tests and the mutation rows' finds name it |
| 6 | `describe_operations` imports `own_argument` unused (ruff F401) | lens, 2 | acted | plan step 4: `summary_of` reads `own_argument`; the describe output is the same |
| 7 | the runner test skips the dest check when argparse's "are required" sentence comes first, so it can pass with the fix removed | refuter, 1 | acted | the dest check stays for the others, and the number of Operations that take the argparse branch is asserted |
| 8 | `servers/mcp/README.md` promises the known projects for a missing `project` | refuter, 2 | acted | the row now says that only an unknown name gets them; a call that leaves `project` out gets the core's sentence (plan choice 3) |
| 9 | the card's title names seven Operations, and the fix covers 29 | plan, risks | acted | the PR says it |
| 10 | the "no op may crash" assertion in `test_operation_catalogue.py` now drops the list of P1414 ([#2030](https://github.com/xmejkal/spark/issues/2030): signals, unverified, kept, need) | refuter | raised | a comment on #2030: "P1822 (#2597): `checked_values` refuses an Operation's own argument that a frontend leaves out, with `bad_argument` and the fix 'needs `<arg>`: give it and run again', for every frontend; the four Operations here no longer crash, and the parity test pins it. Close this card when #2597 merges." |
