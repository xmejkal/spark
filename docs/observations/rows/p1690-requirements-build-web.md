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
