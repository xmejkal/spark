# P1750: `board.py status` names a card too long in Discovery or Design: rows

Card: [P1750 #2487](https://github.com/xmejkal/spark/issues/2487), R12.3 ("Fold findings + age limit"), the PO's
decision of 2026-12-07. Plan `p1750-card-hygiene.md`, with one plan check by the refuter (Opus). This file holds the
acted, raised and rejected findings only (rules.md). A "row" in the last column is a row of
`tests/mutations/p1750-card-age.json`. 2026-12-08.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a write of the same Status could reset the card's days in its stage, so `move --waiting-on` on a card already in that stage hides its age | the plan check, the refuter (Opus) | acted | `move()` skips the Status write when the card is already in the stage; one test, row 6 |
| 2 | the "Found work" bullet is at `scrum/README.md:179-180`, not 178-179 | the plan check, the refuter (Opus) | acted | PR B puts the sentence in the right bullet |
| 3 | a move from Discovery to Design starts the count again | the plan check, the refuter (Opus) | acted | intended (each stage has its own 7 days); PR B's W6 text says so |
| 4 | the status help's new sentence, put inside an existing sentence, broke the existing help test's phrase | the build | acted | the sentence moved after "a working day left without one"; no assertion changed |

## Review findings

(left for the coordinator)
