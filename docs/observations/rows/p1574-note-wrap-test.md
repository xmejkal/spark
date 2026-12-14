# P1574: show-layout --svg keeps every note inside the picture, a test only: rows

Card: [P1574 #2236](https://github.com/xmejkal/spark/issues/2236). The fix is e383f5285 (P1450 L4); this PR adds the "after the move" test. Plan council: a lens (Sonnet) and the refuter (Opus).

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the overflowing line was the 166-character "no top view (...)" note, not wire 5 | plan council | acted | the test's mutation run fails on that very line (580.95 against an edge of 339.55) |
| 2 | the card closes for notes only | plan council | acted | "Closes #2236" in the PR body, with the line that pad labels are P2149 |
| 3 | pad labels in turned groups are not covered | plan | raised | card P2149 #3048 |
| 4 | a small conflict with the sheet-freshness PR in tests/test_show_layout.py is expected | plan council | raised | dropped because it is a merge detail: this PR merges first |
