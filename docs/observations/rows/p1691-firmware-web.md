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
