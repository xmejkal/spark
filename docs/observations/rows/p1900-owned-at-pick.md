# P1900 #2723: the quick answer at the pick (`--pick … --owned N` and the "Do you own …?" box): rows

The plan, its two refuters, the architecture lens and the UX lens are in the PO's plans folder; the PO approved the frame
ViewerWebNeedsQuickAnswerP1900Proposed on 2026-12-11. This file holds the acted, raised and rejected findings only. The
rows below are the builder's; the PR's review adds its own.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | "I have this part now" on every card with `to_get` would pick a part that another need keeps to get for the selected need | build, the look in the browser | acted | fixed: the button shows only on the card the selected need picks (`picked_for`); a needs_view test and a mutation row pin it |
| 2 | `reserved` read `change["now"]["used_in"]` of every change, so an owned change with no hold change would raise | second refuter, must 1 | acted | fixed: `reserved` and `released` read the hold changes before `OwnedPick.merge`; the p97-picks-detail row is re-anchored on `holds` |
| 3 | `LINE_BARE` and its record-less tally test | UX lens fix 5 | rejected | dropped because the UX lens took "Spark has a record of each" out of the line, so `LINE` and `LINE_BARE` are one sentence; mutation row 14 goes with it |
| 4 | the yes-card says "Adds to your drawer: LABEL × N" in place of "Now" | UX lens fix 3 (should) | raised | not built: the words would need a new Python key on the pick's preview; for the coordinator to card or drop |
