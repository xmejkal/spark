# P1637: drag a breadboard part or a jumper end to a hole in the App: rows

Card: [P1637 #2332](https://github.com/xmejkal/spark/issues/2332). This file holds the acted, raised and rejected findings of the build only. 2026-12-05.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a press and release on a pin is a click, which the picker must hear on the part; a pointer capture at the press sent the click to the svg and the part could not be picked near a pin | look check | acted | the capture starts at the first move; the carry moves by the pad's distance from the grab, or the pointer's from the press, so the part is not displaced under the pointer |
| 2 | a mouse press has no focus on a breadboard's sheet (no tab stop), so Esc never reached it | look check | acted | the press gives the sheet `tabindex=-1` when it has none |
| 3 | half a pitch is 6.8 px on the 950 px dev page, less than a 12 px hit | plan check, item 8 | acted | `HoleSnap.reach`: a drop takes the nearest hole within the mouse's reach |
| 4 | a refused answer's words say the same twice: spark's sentence ends with the text of its `fix` ("move the part R1 joins: spark puts ... in that row move the part R1 joins: ...") | look check | raised | [P1648 #2345](https://github.com/xmejkal/spark/issues/2345): a finding whose fix repeats the tail of its sentence; the App shows spark's words as they are |
| 5 | a jumper's words are its ends joined with "to" by the App (the scene has no `data-ends` on a breadboard's jumper) | build | raised | [P1650 #2350](https://github.com/xmejkal/spark/issues/2350): the breadboard's `g.wire` gets a `data-ends` as a trail's group has |
| 6 | the readout of an allowed hole is `data.tell` (plan item 6) | plan check, item 6 | rejected | the PO's artboard shows the preview's words, as the perfboard does; the tell is for Claude only (the look check) |
| 7 | the hint at rest (the plan's point 9) has no place on the page but the hover line | build | acted | the PO approved it on the artboard: the readout holds it on the last step when nothing is hovered, picked or held, from the shell's labels (`restHint`, `atRest`) |
| 8 | a jumper's end must stay in its row in the App | plan | rejected | the core decides the row: the dry run runs and spark's refusal shows in red (the look check) |
| 9 | only spark's words go to Claude after a drop; a run that could not run said the shell's failed label | review 1 | acted | `finding` is null for it and tells nothing; bun test |
| 10 | a perfboard's pointer capture moved from the press to the first move | review 3 | acted | `Kit.captureOnDown`; seen in Chrome (captured at the press) |
| 11 | the carry's transform and the mouse's reach had surviving mutants | review 5 | acted | `lift` and `mouseReach`, tested; four rows |
| 12 | the band ran from the grabbed end, the part left no ghost, the keyboard carry and Enter on an earlier step had no words | look check 3, 4, 6, 7 | acted | `anchors`, `home`, `oldPlace`, `holding`, the shell's `data-hole-holding-label`; seen in Chrome |
