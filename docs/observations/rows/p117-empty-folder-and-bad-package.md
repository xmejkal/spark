# P117 #51 PR 1: an empty --project folder and an unreadable fab package rows

Card: [P117 #51](https://github.com/xmejkal/spark/issues/51). The plan council and the PR review (each a lens on the everyday model and the refuter on Opus) of 2026-12-14. This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | project_unusable's fix "give --project a folder that exists" is wrong for an empty folder, which exists | plan lens | acted | the meaning and the fix name both cases; the contract test's row changes, for the PO's read |
| 2 | an empty folder inside a project still passes, because the project's rules alone run no check | plan refuter | acted | the library condition is gone; only the folder's own build, package, requirements file or chosen board count |
| 3 | `test_a_folder_in_no_project_says_so_and_names_none` pins the pass | plan refuter | acted | its discovery notes stay; its check_all run expects the refusal |
| 4 | a bom.csv that is not UTF-8, and a damaged deflated member (zlib.error), still crash check_bom | plan refuter, PR lens | acted | `read_bom` catches `BadZipFile`, `zlib.error` and `UnicodeDecodeError` as package_unreadable; four test files |
| 5 | `check_bom.py pkg.zip --circuit missing.json` (or not JSON, or JSON that is no list) still crashes or passes | plan refuter, PR refuter | acted | `order_rows_after` reads the circuit first: no_circuit or circuit_not_json, exit 2, one line |
| 6 | the plugin root is refused now | plan refuter | rejected | no test, doc or caller runs check_all on the plugin root; the root holds nothing of a project to check |
| 7 | check.py is at its 600-line budget | plan lens | acted | `every_check`'s docstring names the new refusal in fewer lines |
| 8 | the agents page lists a one-item crash list and says crashes that are fixed | PR lens | acted | the list is gone; each script's exit 2 is said where it is true |
| 9 | `nothing_to_check` reads as a bool | PR lens | acted | renamed `empty_refusal`, like `build_refusal` |
| 10 | a folder whose only file is a broken requirements file or board choice still passes, with vendor-truth on the library's boards | PR refuter | raised | a comment on [#51](https://github.com/xmejkal/spark/issues/51): three P1325 tests pin that a broken requirements file checks every board and names the file, so the rule is the PO's to change |
| 11 | an empty sub-folder of a project with a chosen board is refused now, and the docs did not say so | PR refuter | acted | one sentence in agents/json.md |
| 12 | check_all's order check has no guard for a circuit that is not JSON | PR lens | rejected | check_all runs each check in its own catch: a circuit that is not JSON makes the-order one could-not-run line with the JSONDecodeError, never a traceback (run 2026-12-14); a test pins the package case in check_all |
