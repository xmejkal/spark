# P1955: a caption stays off the rails, and P2124: a pill stays off other nets' rails: rows

Cards: [P1955 #2784](https://github.com/xmejkal/spark/issues/2784) (which holds the Done-when of [P2125 #3007](https://github.com/xmejkal/spark/issues/3007), closed as its duplicate) and [P2124 #3006](https://github.com/xmejkal/spark/issues/3006). The plan (after the plan council and the refuter) is built on main 49a69996f. This file holds the acted, raised and rejected findings only.

## The rule, as built

`PartCaption.place` takes `rails` (`RailBoxes(holes, lines)`): the rail-hole boxes are hard, as a body is; the rail-line boxes (`BoardMarks.rail_line_boxes`) are `LightBox`, so a caption lies on a line only when no clear place is left. `Label` has a last field `free`, True by default; a caption that meets a hole or a line is not `free`. `PillLayout` looks within `FAR` (86.4 px, nine pitches) for a place off the other nets' rails before it keeps an old place on one.

## Rows

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | P2125 is a duplicate of P1955 | plan | acted | closed; its Done-when moved to #2784 |
| 2 | rail lines as `LightBox`: a caption stays inside the board and off every hole, on a line only when nothing is clear | plan council, the PO's decision on #2784 | acted | `TheCaptionsOffTheRailsTest`; the LED's caption on the sheet lies on the `tn` line, inside, not free, in rail-crossing and bus-together |
| 3 | the three pill pins of P2056 (one-pass 7, 11b.i, 17t.b) were tests of the bug | plan | acted | the tests now expect no pill on another rail; `test_breadboard_svg`'s exception for pill 7 is gone |
| 4 | `test_each_pill_is_within_three_pitches_of_its_own_wire` fails for 11b.i pill 8 and 17t.c pill 9 | the build | acted | the three-pitch bound (P1512) is kept; those two pills may lie nine pitches out, as the card asks |
| 5 | on a board with no record (button-light, walk-c6) the caption has no outline to stay in, so it lies above the board where the rails were | the build | raised | the viewBox of those goldens grows; a board with no record is a drawing convention, as P2039 said |
| 6 | pins of the two svg tests and five goldens and six screens fixtures changed | the build | acted | only captions, pills and the view box move (word diff of each) |
| 7 | a pill up to nine pitches from its wire can read as another wire's label | plan risk | raised | the PO sees it on the walk |
