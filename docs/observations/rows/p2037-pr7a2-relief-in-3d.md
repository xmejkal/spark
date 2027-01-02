# P2037 PR 7a-2: the channel and the holes in 3D: rows

Card: [P2037 #2894](https://github.com/xmejkal/spark/issues/2894). The sizes and their rule are PR 7a-1 (`p2037-pr7a1-relief-record.md`).

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a channel mouth of 6 mm passes the rule and would cut into the rows beside it | row 24 of PR 7a-1 | acted | the mouth is held under the rows' distance (7.62 mm) less a hole's mouth: 5.52 mm on the half board. Two passing values of a 7a-1 test (52.8 and 52.9) are refused now, so they left it |
| 2 | the painted channel band of the sheet is 6.35 mm high and the real mouth 3.2 | the build | acted | the 3D face leaves the band out (`layerOf`), or its grey would stand on the plastic beside the channel. The 2D sheet is as before |
| 3 | a wire painted on the plate would be cut by every hole and by the channel | the card: a painted wire bridges the groove at the face's height | acted | the plate is two pictures: the printed board on the face, and the wires and the flat parts on a clear plane 0.02 mm over it |
| 4 | the drawing gives the channel's edge no angle | the build | acted | 45 degrees, as section view A-A shows it (0.51 by 0.51 mm); a look, said so in the file |
| 5 | a resistor's leg stops in the air over an open hole | the look at the sample | acted | on a board with a relief it ends at the funnel's foot; no datasheet gives a leg's length in the hole, so nothing more is drawn |
| 6 | the rail lines of the sheet touch the mouths of the rail holes (3.84 px from their middle, the mouth's half is 3.97), so in 3D a line is thinner beside a hole | the look at the sample | raised | the line's place is a drawing convention of the 2D sheet, which this PR does not change |
| 7 | one-pixel hairlines under some well corners in the container's software renderer | the look at the sample | raised | they stay with the shadows and the wires' plane off, and the face's triangles cover its area exactly (1,632, none thin, none over a hole). Not checked on a real graphics chip |
| 8 | the places of all 400 holes reach Claude's text over MCP, a third of the answer, and only the App draws them | refuter, 2026-12-31 | acted | `_without_svg` leaves `relief.holes.at` out and keeps the sizes and the words; a test and row 14 |
| 9 | the rule on the body's height was dropped, so a body of 5 mm with a mouth of 5.5 passed | refuter, 2026-12-31 | acted | the rule is back beside the new one; a test |
| 10 | a corner radius from about 7 mm cuts the corner holes and breaks the face | refuter, 2026-12-31 | raised | the one record has square corners; a `shortcut:` note in `board_relief_3d.ts` says when to bound it |
| 11 | row "the step's counter is taken after its await" of the P1948 table deletes the counter | refuter, 2026-12-31 | rejected | it did so before this PR; only its anchor moved |
| 12 | the table is the 2D sheet's margin with its note lines painted on it; it becomes plain, and each note goes to the caption (the card's checklist, PR 7) | the card, 2026-12-13 | acted | `tableOf`; the core gives the note as one sentence, `picture_note`. A board with no relief keeps the plate as its table, so a project's own record without these sizes looks as before |
| 13 | a table of the body and a margin cuts off a module or a wire that hangs past the board | refuter of the table, 2026-12-31 | acted | the core gives `relief.table`, the picture's box without the note's room; the table and the camera use it |
| 14 | an edit moves the board under a camera that is kept, and Reset view does not repair it | refuter of the table, 2026-12-31 | acted | `shiftOf` moves the look with the board, and each show saves the look that Reset view goes to; a test and row 19 |
| 15 | `picture_note` doubles a line's full stop | refuter of the table, 2026-12-31 | acted | the stop is taken off before the lines are joined; a test |
| 16 | with the camera on the drawn size, moving a module that hangs past the board by one hole threw the person's look away | refuter of the table, second look, 2026-12-31 | acted | the look is kept while the body's size is the same (`frameOf`); Reset view frames all that is drawn |
