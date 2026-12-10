# P1839: the automatic browser walk in the push gate: rows

Card: [P1839 #2630](https://github.com/xmejkal/spark/issues/2630). The plan is the plan writer's (Opus), and rows 1 to 5 are the
refuter's fixes (Opus), which override the plan's text. Rows 6 to 9 are the build's. Rows 10 to 24 are the review's (the lane's lens on Sonnet and the refuter on Opus). This file holds the acted, raised, rejected
and closed rows.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `WALKED` must also name `boards/`, `parts/`, `chips/` and `tools/circuit-to-wokwi/`, which the build reads | refuter | acted | `browser_walk.WALKED` names them; `NeedsWalkTest` walks a file of each, and a mutation row drops `boards/` |
| 2 | a branch's walk must not count before its merge | refuter | acted | each record line has a `commit` key and a note that starts with it; P1838's `last_walks` skips a line whose commit is not on origin/main, and `RecordTest` reads the lines back through it; the writer does not filter |
| 3 | the PO's own walk needs a writer | refuter | acted | `python3 tools/browser_walk.py record PHASE passed --by NAME`; the line has no commit, so it always counts (`RecordTest`) |
| 4 | the server must not outlive a killed walk | refuter | acted | `exits_on_signals` turns SIGTERM and SIGHUP into `SystemExit`; `SignalsTest` and a mutation row for SIGHUP |
| 5 | a walk that could not run writes no record line | refuter | acted | `record` writes nothing for a result with no phase; the gate's exit 2 line says "no walk line is kept" |
| 6 | the older button-light `light.py` (no console read) passes "2 of 2 imported, 2 pin names" | plan, "not checked" | closed | the first walk by hand passed all 9 steps, and the slow test's planted `STATUS_LEDX` failed the firmware step |
| 7 | no step needs another venv or the whole `downloads` folder | plan, "not checked" | closed | the walk ran with one copied `.bin` and the MCP venv's Python run by its path |
| 8 | P1838's reader keeps only the four keys, so a test cannot read the note back through it | build | acted | `RecordTest` reads the file itself for the commit and the note, and the reader for the step, result and by |
| 9 | the gate imports `browser_walk`, which needs `check_commit.lend_node_modules` | build | acted | `browser_walk.walk` imports `check_commit` inside the function, so no import cycle |
| 10 | any result that is not passed must exit 2 at the gate, never a pass | refuter R1 | acted | `gate` exits 2 for every result but passed and failed; `test_a_result_that_is_not_passed_is_never_a_pass` and a mutation row |
| 11 | exit 0 with phases other than build, firmware and breadboard is not a green walk | refuter R2 | acted | `parse` gives could-not-run and names the missing phase; a test and a row |
| 12 | a server that ignores SIGTERM outlives the walk | refuter R3 | acted | `stop_server` sends SIGKILL after `TERM_WAIT` s; `StopServerTest` with a fake server that ignores SIGTERM, and a row |
| 13 | `check_commit --help` does not name the walk, and the page's reflow of the test-rules bullet is unrelated | refuter R4 | acted | the description names the walk; the reflow is reverted and the walk's text is appended to the drift bullet, so the page stays at its 379 lines; the text names the firmware fixture |
| 14 | a red walk is said in two shapes | lens L1 | acted | the gate prints `walk: failed — <why>` as the CLI does, and the picture line ends with the repeat command |
| 15 | the not-run line cuts the folder list at four | lens L2 | acted | `walk: not run — this push changes no file the page, the build or the walk reads` |
| 16 | the could-not-run causes do not say how to repeat | lens L3 | acted | the server, timeout and init_project causes end with `; repeat with: python3 tools/browser_walk.py` |
| 17 | `record` names two things; the docs miscount the unrecorded steps | lens L4 | acted | the gate's writer is `record_walk`, `record` is only the by-hand verb; 2 of the 9 steps keep no line (the look and the drawer), not 3; the help words say a walk by a person and the automatic walk |
| 18 | `_made` and the argparse test are noise | lens L5 | acted | `_made` is inlined and `test_main_record_needs_by` is gone |
| 19 | a failed write turns red into green | refuter | rejected | `append` catches OSError and ValueError and the exit code is fixed before the `finally` that writes; `test_a_store_that_cannot_be_written_tells_it_and_keeps_the_exit_code` shows the code is kept |
| 20 | the record does not match what `last_walks` reads | refuter | rejected | `RecordTest` reads the written file back through `board.last_walks` on the merged P1838 reader, three phases, with their commit |
| 21 | the walk touches the person's store | refuter | rejected | the walk's store is a new scratch folder; only the MCP venv's Python is run by its path and one `.bin` is copied; the only writes to the person's store are the record and `walk-fail.png`, both planned |
| 22 | the `walker=` seam is forbidden because `which=` and `run=` exist on main | refuter | rejected | `which` and `run` swap node and tsc, not the walk; T2 (no new `mock.patch` in a test file) forbids patching `browser_walk.walk`, so the seam is the one way to test the gate's steps |
| 23 | killing bun on a timeout may not end WebKit's own processes | refuter | raised | a comment on #2630 (the lane posts it) |
| 24 | the "on USB" check reads only the card's text, so a card that words it otherwise would be answered yes | refuter | raised | a comment on #2630 (the lane posts it) |
| 25 | the slow walk test carried no seconds and date, and the list of slow marks did not name it | the hook (story run, ffea4f19e) | acted | its mark says "38 s on 2026-12-10" (the builder's measure), and `test_suite_runs` names it |
