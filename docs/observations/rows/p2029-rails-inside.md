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
| 11 | six of the nine holes where the LED's pin A was checked for pills and captions (`test_wire_pills`) now refuse the move with `join_no_way`; the join edit `8b.j` to `bn.1` ... `bn.5` is refused too; the LED in 12b.j walls in steps 5 and 8, where it walled in 8 only. The half board has room for 2 tracks between row j and its rail, not 3 | the build (not in the plan: the plan named dashed wires, not refused edits) | raised | destination: the follow-up card of the plan's open choice 1 (a better way through: a part moved by the planner, or tracks at a finer spacing beside the rails), to be filed by spark-coordinator under #1745, needed by P2017. Until then the tests keep the holes that are still kept and pin the refused ones (`REFUSED`, `test_a_move_that_leaves_a_wire_no_way_inside_the_body_is_refused`) |
| 12 | the xiao picture that `test_breadboard_svg` pinned was the one-pass picture, in which wire 5 has no way now | the build | acted | `xiao_svg()` takes the sheet's router (rail-crossing), which is the picture of the sheet, the golden and the doc picture. The one-pass routes stay pinned in `test_wire_routing` |
| 13 | stroke past the edge, plan risk 5 | the plan | rejected | dropped because the done sentence names points and no xiao route comes within 0.45 px |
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
| `test_breadboard_svg.test_the_bytes_are_the_ones_reviewed` | `786ef67dd6156295cbacd94c1acae3bcbf4624749ca308f4db5aa4f453aca76f` | `e8bd6f10cc3bfaec268cbfc779dbc114c5cb3537d51e14783e66fe1858641cc6` | the rails and the wires moved, and the picture is now the sheet's (row 12) |
| `test_breadboard_svg` hole centres | rail y 12.3, 22.3, 186.3, 196.3 (Wokwi's) | 16.08, 25.68, 181.92, 191.52 (x stays Wokwi's) | the record places the rails (tp, tn, bp, bn) |
| `test_breadboard_svg.test_every_pill_finds_a_free_place_on_every_fixture` | | skips a wire with no way (`NO_WAY`) | a wire with no way inside the body is not drawn, so it has no line for a pill |
| `test_wire_routing` xiao fallback states | `{5: "", 6: "", 7: "", 8: "", 9: ""}` | `{5: "no_way", 6: "no_way", 7: "", 8: "", 9: "bends"}` | one-pass, `routing` with no retry: two tracks between row j and its rail |
| `test_wire_routing` xiao states, `TheNumbersTest` | `((20, 4, [], 1324), 20983)` | `((14, 6, [9], 594), 18910)` | the same |
| `TheRailCrossingTest.TABLE` xiao | `("243f220fd6f0", (20, 0), (18, 0), 16997)` | `("89067c0ec172", (14, 3), (24, 2), 11254)` | the same, with the member off and on |
| `TheRailCrossingTest.RAIL_CROSSING_HASHES` xiao | `a10978762fb1` | `fb70404d1f04` | the same |
| `TheNumbersInsideTheBodyTest` (tn.4 to 5t.a) | `((62.8, 22.3), (62.8, 27), (64.4, 27), (64.4, 51))` | `((62.8, 25.68), (62.8, 31.8), (64.4, 31.8), (64.4, 51))` | the rail lies at 25.68, so its track is 31.8: the same three pieces |
| rings and no_cross of the rail ends | y `196.3` | y `191.52` | the same sets of cells, the literal follows the rail |
| `TheFallbackTest` notes | `["wire 5 finds no way around the parts and is not drawn"]` | `["wire 9 bends more than 4 times to go around the parts and is drawn dashed, wires 5 and 6 find", "no way around the parts and are not drawn"]` | the same walled end now also leaves wire 6 no way and wire 9 dashed |
| `TheRetryTest` (two tests) | the xiao | the xiao is left out of "nothing undrawn routes once"; the walled-end test reads `button-light` | the xiao has undrawn wires without a wall, so a retry runs by itself |
| `test_wire_routing` per-path tests | every xiao path has points | `each_path` skips a path with no way | the paths of wires 5 and 6 are empty (not drawn) |
| `TheRailCrossingTest.test_a_wire_that_touches_no_rail_keeps_its_bends_with_the_member_on` | | skips a wire the off member leaves undrawn | wire 5 and 6 have no shape to keep |
| `test_breadboard_scene.TheUndrawnWordsTest` | the one-pass router under the undrawn steps | the sheet's router | the premise "none undrawn" holds again |
| `test_breadboard_kind` (LED in 12b.j) | 1 step undrawn (5), "Step 5 still gives its two holes ..." | 2 steps (5 and 8), "Steps 5 and 8 still give their holes ..." | row 11 |
| `test_wire_pills.TheLabelsStayOffOtherWiresTest` | 9 holes | 3 kept, 6 pinned as refused; the "lie across" test reads 11b.f | row 11 |
| `test_edit_layout` join edit on the half board | `8b.j`, `bn.5` | `8b.j`, `bn.7` | `bn.1` to `bn.5` are refused (row 11); `bn.6`, `bn.7`, `bn.8` and `bn.12` stand |
| `test_undo_layout_edit.TheUndrawnJumperIsSaidTest` | button to `20t.e`, step 8, one "not drawn" | `15t.e` (`20t.e` fixes step 5 now), step 5, two "not drawn" | row 11 |
| `tests/golden-records/parts-index-passages-ok-dry-run.txt` (not named in the plan) | `the passage index would hold 333 passages from 12 record files` | `334 passages` | the record `pololu-4000` has one more block with a note, `rails_mm`; `SPARK_ACCEPT=parts python3 -m unittest tests.test_golden_records` |
| `screens/tests/fixtures/*` fingerprints (the record changed, so `PLAN_INPUTS` hashes new bytes) | `button-light.scene` `8cc4a7bf0b27`, `.holes` `b918adca2263`, `xiao` `de6a1f210683` and seven more | `c999ba6b61cf`, `390d7b2fa898`, `d077f8c05ec2` and seven more | `python3 tests/test_screens_contract.py --write`; nine of ten fixtures change their fingerprint only. `button-light-xiao.scene.json` also its rail holes' `at`, its `svg` and `view_box` |
| TS pins (`board_3d`, `scene`, `viewer_3d` tests) | view box `[-17.2, -15.557, 356.75, 257.915]`, outline x 7.21, y 5.08 mm, uv 0.0764 / 0.9462 / 0.1489 / 0.9256 | `[-9.15, -22, 348.699, 283.4]`, 5.08, 6.78, 0.0551 / 0.9449 / 0.2027 / 0.9095 | the picture's box follows what is drawn; each new value computed from the new fixture |

Unchanged and green: `test_surface_record`, `test_wire_routing` (91), `test_breadboard_svg` (95), `test_breadboard_scene`,
`test_board_marks`, `test_breadboard_kept_edits`, `test_planned_layout`, `test_move_preview`, `test_show_layout`,
`test_breadboard_match`, `test_part_shape`, `test_picture_makers`, `test_wiring_holes`, `test_breadboard_layout`
(`test_measured_holes_lie_where_wokwi_drew_them` reads Wokwi's raw geometry and did not move), `test_breadboard_keep`,
`test_breadboard`, `test_stale_preview`, `test_breadboard_steps`, `test_board_look`, `test_screens_contract`, and the
screens' `bun test` (980).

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

`tests/mutations/p2029-rails-inside.json`, ten rows, each planted by hand once (edit, run `tests.test_surface_record`,
restore, `git status` clean): all ten caught. `--anchors` on every rows file is green.
