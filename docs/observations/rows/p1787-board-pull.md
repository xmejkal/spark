# P1787: board.py status names the card an empty or low column pulls: rows

Card: [P1787 #2543](https://github.com/xmejkal/spark/issues/2543), the PO's words of 2026-12-08. A chore, with no plan.
The review had a lens on Sonnet and the refuter on Opus. This file holds the acted, raised and rejected findings only
(rules.md). A "row" in the last column is a row of `tests/mutations/p1787-board-pull.json`. 2026-12-08.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the pull counts and names cards that the gate does not count: an epic, a task on its open story, a card in flight that waits on the PO | the lens (Sonnet), the refuter (Opus) | acted | `_pullable` filters by `check_backlog.counts` and `waits_apart`, and the pull skips any card that waits; a test and two rows |
| 2 | the lanes are mixed: a sound-lane card hides an empty spark column or is pulled into spark's Ready | the lens (Sonnet), the refuter (Opus) | acted | `_pullable` keeps spark's lane only (`lane_of`); the help text says "in spark's lane"; the same test and row |
| 3 | with Discovery, Design and Ready all empty, the same Idea card is named on three lines | the refuter (Opus) | acted | each card, and the "nothing to pull" words, are named once, on the line of the stage nearest Build; a test and a row |
| 4 | the help text does not say the fallback "file an Idea" | the lens (Sonnet) | acted | STATUS_HELP names it |
| 5 | the row "a low Ready is not said" nearly repeats P146's "Ready low is never said" | the refuter (Opus) | acted | the row is removed |
| 6 | scrum/README.md lines 75, 83, 117 and 119 still say that the PO orders Ready when it is down to two, and that a card enters Discovery only on his word | the lens (Sonnet), the refuter (Opus) | raised | scrum/ is the PO's to merge: a separate PR for him (P1787's rules text) |
| 7 | a bench card in Build fills Build, so Build's pull is not named | the lens (Sonnet) | rejected | dropped because the gate counts it the same way |
