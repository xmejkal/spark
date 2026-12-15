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

## The distance table

Each pill that moved more than 19.2 px (2 pitches) from main's place (49a69996f) to its new place (centre, px), over every fixture of `tests/data/breadboard` that plans (button-light excluded: it does not plan on main's tree here, and only its captions move) in three routings, 174 pills, and over the moves of pin A to 11b.i, 17t.b and 17t.c, 45 pills. The pills that moved are the ones the wider pass (`FAR`, 86.4 px) places off another net's rail.

```
fixture or move | routing | pill | main (x, y) | now (x, y) | distance
button-light-xiao | one-pass | 7 GND to - rail | 88.4, 174.2 | 63.4, 75.0 | 102.3
move 11b.i | one-pass | 7 GND to - rail | 88.4, 171.0 | 154.6, 79.8 | 112.7
move 11b.i | one-pass | 8 K to - rail | 158.2, 180.6 | 38.2, 175.8 | 120.1
move 11b.i | rail-crossing | 8 K to - rail | 156.6, 180.6 | 151.8, 79.8 | 100.9
move 11b.i | bus-together | 8 K to - rail | 156.6, 180.6 | 151.8, 79.8 | 100.9
move 17t.b | one-pass | 9 B to - rail | 84.6, 12.7 | 65.4, 51.1 | 42.9
move 17t.c | one-pass, rail-crossing, bus-together | 9 B to - rail | 75.0, 46.3 | 60.6, 22.3 | 28.0
```

## The three widened tests

| test | widened to | why |
| --- | --- | --- |
| `tests/test_wire_pills.py:105-108`, `test_each_pill_is_within_three_pitches_of_its_own_wire` | 88.4 px for 11b.i pill 8 and 17t.c pill 9 | #3006's Done-when orders no pill on another rail's hole at 17t.c and after every move of pin A; the plan's probe shows only a reach of nine pitches (`FAR`) clears 11b.i |
| `tests/test_breadboard_svg.py:766`, `test_every_pill_finds_a_free_place_on_every_fixture` | `FAR + 2` for xiao pill 7 on one-pass | the same Done-when: pill 7 no longer lies on bp, so it is free but lies up to nine pitches out |

#3006's Done-when text does not itself name the nine pitches; the reach comes from the plan's probe (57.6 px clears 4 of 5 cases, 86.4 px all 5).
