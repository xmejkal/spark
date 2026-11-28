# P1363 (#1956): a rebuild keeps the time of the list's first sheet: rows

The plan council's findings are in `~/.local/share/spark/plans/p1363-plan.md`. Each row is acted, raised or rejected.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a rebuild of the same design asks again, with a new sheet mtime (row 6 of [P1270's rows](p1270-rewire-and-stale-pins.md)) | the P1270 refuter | acted | `SheetBase.listed_at` keeps the time of the list's first sheet; `wired_board.follow_up_cutoff` reads it |
| 2 | a `listed_at` that is no time makes the record unreadable, so the next build drops the change list and NOW goes quiet while a rewire is due | the plan refuter | raised | accepted as one rule for the record's times (a bad `at` does the same); the fix is a hand edit. Dropped because no walk has seen it |
| 3 | an old record's base takes the earlier sheet's `at`; a project whose check came before its latest sheet stays open after the next rebuild, and spark asks once more | the plan council | raised | known, not healed: the error is one more ask, never a rewire closed too early. Dropped because it ends at the next design change |
| 4 | no unit test caught a dropped `listed_at is None` guard | the refuter | acted | `test_a_fourth_build_of_the_same_wiring_keeps_the_list_s_first_sheet` and its mutation row |
| 5 | `rewire_since` clashed with `since` (`base.at`) | the everyday lens | acted | the reader is `follow_up_cutoff` |
| 6 | the sitting-2 claim for old records is unproven: no `wiring-record.json` under ~/Development has a check-firmware record beside it | the refuter | raised | dropped because no real project can show it yet; the trace alone holds it |
| 7 | the sheet is written before the record is put in place; when that commit fails the record is the older list's | the plan | raised | dropped because it is rare (an OSError on a rename beside a file just written) |
