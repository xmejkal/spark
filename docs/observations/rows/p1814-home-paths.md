# P1814: two committed rows files name the PO's home folder: rows

Card: [P1814 #2588](https://github.com/xmejkal/spark/issues/2588), from the spark audit of 2026-12-09. No plan: a chore.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | two rows files name the PO's home folder, and the guard does not read `docs/` | audit 2026-12-09, finding 7 | acted | `<home>` in both files; the guard reads every tracked text file but `docs/archive` and `tests/mutations` |
| 2 | the frozen backlog quotes a CI runner's home path | the new guard | acted | `<home>` there too |
