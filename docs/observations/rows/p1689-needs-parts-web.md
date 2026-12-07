# P1689: the needs and parts page in the browser: rows

Card: [P1689 #2411](https://github.com/xmejkal/spark/issues/2411). This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a second screen `NeedsScreen` beside `ToolScreen` is a second run path | plan council A1 | acted | `ToolView` with `paint` and an optional `load`, chosen by `ToolScreen.viewFor`; `GENERIC` is `paintScreen`; `NeedsView` is the needs one (step 4a, `tool_screen.test.ts`, mutation rows 4 and 5) |
| 2 | the load must start from `run` after an ok answer, never from render; a written pick re-opens `needs` | plan council A2, second round 3 and 4 | acted | `run` calls `load` only for status ok, with `isCurrent` and `redraw`; `NeedsView.keep` opens `needs` once, where Keep resolved as written (rows 4, 5, 14) |
| 3 | the SVG check belongs outside the board's viewer | plan council A3 | acted | `safe_svg.ts` holds `unsafeIn`, `Node_`, `runsCode` and `parseSvg`; the seven users changed their import and `viewer.ts` re-exports nothing; row 15 on `unsafeIn` |
| 4 | the pick child needs a name and one factory | plan council A4 | acted | `pickFlow`, made by `screenFor(render)` in `app.ts` as the journey's screen is |
| 5 | bun has no DOM, so a DOM-only check has no bun row | refuter R1 | acted | `parseSvg` is checked in Chrome only; every row is killed by a bun or Python test (all 15 killed by hand) |
| 6 | a `truncated` null must be one page | refuter R2 | acted | one test and row 8 |
| 7 | step 1 must import `_note` | refuter R3 | acted | `list_needs.py` imports it from `spark.records.record_kind`; row 1 |
| 8 | notes and findings first, a test for empty needs | everyday lens E1 | acted | `paint` puts notes and findings before the rows; test "no needs" |
| 9 | a busy state: buttons disabled, a dashed slot while a picture loads, a second Pick this makes no call | E2 | acted | `busy`, `disabled`, `.picture.dashed` with `aria-busy`; row 13 |
| 10 | a need with no match entry shows match's findings; an empty list shows the shell's label | E3 | acted | `matchFindings` by `subject`, `data-needs-no-candidates`; tests 6 and 7, row 9 |
| 11 | paint after each page; a failed page keeps the loaded candidates | E4 | acted | `redraw` per page; row 10 |
| 12 | a refused Keep keeps the selection; the tally is the second call's | E5 | acted | the refused-Keep and Keep tests |
| 13 | keyboard use and focus; one `project_and_picks` value; a null `id` | E6 | acted | native buttons with `aria-pressed`; `data-focus` keeps focus across a redraw and Not now returns it to Pick this; every test sends `["stick=joystick-module-mh"]`; a null-`id` test |
| 14 | the pulse of a loading picture under no-preference motion | plan step 5 | rejected | `preview_marks.test.ts` counts exactly seven `animation:` declarations in `viewer.css`, so a new one fails a test I may not change; the slot is dashed and `aria-busy` only. A later card can add the pulse with that count |
| 15 | `viewOf`'s empty-view test lists the keys of the whole view | `envelope_view.test.ts` | acted | its two expected objects gained `notes: []` and `truncated: null`, the new keys of the same view, nothing else changed |
| 16 | the plan's Chrome check (five rows, the stick's cards, a preview, Not now, the keyboard, Keep on a scratch copy, button-light) | plan step 5 | raised | not done in this build: no browser was driven; goes to the PR's Chrome look before merge |
| 17 | the plan's out-of-scope list (picks before and after, offer fold, three undrawn states, a next step from no needs, paging in Python, words for no candidates; two missing part pictures; show-flow could-not-run on p934-epaper; the App port) | plan | raised | Destination: cards P1710 #2440, P1711 #2441, P1712 #2442; the App port belongs to the port slices of P1686 #2408 |
| 18 | B1: after the tool select leaves `needs` and returns, the five rows stay disabled | Chrome look 1 | acted | the load's last `redraw` ran inside its `try`, before the flag ended, so the final paint was disabled and a load with no pictures never painted again. The flag now ends in `finally`, the load redraws after it, and a load ends only its own flag (`loads` number), current or not. Tests: the last redraw has `busy` false, and an older load that ends late leaves a newer one's flag; mutation rows 16 and 17 |
| 19 | B2: a failed make-picture put its finding in the slot, the After slot and the card button's name | Chrome look 2 | acted | `slotText` gives the shell's `data-needs-no-picture` label for a refused picture; the finding stays in state and is never painted; row 19 |
| 20 | B3: a `needs` answer that is not ok shows a blank page or old rows | refuter 1 | acted | `showsRows(state)`: no stored rows on a refusal or a status that is not ok; `paint` draws the answer's own findings and notes then; row 18 |
| 21 | F1: the need row copied list_needs.py's line format | review | acted | id, does, what and condition are separate spans with no punctuation of the page's own (DOM, Chrome only) |
| 22 | F2: the load was silent for about 3 s and the tally space jumped | review | acted | `data-needs-busy` shows while the latest load is out, and `.tally-box` keeps its height (DOM, Chrome only) |
| 23 | F3: the pick preview came with no scroll or focus | review | acted | the first paint of the preview card scrolls it into view and focuses it (DOM, Chrome only) |
| 24 | F4: a card with no picture needs its frame at a visible strength | review | acted | the shell's no-picture label in a dashed #8A8F99 frame (the label is tested through `slotText`) |
| 25 | F5: pills as the canvas | review | acted | dark, red, green and outline pills with the canvas's colours; the need row's pick is the dark pill with Python's candidate label (`pickLabel`, row 20) |
| 26 | F6: `Node_` to `SvgNode` | review | acted | renamed in `safe_svg.ts`, `preview_marks.ts`, `unsafe_in.test.ts` and the find of the p1705 row |
| 27 | F7: `data-needs-before` shows "Now" | review | acted | one key and one word, `data-needs-now`; `shell.test.ts`'s list of read keys names it, and also the two new labels |
| 28 | F8: no test for a refused first `needs` call | review | acted | a test: Python's findings show and only `needs` is called |
| 29 | F9: `picture()` and `choose()` wrote after the screen was gone | review | acted | both check the load's `isCurrent`; rows 21 and 22 |
| 30 | "Aside" should read differently | review | rejected | Python's `aside` means a need set aside, not one with no pick |
| 31 | "Keep this pick" should be "Keep" | review | rejected | the canvas names it "Keep this pick" |
| 32 | the order of cards inside a need is loose | review | rejected | it is Python's (match's); a note goes to card P1710 #2440 |
| 33 | the keyboard order puts cards after the rows | review | rejected | fine for now |
| 34 | the second Chrome look: the 34 px jump at the end of load, "no picture" only on the chosen card, "free" not set apart and two meanings of the dark pill, the long pick label, the rows' lost separators, the bare empty and broken answers | Chrome look 2 | raised | Destination: card P1713 #2444 |
| 35 | the second Chrome look: the yes card has no Python sentence or picks before and after; the cards have no heading naming their need and match is loose | Chrome look 2 | raised | Destination: card P1710 #2440 (items 1 and its comment on match) |
