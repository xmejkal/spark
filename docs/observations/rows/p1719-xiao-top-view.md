# P1719: the XIAO's top view and the record order that hid it: rows

Card: [P1719 #2451](https://github.com/xmejkal/spark/issues/2451). The plan was written by the plan writer (Opus) and
reviewed by the plan council round 1 (the refuter, Opus); the rows are the council's R1 to R8 and the build's. This file
holds the acted, raised and rejected findings only. 2026-12-07.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the XIAO's `header_order` rows are swapped: the record frame is Wokwi's drawing flipped, the swapped rows are Wokwi turned 180 degrees (0.08 mm off), so the footprint is mirrored | refuter R1 | acted | `boards/xiao-esp32-c6.json` row_left is D7..5V; `tests/test_part_shape.py` TheXiaoIsDrawnAsTheRealBoardTest, `tests/test_emit_footprint.py` TheXiaoPadsAreTheRealBoardsTest |
| 2 | the old plan text said pcbY might point down | refuter R2 | acted | it points up: circuit-to-svg's PCB transform is scale(scaleFactor, -scaleFactor), "Flip in y-direction" (toolchain node_modules/circuit-to-svg/dist/index.js line 9358); so the old footprint was a mirror, and the fix corrects it |
| 3 | both breadboard goldens build on the fresh copy, so they do not change | refuter R3 | acted | a fixture `button-light-xiao-library` builds on the library XIAO, pinned by `tests/test_picture_makers.py`; it is no golden case (see row 8) |
| 4 | the no-top-view line printed a command that refuses for lack of `--made-by`, `--likeness`, `--credit` | refuter R4 | acted | the line names them; `--keep-picture` finds a board's record; spark's library board is `library_record` |
| 5 | step 5 (`library_twin`, a note on a project's copy of a library board) | refuter R5 | raised | card P1737 [#2471](https://github.com/xmejkal/spark/issues/2471) |
| 6 | four tests fail on purpose with the record's change | refuter R6 | acted | `test_xiao_record` (documents, physical: each difference named), `test_make_picture` and `test_keep_picture` (the board lacking a frame is the project's copy), `test_golden_records` (314 to 317 passages) |
| 7 | `PictureCheck` allows `transform` on a `g` | refuter R7 | acted | the drawing is turned inside a group, no coordinate rewritten |
| 8 | a golden sheet whose board has a picture and sits USB-right fails "every turned text reads bottom to top" (`tests/test_breadboard_svg.py`): the real silkscreen reads top to bottom there | build | raised | dropped as a golden case, pinned by a test; the reading rule and a picture of a real board may conflict: a card if the PO wants silkscreen turned |
| 9 | the two tests and three goldens that print the keep-picture command or its help carry the new text | build | acted | `test_picture_makers`, `test_breadboard_svg`, goldens breadboard-ok-c6, breadboard-ok-module, parts-describe-ok |
