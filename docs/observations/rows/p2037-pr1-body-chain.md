# P2037 PR 1: the core picks each body: rows

Card: [P2037 #2894](https://github.com/xmejkal/spark/issues/2894). The design's PR 1 rows, the plan council of PR 1 (the
everyday lens L1 to L11, the architecture lens A1 to A9, the refuter last), then the build. This file holds the acted,
raised and rejected findings only. 2026-12-12.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | A1: the core picks the body, with declines | design | acted | `breadboard/part_bodies.py`: `FamilyBodyMaker` behind `PictureMakerChain`, `body_of` writes `{made_by, declines}` |
| 2 | A2: `FAMILY_BODIES`, with the lens colour and ohms rules | design | acted | `FAMILY_BODIES`, `LENS_COLORS`; the ohms rule is `part_families.ohms_of` and `PartFamily.bands` (row 6) |
| 3 | A9, U5, R15: no `FrameBudget` seam; the cap and the drop while turning | design | acted | `viewer_3d.ts` `MAX_PIXEL_RATIO`, `pixelRatioOf`; checked in the built-in browser |
| 4 | U8, A14: the sentence for a part with no body comes from the core | design | acted | `part_bodies.FLAT_WORDS` and `body_notes`; the shells drop `data-unknown` |
| 5 | U9: one line per part in the CLI's text; A12: the names | design | acted | `show_layout.BODY_LINE`; the names of the plan's section 9 |
| 6 | A2 (plan): `holds_ohms` is a third ohms rule | arch lens, refuter | acted | `ohms_of` then `ResistorColorCode.bands`; `family.bands` carries names; `bandsOf`, `CODE`, `GOLD`, `SUFFIX` leave TS |
| 7 | A7: the drop while turning reallocates buffers on each wheel tick and click | arch lens, refuter | acted | the ratio drops on a `change` while a pointer is down; a refit only when the ratio changes |
| 8 | A1 (plan): `familyLook` can still return null | arch lens, refuter | acted | `familyLook` never returns null; `TheBodyRuleIsOnePlaceTest` pins the families, `LENSES`, `BAND_COLOURS` and `BODIES` |
| 9 | A6: drop the `made_by` enum | arch lens | acted | `{"type": ["string", "null"]}`; the contract test pins `BODY_MAKERS` against `BODIES` |
| 10 | A5, L3: write what fills `declines[].missing` and where `made_by` is None | arch lens, everyday lens | acted | the sizes that fail or the one parameter field; `[]` for the pins, no family, an unknown family and a pair |
| 11 | A8, L8: missing rows (a bool, a string, the empty list, an unknown family, the perfboard's null, the reader's refusals) | arch lens, everyday lens | acted | `test_part_bodies`, `test_perfboard_kind`, `scene.test.ts`; mutation rows `p2037-pr1-body-chain.json` |
| 12 | A9 (plan): `{parts}` once in each note's words | arch lens | acted | an assert in `test_part_bodies` and the `body_notes` row of `layout.md` |
| 13 | L1: a sketch of `FamilyBodyMaker.make` | everyday lens | acted | built as sketched |
| 14 | L4: the ohms rule in its own commit | everyday lens | acted | step 1 |
| 15 | L5: the wheel zoom also drops the ratio | everyday lens | acted | through A7: a wheel tick and a click keep the ratio (checked in the browser) |
| 16 | L6: no test pins the flat words | everyday lens | acted | `test_part_bodies` pins `FLAT_WORDS` to the literal the shells held |
| 17 | L7: the help text written once | everyday lens, refuter | acted | `ShowLayout.details` names `body` and `body_notes`; the layout.py epilog one sentence |
| 18 | refuter 9: a stopped plan has `data["parts"]` None | refuter | acted | the loop reads `data["parts"] or []`; `test_breadboard_kind` checks a stopped plan |
| 19 | A4: lift the chain to a neutral `MakerChain` | arch lens | rejected | the import costs nothing and an alias leaves an old form; the rename is row 25 |
| 20 | A3: a `BodyRequest` now, for PR 2 | arch lens | rejected | the part dict holds what a maker needs; PR 2 adds `record` at one call site |
| 21 | L2: split the viewer step into four commits | everyday lens | rejected | one commit is green alone by construction |
| 22 | L9: rename `body_notes` | everyday lens | rejected | the design's name binds; the prefix keeps it apart from the envelope's `notes` |
| 23 | L10: `PartBody` with one field | everyday lens | rejected | kept: the chain needs a value that is not a `Decline`, and PR 2 adds its fields |
| 24 | the 2D sheet refuses "4.7k": `family_drawings` passes the raw value to `bands` | refuter 1 | raised | card: [P2052 #2914](https://github.com/xmejkal/spark/issues/2914), the 2D call uses `ohms_of` |
| 25 | the neutral `MakerChain` rename of `PictureMakerChain` | refuter 5 | raised | card: [P2053 #2915](https://github.com/xmejkal/spark/issues/2915), the chain rename |
| 26 | `data-assumed` and `data-flat-board` have no PR in the design | plan | raised | a comment on #2894 |
| 27 | the scene reader had to move into step 3: `scene.test.ts` checks that `sceneOf` returns every schema key, so step 3 was red without it | build | acted | `scene.ts` and its tests are in the step 3 commit; step 5 holds the viewer's use |
| 28 | `test_show_layout` lists the keys that come with `--svg` only | build | acted | `body_notes` added to that list, as P1717 added `undrawn` |
| 29 | `test_architecture` lists the breadboard area's modules | build | acted | `part_bodies` added |
| 30 | p1893 row 15 (a convention wins) lost its anchor too: `family!` became `family` | build | acted | re-anchored on `familyLook`'s merge |
| 31 | the plan's new row 15 (the board filter) is the rewritten p1889-3d-view row 10 | build | acted | not written twice |
| 32 | the new loop `data["parts"] or ()` made the p1450-p1467 row 100's anchor occur twice | build | acted | the new loop reads `or []` |
| 33 | `switch_3d.test.ts` "the caption names only the parts placed by the step" made its flat parts by dropping their family, which no longer lays a part flat | build | acted | its input now comes from the core's answer (`flatAs`); its assertion is unchanged |
| 34 | R4: the body line says "none" where the docs and the caption say "flat" | PR lens | acted | `body_words` writes `flat`; `test_show_layout` and `layout.md` follow |
| 35 | A2: new branches with no row (`body_words`' maker branch, `ohms_of`'s other values, `PartFamily.bands` with no ohms, the two decline reasons, a stopped plan's null notes) | PR arch lens | acted | four rows in `p2037-pr1-body-chain.json`, and one for the tolerance guard of row 37. The row for `PartFamily.bands` with no ohms survived when run by hand: the colour code already refuses None, so the guard was dead. The guard is gone and so is the row |
| 36 | A2: the refit wiring in `viewer_3d.ts` (`refit`'s condition, `turning ||= this.held`) has no row | PR arch lens | acted | no row, as the plan accepted: `ThreeBoardRenderer` has no unit seam, so the built-in browser checks it (a drag 975 then 1950 px, a wheel tick and a click no change) |
| 37 | R1: a family with a `color_code` and no `tolerance_band` writes a null band, which the schema and the reader refuse | PR lens | acted | `PartFamily.bands` gives None without it; a case in `TheOhmsRuleTest` |
| 38 | A3: row 4's mutant fails by a TypeError, not by a decline | PR arch lens | acted | the mutant is now `is_length(value) and (isinstance(value, list) or value > 0)`, which lets `[6.0]` stand, so the decline assertion kills it |
| 39 | R6: `ShowLayout.details` and `layout.md` differ on when `body_notes` is null | PR lens | acted | both say "null on a perfboard or a stopped plan" |
| 40 | R7: `family["id"]` can raise in a decline reason | PR lens | acted | `family.get("id")` |
| 41 | R2: no test sends a non-empty `body_notes` through the scene | PR lens | acted | `TheBodyTest` lays R1 flat (no bands) and checks its body, the note and the schema of `parts` and `body_notes` |
| 42 | A5: the schema's history comment reads as if `body_notes` were a family key | PR arch lens | acted | "a family's optional `bands`, and `body_notes`" |
| 43 | A1: the viewer's look seam takes a family, not a part, so `stored` could not answer for a part with no family | PR arch lens, refuter | raised | comment on #2894 (PR 2) |
| 44 | A4: the module-level `CHAIN` moves into `BreadboardJsonScene.__init__` when `stored` takes the store | PR arch lens | raised | comment on #2894 (PR 2) |
| 45 | A6: the dev board's body says flat with no note | PR arch lens, refuter | raised | comment on #2894 (PR 2) |
| 46 | R3: `flatAs` in `switch_3d.test.ts` invents its own words, not the core's `FLAT_WORDS` | PR lens, refuter | raised | comment on #2894 (PR 2) |
