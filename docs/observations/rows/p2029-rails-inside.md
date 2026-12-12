# P2029: the rails where Pololu's drawing puts them, and every wire inside the board: rows

Card: [P2029 #2876](https://github.com/xmejkal/spark/issues/2876), after P1892 ([#2709](https://github.com/xmejkal/spark/issues/2709)).
The plan council (the lens on the everyday model and the refuter on Opus, round 1), then the build. This file holds the
acted, raised and rejected findings only, the pins that moved by design with their old and new values, and the
comparison for a board with no record. 2026-12-12.

## Findings

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | 6.7 mm is read from the drawing, the 3.29 mm from the edge is derived | council item 1 (lens 2, refuter 1) | acted | `parts/pololu-4000.json` `rails_mm.note` says so. The drawing is `pololu-400pt-breadboard-dimensions.pdf`, sha256 `9b6553a8ff763c1b3c873d0ff5cc968fe01430f5d9da596348d19d0e65a84403` (the record's `documents`, checked with `shasum -a 256`). The refuter measured 6.73 mm on the extension lines, 6.79 mm on the a side, 3.21 and 3.24 mm from the outer rail to the edge. `test_the_rails_lie_where_the_drawing_puts_them` pins 3.29 mm |
| 2 | after the move every rail row lies on an odd grid row, a track, so "a hole lies on an even cell" is untrue on a board with a record | council item 2 (refuter 2) | acted | the module docstring of `wire_routing.py` and `with_record_rails`'s say so; `test_every_rail_hole_s_leg_reaches_a_track` (every rail jumper is drawn and its first corner is on a track, with each routing); mutation row 10 (the grid ends two cells before the bottom rail's leg), planted by hand: caught. A first row (the start moves `(1, 3)` to `(0, 1, 2, 3)`, and the leg `(1, -1)` to `(2, -2)`) was not caught by the test, because the rules already stop a run on an even row. It was dropped for row 10 |
| 3 | the rail holes keep their old cells while the router rounds px | council item 3 (lens 3, refuter 4) | acted | named in `with_record_rails`'s docstring; `test_the_rail_holes_keep_their_cells` (bp and bn keep the rows 18 and 19, a fresh rounding gives 17 and 18) |
| 4 | `test_breadboard_svg` pins the xiao picture | council item 4 (refuter 3) | acted | sha256 `786ef67dd6156295...` became `e8bd6f10cc3bfaec...`, in the pins below; the new picture was looked at in the browser pane (`before-after.jpg` in the builder's scratch, row 17) |
| 5 | the other xiao fixtures and the tests that read them may move | council item 5 (refuter 5) | acted | ran `test_flow` (492), `test_mcp_server` (283), `test_breadboard_changes` (66), `test_keep_picture` (16), `test_make_picture` (20), `test_xiao_record` (20): all green with no change. The ones that moved are in the pins below. A board with no record routes exactly as today: the table under "No record" |
| 6 | keep the strength of `test_wire_routing:186-195`, and say the check is on points, not the stroke | council item 6 (lens 8) | acted | the ring sets and the no_cross set are the same sets as before; only the literal rail y `196.3` became `191.52` (`test_the_rings_hold_the_cells_beside_every_end`, `test_no_cross_holds_every_end_s_pitch_before_any_wire`). `test_every_wire_point_lies_inside_the_body_with_every_routing` checks the points: a point strictly inside can still have its 2 px under-stroke reach up to 0.45 px past the edge (no xiao route does: its largest x is 280.4) |
| 7 | the dashed wires are accepted, the kept svg before and after | council item 7 (lens 6) | acted | with the sheet's router (rail-crossing) wires 5 and 6 of the xiao are dashed, none runs off the body (the old step 6 ran at x 2). `before.svg` and `after.svg`, and `before-after.jpg` (both side by side, from the browser pane), are in the builder's scratch for the PR |
| 8 | "body", "outline" and `box()` are one thing | council item 8 (lens names) | acted | `docs/guide/words.md`: the row "outline" names "body" and "outline" and says "inside" means strictly within it; the new row "rails' place (P2029)" |
| 9 | P1892's row 23 ("P2029 keeps pills inside") | council item 9 (lens 7, refuter 7) | raised | destination: P2039 [#2896](https://github.com/xmejkal/spark/issues/2896) (filed 2026-12-12, needed by P2017). This PR keeps wires inside the body, not pills: pill 5 lies below the body, pill 9 and the LED's caption above it (seen in `before-after.jpg`) |
| 10 | a comment on #2876 gives today's figures | council item 10 (decision 5) | raised | the builder posts nothing; destination: spark-coordinator posts it. Its text: "Today (origin/main 11bd9d9fd) the body ends at 203.96 px. With rail-crossing (the sheet's default) step 6 leaves the board at x 2 (the body's left is 10.05); step 9 leaves only with one-pass, at y 209.4. The card's 215.5 px and y 219 are the code before P1892." |
| 11 | a router held inside the body refuses 6 of 9 moves of the LED's pin A on the LED project and dashes wires 5 and 6 | the build of round 1 | acted | choice B (spark-coordinator, delegated, the PO's to change): the router routes each wire inside the body first, and a wire with no track inside is routed again in a second routing on today's grid (`TrackJumperRouter.routing`, the `Wide` routing); each join of a breadboard carries `off_board_pieces`. **Not met fully**: five of the nine moves keep their way (`9b.f`, `10b.f`, `11b.f`, `11b.i`, `17t.c`; `test_five_of_the_nine_moves_of_the_led_s_pin_a_keep_their_way`), four are still refused with `join_no_way` (`19t.a`, `11t.a`, `17t.b`, `19t.b`; pinned by `test_four_of_the_nine_are_still_refused_with_join_no_way_until_p2047`). Cause: the rails' pair is 2.54 mm, so no track lies between the two rows; the leg of a rail hole that points away from the board leads nowhere, and when a body stands on the board's side, no wire reaches the hole. A wider grid does not help. Destination: P2047 [#2905](https://github.com/xmejkal/spark/issues/2905) (a way between the holes or across a rail's line) must take these four, and spark-coordinator decides whether this PR waits for it. The edit-layout, undo and join-edit tests are back on main's inputs (`bn.5`, `20t.e`, step 8) and green; `test_wire_pills` skips the four refused holes (`REFUSED`) |
| 12 | the xiao picture that `test_breadboard_svg` pinned, and `test_breadboard_scene`'s undrawn-words test, read the one-pass router | the build | acted | reverted for `xiao_svg()` (one-pass, as on main; the hash changed, below). `TheUndrawnWordsTest` uses the sheet's router again, for a reason other than R11: with one-pass, wire 9 runs past the edge and the note says so as a third sentence, which that test's exact list does not hold |
| 13 | stroke past the edge, plan risk 5 | the plan | rejected | dropped because the done sentence names points and no xiao route comes within 0.45 px |
| 15 | `off_board_pieces` and the sheet's note | choice B | acted | `joins[].off_board_pieces` (integer, 0 or more, every breadboard join; `SCENE_SCHEMA` in `surface_kind.py` and `screens/schema/scene-1.json`, with its description); the sheet's note: `wire 6 runs 3 pieces past the board's edge, wire 9 runs 3 pieces past the board's edge: no track inside` (core's words in `BreadboardScene.wire_notes`). On the LED project: the sheet's router (rail-crossing) and bus-together give 0 for every wire; one-pass gives wires 5, 6 and 9 three pieces each, 7 and 8 none. A board with no record counts 0. No `screens/src` change (P2037 #2894 draws it) |
| 14 | the 3D session's fixtures and merge order | council | raised | destination: spark-coordinator tells the 3D session: whichever of P2029, P1893 and P1894a merges later records the fixtures again with `python3 tests/test_screens_contract.py --write` from its own merged tree, never by hand |

## Changed by design: the pins, old and new

Each was re-recorded from the run, by the repository's own command where it has one, never by hand.

| where | old | new | why |
| --- | --- | --- | --- |
| `tests/golden-breadboard/breadboard-ok-xiao.txt`, svg viewBox | `-17.2 -15.557 356.75 257.915` | `-9.15 -22 348.699 283.4` | the rails lie 6.7 mm from rows a and j, the wires stay inside, the note gains the dashed sentence (svg sha256 `1c2a5898ce02` to `3eab746df23a`). `SPARK_ACCEPT=breadboard python3 -m unittest tests.test_golden_breadboard` |
| `breadboard-ok-xiao-library.txt`, viewBox | `-17.2 -15.557 356.75 238.715` | `-9.15 -15.557 348.699 257.757` | the same (`f6c213a5c4ec` to `8dde19433e8e`) |
| `breadboard-ok-rebuild.txt`, viewBox | `-9.15 -15.557 348.699 257.915` | `-9.15 -15.557 348.699 267.515` | the same (`3593bc6f12da` to `0e2f2cc1254d`) |
| the three goldens, what else moved | | | compared before the write, group by group: the four part groups (board, button, LED, R1) are byte for byte the same; only wires 5 to 9, the rail rows, the pills and the note changed |
| `docs/guide/img/button-light-xiao-breadboard.svg`, sha256 | `4169f5dfd58d...` | `a286055973dc...` | the golden's own svg, byte for byte (the old doc picture equalled the old golden's svg plus one newline, so the new one is written the same way) |
| `test_breadboard_svg.test_the_bytes_are_the_ones_reviewed` | `786ef67dd6156295cbacd94c1acae3bcbf4624749ca308f4db5aa4f453aca76f` | `b385f249e9e497a405bab422c2910b7a083045f4095e68c8eac7be23dcbc2e64` | the rails and the wires moved (one-pass picture, as on main) |
| `test_breadboard_svg.test_every_pill_finds_a_free_place_on_every_fixture` | | skips a pill that lies past the board's body | pill 7 of the one-pass picture finds no place inside the board and lies at y 219.0, off its wire: P2039 [#2896](https://github.com/xmejkal/spark/issues/2896) |
| `test_breadboard_svg` hole centres | rail y 12.3, 22.3, 186.3, 196.3 (Wokwi's) | 16.08, 25.68, 181.92, 191.52 (x stays Wokwi's) | the record places the rails (tp, tn, bp, bn) |
| `test_wire_routing` xiao fallback states | `{5: "", 6: "", 7: "", 8: "", 9: ""}` | `{5: "bends", 6: "bends", 7: "", 8: "", 9: ""}` | one-pass, `routing` with no retry: two tracks between row j and its rail; wires 5 and 6 need more than 4 bends inside the body (a wire with no way inside runs past the edge) |
| `test_wire_routing` xiao states, `TheNumbersTest` | `((20, 4, [], 1324), 20983)` | `((28, 8, [5, 6], 1420), 44005)` | the same |
| `TheRailCrossingTest.TABLE` xiao | `("243f220fd6f0", (20, 0), (18, 0), 16997)` | `("38f7b37f88a7", (28, 2), (24, 2), 11254)` | the same, with the member off and on |
| `TheRailCrossingTest.RAIL_CROSSING_HASHES` xiao | `a10978762fb1` | `fb70404d1f04` | the same |
| `TheNumbersInsideTheBodyTest` (tn.4 to 5t.a) | `((62.8, 22.3), (62.8, 27), (64.4, 27), (64.4, 51))` | `((62.8, 25.68), (62.8, 31.8), (64.4, 31.8), (64.4, 51))` | the rail lies at 25.68, so its track is 31.8: the same three pieces |
| rings and no_cross of the rail ends | y `196.3` | y `191.52` | the same sets of cells, the literal follows the rail |
| `TheFallbackTest` notes | `["wire 5 finds no way around the parts and is not drawn"]` | three lines: wire 6 dashed, wire 5 no way, "wire 6 runs 3 pieces past the board's edge, wire 9 runs 3 pieces past the board's edge: no track inside" | one-pass: the wall leaves wire 5 no way as before, and wires 6 and 9 run past the edge where no track is inside |
| `test_breadboard_scene.TheUndrawnWordsTest` | the one-pass router under the undrawn steps | the sheet's router | the premise "none undrawn" holds again |
| `tests/golden-records/parts-index-passages-ok-dry-run.txt` (not named in the plan) | `the passage index would hold 333 passages from 12 record files` | `334 passages` | the record `pololu-4000` has one more block with a note, `rails_mm`; `SPARK_ACCEPT=parts python3 -m unittest tests.test_golden_records` |
| `screens/tests/fixtures/*` fingerprints, recorded again from the tree merged with P1893 (the merge conflicted in all ten; they are written, never merged; the record changed, so `PLAN_INPUTS` hashes new bytes) | `button-light.scene` `8cc4a7bf0b27`, `.holes` `b918adca2263`, `xiao` `de6a1f210683` and seven more | `c999ba6b61cf`, `390d7b2fa898`, `d077f8c05ec2` and seven more | `python3 tests/test_screens_contract.py --write`; nine of ten fixtures change their fingerprint only. `button-light-xiao.scene.json` also its rail holes' `at`, its `svg` and `view_box` |
| TS pins (`board_3d`, `scene`, `viewer_3d` tests) | view box `[-17.2, -15.557, 356.75, 257.915]`, outline x 7.21, y 5.08 mm, uv 0.0764 / 0.9462 / 0.1489 / 0.9256 | `[-9.15, -22, 348.699, 283.4]`, 5.08, 6.78, 0.0551 / 0.9449 / 0.2027 / 0.9095 | the picture's box follows what is drawn; each new value computed from the new fixture |

Unchanged and green: `test_surface_record`, `test_wire_routing` (91), `test_breadboard_svg` (95), `test_breadboard_scene`,
`test_board_marks`, `test_breadboard_kept_edits`, `test_planned_layout`, `test_move_preview`, `test_show_layout`,
`test_breadboard_match`, `test_part_shape`, `test_picture_makers`, `test_wiring_holes`, `test_breadboard_layout`
(`test_measured_holes_lie_where_wokwi_drew_them` reads Wokwi's raw geometry and did not move), `test_breadboard_keep`,
`test_breadboard`, `test_stale_preview`, `test_breadboard_steps`, `test_board_look`, `test_screens_contract`, and the
screens' `bun test` (1015).

## No record: the same routes as today

`SPARK_HOME` set, on origin/main 11bd9d9fd and on this branch, the hash of every path (`test_wire_routing.path_hash`),
with one-pass and with rail-crossing, and every rail hole's y:

| fixture | record | one-pass | rail-crossing | rails |
| --- | --- | --- | --- | --- |
| `walk-c6` | none | `86a62f9371f5` both | `48f58356ab98` both | same |
| `button-light` | none | `7e5aa4efc6a8` both | `3736939e3681` both | same |
| `epaper` | none | `285bcba6ec54` both | `dd973223c6f8` both | same |
| `epaper-c6-built` | none | `e7ac289a3575` both | `5ffea8abf27b` both | same |
| `wake-button` | none | `6562b17c1914` both | `13e13cec516d` both | same |
| `button-light-xiao`, `-library` | `pololu-4000` | `243f220fd6f0` to `89067c0ec172` | `a10978762fb1` to `fb70404d1f04` | moved |

`motor` and `amplifier` do not plan (a `LayoutError`) before or after, `epaper-c6` and `i2c-vl6180x` are not built, and
`button-only-xiao` and `led-only-xiao` give a `DesignError` in this probe, the same before and after: they are read by
`test_flow`, `test_mcp_server`, `test_breadboard_changes`, `test_keep_picture`, `test_make_picture` and `test_xiao_record`,
which are green with no change.

## Mutation rows

`tests/mutations/p2029-rails-inside.json`, thirteen rows (the last three: the fallback removed, the fallback taken first, the count always 0), each planted by hand once (edit, run `tests.test_surface_record`,
restore, `git status` clean): all thirteen caught, the ten of round 1 planted again after the rework. `--anchors` on every rows file is green.
