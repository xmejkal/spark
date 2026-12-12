# P1982 #2818 and P1989 #2826: the push gate runs its fast checks first, and the loop test times out only the looping module: rows

The plan and its council round 1 (the lens on Sonnet, the refuter on Opus) are in the PO's plans folder. This file holds the
acted, raised and rejected findings only. Rows 1 to 10 are the council's changes to the plan, 11 to 14 are the council's
rejected points, and the rest are the builder's.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a red fast check should name how to repeat it | plan council, lens 1 (must) | acted | fixed: `repeat_line` prints `repeat: python3 -m unittest tests.<module> …` from the red lines, else every fast check that ran; a test pins both |
| 2 | a skipped `test_lint` (no ruff) must not be a silent green | plan council, lens 2 | acted | fixed: the fast line keeps unittest's verdict, so it reads `OK (skipped=1)`; a test and the row verdict-dropped pin it |
| 3 | the `if rest else story` fallback, the `story.state == CHOSEN` condition and the `fast_left` half of the stop need rows | plan council, lens 3 | acted | fixed: rows story-empty-fallback and fast-left-half, each with a test; the CHOSEN condition has no row because it is not in the code: a quick run's story has no modules, so `rest` is empty and the story stays (the fallback row covers it) |
| 4 | the plan's line numbers and the helpers' signatures had moved on main | plan council, lens 4 and refuter 5 | acted | fixed: the build reads main at cd08cc38d; `dataclasses` is imported in `check_commit.py` |
| 5 | the long-sleep test would no longer catch a 1 s wait | plan council, lens 5 | acted | said in the P1989 commit message: it keeps the check's 5 s and still catches a stand-in that sleeps 10 s |
| 6 | the detail sentence of the cut-off helper names the wrong timeout | plan council, refuter 2 | acted | fixed: the comment by `cut_off` names the Operation's timeout, 5 s |
| 7 | a sweep must never be stopped early by the fast step | plan council, refuter 3 | acted | fixed: `fast = () if full else …`; a test and the row fast-under-full pin it |
| 8 | the fix line must print only when a fast check is red | plan council, refuter 4 | acted | fixed: `FAST_FIX` is under `if not fast_ok`; a test and the row fix-line-always pin it |
| 9 | `tools/gate_times.py` lists the steps | plan council, refuter 5 | acted | fixed: `walk` and `fast` are in its docstring |
| 10 | the name | plan council, lens 7 and refuter 8 | acted | kept: "the fast checks", `FAST_TESTS`, the step `fast` |
| 11 | the P1989 seam does not cut `spin` or lets `pins` import | plan council, refuter 1 | rejected | `spin` was cut and `pins` imported in 0.56 s through `cut_off` |
| 12 | the four planned rows are not killed | plan council, refuter 6 | rejected | each is killed by hand; the builder's ten rows are killed too |
| 13 | the eight modules race the walk | plan council, refuter 7 | rejected | they read only the tree |
| 14 | `test_docs` belongs in the fast checks | plan, open choice 3 | rejected | dropped because it takes 28.6 s, which is not seconds |
| 15 | the fast checks add about 38 s to a quick run | the builder | raised | accepted and documented: a quick run comes only from a doubt, and a sweep counts every test once; no card |
| 16 | a missing ruff skips `test_lint`, and the gate has no refusal for it | the plan's risk 1 | raised | the skip shows in the fast line (row 2); a refusal like `node_refusal` is card [P2009](https://github.com/xmejkal/spark/issues/2853) |
| 17 | `screens/node_modules` of a fresh worktree has no `three`, so `TheGateNeedsBunAndTscForTheViewerTest.test_with_both_tools_or_without_the_contract_test_the_story_runs` is red there | the builder, in a new worktree | rejected | dropped because it is the worktree's missing install, not this change; no code of this PR touches it |
| 18 | the loop test gave 0.5 s to every module, so a busy machine could time out `pins`, which only has to import | P1989 #2826, the builder | acted | fixed in the test's seam: `cut_off("spin")` is an OutsideWorld whose `run` gives only the looping module the short timeout; the loop and codes tests use it, and the product is unchanged. The three P59 cut-off rows are killed against `test_import_firmware` |
| 19 | the long-sleep test no longer catches a stand-in that waits 1 s, only one that waits past 5 s | plan council, lens 5 | raised | accepted and said in the commit: its stand-in sleeps add up to 20 s, so it still proves that the sleeps do not wait, and the 0.5 s wait was the flake; no card |
| 20 | the repeat line names a whole module, so a red `@slow` reasons test repeats all of test_suite_runs; a module that did not import is not named | review lens 1 and refuter 1 | acted | fixed: `RED_NAME` takes the whole dotted name, `FAILED_IMPORT` names a module in both the 3.10 and the 3.11 form; three tests and the rows repeat-310-form and repeat-dotted-cut pin them |
| 21 | a temp folder that cannot be listed has no test and no row | review lens 2 | acted | fixed: a measure stub gives `left=None`, the gate is could-not-run with no "fix these first"; row fast-unchecked |
| 22 | the line `fast checks: Ran` is written by hand next to `RUN_FAST` | review lens 3 | acted | fixed: the line and `FAST_FIX` are built from `RUN_FAST` |
| 23 | "eight tests" is wrong: one is a single test and the others are modules | review lens 4 | acted | fixed: "eight checks" in the docstring, `--help` and developing.md |
| 24 | a stop on the temp folder prints no repeat line | review lens 5 | acted | fixed: one line, `repeat_line`, prints on both stops; `FAST_FIX` stays for a red test only |
| 25 | "all eight run" and "a skipped ruff is no pass" are not true as written | review refuter 2 | acted | fixed in check_commit.py and developing.md: a syntax error stops the runner at once and names only that module; a skipped ruff shows and the gate exits 0, and P2009 #2853 adds the refusal |
| 26 | the green line says the story run leaves modules out when the story held only fast modules, or a quick run | review refuter 5 | acted | fixed: the names are those of the story's modules left out, and only when the story keeps others; the only-fast and quick tests assert no parentheses; row fast-line-always-leaves-out |
| 27 | the `fast checks: Ran` literal in a test is a self-confirmation | review lens 6 | rejected | dropped because a literal expected value is the self-confirmation rule's own form |
| 28 | dropping `story.state == CHOSEN` loses a case | review refuter 4 | rejected | dropped because the only non-CHOSEN story is `StoryTests((), QUICK_RUN, why)` (story_tests.py:109), whose modules are empty |
| 29 | `cut_off` times out `broken` or `light` | review refuter 6 | rejected | dropped because it gives broken and light 5.0 s and spin 0.5 s, and the long-sleep test's 20 s still beats 5 s |
| 30 | the new rows' anchors are not unique or not killed | review refuter 7 | rejected | dropped because the 10 anchors occur once and were killed by hand (now 14 rows, all killed) |
| 31 | the step order is wrong or `--full` runs the fast step | review refuter 8 | rejected | dropped because the order is rows, fast, walk, suite, and `--full` has no fast step (a test pins it) |
| 32 | `test_architecture` belongs in the fast checks: P1901's push lost a 22-minute run to 6 of its failures, which it shows in about 56 s | spark-coordinator, 2026-12-12, after P1901's push | acted | fixed: it is in `FAST_TESTS`; the nine run 162 tests in 56.4 s; a test and the row architecture-not-fast pin it. It reads the tree and starts only short `python -c import` children, no store, network, browser or child suite |
| 33 | my own new test used `mock.patch.object` and made test_architecture's T2 red (16 to 17) | the fast run, before the commit | acted | fixed: the stub is a plain swap restored by a cleanup; the first thing the new fast check caught |
