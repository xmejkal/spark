# P1893: true part shapes in the 3D view, from cited sizes: rows

Card: [P1893 #2710](https://github.com/xmejkal/spark/issues/2710), item 5 of the 3D-1 list "The board turns". The plan
council (the everyday lens L1 to L8, the architecture lens A1 to A8 on Opus and the refuter on Opus, with its round 2
M1 to M3), then the build. This file holds the acted, raised and rejected findings only. 2026-12-12.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | this PR meets three of the five parts: the headers and a capacitor have no kept source here | plan lens L1 | acted | the headers are [P2032 #2885](https://github.com/xmejkal/spark/issues/2885); the PO's project has no capacitor; the PO took the new done words on #2710; the PR says "Refs #2710" |
| 2 | the new facts need their tolerances | plan lens L2 | acted | each source in `data/part-families.json` names it: the LED's +/- 0.25 (note 2), the button's 4.3 +-0.2 and 3.4 +-0.4 (page 4's note) |
| 3 | delete `span()`, the button's turn rule and its leg places | plan lens L3 | acted in part | `span()`, `px, pz` and the `x > z` rule are gone; the button keeps `turn = 0` (its first pin to its last is a diagonal of about 56 degrees, round 2); `viewer_3d.test.ts` pins `rotation.y` 0 |
| 4 | an `unsized` caption cannot be reached with real data | plan lens L4, refuter R2 | acted | one sentence for both: "Flat, as its shape or size is not known: {parts}." in both shells; the `NEEDS` gate stays (row 8) |
| 5 | the switch test's name is the fixture's caption, and the test has its own words | plan lens L5 | acted | `switch_3d.test.ts`: "Flat: Kingbright L-7113ID 5 mm red LED." with the test's own dataset |
| 6 | rows 1 and 2 named the wrong killers; the dome, the flange and the bands had no row | plan lens L6 | acted | rows 1 and 2 name `test_part_families`; rows 10, 11 and 12 |
| 7 | a scan for literals in the shapes | plan lens L7, refuter R8 | acted | the doubled test in `viewer_3d.test.ts`: each shape built twice, every size and the resistor's span doubled, each box doubles |
| 8 | one key `sizes` for facts and conventions | plan lens L8, architecture A1 | rejected | refuter R1: an agent would read spark's choice as a datasheet fact; the scene keeps `sizes` and `conventions`, the look merges them |
| 9 | a null fact travels as null | architecture A2 | acted | `PartFamily.sizes`; row 3 |
| 10 | one injected rule, no `sizes=` argument | architecture A3 | acted | `FamilyChoice` gains `sizes` and `conventions`, filled by `family_of`; both kinds keep their one `family` argument |
| 11 | the fingerprint does not hash the data files the scene reads | architecture A4, refuter R6 | acted | `PLAN_INPUTS` gains `spark:data/part-families.json`, `breadboards.json` and `wokwi-geometry.json`; the gap dates from P1889 and P1892; all ten fixtures' fingerprints moved; row 14 |
| 12 | the headers' sizes have no key here | architecture A5 | acted | P2032 #2885 designs its own key |
| 13 | two methods and one cached read | architecture A6, round 2 M3 | acted in part | `sizes()` and `conventions_mm()`; no cache, as P1892 dropped its own: the MCP server and `--web` run Operations in one long process, so a cache would give a new fingerprint with old sizes |
| 14 | the flat's side comes from the pin order | architecture A7 | acted | `board_3d.test.ts` pins the LED's pins `A` then `K`; the comment in `part_shapes_3d.ts` cites `flat_side` and `pin_order` |
| 15 | which test catches a renamed fact | architecture A8 | acted | `viewer_3d.test.ts` (the fixture's three shapes) and the literals in `board_3d.test.ts` |
| 16 | an unverified value passes as a size | refuter R4 | acted | `sizes()` gives `None`; row 13 |
| 17 | `layout.md` must say that a convention is spark's choice | refuter R10 | acted | `docs/guide/agents/layout.md`, the `family` paragraph |
| 18 | `test_show_layout`'s `NAMED` pins `PLAN_INPUTS` | round 2 M1 | acted | `NAMED` gains the three names, said in the step 3 commit |
| 19 | `shell.test.ts` pins the whole `caption3d` line | round 2 M2 | acted | the literal changes on purpose, said in the step 4 commit; `switch_3d.ts`'s comment changes with the words |
| 20 | the old flange's extrude bevel made it 1.2 high | round 2 | acted | the flange has no bevel; the box's rounding is the named look constant `CORNER`, beside `BAND_PROUD` |
| 21 | `sizes()` passes a verified `_mm` fact in words | round 2 nit | acted | `sizes()` and `conventions_mm()` both keep only a number or a list of numbers (`is_length`); `test_a_verified_mm_fact_in_words_is_no_size` |
| 22 | the plan's "the resistor's lowest point is 0" does not hold with `BAND_PROUD`: the bands dip 0.012 mm under the face | the build | acted | the test pins the body and both leads at 0, and says why the bands dip |
| 23 | the rows of `p1450-p1467.json:51` and `p1889-scene-family.json:23` anchor on `family_of`'s two returns | the build | acted | the returns moved unchanged into `_named_family`, so no row needed a new anchor; `--anchors` holds on every table |
