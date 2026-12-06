# P1673: every value of a Finding sentence on one line: rows

Card: [P1673 #2386](https://github.com/xmejkal/spark/issues/2386), from the inventory of [P1293](p1293-line-alone.md). This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `image_builder.make_image`'s Refusal sentences may carry a raw value | P1293 inventory | rejected | already flat since P1320: `flat_line` for the interpreter path and the folder, `ValueMessageError` for the rest; pinned by `test_flash_image` (a folder and an image name with a line break) |
| 2 | `import_probe.py`'s sentences may carry a raw value | P1293 inventory | rejected | the last stderr line is cut by `splitlines`, which splits at every break, so it holds none; the other sentences are `flat_line` or constants; pinned by `test_values_one_line.TheSentencesTest` |
| 3 | `move_hold.py`'s refusal sentences take a folder name and a pick id raw | P1293 inventory | acted | `flat_line` for each of the five; `test_needs.TheMoveHoldTest` |
| 4 | the layout area: `layout_edits.refused_findings` puts a fix with the record's hole into a sentence raw | P1293 inventory | acted | `flat_line`; `test_layout_edits` |
| 5 | `GateClosedError` is no `ValueMessageError` | P1293 inventory | rejected | it is one since P1320; `test_values_one_line.TheSentencesTest` pins it |
| 6 | the catalogue holds sentences that the inventory did not name: the tally's not-listed sentence, the kept finder's nothing-matches sentence, the datasheet reader's not-found line and its problem subject | the catalogue-wide test, red before the fix | acted | `flat_line`; `TheCatalogueTest` |
| 7 | the plain-string `Refusal`s and `Finding`s of `project_setup`, `build_check`, `check`, `vendor_pins_check`, `physics_check`, `order_check`, the footprint and board emitters, `known_board`, `look_at_board`, `show_bench`, `replies` and `catalogue_runner` build a sentence with `%` | an AST scan of `scripts/spark` for `Refusal(` and `Finding.of(` whose sentence is a `%` | raised | card P1681: "the plain-string sentences of the other areas hold their values on one line"; the catalogue-wide test reaches only the Operations that read, with the values that no check refuses first |
| 8 | the mapping templates of `breadboard_codes.join_no_way_words` (`%(ends)s`) cannot go through `flat_line` | the plan | raised | card P1681 too; the ends and parts are ids of the plan, not a person's free text |
| 9 | a fix may hold a raw value with a line break in `--json` (`HOLE_UNKNOWN.fix % {"hole": ...}`) | `try` run of edit-layout | rejected | dropped because the text report puts a fix through `printable`, so it shows as `?`, and a fix is no sentence |
| 10 | the first catalogue test planted a break in every value at once, so a first refusal hid the leaks: `--match`, `--need` and `--make-picture --family` leaked | the refuter | acted | the test plants one argument at a time; `flat_line` in `match_needs`, `find_offers` and `make_picture`; a quote with a no-break space reads back unchanged (`test_parts`) |
