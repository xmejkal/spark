# P1869: the home and the sheet say to get (PR 3): rows

Card: [P1869 #2678](https://github.com/xmejkal/spark/issues/2678). Plan `p1869-drawer-held-and-counts.md`, with the refuter's fixes.
This file holds the acted, raised and rejected findings only (rules.md).

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the home's parts phase showed a tick and no line for a pick you own none of | dry run 2026-12-10, gap 3 | acted | `pick_notes.to_get_says` puts the to-get line under the need, on `needs.owned`, the tally's rule |
| 2 | the breadboard sheet said "yours" for a part this project holds at a count of 0 | plan, found on the code | acted | `sheet._have` reads the count, so the hold on none is "to get" |
| 3 | the pick offer said "yours" where the sheet says "to get" | refuter fix 1 | acted | `sheet.have_of` checks `owned` beside `held_here`; a test and a mutation row |
| 4 | `refused_part` named only the other holder, or none, when this project holds a piece | PR 2 review, comment on #2678 | acted | `pick_notes.held_words` adds ", N held by this project"; `test_flow.test_a_part_held_by_another_project_and_by_this_one_is_counted_as_refused` changes its assert from "(none free, held by other)" to "(none free, held by other, 1 held by this project)" by this rule |
| 5 | a pick of a record-less drawer entry at count 0 is no offer (offers.py:65), so no candidate gets `to_get` | PR 2 review, comment on #2678 | acted | the home closes the gap, because `to_get_says` reads the pick in the drawer, not a candidate; a test pins it. The needs screen does not close it: it still shows no "To get" for that pick, and `offers.py` is unchanged |
| 6 | a need with two picks says "You have none" though you own one of them | plan, risks | rejected | dropped because two picks for one need are rare (P387 keeps one board); the line is true of the pick you lack |
| 7 | the `--web` home (`flow_view.ts`) draws no per-need lines, so the PO's web home shows only the tick | plan, not checked | rejected | dropped because the line is for `flow.py show`, `--json` and page.html, as the plan said; the web home draws the stations and the NOW box by design, and a new view is another card's step |
| 8 | the hook refused four rows that anchored the lines this PR changed (p1135-less-text 0 and 3, p991-offers 9 and 13) | the hook | acted | re-anchored to the new lines, with the same defects; `tools/mutate.py --anchors tests/mutations/*.json`: every anchor present, once |
