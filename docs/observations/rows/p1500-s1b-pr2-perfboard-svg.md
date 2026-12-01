# P1500 S1b PR 2: the picture of the bare perfboard: rows

Card: [P1500 #2134](https://github.com/xmejkal/spark/issues/2134). PR 2 of S1b: `SvgPerfboardDiagram`, `show-layout --svg` on a perfboard, the third viewer fixture, the App's words and title. The mutation table is `tests/mutations/p1500-perfboard-surface.json` (now 14 rows: rows 13 and 14 are PR 2's).

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `--svg` on a perfboard gives `view_box` and `svg`, no longer `null` (PR 1 row 13) | plan | acted | `perfboard_kind.scene`; `test_perfboard_kind.TheShowTest.test_with_svg_the_picture_is_the_bare_board_and_its_view_box` replaces `..._is_not_there_yet`: the old test held `null` for both keys, the new one holds the view box `[-14, -14, 405.953, 311.465]`, 1004 circles and the schema. The plan names this change |
| 2 | the board's body size comes from the record's `body_mm` (100 by 75 mm), at 9.6 px per 2.54 mm; a record with no `body_mm` gets the holes' extent plus the first hole's margin | plan, build | acted | `PerfboardSurface.body` (a `BodySize`), `PerfboardSurfaceMaker._body`; `PerfboardSurface` takes a `PadGrid` so it keeps five parameters |
| 3 | the SVG is small | plan (risk, unmeasured) | acted | 45,688 characters for the FIT0193 (1004 circles in one `g`, whose fill and stroke are the group's); `show-layout`'s `details` says 46 KB |
| 4 | the board gets no `data-step`, because the viewer takes each `g[data-step]` for a join | plan | acted | `test_svg_perfboard`; mutation row 14 |
| 5 | the third fixture, `button-light.perfboard.scene.json`; the two old fixtures and the schema keep their bytes | plan | acted | `test_screens_contract.fixture_text` copies a golden into a scratch folder, puts the FIT0193 test record in its `parts/`, runs `layout.py add`, then `show --surface perfboard --svg --json`. `git status` shows no change to the two old fixtures or `scene-1.json` |
| 6 | `APP_SAYS`, the App's title ("spark layout"), the `--svg` help; the App is rebuilt with bun 1.4.2 | plan | acted | `calls.py`, `shells/app.html`, `show_layout.py`; `screens/app/viewer.html` and its manifest rebuilt; `test_mcp_server` read the new words and passed unchanged |
| 7 | the viewer opens a bare perfboard at step 1 of 1 with no part, and Next is disabled | plan | acted | `viewer.test.ts` tests `firstStep`, `lastStep`, `partsAt` and `stepFrom` on the fixture (`screen.ts:55` sets `disabled` from `n === last`). The DOM itself is not run by bun |
| 8 | `test_architecture` lists the area's modules: `svg_perfboard` is added | build | acted | `ThePerfboardAreaTest.MODULES`; a longer list, no weaker assertion |
| 9 | the dev page is looked at in Chrome with the perfboard fixture | plan | raised | not done by the builder (no Chrome in this run); the SVG is in the store's `agents/p1500-look/perfboard-front.svg` for spark-main to show the PO |
| 10 | pad and rail circles look the same; the pad kind is unverified | design | raised | dropped because step 1 is the bare face; the look is the PO's to judge on the SVG |
| 11 | review: the App's first line says "Waiting for the sheet." | review | acted | now "Waiting for the layout."; the App is rebuilt |
| 12 | review: the record prints each rail's sign at both ends, and only the left end was drawn | review | acted | `_marks` draws it at both ends; `test_svg_perfboard.test_each_rail_is_signed_at_both_ends_by_its_first_and_last_hole` |
| 13 | review: `_marks` found the rails by the hole names `+1` and `-1` | review | acted | it takes each rail's first and last hole from the hole names; `test_a_rail_with_another_name_is_signed_too` |
| 14 | review: `_body`'s fallback used the left margin for the bottom edge | review | acted | the right edge takes the left margin and the bottom edge the top margin; the no-`body_mm` test now checks both edges (it checked the width only) |
