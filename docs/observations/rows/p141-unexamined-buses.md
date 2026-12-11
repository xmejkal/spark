# P141: physics says nothing of the buses and signals no rule examined: rows

Card: [P141 #75](https://github.com/xmejkal/spark/issues/75). The plan (`p141-unexamined-buses.md`) was refuted, and spark-main chose on the
refuter's fixes (2026-12-10). This file holds the acted, raised and rejected rows only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the fake `physics_check.run` lambdas at `test_check_physics.py:686` and `:742` take 3 arguments, and the new call passes 4 | refuter, fix 1 | acted | both take `signals=None`: a signature change that follows the code's, not a test changed to pass |
| 2 | the page says "could not measure" for a note that no measurement settles | refuter, fix 2; spark-main | acted | `UNMEASURED_COUNT` is "%d thing is left open" / "%d things are left open" and the label is "Left open:"; the four assertions of `test_design_page_words.py`, two of `design_check_view.test.ts`, the p1790 fixture and the bundle follow |
| 3 | the rename leaves `rail_loads_in` in two comments | refuter, fix 3 | acted | `check.py` and `test_check_all.py` say `design_in` |
| 4 | the card's value line names `check_physics.py`, which now names nothing alone | refuter, fix 4 | raised | a comment on #75 with the new value line (check_all and check-design, records-matched designs only) before it is called Done |
| 5 | `test_every_severity_written_at_a_call_site_is_one_of_the_three` scans literals | refuter, fix 5 | acted | the new code writes `severity=NOT_EXAMINED`, never the literal; the docstring "one of the three" is reworded; the test's name still says three, and is left as it is |
| 6 | rows of `p1790` and `p143` are counted from 0 | refuter, fix 6 | acted | "PhysicsCheck keeps no fix (P1790)" in `p1790-design-checks-screen.json` is re-anchored on the new `unmeasured=` text |
| 7 | a requirements-level signal's `bus` is not validated | refuter, fix 7 | acted | a bus that is not text is skipped; `test_a_bus_that_is_no_text_is_skipped_not_a_crash` and mutation row 7 |
| 8 | if P1610's choice 4 is reversed, the I2C note is false | refuter, fix 8 | raised | the PR that reverses it drops `i2c` from the note |
| 9 | `rail_loads_in` becomes `design_in`, which returns the Design | plan | acted | three tests call `design_in`, with `loads` read through `power_rails.rail_loads`, `assertIsNone(design)` and `assertIsNotNone(design, notes)`: the same meaning |
| 10 | step 1: the red run was not shown | builder | acted | the code came before the test run, so no red was seen for step 1; the tests passed at its commit. From step 2 on, each test was run red first (step 2: `KeyError: 'unmeasured'` and `AttributeError: ... no attribute 'design_in'`; fix 2: 4 failures) |
| 11 | UART and 1-Wire are not in `part_rules.BUSES` | plan | raised | a comment on parent P133 (#67): records mark UART and 1-Wire lines |
| 12 | a per-device line (`EPD_CS`) and a plain digital line (`BUTTON`) are not named | plan | rejected | dropped because the record decides, and the card limits itself to buses and analogue inputs |
