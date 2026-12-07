# P1691: the firmware step in the browser: rows

Card: [P1691 #2413](https://github.com/xmejkal/spark/issues/2413). This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `fills_in` is the one fact for the places, with no second way beside `REQUIRED_PATHS` | architecture A1, round 2 R2-1 | acted | each Operation has a static `places`; `fills_in(project)` gives the values and flash-image's `files` and `output`; `REQUIRED_PATHS`, `_place_value` and the `shortcut:` comment are gone; `tests/test_fills_in.py`; rows 1 to 7 |
| 2 | only pick, needs-set and build-board have a place beside `project` | plan step 1 | acted | checked over `ALLOW` on main with `required_of`: true; pinned by `test_only_pick_needs_set_and_build_board_have_a_place_beside_project` |
| 3 | no third way to find the image | architecture A2 | acted | `fills_in` calls `scenario_run.image_in`; a bad firmware line gives no `output`; rows 2 and the test |
| 4 | `HeldCall` carries `wasBusy` | architecture A4 | acted | `held_call.ts`; BuildView's tests pass unchanged; `held_call.test.ts`; rows 10 and 11 |
| 5 | block status is Python's | everyday 1, architecture 6 | acted | `data.statuses` in check-firmware; goldens differ by the one key; `TheBlockStatusesTest`; rows 9 and 12 |
| 6 | no scenario, an image that cannot be made, the paid line holds only Copy | E2, E3, E5 | acted | `scenario_view.test.ts`, `image_view.test.ts`; rows 13 to 15 |
| 7 | tool meta takes the Operation: `tool_meta(operation, effects)` | the build | acted | `calls._tool` and both policies; the `spark/fills` row is only for fills beyond the places, so build-board's card is unchanged |
| 8 | existing mutation rows named removed code | the build | acted | the P1534, P1687 and P1688 rows follow `places`, `_fills`, `_place_of` and `PROJECT_DEST`; proven with `--anchors` |
| 9 | the tool list fixture and the bundle change | the build | acted | `web-tools.json` made again (flash-image lists no `files` or `output`); `viewer.html` rebuilt; `preview_marks.test.ts` counts nine animations (the line card's ticks) |
| 10 | a tool that opens on its yes card comes back to it with the last answer above | the build | acted | `HeldCall.shown(..., yesToo)`; `check_view.test.ts` switch test |
| 11 | P1671 #2383 stays open | architecture A1, R2-3 | raised | Destination: a comment on card P1671 #2383: `written_project` (`pick_parts.py`, `build_board.py`) and `catalogue_runner.py` read `places` next |
| 12 | the real Chrome look (the three views, a tool switch during a check, `write_running`, Copy, no scenario, a refused image, focus, reduced motion) | plan step 9 | raised | not done in this build: no browser was driven; the fixtures are real answers of scratch copies. Destination: the PR's Chrome look before merge |
| 13 | the dry run's own log and the free checks' lines | plan, out of scope 1 | raised | Destination: a card to file ("data holds the free checks' lines and the newest log") |
| 14 | the paid line loses a store that is not the default | plan, out of scope 3 | raised | Destination: a card to file |
| 15 | a wokwi.toml whose firmware is outside the project made `tool_meta` raise and the tool list fail | refuter (confirmed by a run) | acted | `MakeFlashImage.fills_in` gives `output` only when `resolves_inside` accepts it for `sim/*.bin`; tests: `../../x.bin`, an absolute path and `game.txt` give no fill, and the web tool list still lists with `output` required; row 18 |
| 16 | rename `places` to `project_places` (and `_place_of`) | architecture | acted | everywhere: Operation, the three overrides, the policy, tests, rows, words.md, the README |
| 17 | the default of `project_places` | architecture, refuter | acted | kept `(PROJECT_DEST,)` as the default (seven Operations with no project path declare their own: `()`, or `project_and_step` for mark-step), and the test now walks the whole catalogue, so a wrong declaration fails; the smaller of the two forms |
| 18 | CheckView hid all three blocks on a could-not-run answer | architecture | acted | each block is drawn whenever its own data holds a value; test with a run that gave no count; row 19 |
| 19 | json.md: statuses values | architecture | acted | `ok`, `problems` or `could-not-run` |
| 20 | the scenario select showed the first scenario after the answer | everyday | acted | `ScenarioView` keeps the sent scenario and sets it on each repaint; test with two scenarios; row 17 |
| 21 | the answer rows showed raw keys and `false` | everyday | acted | shell words for each row label (`data-scenario-row-*`), yes and no, and the no-value word; `scenario_view.test.ts` follows |
| 22 | a test that each state of firmware_check has a `data-check-state-*` word | everyday | acted | `TheCheckStatesHaveWordsTest` in `test_screens_contract.py`; it also fails on a state not yet worded |
| 23 | focus tests: a repaint keeps the focus at one; the dead `open("show-flow")` line | everyday | acted | check, scenario (and image) tests; the scenario's rows are now a focus target (tabindex -1) |
| 24 | three small tests: could-not-run, failed tests and missing pins lists, an unknown block status | everyday | acted | `check_view.test.ts` |
| 25 | the image refusal test used a made-up answer | everyday | acted | `flash-image.no-firmware.json`, a real run on a scratch copy with no `firmware/` |
| 26 | names: `scenarioNone` to `scenarioNoValue`, `imageNone` to `imageEmpty`; "dry run" wording | everyday | acted | the run button says "Dry run, for free" |
| 27 | a refusal that is not write_running shows its fix | everyday | acted | through `paintScreen`'s findings (test: the could-not-run answer's fix "Run them again" shows); the real no-firmware refusal too |
| 28 | `make_flash_image.py` repeated the no-toml default and the toml path | everyday | acted | `scenario_run.image_in_sim(sim)` is the one place; row 1 follows |
| 29 | `PROJECT_DEST` lives beside Operation | architecture | acted | `spark.core.operation.PROJECT_DEST`, imported by the policy |
| 30 | the paid step card said "no line to paste" (Chrome look, frame 09) | Chrome look | dropped, with a test | not a defect of the page: `copy_line` gives no line for a script outside the home folder, by design (P1286), and the look ran from a worktree under /tmp. A checkout under `$HOME` gives the line (`test_a_passing_dry_run_s_paid_step_carries_the_line...`, which also pins the outside case to None); the card shows it with only Copy (`scenario_view.test.ts`) |
| 31 | Cancel on the yes cards was filled like Yes | Chrome look | acted | `check-cancel` and `image-cancel` are outline buttons |
| 32 | an 80 px gap above the check yes card's sentence | Chrome look | acted | the blocks row is drawn only while working or with blocks, as P1690 did for the build strip |
| 33 | flash-image opened with an empty dashed box and no words | Chrome look | acted | the shell's `data-image-empty` word in the slot |
| 34 | fills were unlabelled lines; the offsets were raw; the files part of the bar was invisible | Chrome look | acted | `data-yes-fill-*` labels, `data-image-micropython-at` and `data-image-filesystem-at` templates, the bar starts with the interpreter's end (Python's number, no arithmetic) and a file block is at least 6 px wide |
| 35 | a call that landed on another tool came back as a fresh yes card without Done | Chrome look | acted | a `back` repaint is the answer state with the written word and the again button (check and image); tests |
| 36 | focus stayed on body after the scenario dry run and the flash image | Chrome look | acted | the scenario rows take focus once per answer (tabindex), the image slot already did; fake-DOM tests only: not checked in a browser |
| 37 | p934's sentence said the fix twice, and the import list ran together | Chrome look | acted | `findingWords` drops a fix that the sentence already ends with after a colon (envelope test); each module is its own line (`ul.modules` as blocks, `module: status`); the scenario test comment about button-light is corrected |
| 38 | a could-not-run check showed only the core's red sentence and Check again (Chrome look 2, frame 06) | Chrome look 2, A | acted | the first fix passed a fake-DOM test whose answer was no real shape: the host sends a could-not-run envelope as an error, so the runner gave a refusal and the page dropped the envelope. `RunResult` (not ok) now carries `structured`, `ToolScreen` hands it to the view as `partial` (`ended` and `HeldCall` keep it), and `CheckView` draws the status line and each block that holds data; the sentence shows once. The test uses `check-firmware.no-count.json`, a real run on a scratch copy of button-light with an empty tests/ file, and failed on c1744fb2 first |
| 39 | the scenario banner said "spark answers: ok" without Done | Chrome look 2, C | acted | `ScenarioView` uses the written outcome word as check and image do; test |
| 40 | the image bar had no legend | Chrome look 2, D | acted | a legend of two swatches with the labels of the rows above (`data-image-micropython`, `data-image-filesystem`); test |
| 41 | the could-not-run sentence says "run check_firmware.py again", a CLI word, but it is the core's shared sentence | Chrome look 2, B | raised | Destination: card P1729 #2462 (https://github.com/xmejkal/spark/issues/2462) |
