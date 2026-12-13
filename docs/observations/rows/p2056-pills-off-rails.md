# P2056: a pill never lies on a rail hole unless its own wire ends in that rail: rows

Card: [P2056 #2919](https://github.com/xmejkal/spark/issues/2919), raised by P2039's row 9. The plan (after the plan council and the refuter), built on main 3e8d34da3. This file holds the acted, raised and rejected findings only.

## The rule, as built

`BoardMarks.rail_hole_boxes()` gives `(rail, box)` for each rail hole. `PillLayout.place(..., rail_boxes=())` blocks, for each jumper, the boxes of every rail its two holes' groups do not name (`_other_rail_boxes`), hard, as a body. A pill with no place off them is placed again without them, where it lay before, and is not `free` if it lies on one. When a pill so has no place at all where it had one before (the cascade of the moved pills), every pill keeps its place of before, flagged the same way.

The SVG still draws the rail holes as one path of squares (`svg_diagram.py`, stroke-linecap square): taking each square from `rail_hole_boxes()` would draw 100 elements for one and change every golden's bytes for no change in the picture. The boxes and the picture read the same `sizes["rail_hole"]`.

## Rows

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | blocking every rail hole for every pill leaves the LED sheet's pill 7 no free place | plan probe | rejected | the rule is the own-rail rule: `{jumper.one.group, jumper.other.group}` is the pill's own rails |
| 2 | rails as `LightBox` leave pill 7 on `bp` | plan probe | rejected | the boxes are hard; mutation row 3 plants the light box and `test_no_pill_of_the_led_sheet_lies_on_another_rail_but_one_pass_pill_7` kills it |
| 3 | two moves of pin A (11b.i pill 8, 17t.c pill 9) get a `free=False` pill with the rails hard, worse than main | plan refuter | acted | re-placed without the rails; and the 17t.c cascade (pill 6 moves onto pill 9's old place, so pill 9 falls back and covers wires 7 and 8, which `TheLabelsStayOffOtherWiresTest` caught) is met by the whole-layout return of the places before |
| 4 | on the moves the re-placed pill is free | plan refuter | rejected | the plan lens's rule wins: a pill that lies on another rail's hole is not `free`; at 11b.i it is pill 8, at 17t.c pills 6 and 7 (the leftover cases below) |
| 5 | one-pass pill 7 of the two xiao fixtures still lies on `bp` | plan probe | rejected | the existing P2039 row 10: no free place inside the outline on one-pass, clamped, not free; named and asserted in the done test |
| 6 | the leftover cases below (a pill that still lies on another rail's hole) | the build | raised | one card on the v0.12 milestone for the PO's v0.12 walk (spark-coordinator, delegated); the coordinator files it, number to follow |
| 7 | three sha256 pins, six goldens, two scene fixtures, the move-led-a answer and the doc picture change | the build | acted | only pills move (the word diff of each golden); named in the PR |
| 8 | walk-c6, rail-crossing, pill 12 moves 116.9 px, and on `bus-together` pill 11 lies at x -17.2, left of the board | the build | raised | walk-c6 has no record, so no outline bounds; the scene's extent grows. Goes to the same card as row 6 |

## The distance table

Each pill that moved, from main's place to its new place (centre, px), over all 156 pills (the fixtures that plan, three routings each). Flagged: over 19.2 px (2 pitches). `rail-crossing` is the LED sheet's routing.

| fixture | routing | pill | main (x, y) | now (x, y) | distance | flag |
| --- | --- | --- | --- | --- | --- | --- |
| button-light | one-pass | 5 R1 end 1 to A5 | 282.8, 27.0 | 414.8, 70.2 (turned) | 138.9 | over |
| button-light | one-pass | 7 GND to - rail | 64.2, 180.6 | 64.2, 178.2 | 2.4 |  |
| button-light | rail-crossing | 5 R1 end 1 to A5 | 282.8, 27.0 | 414.8, 70.2 (turned) | 138.9 | over |
| button-light | bus-together | 5 R1 end 1 to A5 | 282.8, 27.0 | 414.8, 70.2 (turned) | 138.9 | over |
| button-light-xiao | one-pass | 6 A to D10 | 198.8, 180.6 | 206.0, 55.8 | 125.0 | over |
| button-light-xiao | rail-crossing | 6 A to D10 | 198.8, 180.6 | 210.8, 55.8 | 125.4 | over |
| button-light-xiao | rail-crossing | 7 GND to - rail | 57.0, 190.2 | 57.0, 195.0 | 4.8 |  |
| button-light-xiao | bus-together | 6 A to D10 | 198.8, 180.6 | 210.8, 55.8 | 125.4 | over |
| button-light-xiao | bus-together | 7 GND to - rail | 57.0, 190.2 | 57.0, 195.0 | 4.8 |  |
| button-light-xiao-library | one-pass | 6 A to D10 | 198.8, 180.6 | 206.0, 55.8 | 125.0 | over |
| button-light-xiao-library | rail-crossing | 6 A to D10 | 198.8, 180.6 | 210.8, 55.8 | 125.4 | over |
| button-light-xiao-library | rail-crossing | 7 GND to - rail | 57.0, 190.2 | 57.0, 195.0 | 4.8 |  |
| button-light-xiao-library | bus-together | 6 A to D10 | 198.8, 180.6 | 210.8, 55.8 | 125.4 | over |
| button-light-xiao-library | bus-together | 7 GND to - rail | 57.0, 190.2 | 57.0, 195.0 | 4.8 |  |
| epaper | one-pass | 11 SDI to MO | 232.4, 17.4 | 64.4, 219.0 | 262.4 | over |
| epaper | rail-crossing | 11 SDI to MO | 232.4, 17.4 | 64.4, 219.0 | 262.4 | over |
| epaper | bus-together | 5 D/C to A5 | 297.2, 27.0 | 191.6, 35.8 | 106.0 | over |
| epaper-c6-built | one-pass | 6 CS to D3 | 222.8, 17.4 | 93.2, 219.0 | 239.7 | over |
| epaper-c6-built | rail-crossing | 6 CS to D3 | 222.8, 17.4 | 93.2, 219.0 | 239.7 | over |
| epaper-c6-built | bus-together | 3 3V3 to + rail | 74.0, 220.6 (turned) | 49.0, 161.4 | 64.3 | over |
| epaper-c6-built | bus-together | 9 GND to - rail | 102.8, 230.2 (turned) | 67.6, 195.0 | 49.8 | over |
| wake-button | one-pass | 7 GND to - rail | 131.8, 180.6 | 131.8, 178.2 | 2.4 |  |
| walk-c6 | one-pass | 12 Busy to SCL | 278.0, 17.4 | 384.6, 65.4 | 116.9 | over |
| walk-c6 | rail-crossing | 12 Busy to SCL | 278.0, 17.4 | 384.6, 65.4 | 116.9 | over |
| walk-c6 | bus-together | 10 SDI to MOSI | 227.6, 17.4 | 64.4, 219.0 | 259.4 | over |
| walk-c6 | bus-together | 11 SCLK to SCK | 173.6, 27.0 | -17.2, 127.8 (turned) | 215.8 | over |
| walk-c6 | bus-together | 12 Busy to SCL | 227.6, 36.6 | 206.0, 36.6 | 21.6 | over |

The pills that sat on a rail on main were mostly in a corner; most moves over 19.2 px are such a pill that had to leave a rail row (the top rails, y 12 to 22, and the bottom rails). The PO's LED sheet (`rail-crossing`) moves pill 6 by 125.4 px (it lay on `bp` at the board's bottom; it now lies on wire 6's run at the top) and pill 7 by 4.8 px.

## The leftover cases

A pill that still lies on a hole of another rail, each `free=False`:

| fixture | routing / move | pill | on rail | why |
| --- | --- | --- | --- | --- |
| button-light-xiao | one-pass | 7 GND to - rail | bp | no free place inside the outline; clamped (P2039 row 10) |
| button-light-xiao-library | one-pass | 7 GND to - rail | bp | the same |
| button-light-xiao | move of pin A to 11b.i, rail-crossing | 8 K to - rail | bp | no place off the + rail; it keeps main's place |
| button-light-xiao | move of pin A to 17t.c, rail-crossing | 6 A to D10 | bp | with the rails hard, pill 9 falls back over wires 7 and 8, so every pill keeps main's place |
| button-light-xiao | move of pin A to 17t.c, rail-crossing | 7 GND to - rail | tp | the same |

The other moves of `TheLabelsStayOffOtherWiresTest` (9b.f, 10b.f, 11b.f, 19t.a) leave no pill on another rail's hole. Row 6 names the card.
