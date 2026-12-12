# P1891: the scene says the board's thickness, and the 3D view holds no size constant: rows

Card: [P1891 #2708](https://github.com/xmejkal/spark/issues/2708). Reviews of the plan: the architecture lens (Opus), the everyday lens and the refuter (Opus). This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `surface.outline` has no reader on main while `thickness_mm` is `null`, and `board_pad` is a drawing pad, not a measure | architecture lens | acted | `outline`, `outline_of`, `Board3d.outline`, the slab and their rows left; handed to P1892 #2709 |
| 2 | "Done when" says "the 3D viewer", but `part_shapes_3d.ts` holds sizes this card does not move | refuter | acted | the goal is narrowed to `board_3d.ts` and `viewer_3d.ts`; part sizes handed to P1893 #2710 |
| 3 | the card's title promises the route and the outline, which this plan does not deliver | refuter | acted | three hand-overs (P1892, P1893, P1894); the coordinator posts the card comments |
| 4 | outline rows computed their expected value with the code they mutate | refuter | acted | the outline rows left with the outline; each row of `p1891-scene-3d-keys.json` has a literal expected value |
| 5 | the board sentence had two conditions | refuter | acted | one condition: `board.thickness === null` |
| 6 | the wire sentence showed at step 1 and with no jumper | refuter, everyday lens | acted | it reads `View3d.step.wires`; two tests |
| 7 | the PR must say that main loses the guessed slab | refuter | acted | the PR summary says it |
| 8 | the outline's rounding and its stopped-plan row | refuter | acted | gone with the outline |
| 9 | rows 9 and 10 had the same `find` | everyday lens | acted | row 10 dropped; P1948's row re-anchored in its own file |
| 10 | the caption's words | everyday lens | acted | "The board lies flat: its thickness is not known." and "The wires lie flat, as on the 2D sheet: their thickness is not known." |
| 11 | where a module function goes | everyday lens | acted | no new module function: one key in a dict literal |
| 12 | the plan left two choices open | everyday lens | acted | `firstLook` loses its thickness term; `captionOf` takes `wires` |
| 13 | the `userData` shapes were vague | everyday lens | acted | one shape remains: `group.userData.top` |
| 14 | no check that the golden rewrite holds only the new key | everyday lens | acted | the rewrite's JSON was compared with the old one with `thickness_mm` removed: equal in all 7 changed fixtures |
| 15 | a non-null `thickness_mm` reaches P1891's view, which draws no slab, and the caption then says nothing | plan writer | raised | P1892 #2709: Python writes only `null` in P1891 (a test pins it); P1892 brings the first number and the slab in one PR |
| 16 | the plan keeps the broken-hole test, but joins are no longer converted to mm, so it could not throw | builder | acted | the test breaks a part's pin hole instead; same guard, `board_3d.test.ts` |
| 17 | the board is now one plane drawn on one side; OrbitControls lets a drag go under it, where the board is not drawn and the parts float | PR review, refuter (Opus) | acted | `controls.maxPolarAngle = Math.PI / 2`, a source-text test in `viewer_3d.test.ts` and a mutation row |
| 18 | two comments still say a join goes through the hole lookup (`switch_3d.ts`, `board_3d.ts`) | PR review, refuter | acted | both now name a part's pin only |
| 19 | rows file row 14 says 8 files; the diff changes 7 fixtures | PR review, refuter | acted | row 14 says 7 |
| 20 | `scene.ts` refuses a thickness of 0 or less, but `SCENE_SCHEMA` and `scene-1.json` accept any number | PR review, refuter | raised | a comment on P1892 #2709, which writes the first number; Python writes only null today |
| 21 | no mesh carries `userData.step`, so the jumper branch of `light()` has no caller outside its tests | PR review, refuter | rejected | kept for P1894 #2711, which gives the jumpers a body (the plan council's decision, `Step3d.wires`); the comment above `light()` now says so |
| 22 | the 2D sheet's note ("no top view ...") is drawn on the 3D plate, tilted and unreadable at 375 px | PR review, lens (Sonnet) | raised | a comment on P1892 #2709, the board's 3D look; the plate is the 2D picture since P1948, so the note is there in both views |
| 23 | "lies flat" in words.md names only the parts' case | PR review, lens | acted | the row names the part with no shape, the board and the wires |
| 24 | the caption sits below the buttons, under the fold at 375 px | PR review, lens | raised | the same comment on P1892 #2709 |
| 25 | the two sentences repeat "thickness is not known" | PR review, lens | raised | the same comment on P1892 #2709, which replaces the board sentence with its number |
| 26 | `3d-and-space.md` still says the boards lie flat from P1889 | PR review, lens | acted | only the P1891 sentence speaks of it |
