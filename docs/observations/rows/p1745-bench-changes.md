# P1745: the bench changes count from the sheet last on the bench: rows

Card: [P1745 #2482](https://github.com/xmejkal/spark/issues/2482). The plan was written on origin/main and revised by
the refuter (Opus); rows 1 to 6 are the plan's and the refuter's, rows 7 on the build's. This file holds the acted, raised and rejected findings only. 2026-12-10.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a build that changes the wiring moves the base to the last sheet, so one change between two builds drops the earlier lines | plan (reproduced on main) | acted | `WiringLog.from_build` moves the base only with no base yet, or after a deploy; `BaseKeptTest.test_a_third_wiring_with_no_bench_keeps_the_first_base` |
| 2 | the card's own case (a second build at once) does not happen on main, and how the 12-07 record got `base: null` is unchecked | plan | raised | dropped because the loss is reproduced and fixed with one change between the builds; the real project was not touched |
| 3 | compare the board log with the time the wiring was first listed (`base.listed_at`), not the last build | refuter fix 1 | acted | `zone_time.is_after(bench_at, base.listed_at)`; `test_a_deploy_then_the_same_wiring_then_another_wiring_moves_the_base`; a mutation row |
| 4 | a growing list is not safe, so "safer than lost changes" is out of the docs, which say what to do when the sheet was not wired | refuter fix 2 | acted | `docs/guide/agents/scripts.md` and `commands/build.md`: take the jumpers out and wire from the sheet's steps |
| 5 | read the board log from the folder of the requirements file, not from the `--keep` destination | refuter fix 3 | acted | `kept_files.keep_breadboard` passes `board_log.newest_logged_at(Path(requirements).parent)` |
| 6 | the moment word that `board_log.py` reads must carry a zone, or the rule never fires | refuter fix 4 | acted | checked: `SystemClock.now` is aware (`.astimezone()`) and the log writes `moment.isoformat(timespec="seconds")`, which has the offset; a moment with no zone is "not after" (`is_after`) |
| 7 | open choice 1: what counts as on the bench | plan, first recommendation taken | acted | the newest board log only; a person's mark (`breadboard.py --wired`) is not built. Dropped because the board-log rule already stops the loss and a mark needs a new Operation, docs and the page: the PO files it if he wants it |
| 8 | open choice 2: a flash before the rewiring moves the base anyway | plan, first recommendation taken | acted | accepted, and said in `scripts.md` |
| 9 | `is_after` lived in `flow/wired_board.py`, and `bench_changes` cannot import the flow (a cycle) | plan | acted | moved to `spark.core.zone_time`; `wired_board` calls it from there |
| 10 | a log that cannot be read must not make the list say less | plan | acted | `board_log.newest_logged_at` returns None for `BoardLogError` and `OSError`, so the base stays; kept_files.py has no room (600 of 600 lines), so the reader lives in board_log.py |
| 11 | `test_flow.TheRewireTest.test_a_rebuild_of_another_design_after_a_check_names_the_rewire_with_the_count` rebuilt as the base's own design (button-only-xiao), so with no deploy the list is empty by the new rule | the build, test run | acted | its third design is now led-only-xiao, a design that differs from the base; its assertions are unchanged. The PO may want to look: the old setup models a person who wired the middle sheet, which spark cannot know without a deploy |
| 12 | `WiringLog.from_build` has a sixth parameter, and R3 allows 5 | `test_architecture` | acted | `at` may be the pair (at, bench_at), with a `shortcut:` comment; no baseline entry added |
| 13 | `p875-sheet-changes.json` row 1 lost its anchor | plan | acted | re-anchored on `changed = usable and changes_between(...)`, the same defect |
| 14 | `sheet.py` comments still said "the last sheet for another design" | the build | acted | three comments say "the sheet the board last had on the bench" |
| 15 | with no deploy, a build that returns to an earlier wiring lists "nothing to change" (the first base equals it) | the build, `test_no_board_log_keeps_the_first_base_so_the_wiring_that_came_back_lists_nothing` | raised | dropped because it is right when the person never wired the middle sheet, and the heading names the sheet the list counts from |
