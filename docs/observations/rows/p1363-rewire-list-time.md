# P1363 (#1956): a rebuild keeps the time of the list's first sheet: rows

Card: [P1363 #1956](https://github.com/xmejkal/spark/issues/1956). This file holds the acted, raised and rejected findings only. 2026-11-28. The plan council's findings are in `~/.local/share/spark/plans/p1363-plan.md`.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a rebuild of the same design asks again, with a new sheet mtime (row 6 of [P1270's rows](p1270-rewire-and-stale-pins.md)) | the P1270 refuter | acted | `SheetBase.listed_at` keeps the time of the list's first sheet; `wired_board.follow_up_cutoff` reads it |
| 2 | a `listed_at` that is no time makes the record unreadable, so the next build drops the change list and NOW goes quiet while a rewire is due | the plan refuter | raised | accepted as one rule for the record's times (a bad `at` does the same); the fix is a hand edit. Dropped because no walk has seen it |
| 3 | an old record's base takes the earlier sheet's `at`; a project whose check came before its latest sheet stays open after the next rebuild, and spark asks once more | the plan council | raised | known, not healed: the error is one more ask, never a rewire closed too early. Dropped because it ends at the next check or board log after that build |
| 4 | no unit test caught a dropped `listed_at is None` guard | the refuter | acted | `test_a_fourth_build_of_the_same_wiring_keeps_the_list_s_first_sheet` and its mutation row |
| 5 | `rewire_since` clashed with `since` (`base.at`) | the everyday lens | acted | the reader is `follow_up_cutoff` |
| 6 | the sitting-2 claim for old records is unproven: no `wiring-record.json` under ~/Development has a check-firmware record beside it | the refuter | raised | dropped because no real project can show it yet; the trace alone holds it |
| 7 | the sheet is written before the record is put in place; when that commit fails the record is the older list's | the plan | raised | dropped because it is rare (an OSError on a rename beside a file just written) |
| 8 | the card's flow test sets `listed_at` by hand: the natural order runs in one second | the plan council | acted in part | the test's docstring says why (`sheet.write` makes `WiringLogStore` with no clock); no clock parameter was added for a test |
| 9 | with the `os.utime` gone, no flow test showed a follow-up between `listed_at` and a newer sheet | the plan refuter | acted | the board-log test sets `listed_at` to THEN's time and drops its `utime`; both P1270 tests are renamed, asserts unchanged |
| 10 | rows were missing for the `listed_at is None` guard and the `log.base is not None` check; R8 cannot be reached | the plan council | acted | rows R9 and R10 added, R8 dropped, the `try` stays |
| 11 | `:167-169` is really `:168-169` | the plan lens | rejected | dropped because line 167 is the line the plan cites |
| 12 | the step 1 test of an old base must write ISO times | the plan lens | acted | it already did |
| 13 | `rewire_count`'s docstring said it reads only breadboard.md, and the class docstring said "after the sheet" | the final refuter | acted | fixed: both docstrings name wiring-record.json and the list's first sheet |
| 14 | row 3 said the old-record case ends at the next design change | the final refuter | acted | fixed: it ends at the next check or board log (row 3) |
| 15 | this file lacked the `Card:` line and rows for the council's findings | the final lens | acted | fixed: the line and rows 8 to 12 |
| 16 | the help's line 29 was short, `bench_changes.py`'s first lines did not name `listed_at`, `build.md` had no P1363 link | the final lens | acted | fixed: the help is reflowed, the docstring names it, the link is written |
| 17 | `wired_board.py` built the record's path itself | the final lens | acted | fixed: `WiringLogStore(project).path`, as `sheet.py` does |
| 18 | the flow test takes its expected count from `bench_changes.listed_count` | the final lens | rejected | dropped because the P1270 test does the same, `listed_count` has its own tests, and the `assertGreater` and the "lists %d change" asserts stand |
| 19 | "first sheet time" in test and row names, "the list's first sheet" in the docs | the final lens | acted | fixed: the two `BaseKeptTest` tests and rows R3 and R5 use "the list's first sheet" |
