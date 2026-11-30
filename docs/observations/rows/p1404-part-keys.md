# P1404: a part's caption, pad labels and pin dots carry its key, step A2: rows

Card: [P1404 #2016](https://github.com/xmejkal/spark/issues/2016), slice A2 of the viewers release
[P1438 #2060](https://github.com/xmejkal/spark/issues/2060). The plan had a plan check: one lens on Sonnet and the
refuter on Opus, last. This file holds the acted, raised and rejected findings of that check and of the build.
2026-11-30.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the pad-labels element is a `<g>`, so `g[@data-part]` matches it as well as the body | refuter | acted | the body group gets `class="part"`; tests and the bun test select `g.part[data-part]`; the viewer needs no change |
| 2 | `test_breadboard_svg.py:1092` counts the board's `[@data-part]` too | lens | acted | :443, :1088, :1092 and `test_flow_page.py:1005` use the body selector |
| 3 | `_words` loops over captions, so the part id is not in scope | both | acted | it loops over `scene.parts` and reads `part.caption` and `part.part.id` |
| 4 | the mutation rows fail as written: `--retarget` changes only `file`, a find occurs once, `DATA_PART: part.part.id` occurs three times | refuter | acted | rows 8-9 of `p949-page-look.json` and the row of `p1395-viewer-package.json` edited by hand; each new row's find is unique to its function; `--anchors`: 26 mutations, every anchor present once |
| 5 | a one-line golden hides the change in a line diff | lens | acted | each new golden with the keys removed equals the old one with the keys removed (six results in the PR) |
| 6 | the reason for keyed elements over one outer group per part is the draw order | refuter | acted | written in `SvgBreadboardDiagram`'s docstring and the PR: the dots are drawn after the wires, so a group per part would reorder every golden |
| 7 | one commit for the constants and the keys | lens | acted | one commit |
| 8 | the plan's golden check (remove the keys from the new file, `cmp` with the old) cannot pass: the old body group already held `data-part` | build | acted | the keys are removed from both files before the `cmp`; the not-drawn golden is unchanged |
| 9 | three tests pin the whole picture's sha256 (`test_breadboard_svg` two, `test_breadboard_scene` one), and the plan did not name them | build | acted | the pins take the new hashes; the scene pin hashes the same SVG, and the refuter showed it byte-equal to main's after removing the added attributes (finding 8) |
| 10 | `screens/tests/scene.test.ts:49` matched every `<g data-part>`, so the pad-labels groups joined the list | build | acted | it matches `class="part"` first, as finding 1 orders |
| 11 | a part's human name ("Red LED") in the scene | plan | raised | dropped because the PO said "not necessarily" on 2026-11-30 (#2016 comment): the caption in the picture holds it; a key added later keeps schema 1 |
| 12 | a docstring line of 287 characters and one of 146 in `svg_diagram.py` | lens (review) | acted | fixed: wrapped to 120 |
| 13 | the board lookup in `test_breadboard_svg.py` also matches the pad-labels group | lens (review) | acted | fixed: it selects `class="part"`, so it does not depend on draw order |
| 14 | the three new sha256 pins carry no card in their comments | lens (review) | acted | fixed: each comment starts with "P1404: the keys on caption, labels and dots" |
| 15 | the pad-labels check `in ids` is weak | lens (review) | acted | fixed: the sorted pad-labels keys equal the sorted ids of the parts that have labels |
| 16 | mutation rows not run | lens (review) | acted | fixed: the refuter planted rows 1 and 5 and TheKeysTest went red |
| 17 | `viewer.ts` says the words for a part wait for A2 (P1404) | refuter (review) | acted | fixed: it cites the PO's decision of 2026-11-30, a part's name is its id and its caption shows the human name |
| 18 | a docstring and a test line too long | refuter (review) | acted | fixed: see the lens's first row |
| 19 | a pin's comment names no card | refuter (review) | acted | fixed: see the lens's third row |
| 20 | no DOM test for mount/show hiding a part's caption, dots and labels | refuter (review) | raised | dropped because A3 (P1302 #1872) checks it in the PO's look in Claude Desktop |
