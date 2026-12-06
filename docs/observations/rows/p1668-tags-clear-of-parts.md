# P1668: the move preview's tags clear of the parts' pictures and the board's numbers

Card: [P1668 #2378](https://github.com/xmejkal/spark/issues/2378). 2026-12-06.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a tag covers a board's column number (the look: the bottom "moved" over rail number 20) | the look of #2372 | acted | `BreadboardSurfaceKind.obstacles` and `PerfboardSurfaceKind.obstacles` add the board's letters, numbers and signs (`BoardMarks.obstacles` and `sign_boxes`; `SvgPerfboardDiagram.mark_boxes`, which shares `mark_texts` with the drawing, both faces); the one placer (`LabelPlacer`) is untouched. Red first: `TheTagTest` on the LED to 20b.f, and `tags_clear_of_parts.test.ts` on the new fixture `button-light.move-led-a-20b.answer.json` |
| 2 | a tag covers the LED's lens and R1's body | the look of #2372 | rejected, dropped because not reproduced | the parts' true bodies were already obstacles, and no tag of the golden project's run meets a part's picture box (the test checks the picture boxes from the svg's own groups). The look may have come from an older server process; no code changed for it |
| 3 | the perfboard's tags covered a number | card | rejected, dropped because none does today | no hole tried (h20, z20, h30, j34, h36, h5) put a tag over a mark; the marks are obstacles all the same, and the kind's obstacle count test pins them |
| 4 | a tag covers a part's pad label (the XIAO board's "MO" at 86, 123 in the 20b.f run) | the new bun test | raised, a card | pad labels are part of the picture but are in no obstacle list; the bun test skips texts with a transform. One line for a card: put the pad labels' boxes (`ScenePart.labels`) in the breadboard's obstacles |
| 5 | the golden test counted 2 per part and 1 per jumper | the change | acted | the count now adds the board's 36 letters and numbers and 4 rail signs |
| 6 | the third mutation row (the perfboard's back face left out) | the build | rejected, dropped because no test kills it | no test puts a tag on the back face's numbers; a row that survives is not written |
