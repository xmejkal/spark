# P1748: every story run runs the seven tests that read the whole tree: rows

Card: [P1748 #2485](https://github.com/xmejkal/spark/issues/2485), R12.1, the PO's decision of 2026-12-07. The plan
check: the refuter (Opus), 2026-12-08. This file holds the acted, raised and rejected findings only. A "row" in the last
column is a row of `tests/mutations/p1748-story-run.json`.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the plan's claim that `screens_refusal` now covers every push is false: a quick run (a doubt, the core, an `__init__.py`) has no modules, so without bun or tsc it still skips the screens test | the plan check, the refuter (Opus) | acted | developing.md says that the story run needs bun and tsc, and that the quick run skips the screens test without them, as before |
| 2 | developing.md must name the pinned versions: tsc 7.0 (`test_tsc_passes_on_src` fails on another) and bun 1.4.2 (the bundle's rebuild skips on another) | the plan check, the refuter (Opus) | acted | developing.md names tsc 7.0 and the bun of `screens/app/viewer.sources.json`, 1.4.2 today |
| 3 | the comment "no file's name finds them" is not true for test_board_look and test_screens_contract | the plan check, the refuter (Opus) | acted | the comment above `ALWAYS_RUN_TESTS` says they read much of the tree, so they run in every story run (R12.1) |
| 4 | each mutation row's anchored pair of names must stay on one line, with no trailing space in the anchor | the plan check, the refuter (Opus) | acted | `SHOWN_ALWAYS_RUN_TESTS` keeps each pair on one line, and rows 1 and 2 end their anchor at the comma. `mutate.py --anchors`: 4 rows, every anchor once |
| 5 | the gate does not refuse the `needs_littlefs` skips in test_board_look nor the bun-version skip in test_screens_contract; with both modules in every story run, that now touches every push | the plan check, the refuter (Opus) | raised | a card (filed by the coordinator session) |
| 6 | the plan's new scope test expected "3 of 12 test files": the run holds test_widget, test_docs, test_map and test_routes, so it is 4 | the build | acted | `test_the_story_line_names_the_shown_always_run_tests_it_holds` expects "4 of 12 test files, among them test_routes, test_map" |
