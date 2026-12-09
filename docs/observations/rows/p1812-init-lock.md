# P1812: init writes the projects list without the store lock: rows

Card: [P1812 #2586](https://github.com/xmejkal/spark/issues/2586), from the spark audit of 2026-12-09. No plan: a one-lock fix.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | two `init` runs at one moment drop a project from the list | audit 2026-12-09, finding 1 | acted | `list_project` holds `store.locked()`, so init's list write and shelf adoption are one writer; `test_init_waits_while_another_holds_the_store_so_no_project_drops_off_the_list` fails without it |
| 2 | the new test did not assert init's exit code | refuter, 4 | acted | `assertEqual(writer.wait(timeout=60), 0)` |
| 3 | with a start slower than 1.5 s the test can pass without the fix | lens 1, refuter 4 | rejected | the test failed 6 of 6 runs without the fix (refuter); init starts in about 0.3 s; the sibling lock tests use the same wait |
| 4 | `init --dry-run` now takes the lock, so a store that cannot be made gives "not on your projects list" where it gave "would be" | lens 2, refuter 3 | rejected | it now says what the real run says, as pick and mark-step do; exit code unchanged |
