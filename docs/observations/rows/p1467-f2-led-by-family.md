# P1467 F2: the true-scale 5 mm LED drawn by its family: rows

Card: [P1467 #2093](https://github.com/xmejkal/spark/issues/2093). The plan (Opus) had a council of one lens (Sonnet) and the
refuter (Opus) on 2026-12-02. This file holds the acted, raised and rejected findings of that council and of the build. The
mutation table is `tests/mutations/p1450-p1467.json` (11 new rows, and F1's row "the family maker answers a request that has a
record" and its "candidate drops its pins" row rewritten to the new lines).

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the five open choices (the LED only, the inside and highlight drawn, `lens_color` with only red, the Wokwi pin map read by `drawing.wokwi_of` in the maker, the flat on the cathode's side and unverified) | council (delegated, the PO's to change) | acted | built as recommended; the button stays a pictogram (F3) |
| 2 | (L-1) the decline test is one line, and the rewritten F1 row names its exact text | council | acted | `if not (isinstance(block, dict) and ...)` in `FamilyPictureMaker.make`; the row's find is that line |
| 3 | (R-1) `test_part_families` pinned `sorted(families) == [RESISTOR]` | council | acted | the test loops over every family and lists both ids; the one spec change of an existing assertion in `test_part_families` |
| 4 | (R-2) `make()` never raises: decline unless `id` is a string and `parameters` an object; a `lens_color` that is not a string is refused before the lookup | council | acted | `test_a_broken_family_block_is_declined_and_never_raises`, `test_a_lens_color_that_is_not_a_string_is_declined`, `test_no_lens_color_raises` |
| 5 | (R-3) a test that calls `part_records.validate` with a bad family, so that the `RULES` row is caught | council | acted | `test_parts.TheContractTest.test_a_family_that_is_no_family_is_caught_by_validate`; placed in `test_parts` (where `validate` is tested over a record), not in `test_check_record`, which tests `CheckRecordStore` only |
| 6 | (R-7) breadboard-codes.md's clause "and not from a record" | council | acted | rewritten with the paragraph on a record's `family` |
| 7 | (R-5) `uses()` already names `family`, so it and its test stay; (R-6) the `family` bullet goes in the parts-researcher's field list (beside `own_socket`, before `pin_order`) | council | acted | `uses()` untouched; `agents/parts-researcher.md` |
| 8 | (L-2, L-3) dropped by the refuter's R-5 and R-6 | council | rejected | dropped because R-5 and R-6 override them |
| 9 | (L-8) the canvas gallery's LED | council | raised | owed to the artifact batch after the merge (`Built.dc.html`, the "Part pictures" artboard, the story map chip) |
| 10 | the flat's side on the Kingbright PDF (the refuter's "unchecked") | build | acted | read page 1 at 400 dpi before step 2: the side view labels the upper lead Cathode, and the end view draws the flat at the top, on that lead's axis and side; so the flat is on the cathode (K) side as drawn. The side view does not label the flat in words, so the family fact stays `verified: false` |
| 11 | the passage-index golden `parts-index-passages-ok-dry-run.txt` counted 287 passages and now counts 289 (the record's `//family` and `family` fields) | build | acted | an eighth output file, written with `SPARK_ACCEPT=parts`; the plan named `test_golden_records` as a precaution, and this is what moved |
| 12 | the perfboard fixture's LED passes the 1 mm rule (the plan's unchecked) | build | acted | the scene fixture's svg changed and the 1 mm rule held: the perfboard picture shows the LED drawn by its family (the Chrome look) |
| 13 | the Chrome look: the flange covers part of the next row's hole under R1's end | build | acted | headless Chrome on `breadboard.svg` of button-light-xiao and on the perfboard picture: the gradient lens, the flange and the leads on their holes show, the pin dots are drawn over them, and R1 stays visible; the viewer's dev shell showed step 1 only (headless Chrome cannot click Next), so the viewer's drawing was checked by inlining the fixture's SVG, which is what the viewer draws |
| 14 | the mutation rows were proved with `tools/mutate.py --anchors` (every anchor present, once), and not run | build | raised | the rows run in the sweep; dropped as a PR step because the plan asks for the anchors proof only |
