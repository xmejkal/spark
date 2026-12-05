# P1636: drag a perfboard trail through a pad in the App: rows

Card: [P1636 #2331](https://github.com/xmejkal/spark/issues/2331). The plan check's changes (one waiting dry run, `DATA_HOLE` beside `DATA_FACE`, `TrailMover` on `g.trail` only, Keep, the loupe and the Q3 marks out) are in the plan. This file holds the acted, raised and rejected findings of the build only. 2026-12-05.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the picture's size ceiling of 102,000 bytes fails once each back pad names its hole (107,761 bytes) | build | acted | `test_the_picture_is_small` is 110,000: the plan named the cost of `data-hole`, and the ceiling still bounds the picture |
| 2 | a trail that the step has not drawn yet must not be grabbable | look check | acted | `TrailMover` takes `shown(step)` from `joinsAt`; a bun test pins it |
| 3 | the picker's pointerover wrote the readout again and cleared a drag's words | look check | acted | `dragSays` in `screen.ts`; the hint is cleared only when it was set |
| 4 | a press on the picture did not move the focus (the press's `preventDefault`), so Esc did not reach the sheet | look check | acted | `sheet.focus()` on a grab |
| 5 | the long press and the touch loupe of the card's spec | plan | raised | the touch loupe is [P1643 #2340](https://github.com/xmejkal/spark/issues/2340); tap-tap on touch is built, the 400 ms long press is not: it needs the loupe's drag, which is that card's |
| 6 | a drop on a refused pad says the sentence and then its fix, and the sentence already holds the fix | look check | raised | the words are Python's (`findingWords` joins sentence and fix); the repeat is in `no_trail_through`'s sentence, for the core's card P1645 (the dry run's change words), which the card's last comment names |
