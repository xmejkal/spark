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
| 6 | breadboard.py's refusal reads as the script's own sentence, then `fix:`, not the core's `(write_running)` line | plan lens | acted | the shape of its other refusals; `BreadboardHoldsTheLockOfTheSheetsFolderTest` pins the sentence and `fix: wait` |
| 7 | a helper `_locked_write` keeps `main` short | builder | rejected | dropped because `test_scripts_holds_the_cli_and_no_breadboard_library_module` allows only `main` in the script; the lock went inline and `requirements` became a `Path` argument, so `main` stays at 26 lines (R1) |
| 8 | `scripts/emit_footprint.py:45` writes a file with no lock | plan refuter | rejected | dropped because it writes a footprint file at the path given, not a project's state, which the lock guards |
| 9 | `commands/page.md` and `patterns-and-names.md` still say "at any status but a crash" | review refuter | acted | both name the refusal by the write lock (P1909) |
| 10 | the MCP README lists `breadboard.py` among the runs refused "from the CLI or from Claude Desktop" | review refuter | acted | it says CLI only, in its own sentence |
| 11 | a `ResourceWarning: unclosed file` in the two test modules | review refuter | rejected | dropped because `Held.child()` (P1724) never closes `proc.stdout`, and an old test shows it alone; no new test adds it |
| 12 | the `shortcut:` comment is a semicolon sentence on the `with` line | review lens | acted | one line above `main` (a line inside it breaks R1's 26), in the form "the limit, until P2064 #2927" |
| 13 | breadboard.py's docstring says the refusal two ways and names `write_running`, which stderr never prints | review lens | acted | one wording; the Exit line says the core calls it `write_running` |
| 14 | the P1909 parenthesis sits in the middle of `run_operation`'s docstring | review lens | acted | its own sentence at the end |
| 15 | the new test classes are not named as sentences; `LockProbe` has a needless `return None` | review lens | acted | `TheFollowUpHoldsTheLockTest`, `BreadboardHoldsTheLockOfTheSheetsFolderTest`; the return is gone; mutation rows 3 and 4 name the new class |
