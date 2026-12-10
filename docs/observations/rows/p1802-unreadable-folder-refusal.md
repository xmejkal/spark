# P1802: an unreadable project folder is a refusal, not a crash: rows

Card: [P1802 #2571](https://github.com/xmejkal/spark/issues/2571). Plan: the store's `plans/p1802-unreadable-folder-refusal.md`.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the `--web` slot's refusal raised `TypeError`: `CatalogueRunner._checked` passed no `fix`, and the new code's fix is a template | plan refuter, 1 | acted | `_checked` passes `getattr(crashed, "fix", None)` when the code is not `crash`; `test_mcp_server.WriteSlotTest.test_a_project_folder_the_system_refuses_is_permission_denied_with_its_fix_not_a_crash_is_P1802`; mutation row 8 |
| 2 | macOS answers EPERM for a folder its Privacy & Security settings close, where "check the permissions" is wrong | plan refuter, 2 | acted | only `errno.EACCES` is the refusal (`errors.refused_by_system`); EPERM stays a `crash`: `test_core` `..._stays_a_crash_is_P1802`; mutation row 6; its own card after the merge (spark-main) |
| 3 | a defect that writes a wrong path must keep its traceback | plan refuter, 3 | acted | the refusal's diagnostics are the refusal line and the traceback, on stderr only; the envelope is unchanged; `test_core` `..._with_its_traceback_on_stderr_is_P1802` |
| 4 | the `[Errno 13]` sentences of `file_refused`, `record_unreadable` and `page_not_written` read in a developer's words | plan, open choice 4 | raised, dropped because decided for later (spark-main) | no card now |
| 5 | `test_the_core_codes_are_its_own_...` lists the core's codes, and now holds `permission_denied` | the table changed on purpose | acted | spec change of `tests/test_core.py` (the list of `codes.CODES`), since the code table grew; not a test bent to pass |
| 6 | the guard test first named the lock's `run` argument wrong, so a `TypeError` made it pass for a wrong reason | my own check, by hand on each mutation row | acted | the test's `run` takes `what`, and the two rows that survived are killed |
| 7 | the lock test class `PermissionDeniedTest` stood below `if __name__ == "__main__"`, so running the file directly skipped it | lens 1, refuter R2 | acted | moved above the block; run with `python3 tests/test_project_write_lock.py` |
| 8 | json.md named no limit of the code: only EACCES with a path is `permission_denied`, and the lock's refusal has no traceback | lens 2, architecture A1 | acted | `docs/guide/agents/json.md`, one sentence |
| 9 | patterns-and-names said any other exception is a crash, and listed none of the new helpers | lens 3 | acted | `docs/guide/patterns-and-names.md`: the exception to the crash rule and `denied_path`, `refused_by_system`, `permission_denied` |
| 10 | an EPERM or path-less error re-raised from `take` gave a raw traceback on the CLI | lens 4, architecture A2, refuter R1 | acted | `run_operation` answers it as a `crash` finding with its traceback on stderr; `test_project_write_lock.PermissionDeniedTest...is_P1829`; mutation row 9; card [P1829 #2610](https://github.com/xmejkal/spark/issues/2610) closes with this PR |
| 11 | the fix said "needs to read, write and open it", too exact for a folder's permissions | lens 5 | acted | `codes.PERMISSION_DENIED`: "needs access to it" |
| 12 | mutation row names did not name the real test classes | lens 6 | acted | each row of `tests/mutations/p1802-unreadable-folder-refusal.json` names its class and test |
| 13 | `_guarded_result` had a separate `except PermissionError` beside the catch-all | architecture A3 | acted | one place: `refused_by_system(crashed)` inside `except Exception` |
| 14 | the page says "then run again" and the home has nothing to run | Chrome look | rejected | spark-main decided on 2026-12-09 that the page and the CLI get the same words (the plan's "Decided") |
| 15 | the CLI sentence and fix carry the raw absolute path where an Operation has no `privacy_for` | refuter R6 | raised, dropped because the CLI is the person's own terminal and its other sentences name paths the same way; the page is masked | no card |
