# P1977: the team tools count a closed card as closed: rows

Card: [P1977 #2813](https://github.com/xmejkal/spark/issues/2813), batch 1 of the backlog cleanup
([P1962 #2795](https://github.com/xmejkal/spark/issues/2795)). This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the tools count a card as open when its stage is not Done and never ask whether its issue is closed, in five places | the P1962 synthesis, batch 1 | acted | `check_backlog.is_open` is the one rule; the status header, the hook's summary, `_waits`, `problems()` with `rushed`, and `_pullable` read it, and so do `release_lines`, `later_lines` and (row 3) `in_flight`. The table `tests/mutations/p1977-is-open.json` holds 10 rows |
| 2 | `board._done` is a second form of the rule | the card | acted | removed; its two callers read `check_backlog.is_open`. The anchors of rows in p146, p1787, p1837, p1838 and p1847 that named the old text are moved to the new text |
| 3 | `ready()`, `in_flight()` and `too_long_in_stage()` still list a closed card by its stage | the build, the refuter | acted | fixed for `in_flight()`, and so for `too_long_in_stage()`, which reads it: a PR that merges with "Closes #N" closes a card while it still stands in Review, and the docstring says it counts as the check does. `ready()` is left as it is, because it shows the Ready column in the PO's own order, as the board holds it |
| 4 | the pull test's closed card also waits on the PO, and `pull_from` skips a waiting card anyway, so the mutant "a closed card is pulled" escapes | refuter | acted | a second closed card that waits on nobody stands first in Idea; the mutant, applied once by hand, fails `test_board` |
| 5 | no test has a closed card in Build or Review, so the limits' closed check is not shown there | refuter | acted | `test_a_closed_card_in_build_takes_no_place_in_the_flight_or_the_stage`, with one mutation row; the mutant, applied once by hand, fails it |
| 6 | P1977's row "a closed card is open" repeats the retargeted P1837 row "a closed card is judged" | refuter | acted | the P1977 row is removed; the P1837 row keeps the rule pinned |
| 7 | `later_lines` keeps `not _dropped(i)` beside `is_open(i)`, and a dropped card is closed | lens | acted | removed from `later_lines`: `_dropped` needs a closed card, so `is_open` already leaves it out. `release_lines` keeps `_dropped` for its "dropped" count |
