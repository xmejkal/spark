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
| 7 | review 1: a refusal's red words outlive a step change and a face change | PR review | acted | `DragSession.forget`, called after `cancel` in `stepped()` and `face()`; a bun test for it (the view's two calls are checked in Chrome) |
| 8 | review 2: the size comment says "about 5.8 KB", the cost is 15,812 bytes (91,949 to 107,761) | PR review | acted | the comment is fixed; the 110,000 ceiling stays |
| 9 | review 3: tests that did not bite (a cancel keeping the waiting run, a stale answer, the snap's `<=` edge) | PR review | acted | three bun tests and four TS mutation rows in `tests/mutations/p1636-trail-drag.json`, each caught by hand |
| 10 | review 4: the new words rows lacked their fourth cell, and "through-pad" repeats "through pad (P1552)" | PR review | acted | `words.md`: four cells, the through-pad row folded into the P1552 row |
| 11 | review: findings 4, 6 and 7 of the review | PR review | rejected | the coordinator's decision, as sent with this pass |
| 12 | review 5: `wireDrag` is hardwired to `TrailMover` | PR review | raised | to P1637's plan, which adds `BreadboardMover` and makes the mover a parameter |
| 13 | look check against the canvas: the labels, the mouse hover and the keyboard pick lines, the checking line, the ring contrast | spark-artifact look check | acted | the four labels and `data-enter-label` are shell words; `trailLine`; `{pad}` filled in by the session; the refused ring is #F87171. On a keyboard pickup the own pad is not checked, so the readout holds the grab line until the first arrow says "Through PAD, checking" |
| 14 | the preview's marks on a perfboard | look check | raised | P1642 #2339 |
| 15 | spark's fix said twice in a refusal | look check | raised | P1648 #2345 |
| 16 | "moves to holes e9" in the dry run's words | look check | raised | P1645 #2342 |
