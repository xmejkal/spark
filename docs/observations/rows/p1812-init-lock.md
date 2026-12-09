# P1812: init writes the projects list without the store lock: rows

Card: [P1812 #2586](https://github.com/xmejkal/spark/issues/2586), from the spark audit of 2026-12-09. No plan: a one-lock fix.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | two `init` runs at one moment drop a project from the list | audit 2026-12-09, finding 1 | acted | `list_project` holds `store.locked()`, so init's list write and shelf adoption are one writer; `test_init_waits_while_another_holds_the_store_so_no_project_drops_off_the_list` fails without it |
