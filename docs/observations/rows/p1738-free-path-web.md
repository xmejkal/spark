# P1738, P1736: the free path on `--web` and the look with no simulation: rows

Cards: [P1738 #2474](https://github.com/xmejkal/spark/issues/2474), [P1736 #2470](https://github.com/xmejkal/spark/issues/2470). This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the simulate's two NOW rows are PR B's, and `ThePageWordsTest`'s two exceptions go | council round 1, amendment 1 | acted | `page_words.NOW_ON_PAGE` holds `SIMULATE_NOW` and `SCENARIO_FIRST_NOW`; `PAGE_WORDS_LATER` is gone; `test_a_sentence_with_no_page_words_gets_none_and_so_no_key` uses a sentence no table holds |
| 2 | `SIMULATE_NOW` names the free check first | amendment 2 | acted | `flow_codes.FREE_PATH_NOW`; the literals of `test_flow`, `test_next_words` follow. `test_mcp_server` pinned no literal of it |
| 3 | mutation row 7 tests with a step that only `needs_yes` keeps apart | amendment 3 | acted | the real deploy's argv with `--dry-run` and `needs_yes`: `test_a_step_that_erases_spends_or_is_still_to_be_filled_in_is_never_pressable`. The plan named init-project's dry run; its argv holds `<answers.json>`, a placeholder, so it would not tell the two guards apart |
| 4 | `NOW_ON_PAGE` as `{**NOW_BUTTON, ...}` | amendment 4 | acted | already so after PR A |
| 5 | a preset field on `DryOnly` | amendment 5 | acted | `DryOnly.preset`, `policy.DRY_RUN_PRESET` is its default; `calls.listed` reads the entry's own |
| 6 | one helper for the placeholder check | amendment 6 | acted | `_is_open_placeholder` is the one check of an open placeholder; `_is_masked` keeps the mask's own, which never makes a step unpressable |
| 7 | the needs screen's `notes` sentence | amendment 7 | rejected | PR A's: not in PR B |
| 8 | in button-light `deploy --no-simulation --dry-run` refuses with `next: []` | amendment 8 | acted | `deploy_image.plan` sets `image_next` when the refusal holds `image_evidence.DOES_NOT_MATCH`; `board_envelope._steps` returns it first; `test_deploy` |
| 9 | the simulation counts as open while the deploy is ok | amendment 9 | acted | `guide.closed_by_deploy(fact, deploy)` hands `now_phase` no image fact when the deploy is ok on the image now: an untested or older simulation closes, a failed run never; two tests |
| 10 | no stdio clause | amendment 10 | acted | `values` and `pressable` are on `--web` only; the README says the stdio App never reads them |
| 11 | the three tests that read `next[0]` | amendment 11 | acted | `test_flow`: the free step is `next[0]`, the scenario runs are `next[1:]`; `flow_view.ts` reads the server's decision |
| 12 | no `/spark:flow` | amendment 12 | acted | not in the docs list |
| 13 | `image_in_sim` takes the `sim/` folder | amendment 13 | acted | `free_steps` passes `project / "sim"` |
| 14 | `flash-image` had no script name | the build | acted | `renderers.OP_SCRIPTS` gets `flash-image: flash_image.py`; the test that every step's op has its script found it |
| 15 | three old mutation rows anchored on code that moved | the hook | acted | `p463-printed-lines`, `p977-guide`, `p1419-init-and-flash` re-anchored on the same defects |
| 16 | deploy's `readOnlyHint` is false on `--web`, so `pressOf("deploy")` is "yes" and the dry run asks first | the plan, risks | acted | `test_mcp_server`, `tool_screen.test.ts` change `read` to `yes` (old assertion `readOnlyHint` true and `pressOf` "read"; new the opposite, and `spark/effects` is reads, runs) |
| 17 | a `needs_person` look on the home is a button | plan open question 3 | acted | the server's `pressable`; the line card stays for the real deploy and the agent's steps |
| 18 | the real Chrome look and the XIAO C6 bench | the plan, "The Chrome look" | raised | not done by the builder: no browser was driven here. Destination: the PO's bench step and the PR's Chrome step |
| 19 | `deploy` step label "Dry run, no simulation" shows on a line card of the real deploy | the build | rejected | dropped because the line card draws the step's `why`, not its label |
| 20 | on `--web` the home's "Dry run, no simulation" opened the deploy form, and its press did nothing: `deploy_view` drew no yes card | spark-main's Chrome walk, F1 | acted | fixed: `deploy_view` passes the card to `paintScreen` and draws the generic yes card, as the look does; `deploy_view.test.ts` presses, sees the card, clicks Yes and the call runs |
| 21 | after a dry run that passed the home still named the same dry run (a dry run writes no record) | refuter, F2 | acted | fixed: `free_steps` offers the look with `--no-simulation` once the checks and the image stand, the dry run second. Chosen because it writes nothing and a record of a dry run would be a new truth to keep current. The dry run stays reachable from the look's answer and the deploy tool |
| 22 | the NOW sentence for an older image said Claude makes it while the page shows a button | spark-main's Chrome walk, F3 | acted | `NOW_ON_PAGE[IMAGE_OLDER_NOW]` points to the button; a test checks every sentence whose step is a button on the page for "button" and no "Claude" |
| 23 | the label "Dry run, no simulation" was keyed by op alone | refuter, F4 | acted | `page_words.label_of`: the label only when the step's values hold `dry_run` and `no_simulation` |
| 24 | the simulate heading said "by your terminal" while the free steps lead; flash-image's answer had no next | refuter, F5 | acted | the sentences are by claude and your terminal; `flash-image` names the look (needs the person) as its next, so its screen offers it. `test_flash_image` now checks the privacy of everything but `next`, whose steps keep the whole path a person pastes, as every next step does |
