# P1467 F4: make-picture, one part's picture for the CLI, the chat and the gallery: rows

Card: [P1467 #2093](https://github.com/xmejkal/spark/issues/2093). The plan (Opus) had the architecture lens (Opus), the everyday
lens (Sonnet) and the refuter (Opus) on 2026-12-02. This file holds the acted, raised and rejected findings of that council and
of the build. The mutation table is `tests/mutations/p1450-p1467.json` (19 new rows, 64 to 82; rows 6 and 24 and p1394's row 0
rewritten).

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | (A1, A2, A3) one `request_of`, one record-less branch, the record wins | architecture lens | acted | `picture_makers.request_of`; `FamilyPictureMaker.make` reads a record, else `request.family`; `TheFamilyMakerTest.test_the_record_wins_over_a_family_the_request_names` |
| 2 | (A4) the flag is `--parameter KEY=VALUE`, dest `parameters` | architecture lens | acted | `make_picture.py`; the MCP argument is `parameters`, an array |
| 3 | (A5, E-1, R-2) all five SVG roots on `part_pictures.svg_file`, each with its caller's number writer | architecture lens, everyday lens, refuter | acted | `family_drawings` x3, `features_picture`, `FramePictureMaker`; sha256 of 13 drawings before and after are the same (in the PR body) |
| 4 | (A6, E-3) the svg stays in Claude's text for an Operation no App draws, up to 65,536 bytes; over it null with a decline | architecture lens | acted | `calls._capped`, `policy.SVG_TEXT_MAX_BYTES` |
| 5 | (A7) `families` only with `no_such_family` | architecture lens | acted | `test_an_unknown_family_lists_the_families_with_their_words` and the resistor test (null) |
| 6 | (A8, R-4) one count: the sourcing table's 26 | architecture lens, refuter | acted | `sourcing_operations.py` docstring and `tests/test_architecture.py` |
| 7 | (E-2) the key is `pins_on_holes` | everyday lens | acted | `words.md` row; `json.md`; `never-assume.md` (E-8) |
| 8 | (E-4) rows 6 and 24 and p1394 row 0 rewritten, not re-anchored | everyday lens | acted | each proved red by hand (row 6, 24, p1394:0) |
| 9 | (E-7) step 3 moves no behaviour; `misplaced` public and `place_alone` in step 4 | everyday lens | acted | the build's tests passed unchanged at step 3, but for the request form of R-1's list |
| 10 | (R-1) the record-less tests take the new request form | refuter | acted | the spec changes of step 3 only: `ASKED`, the 332-ohm test, the no-value test, `test_breadboard_svg:1280`, the attrs-reach-the-chain test; every assert keeps its meaning |
| 11 | (R-3) `PictureRequest` defaults `(None, None)`; `FamilyChoice` `assumed` defaults False | refuter | acted | the 3-argument calls of the old tests run unchanged |
| 12 | (R-6) the cap's decline names the Desktop step first | refuter | acted | `test_a_picture_of_more_than_the_cap_...` |
| 13 | `_for_claude(envelope, app_draws=True)`, not the plan's `_for_claude(name, envelope)` | build | acted | the old call `calls._for_claude(structured)` in `test_mcp_server` keeps working and keeps its meaning (an App's picture is dropped by default); `result_of` passes `name in APP_FOR`. No existing test changed for it |
| 14 | row 68 of the plan (`place_alone` with an empty `DrawnPart.pins`) escaped: the placed part holds every pin of its footprint either way | build | acted | the row is now "place_alone lets the planner's refusal through", caught by `PlaceAloneTest.test_a_record_whose_pin_the_geometry_lacks_is_not_placed` |
| 15 | the mutation rows were proved with `tools/mutate.py --anchors` (83 rows in `p1450-p1467.json`, every anchor present, once; 6,062 rows in 504 tables) and each new or rewritten row once by hand against its named tests, restored after each | build | acted | `tools/mutate.py` itself was not run on a table: its run starts with the whole suite, which the rules keep for the hook |
| 16 | `FamilyPictureMaker.make` reached 42 lines (the limit is 40), so the credit moved to `_credit` | build | acted | `test_architecture` R1 |
| 17 | the namespace of each child that `read_picture` writes is taken out of the file `make-picture` gives | build | acted | `test_the_file_holds_the_namespace_once`; the file reads back with `read_picture` |
| 18 | a record whose frame `shape_of` refuses (the XIAO) says the error's own sentence | build | acted | `test_a_board_whose_frame_the_file_does_not_say_...` |
| 19 | `--picture-frame` still says "it lacks None" for an error with no subject (the XIAO) | build | raised | a card line, owed to spark-main: DrawPictureFrame words its problem from `missing.subject`; make-picture uses the error's sentence |
| 20 | the Chrome look at the three family SVGs and one record's SVG | plan, section 9 | raised | not done by the builder (no browser in this run): the three family files and the LED's are in the PR body's commands, and the reviewer or the PO opens them; the canvas gallery step (spark-artifact) opens them again |
| 21 | the canvas's "Part pictures" gallery, `Built.dc.html`, the story map and the epic frame | plan, section 9 | raised | owed to the artifact batch after the merge (P645) |
| 22 | `pins_on_holes` for a board or a module drawn from its record is null (choice 8) | plan | raised | a card line if the PO wants it: it needs the build's read of the whole project (`planned_layout.load_part_inputs`) |
| 23 | the pin check is made at the first fit on an empty breadboard; a part across the channel can sit on holes spaced otherwise | plan, risks | raised | Unchecked, stated in `json.md` and `words.md`: the verdict is the same wherever the holes keep their spacing |
| 24 | the full `tools/mutate.py` run of rows 6, 23 and 24 in a copy | build | rejected | dropped because its first step runs the whole suite (25 minutes and over 1 GB on this Mac); the named tests were run by hand instead |
