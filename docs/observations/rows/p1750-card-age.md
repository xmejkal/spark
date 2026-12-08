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

The lens (Sonnet) and the refuter (Opus) read the PR in parallel.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 5 | the move docs in `developing.md` do not say that a card already in its stage gets no Status write | the lens (Sonnet) | acted | one sentence on the existing line, the budget stays at 379 |
| 6 | the help states as fact that a same-Status write resets the age, which nobody checked | the lens (Sonnet) | acted | the help now says "in case a write of the same Status resets its days" |
| 7 | a card with no Status time makes the whole status could-not-run | the lens (Sonnet) | rejected | could-not-run is the honest answer and never a guessed age; `in_flight()` already does the same; GitHub's schema makes the field non-null |
| 8 | in `scripts.md` the new `  ! ` line follows "if either of these two lines starts `  ! `, the close is at risk" | the lens (Sonnet) | acted | the sentence moved after the could-not-run sentence and starts "A separate line" |
| 9 | the skip compares the call by identity (`is`) | the lens (Sonnet) | acted | the calls list leaves out the Status call by value; row 6 follows the new code and is caught |
| 10 | a move from Done to Done with a wait is untested | the lens (Sonnet) | rejected | `--waiting-on` with Done exits 2, so the case cannot happen |
| 11 | the help repeats "7 days" rather than the constant | the lens (Sonnet) | rejected | the help is text that tests pin; a constant in it adds code for no reader |
| 12 | `move N Build --waiting-on` on a Build card says "moved #N to Build" | the refuter (Opus) | acted | it now says "#N stays in Build, waiting on …"; the test pins the line |
| 13 | PR B's W6 paragraph sits before "The gate sees none of these four rules" | the refuter (Opus) | acted | fixed in PR B: the paragraph moved after "One gap is known" |
