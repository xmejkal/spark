# P1460: the compact widget of the design: rows

Card: [P1460 #2085](https://github.com/xmejkal/spark/issues/2085), under P1438 #2060. The plan with its two council rounds
(the plan lens on Sonnet, the refuter on Opus). This file holds the acted, raised and rejected findings. 2026-12-04.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | app.html and page.html repeat the step and words CSS (P1441 #7) | P1441 rows | acted | one `shells/viewer.css`; the App inlines it, the dev page links it |
| 2 | the step line is 0.85rem #666; the design is 13 px, weight 600, #5B6270 (P1441 #8) | P1441 rows | acted | `#step` in `viewer.css`; `shell.test.ts` |
| 3 | the empty band under the sheet | comment of 2026-11-30 | raised | not measured: this build had no Chrome. Dropped from this PR; the Chrome look (step 4 of the plan) is owed, and a card holds the measurement if it shows a band |
| 4 | a tap fires pointerover, so touch would show a hover line | plan lens | acted | `hovered` only for a mouse or a pen; `picker.test.ts` |
| 5 | a hover over the picked part or a part the step refuses leaves an old line | refuter | acted | `hovered(null)` there; `picker.test.ts` |
| 6 | a screen reader reads each hover | plan lens, refuter | acted | `aria-live="off"` while a hover shows, the pick's line written first and polite set after; `context_sink.test.ts` |
| 7 | a tooltip never shows on touch, so a one-line ellipsis loses the title | plan lens | acted | a two-line clamp, the tooltip kept; `shell.test.ts` |
| 8 | the mutation rows prove nothing while any change under `screens/` fails the bundle manifest test | refuter | raised | the rows are written and their anchors proven; they wait on P1634 #2325. Not counted as proven. The row for `screen.ts` (a hover tells Claude) is dropped because no bun test reaches `screen.ts`'s DOM wiring |
| 9 | the VoiceOver reading of a hover | refuter | raised | not tried: no VoiceOver in this build; the PO's look in Claude Desktop |

Not tested: the look in Chrome (keyboard, focus rings, a 60-character title, 320, 375 and 720 px widths) and the ViewerWidget artboard comparison.
