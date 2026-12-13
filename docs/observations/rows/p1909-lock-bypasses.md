# P1909: both bypasses of the project write lock closed: rows

Card: [P1909 #2735](https://github.com/xmejkal/spark/issues/2735). The plan writer (Opus) wrote the plan, the lens
(Sonnet) and the refuter (Opus) checked it. All rows are from 2026-12-13. This file holds the acted, raised and
rejected findings only (a dropped one is rejected, with its reason).

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | skip the follow-up on a refusal, or move it into the lock | plan | acted | the move: `_followed` runs inside the `with` of `run_operation`; mutation rows 1 and 2 |
| 2 | `permission_denied` from taking the lock also refreshed the page | plan | acted | the same move: that refusal never enters the block |
| 3 | the run's seconds now count the follow-up | plan | acted | said in `run_operation`'s docstring |
| 4 | an `effects_of` raise in `_followed` now lands in the `except` branches | plan | rejected | dropped because every risky step in `_followed` catches its own, and no test or caller sees it |
| 5 | breadboard.py has no Operation, so it holds the lock by hand | plan | raised | [P2064 #2927](https://github.com/xmejkal/spark/issues/2927): a comment says the lock goes when breadboard.py moves to `run_cli` |
| 6 | breadboard.py's refusal reads as the script's own sentence, then `fix:`, not the core's `(write_running)` line | plan lens | acted | the shape of its other refusals; `BreadboardTest` pins the sentence and `fix: wait` |
| 7 | a helper `_locked_write` keeps `main` short | builder | rejected | dropped because `test_scripts_holds_the_cli_and_no_breadboard_library_module` allows only `main` in the script; the lock went inline and `requirements` became a `Path` argument, so `main` stays at 26 lines (R1) |
| 8 | `scripts/emit_footprint.py:45` writes a file with no lock | plan refuter | rejected | dropped because it writes a footprint file at the path given, not a project's state, which the lock guards |
