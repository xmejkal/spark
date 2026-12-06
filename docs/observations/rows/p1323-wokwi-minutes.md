# P1323: a run says that wokwi-cli does not report its Wokwi minutes: rows

Card: [P1323 #1901](https://github.com/xmejkal/spark/issues/1901). This file holds the acted, raised and rejected findings
of the PR's refuter only. 2026-12-06.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `MINUTES_LINE` says "wokwi-cli does not report them" with no version | PR refuter | acted | `RunScenario.minutes_line` reads the `Wokwi CLI v<version>` line of the run's log and says "wokwi-cli 0.28.0 does not report them", or "this wokwi-cli" when the log has no version line. Both tested; the two goldens say the fake's version. Row 3 of `tests/mutations/p1323-wokwi-minutes.json` |
| 2 | the test that passes `REAL_RUN` proves nothing, no code reads the fixture | PR refuter | acted | the test asserts the fixture holds no "minute" (case-insensitive) and takes its version from the fixture's version line |
| 3 | firmware-codes.md has a parenthesis inside a parenthesis | PR refuter | acted | the list reads "`log` (...), `ran` (...) and `wokwi_minutes` (...)", and "Never fill in ..." is its own sentence |
