# P1467 F3: the true-scale tactile button drawn by its family: rows

Card: [P1467 #2093](https://github.com/xmejkal/spark/issues/2093). The plan (Opus) had a council of one lens (Sonnet) and the
refuter (Opus) on 2026-12-02. This file holds the acted, raised and rejected findings of that council and of the build. The
mutation table is `tests/mutations/p1450-p1467.json` (9 new rows, and F2's row "a pin's Wokwi name that is not a string is kept"
rewritten to the new filter line).

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | open choice 1 (the PO's): the record stays generic, drawn as the Omron B3F-1000; the rest as recommended (the wokwi block holds the picture's pin map, no `validate` rule, no plunger parameter, `joined_pins` kept) | council (the PO, 2026-12-02; the rest delegated) | acted | built as chosen; the `"//family"` line says the record names no maker, and `agents/parts-researcher.md` holds the clause |
| 2 | (L-1, R-8) one comprehension reads `pins` and `picture_pin_names`, so F2's row keeps its one anchor | council | acted | `FamilyPictureMaker.make`; F2's row now finds `for pin, name in block.items() if isinstance(name, str)}`. Row 6 drops the `picture_pin_names` read (R-8). Row 7 drops the shared `if isinstance(block, dict)` guard (L-1's guard, as the one comprehension has it) |
| 3 | (L-2, L-3, R-6) rows 2 and 8 name their catchers | council | acted | row 2 is caught by the 6.5 test and by the card's 0.5 mm lower bound; row 8 by the card's 1 mm test alone (swapping 4 and 3 keeps the joined pairs, so the joined-pairs test does not see it); `"4": "1.l", "3": "1.r"` is on one line |
| 4 | (L-4) F1's true-scale test excludes the button by name and counts what is left | council | acted | `test_r1_is_placed_by_its_pins_at_3_78_px_per_mm_and_the_board_is_not` asserts the remaining parts are `["board"]`; the one spec change of an existing assertion in `test_breadboard_svg` |
| 5 | (L-5) `joined_pins` stays, because a test cross-checks it with `data/wokwi-geometry.json` | council | acted | `TheButtonRecordsPicturePinsTest` |
| 6 | (L-6, R-2) the record's key is `picture_pin_names` and its `//` line says these are the picture's pins, not pads | council | acted | `parts/tactile-button.json`; `Picture.pins` keeps its meaning (`words.md`) |
| 7 | (L-7) docs also in `breadboard-codes.md` and the `//family` convention in `parts-researcher.md` | council | acted | both written; `words.md`, `--help` and `scripts.md` too |
| 8 | (L-8) the perfboard's back face draws joints only | council | acted | settled by the refuter (`svg_perfboard.py:97-98`); the look shows the front's button with its pin dots |
| 9 | (R-1) a ninth output moves: `parts-index-passages-ok-dry-run.txt` counted 289 passages and counts 291 | council | acted | written with `SPARK_ACCEPT=parts`; the other eight are four breadboard goldens, three screen fixtures and `docs/guide/img/button-light-xiao-breadboard.svg`; the diff of each holds only the button's group |
| 10 | (R-7) `test_part_rules` is no module | council | acted | not used; the touched modules' run listed `test_check_record`, `test_golden_records` and the others that exist |
| 11 | the story run by hand: the touched modules (574 tests) and `test_architecture`, `test_self_confirmation` | build | acted | all green before the push |
| 12 | the mutation rows were proved with `tools/mutate.py --anchors` (every anchor present, once) and each new row once by hand: the named tests went red on every row, and the files were restored | build | acted | 9 rows (8 new, F2's rewritten) |
| 13 | the Chrome look: the plunger is ivory, the pin dots sit on the corner tabs and cover most of each tab, the caption and the wires stay clear | build | acted | PNGs kept outside the repository by the builder (not committed): the sheet, a crop of the button, the perfboard front |
| 14 | the canvas's "Part pictures" gallery, `Built.dc.html` and the story map chip "P1467 F3: the button by family" | council | raised | owed to the artifact batch after the merge |
| 15 | the store's `tactile-button-top.svg` title says "along the 4.5 mm side" where the datasheet's pairs span 6.5 mm | council | raised | a store file, the PO's to change; recorded in the plan's later list |
| 16 | the viewer and the page were not opened apart from the SVGs | build | rejected | dropped because the sheet, the perfboard and the viewer read the same SVG that the scene fixtures hold and the contract test pins; the look checked that SVG in Chrome |
| 17 | (review, should) the `words.md` family picture cell lost "the bands by `ResistorColorCode`" and "Strategy" | review | acted | put back, with the cell at 292 characters (limit 300) |
| 18 | (review, should, reproduced by the refuter, older than F3) `make()` raised KeyError or TypeError when a family's conventions or facts were broken, because `family_problems` returns [] for them | review | acted | `FamilyPictureMaker.make` declines on KeyError and TypeError from the drawing, with the family named; one test per broken shape for the button and for the LED; one new mutation row on the guard (9 new rows in all), proved with `--anchors` and red by hand |
| 19 | (review, nit) nothing asserted the terminals' outer edges at the centre plus or minus 3.85 mm (the refuter's mutation stayed green) | review | acted | `test_the_outer_terminal_edges_are_the_7_7_mm_span_about_the_centre`; the mutation now goes red |
| 20 | (review, nit) the highlight's `r="0.45"` was a literal, and `face_inset_mm` was also the plunger ring's width without saying so | review | acted | `highlight_radius_mm` is a convention of the family, and its `why` names the ring; no output byte moved |
| 21 | (review, nit) the lens's literal stroke widths | review | rejected | dropped because F2's LED writes them the same way |
| 22 | (review, nit) F1's test exclusion list and the computed sorted list in `test_part_families` | review | rejected | dropped because the refuter judged them right and harmless |
| 23 | (review, nit) the rows file's citations and the "F2's rewritten" wording | review | rejected | dropped because the refuter checked the anchors and row 2 |
