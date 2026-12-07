# P1690: the requirements preview and the build in the browser: rows

Card: [P1690 #2412](https://github.com/xmejkal/spark/issues/2412). This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a second write must be refused at once, never queued | spark-main D2 | acted | `WriteSlot` in `policy.py`, taken by `WebRunPolicy.why_not` for a call that is not read-only; the core code `write_running` (not `busy`, which the page uses for a run that is out; second round 1); `WriteSlotTest`, rows 2 to 4 |
| 2 | the lock rule must read the call's effects, with no `PREVIEW_TOOLS` special case | architecture 3, refuter 2 | acted | `hints_of(effects)["readOnlyHint"]` with the `effects` that `CatalogueRunner` hands to `why_not`; tests: a preview, a dry run and `show-flow` take no slot, `look` does; rows 3 and 4 |
| 3 | before and after on a changed entry | architecture 1 | acted | dropped: each kept row is styled by its `did` and `code` alone (row 10's test) |
| 4 | `MAIN_THREAD` for deploy | architecture 4 | acted | dropped with its row; deploy stays out of `--web` |
| 5 | a server that stops during a build | E2 | acted | `ToolScreen.run` catches a throwing runner; `BuildView` shows `data-build-stopped` after its own working state when the refusal is the shell's generic one (the bridge's refusal of a failed fetch, `web_bridge.ts`), and clears the timer; both paths tested; rows 6 and 9 |
| 6 | a timer that outlives its page | A2 | acted | the tick stops for a span gone from the page or a screen no longer busy; test and row 8 |
| 7 | from kept requirements to Build | E3, R1 | acted | "Build the board" after a written, ok Keep opens `build-board` and submits `{}` to its yes card; test and row 11 |
| 8 | a test that hangs on mutant 1 | R7 | acted | the blocking stub waits `timeout=5` and the test asserts the order of the two calls; row 1 fails in seconds |
| 9 | P1689's picture rows must follow the moved lines | R8 | acted | the cache, the refused-slot and the stale-picture rows now target `part_pictures.ts` (the cache and stale rows with new `find` text); proven with `tools/mutate.py --anchors` and planted by hand |
| 10 | the failure look | E4 | acted | `could-not-run` and `problems` chips are failed (red); a `not written` kept entry is a row of its own with the `did-not-written` class; row 7 |
| 11 | test and split | E6 | acted | step 2 is one commit for 2a and 2b (their files were one view); step 1 has the test that a preview takes no slot |
| 12 | what Ctrl-C does, in the docs | refuter 4 | acted | `servers/mcp/README.md`, the `--web` section |
| 13 | the existing core test of the code list and the animation count must change | the build | acted | `tests/test_core.py` lists the codes by word: `write_running` is added to it. `screens/tests/preview_marks.test.ts` counted seven `animation:` declarations: the build bar's slide is the eighth, inside the no-preference media query (it asserts none sits before it). `screens/tests/shell.test.ts`: the needs-labels test reads `part_pictures.ts` too, since the picture words moved there |
| 14 | the plan's Chrome check (read only on the real projects, writes on a scratch copy, Chrome's fetch limit E5, Ctrl-C during a build, `part_unusable`) | plan step 4 | raised | not done in this build: no browser was driven; Destination: the PR's Chrome look before merge |
| 15 | A. Live build (frame A): stage events to the page, "not tried" chips, a page that comes back to a running build, a stop press | plan section 6 | raised | Destination: card P1714 #2445 |
| 16 | B. build-board lists every stage, also those that end ok, and Python's own before and after on a changed entry | plan section 6, spark-main 1 | raised | Destination: card P1715 #2446 |
| 17 | C. Concurrency beyond one `--web` process: a project lock across processes, a worker thread for stdio and `--http`, the records' caches under concurrent runs, Chrome's fetch limit on a long build | plan section 6 | raised | Destination: card P1716 #2447 |
| 18 | the optional `firmware` field of `build-board` is not offered by `BuildView` | the build | raised | the page runs `build-board` with no value, so a kept `wokwi.toml` image is used; Destination: card P1714 #2445 (a comment there) |
| 19 | the ended build's stages and kept rows vanish after a switch to another tool and back, and the working chip vanishes mid-build | Chrome look 1, frames 06 and 07 (blocker) | acted | `ToolView.began` and `ended`, told for the tool's call even when the epoch moved on; `BuildView` keeps the running call and the last answer and draws them on a fresh form; a stale answer still never paints another tool. Tests: away and back mid-build, away and back after; `tool_screen.test`; rows 13, 14, 18. A reload is card P1714 #2445 |
| 20 | C2: Build again repeated the write_running refusal | Chrome look 1 | acted | the runner carries the refusal's `code`; after `write_running` Build again is disabled with `data-build-waiting`; rows 15 and 20 |
| 21 | C3: the generic dump (check, status) showed above the stage strip | Chrome look 1 | acted | the view draws the other data rows last, after the strip and the kept rows; row 17 |
| 22 | C6: after Keep the focus did not move; Keep's label; a blank gap above the yes card's sentence | Chrome look 1 | acted | the kept line takes the focus once and keeps it through a redraw, Keep reads `data-requirements-keep` ("Keep requirements.json"), and the strip is drawn only while working or with chips; rows 16 and 19 |
| 23 | C8: the stopped label does not say to start spark again | Chrome look 1 | acted | the shell word now says it; `shell.test.ts` |
| 24 | L1: servers/mcp/README.md still described the frozen page | review | acted | one sentence: a build holds no other read, a second write is refused with `write_running` |
| 25 | L2: `web_policy` beside `WebPolicy` and `web_result_of` | review | acted | the wrapper is gone and callers use `WebPolicy(project)` (a mechanical rename in two test files); `WebPolicy` and `web_result_of` are in words.md |
| 26 | L3: the WriteSlot row | review | acted | "except by its own thread" added |
| 27 | L4: the README's Ctrl-C claims | review | acted | the README says no test checks them |
| 28 | L5: Keep then Build the board ends on the yes card with {} submitted | review | acted | a test in requirements_view.test.ts |
| 29 | L6: the class `did-not-written` | review | acted | `not-written` (and `changed`); the build_view test's expected class was renamed with it |
| 30 | C4: every stage listed | Chrome look 1 | raised | Destination: card P1715 #2446 |
| 31 | C5: changed rows styled by before and after | Chrome look 1 | raised | Destination: card P1715 #2446. The board button now leads and is the green one (one CSS line, acted) |
| 32 | C7: the board opened after a build shows a problems banner and form fields above the picture | Chrome look 1 | raised | Destination: card P1717 #2448 |
| 33 | C9 and the 72 s fetch limit | Chrome look 1 | raised | Destination: card P1716 #2447 |
| 34 | C10: one frame per second of the look | Chrome look 1 | rejected | not judged: the look takes one frame per second |
| 35 | existing tests that changed in this pass | the build | acted | none for a changed expectation; `shell.test.ts`'s own P1690 label lists gained `requirementsKeep` and `buildWaiting` |
| 36 | the second Chrome look: the blocker (a switch away loses the build), the second tab's button, the strip leading, the board button leading, the Keep label and the yes card's gap, the stopped label | Chrome look 2 | acted | seen fixed in frames 01 to 06 of `spark-looks/p1690-chrome-look-2/` |
| 37 | the second Chrome look: the focus stays on the body after Keep, the seconds restart on a return, a second tab stays disabled after the other build ends, a build refused at its input shows no stage strip | Chrome look 2 | raised | Destination: card P1718 #2449 |
