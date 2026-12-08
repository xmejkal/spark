# P1724: one project write lock across processes: rows

Card: [P1724 #2456](https://github.com/xmejkal/spark/issues/2456). The plan writer (Opus) wrote the plan, and the
refuter (Opus) checked it. Rows 1 to 6 are the plan refuter's findings and the plan's open choices. Rows 7 to 8 come
from the build. Rows 9 on come from the review of the branch before the push (a lens on Sonnet, the refuter on Opus).
All rows are from 2026-12-08. This file holds the acted, raised and rejected findings only (a dropped one is rejected, with its reason).

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a nested write in another thread or a child process refuses itself | plan refuter | rejected | the nested runs (`move_hold.py:240`, `run_request.py:209`) run in the same thread, and the web's check and run share one worker thread; no child process runs a spark write |
| 2 | the docs claim that every write is locked, but many writers name no project | plan refuter | acted, raised | the docs name only the runs that name their project; the rest went onto [P1716 #2447](https://github.com/xmejkal/spark/issues/2447) as a comment (P1750) |
| 3 | the CLI swallows a `written_project` that raises; the plan turned it into a crash | plan refuter | acted | `_writing` reuses `_written_project`; mutation row 7 and `test_an_effects_of_that_raises_is_the_runs_crash_and_takes_no_lock` |
| 4 | calling `project_lock.py` "a leaf" makes `test_architecture` require it in `measure.LEAVES` | plan refuter | acted | its docstring says "Service:" |
| 5 | the lock file needs a `.gitignore` line | plan | rejected | dropped because the review moved the lock onto the project folder, so no lock file is left (comment withdrawn on [P1175 #1716](https://github.com/xmejkal/spark/issues/1716)) |
| 6 | no `--help` change | plan | acted | the refusal names its fix in the run's own diagnostics |
| 7 | a refused run still refreshes `page.html` without the lock | builder | rejected | dropped because the plan accepted this race: the refresh rewrites the page from the records, and the next run writes it again |
| 8 | making `.spark` for the lock breaks the tests that read `.spark` as "this folder is a project" | builder | acted | the lock makes no folder (row 9 holds the final form) |
| 9 | a project with no `.spark` lost the web's one-write slot, and a test was changed to hide it | refuter | acted | the lock is a flock on the project folder itself; `tests/test_needs.py` and `tests/test_mcp_server.py` match main again; two no-`.spark` tests, across threads and across processes |
| 10 | a refused CLI build prints nothing, in plain and `--json` | lens, refuter | acted | the refusal adds one diagnostics line with the sentence, the code and the fix; the CLI test expects it on stderr in both modes; mutation row 8 |
| 11 | the `except OSError` hides an unwritable folder | lens | acted | only `FileNotFoundError` holds nothing |
| 12 | a `PermissionError` or `NotADirectoryError` on the project path escapes `take()` as a crash | builder | rejected | dropped because the run cannot write such a path either, and a crash names the path's own error |
| 13 | `words.md` omits the lock's limit | lens | acted | its row says "held only for runs that name their project and write it" |
| 14 | no row pins `written` passed to `_followed`, or `_writing`'s except | lens | acted | rows 6 and 7; each of rows 1 to 8 was killed by hand against its test module |
| 15 | the `test_needs` digest that skipped `write.lock` was a change made only to pass | refuter | rejected | it was a change for a real new file, and it is undone because no file is left now |
