# P1814: two committed rows files name the PO's home folder: rows

Card: [P1814 #2588](https://github.com/xmejkal/spark/issues/2588), from the spark audit of 2026-12-09. No plan: a chore.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | two rows files name the PO's home folder, and the guard does not read `docs/` | audit 2026-12-09, finding 7 | acted | `<home>` in both files; the guard reads every tracked text file but `docs/archive` and `tests/mutations` |
| 2 | the frozen backlog quotes a CI runner's home path | the new guard | acted | `<home>` there too |
| 3 | a retro file holds the home path in Claude's dash form, and the guard does not see that form | refuter, 1 | acted | `<project>` there; the pattern also reads `-Users-<name>` |
| 4 | a Windows path with one backslash passes the guard | refuter, 2 | acted | the pattern takes one or two backslashes |
| 5 | old commits still hold the paths | refuter, 7 | rejected | history is rewritten only for secrets (the PO, 2026-11-23) |
