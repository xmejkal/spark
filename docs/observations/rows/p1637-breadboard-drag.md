# P1637: drag a breadboard part or a jumper end to a hole in the App: rows

Card: [P1637 #2332](https://github.com/xmejkal/spark/issues/2332). This file holds the acted, raised and rejected findings of the build only. 2026-12-05.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a press and release on a pin is a click, which the picker must hear on the part; a pointer capture at the press sent the click to the svg and the part could not be picked near a pin | look check | acted | the capture starts at the first move; the carry moves by the pad's distance from the grab, or the pointer's from the press, so the part is not displaced under the pointer |
| 2 | a mouse press has no focus on a breadboard's sheet (no tab stop), so Esc never reached it | look check | acted | the press gives the sheet `tabindex=-1` when it has none |
| 3 | half a pitch is 6.8 px on the 950 px dev page, less than a 12 px hit | plan check, item 8 | acted | `HoleSnap.reach`: a drop takes the nearest hole within the mouse's reach |
| 4 | a refused answer's words say the same twice: spark's sentence ends with the text of its `fix` ("move the part R1 joins: spark puts ... in that row move the part R1 joins: ...") | look check | raised | a Python card: a finding whose fix repeats the tail of its sentence; the App shows spark's words as they are |
| 5 | a jumper's words are its ends joined with "to" by the App (the scene has no `data-ends` on a breadboard's jumper) | build | raised | a card: the breadboard's `g.wire` gets a `data-ends` as a trail's group has |
| 6 | the perfboard's readout of an allowed pad keeps `preview.words`, the breadboard's is `data.tell` (P1647 #2344: the two counts differ) | plan check, item 6 | acted | `Mover.says`, set by the breadboard's Mover only; the perfboard behaves as before |
| 7 | the hint at rest (the plan's point 9) has no place on the page but the hover line | build | raised | the hover line and the keyboard pick line read it; a standing line is for the PO's look |
