# P1977: the team tools count a closed card as closed: rows

Card: [P1977 #2813](https://github.com/xmejkal/spark/issues/2813), batch 1 of the backlog cleanup
([P1962 #2795](https://github.com/xmejkal/spark/issues/2795)). This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the tools count a card as open when its stage is not Done and never ask whether its issue is closed, in five places | the P1962 synthesis, batch 1 | acted | `check_backlog.is_open` is the one rule; the status header, the hook's summary, `_waits`, `problems()` with `rushed`, and `_pullable` read it. Rows 1 to 9 of `tests/mutations/p1977-is-open.json` |
| 2 | `board._done` is a second form of the rule | the card | acted | removed; its two callers read `check_backlog.is_open`. The anchors of rows in p146, p1787, p1837, p1838 and p1847 that named the old text are moved to the new text |
| 3 | `ready()`, `in_flight()` and `too_long_in_stage()` still list a closed card by its stage | the build | raised | dropped because the card's five places do not include them, and the P1962 archive (batch 3) takes the closed cards off the board |
