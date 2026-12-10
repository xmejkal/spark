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
