# P2056: a pill never lies on a rail hole unless its own wire ends in that rail: rows

Card: [P2056 #2919](https://github.com/xmejkal/spark/issues/2919), raised by P2039's row 9. The plan (after the plan council and the refuter), built on main 3e8d34da3. This file holds the acted, raised and rejected findings only.

## The rule, as built

`BoardMarks.rail_hole_boxes()` gives `(rail, box)` for each rail hole. `PillLayout.place(..., rail_boxes=())` blocks, for each jumper, the boxes of every rail its two holes' groups do not name (`_other_rail_boxes`), hard, as a body. A pill with no place off them is placed again without them, where it lay before, and is not `free` if it lies on one. When a pill so has no place at all where it had one in its old place (the cascade of the moved pills), those pills keep their old places, reserved, and every other pill is placed again off the other rails; only if one still has none does every pill keep its old place, flagged the same way.

The SVG still draws the rail holes as one path of squares (`svg_diagram.py`, stroke-linecap square): taking each square from `rail_hole_boxes()` would draw one element per hole instead of one path and change every golden's bytes for no change in the picture. The boxes and the picture read the same `sizes["rail_hole"]`.

## Rows

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | blocking every rail hole for every pill leaves the LED sheet's pill 7 no free place | plan probe | rejected | the rule is the own-rail rule: `{jumper.one.group, jumper.other.group}` is the pill's own rails |
| 2 | rails as `LightBox` leave pill 7 on `bp` | plan probe | rejected | the boxes are hard; mutation row 3 plants the light box and `test_no_pill_of_the_led_sheet_lies_on_another_rail_but_one_pass_pill_7` kills it |
| 3 | two moves of pin A (11b.i pill 8, 17t.c pill 9) get a `free=False` pill with the rails hard, worse than main | plan refuter | acted | re-placed without the rails; the 17t.c cascade (pill 6 moves onto pill 9's old place, so pill 9 falls back and covers wires 7 and 8, which `TheLabelsStayOffOtherWiresTest` caught) is met per pill: the stuck pill keeps its old place, reserved, and the others are placed again off the other rails (the build's first whole-layout return was replaced after the PR refuter). At 17t.c no pill is stuck or on another rail in any routing |
| 4 | on the moves the re-placed pill is free | plan refuter | rejected | the plan lens's rule wins: a pill that lies on another rail's hole is not `free`; at 11b.i it is pill 8 (rail-crossing, bus-together) and pills 7 and 8 (one-pass), see the leftover cases below |
| 5 | one-pass pill 7 of the two xiao fixtures still lies on `bp` | plan probe | rejected (superseded: P2124 #3006 fixed it) | the existing P2039 row 10: no free place inside the outline on one-pass, clamped, not free; named and asserted in the done test |
| 6 | the leftover cases below (a pill that still lies on another rail's hole) | the build | raised | [P2124 #3006](https://github.com/xmejkal/spark/issues/3006) on v0.12.0 |
| 7 | three sha256 pins (one recorded again after P2111's walk), six goldens, two scene fixtures, the move-led-a answer and the doc picture change | the build | acted | only pills move (the word diff of each golden); named in the PR |
| 8 | walk-c6-routes (the old walk, which P2111 kept as a fixture), rail-crossing, pill 12 moves 116.9 px, and on `bus-together` pill 11 lies at x -17.2, left of the board | the build | raised | the walk's fixtures have no record, so no outline bounds; the scene's extent grows. [P2124 #3006](https://github.com/xmejkal/spark/issues/3006) |
| 9 | the whole-layout return to the old places leaves 17t.c's pills 6 and 7 on bp and tp | PR refuter | acted | a per-pill rule: only the stuck pill keeps its old place; `test_after_a_move_of_pin_a_a_pill_on_another_rail_is_not_free` expects no pill on another rail at 17t.c; mutation rows 5 and 8 |
| 10 | one-pass at 11b.i leaves pill 7 on bp, and at 17t.b pill 9 on tp | PR refuter | raised | the leftover cases below; [P2124 #3006](https://github.com/xmejkal/spark/issues/3006) (fixed there: the wider pass leaves no pill on another rail) |
| 11 | `WirePill.free` is also False for a pill on another rail's hole | PR refuter | acted | the `WirePill` docstring says so; the docs have one sentence with the exception |
| 12 | `_pass` rebound `rails` and mixed a pair with a list | PR lens | acted | a `RailRule(boxes, hard, kept)` value in, `other_rails` for the list; five parameters |
| 13 | the class docstring mixes "own rail", "another net" and "the other rails" | PR lens | acted | split in two paragraphs: "its wire's rails" and "the other rails" throughout |
| 14 | a board_marks.py docstring line over 120 characters; "before P2056" in comments | PR lens | acted | rewrapped; the comments say "the old place" |
| 15 | captions can lie over rail holes | PR lens | raised | [P2125 #3007](https://github.com/xmejkal/spark/issues/3007) |
| 16 | on the LED sheet pill 9 lies 140 px from its wire's top run | PR lens | rejected | the same place as on main; not this card |

## The distance table

Each pill that moved, from main's place to its new place (centre, px), over all 189 pills (the fixtures that plan, three routings each), on main after P2111 #2981 rebuilt the walk and the library project. Flagged: over 19.2 px (2 pitches). `rail-crossing` is the LED sheet's routing.

```
fixture | routing | pill | main (x, y) | now (x, y) | distance | flag
button-light | one-pass | 5 R1 end 1 to A5 | 282.8, 27.0 | 414.8, 70.2 (turned) | 138.9 | over
button-light | one-pass | 7 GND to - rail | 64.2, 180.6 | 64.2, 178.2 | 2.4 | 
button-light | rail-crossing | 5 R1 end 1 to A5 | 282.8, 27.0 | 414.8, 70.2 (turned) | 138.9 | over
button-light | bus-together | 5 R1 end 1 to A5 | 282.8, 27.0 | 414.8, 70.2 (turned) | 138.9 | over
button-light-xiao | one-pass | 6 A to D10 | 198.8, 180.6 | 206.0, 55.8 | 125.0 | over
button-light-xiao | rail-crossing | 6 A to D10 | 198.8, 180.6 | 210.8, 55.8 | 125.4 | over
button-light-xiao | rail-crossing | 7 GND to - rail | 57.0, 190.2 | 57.0, 195.0 | 4.8 | 
button-light-xiao | bus-together | 6 A to D10 | 198.8, 180.6 | 210.8, 55.8 | 125.4 | over
button-light-xiao | bus-together | 7 GND to - rail | 57.0, 190.2 | 57.0, 195.0 | 4.8 | 
button-light-xiao-library | one-pass | 4 A to D7 | 197.6, 180.6 | 206.0, 55.8 | 125.1 | over
button-light-xiao-library | one-pass | 7 GND to - rail | 44.2, 190.2 | 44.2, 195.0 | 4.8 | 
button-light-xiao-library | rail-crossing | 4 A to D7 | 197.6, 180.6 | 210.8, 55.8 | 125.5 | over
button-light-xiao-library | rail-crossing | 7 GND to - rail | 57.0, 190.2 | 57.0, 195.0 | 4.8 | 
button-light-xiao-library | bus-together | 4 A to D7 | 197.6, 180.6 | 210.8, 55.8 | 125.5 | over
button-light-xiao-library | bus-together | 7 GND to - rail | 57.0, 190.2 | 57.0, 195.0 | 4.8 | 
epaper | one-pass | 11 SDI to MO | 232.4, 17.4 | 64.4, 219.0 | 262.4 | over
epaper | rail-crossing | 11 SDI to MO | 232.4, 17.4 | 64.4, 219.0 | 262.4 | over
epaper | bus-together | 5 D/C to A5 | 297.2, 27.0 | 191.6, 35.8 | 106.0 | over
epaper-c6-built | one-pass | 6 CS to D3 | 222.8, 17.4 | 93.2, 219.0 | 239.7 | over
epaper-c6-built | rail-crossing | 6 CS to D3 | 222.8, 17.4 | 93.2, 219.0 | 239.7 | over
epaper-c6-built | bus-together | 3 3V3 to + rail | 74.0, 220.6 (turned) | 49.0, 161.4 | 64.3 | over
epaper-c6-built | bus-together | 9 GND to - rail | 102.8, 230.2 (turned) | 67.6, 195.0 | 49.8 | over
wake-button | one-pass | 7 GND to - rail | 131.8, 180.6 | 131.8, 178.2 | 2.4 | 
walk-c6 | one-pass | 6 CS to D3 | 222.8, 17.4 | 93.2, 219.0 | 239.7 | over
walk-c6 | rail-crossing | 6 CS to D3 | 222.8, 17.4 | 93.2, 219.0 | 239.7 | over
walk-c6 | bus-together | 3 3V3 to + rail | 74.0, 220.6 (turned) | 49.0, 161.4 | 64.3 | over
walk-c6 | bus-together | 9 GND to - rail | 102.8, 230.2 (turned) | 67.6, 195.0 | 49.8 | over
walk-c6-routes | one-pass | 12 Busy to SCL | 278.0, 17.4 | 384.6, 65.4 | 116.9 | over
walk-c6-routes | rail-crossing | 12 Busy to SCL | 278.0, 17.4 | 384.6, 65.4 | 116.9 | over
walk-c6-routes | bus-together | 10 SDI to MOSI | 227.6, 17.4 | 64.4, 219.0 | 259.4 | over
walk-c6-routes | bus-together | 11 SCLK to SCK | 173.6, 27.0 | -17.2, 127.8 (turned) | 215.8 | over
walk-c6-routes | bus-together | 12 Busy to SCL | 227.6, 36.6 | 206.0, 36.6 | 21.6 | over
```

The pills that sat on a rail on main were mostly in a corner; most moves over 19.2 px are such a pill that had to leave a rail row (the top rails, y 12 to 22, and the bottom rails). The PO's LED sheet (`rail-crossing`) moves pill 6 by 125.4 px (it lay on `bp` at the board's bottom; it now lies on wire 6's run at the top) and pill 7 by 4.8 px.

## The leftover cases
After the merge of main (P2111), the library project's pill 7 finds a free place on one-pass, so its leftover case is gone. A pill that still lies on a hole of another rail, each `free=False`, from the probe of the baseline and of ten moves of pin A (9b.f, 10b.f, 11b.f, 11b.i, 17t.c, 19t.a, 11t.a, 17t.b, 19t.b, 17t.a) in every routing:
```
button-light-xiao          one-pass                     pill 7 GND to - rail   on bp   no free place inside the outline; clamped (P2039 row 10)
button-light-xiao          move 11b.i, rail-crossing    pill 8 K to - rail     on bp   no place off the + rail; it keeps its old place
button-light-xiao          move 11b.i, bus-together     pill 8 K to - rail     on bp   the same
button-light-xiao          move 11b.i, one-pass         pill 7 GND to - rail   on bp   the same
button-light-xiao          move 11b.i, one-pass         pill 8 K to - rail     on bp   the same
button-light-xiao          move 17t.b, one-pass         pill 9 B to - rail     on tp   the same
```
At 17t.c, 9b.f, 10b.f, 11b.f, 19t.a, 11t.a, 19t.b and 17t.a no pill lies on another rail's hole in any routing. Row 6 names the card.
