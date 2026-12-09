# P1512: a label never covers another wire: rows

Card: [P1512 #2151](https://github.com/xmejkal/spark/issues/2151). The plan writer (Opus) wrote the plan and the refuter
(Opus) checked it; rows 1 to 6 are the refuter's council changes, which the lane took. Rows 7 and 8 come from the build.
This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | captions are labels too: one fix for pills and captions | plan refuter | acted | `PartCaption.place` goes through the same `place_near` as `PillLayout`; the red test has the caption holes 11t.a, 17t.b and 19t.b |
| 2 | the near tries belong in `LabelPlacer`, with marks as `LightBox`; `PillLayout._clear` must not grow a second placer | plan refuter | acted | `Box.gap`, `LabelPlacer.near`, `place_near` and `clear_of(light=)`; `PillLayout._clear` is deleted and the pill's tries go through a `LabelPlacer` per jumper; the scene maker wraps the marks it hands to the captions in `LightBox` |
| 3 | the red test must assert each move exits 0, so a refused move cannot turn it green | plan refuter | acted | `TheLabelsStayOffOtherWiresTest.covers` asserts `edit_pin_a` is 0; it was red on origin/main 6e30bd7d (10 failing subtests, 9 pill covers and 3 layouts with a caption cover) |
| 4 | the golden guard is a guard only, not the red proof | plan refuter | acted | `test_no_pill_meets_another_wire_on_any_golden_sheet`, green on main and after |
| 5 | `breadboard-codes.md` states what the near try allows, not a sentence after it | plan refuter | acted | the pills paragraph is reworded; `words.md` follows |
| 6 | the `others` mutation row needs a case where the nearest near try lies over the other wire | plan refuter | acted | `TheNearPillTest.test_it_lies_over_a_mark_when_no_place_is_clear_but_never_over_a_wire`; the row is "the near pass over the light boxes can cover any box" |
| 7 | the plan says `scripts/spark/breadboard/label_placer.py`; the file is `scripts/spark/layout/label_placer.py` | build | acted | the code goes in the layout area's one `LabelPlacer` |
| 8 | hand-captured answers (`edit-layout-*preview.answer.json`, `p1689` to `p1692`) are not regenerated | plan refuter | acted | no golden, fixture or answer changed bytes; `test_golden_breadboard` and `test_screens_contract` pass untouched |
| 9 | `TheNearTest` sits after the `__main__` block, so running the file as a script skips it | PR lens, PR refuter | acted | the `__main__` block is last; the file run as a script runs 13 tests |
| 10 | the test's 30.8 px is not explained | PR lens | acted | a comment says three pitches (28.8 px) and 2 px for the wire's half stroke and the pill's clearance |
| 11 | the fallback pill is built for every pill, not only when nothing fits | PR lens | rejected | dropped because `_fallback` is pure and cheap and the result is the same; a lazy form would change `place_near` for captions too |
| 12 | a near pill is not kept off its own wire's bend | PR refuter | rejected | dropped because no case was seen in 156 swept layouts, and a pill over its own wire hides no other wire |
| 13 | the hook refused three older mutation rows whose anchors the change moved (batch3c-labels[0], p953-labels[4], p953-pills[3]) | hook | acted | each is re-anchored on the new code; `mutate.py --anchors` passes, and each mutant applied fails its tests (13, 14 and 21 failures) |
