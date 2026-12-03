# P1482: one pin name, the record's, in show-layout and edit-layout: rows

Card: [P1482 #2111](https://github.com/xmejkal/spark/issues/2111). The plan (with its Council section C-1 to C-7) is in the
store's `plans/p1482-one-pin-name.md`. The mutation table is `tests/mutations/p1482-one-pin-name.json` (9 rows).

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `edit-layout --pin K` is kept on button-light (breadboard and perfboard); an older record's `C` and `1.l` still read; `--pin Q` is `pin_unknown` listing `A, K` | plan, tests | acted | `test_layout_footprint.TheNamedFootprintTest`, `test_breadboard_kept_edits`, `test_edit_layout` |
| 2 | one surface pin with several record names keeps its own name when a record names it (a board's `GND` and `GND2`) | C-1 | acted | `footprint.record_names`; `test_a_surface_pin_with_several_record_names_keeps_its_own...` |
| 3 | a part kept from an earlier diagram (`kept_moves`) gets the names too, filled where it is built | C-2 | acted | `kept_moves.py`, a mutation row; the rebuild golden says `A`, `B` |
| 4 | the step lookup of a pin in the scene stays by Wokwi's name: `find_pin_put_in` gives a pin only for a resistor, whose pins are `1`, `2` under both names | C-3 | rejected | the plan's claim and its row 5 and cathode test are dropped, as the council ruled |
| 5 | the vl6180 and l9110s scene pins do not change | C-4 | rejected | wrong in part: a module's holes are keyed by the printed label (`D/C`, `Busy`, `Reset`), and its record names the pins `DC`, `BUSY`, `RESET`, so the e-paper's scene pin and `data-pin` now say the record's. Only `data-pin` moved in the goldens (c6, module); `test_picture_makers` compares the frame's printed labels through `ModuleShapeSource.find_pin_names` |
| 6 | refusals word a pin as the record does: `hole_taken` "holds TactileButton A", `pin_off_group`, `group_shared`, `pin_off_hole` | C-5 | acted | `placement.check_place`, `claim_place`; four assertions of `test_breadboard_kept_edits` and `test_perfboard_kind` changed (in the PR body); the point-pads ledger and kept moves word it too |
| 7 | the scene and the SVG are asserted on `K` directly, not only that two sets agree | C-6 | acted | `test_breadboard_svg` (LED dots `A`, `K`), `test_perfboard_kind`, `test_show_layout` |
| 8 | `docs/guide/words.md` tell row follows; `docs/guide/img/button-light-xiao-breadboard.svg` is a recorded picture and its `data-pin` values are stale (`C`, `1.l`) | C-7 | raised | dropped because the picture is a record of 2026-11, left as it is; it is stale and named here |
| 9 | the note for an older record's `C` ("pin C in the layout record is Wokwi's name for K") is not built | plan step 3 | raised | destination: a card. A note on a kept edit conflicts with `test_perfboard_kind.TheKeptEditsTest.test_an_edit_the_plan_did_not_keep_is_a_note...`, which asserts that a kept edit (its fixture holds `1.l`) leaves no note; the old name reads and is kept, in silence |
| 10 | `tests/data/breadboard/edits/button-light-tactile.json` keeps `"pin": "1.l"`: it is the older-record fixture and still reads | plan step 5 | acted | left as it is on purpose; its golden (`breadboard-ok-firebeetle-edit`) moves in `data-pin` only |
| 11 | the SHA-256 pins of three drawn SVGs (`test_breadboard_svg` twice, `test_breadboard_scene`) moved | plan step 5 | acted | the goldens read with `data-pin` removed equal the old ones (checked on the six goldens and the three scene fixtures: only pin names differ) |
