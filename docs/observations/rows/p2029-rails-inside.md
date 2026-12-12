# P2029: every wire inside the board's body, counted when it is not: rows

Card: [P2029 #2876](https://github.com/xmejkal/spark/issues/2876), after P1892 ([#2709](https://github.com/xmejkal/spark/issues/2709)).
The plan council (round 1), choice B (round 2) and choice 3 (round 3, spark-coordinator, delegated, the PO's to change).
This file holds the acted, raised and rejected findings only, every change from main with its why, and the comparison
for a board with no record. 2026-12-12.

## What the PR holds after choice 3

- The rails stay where main has them (Wokwi's measured rails). The rail move, with its cited 6.7 mm, goes to P2047
  [#2905](https://github.com/xmejkal/spark/issues/2905), so the rails move together with a router that has a way.
- A board with a record routes each wire on a grid that ends strictly inside the body. A wire with no track inside is
  routed again on today's grid (past the body); that is the one fallback (`TrackJumperRouter.routing`, `TrackRouting.wide`).
- Each join of a breadboard scene carries `off_board_pieces` (`SCENE_SCHEMA`, `screens/schema/scene-1.json`); the sheet's
  note says it once. The viewer does not draw it yet (P2037 [#2894](https://github.com/xmejkal/spark/issues/2894)).
- All nine moves of the LED's pin A keep their way, and no wire that main draws goes undrawn (`test_surface_record`).

## What moved to P2047 (#2905), and where it is

The code, the record block, the tests and the rows of the rail move are in these commits of this branch, in this order, so
P2047 can take them back (`git show <sha>`): `9d07e4157` (the record holds the rails' place: `rails_mm` in
`parts/pololu-4000.json`, `SurfaceRecord.rails_from_row_mm`), `3c31babfb` (`planned_layout.with_record_rails`, and the
grid ending inside the body), `ab77a1375` (goldens, doc picture, svg pins), `eb7f18168` and `ca94fcde5` (screens fixtures
and TS pins), `13c750105` and `7545d2f23` (tests that follow the moved rails), `e26c4ffa7` (join-edit, undo, docs, words
and the first mutation rows), `6c9b49bde` (the rail leg test), `0888134ab` (the first rows file) and `6b39e8b2e` (the passage
index golden, 333 to 334). Choice B's step is `836431625`. Choice 3 takes the rail move out in the commit named "choice 3".
Its measured result on this tree: with the rails moved to 6.7 mm, five of the nine moves kept their way and four were
refused with `join_no_way` (`19t.a`, `11t.a`, `17t.b`, `19t.b`): no track lies between the two rail rows, so a wire with a body
on the board's side finds no way to a rail hole's far leg. P2047 must give those four a way first.

## Findings

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | 6.7 mm is read from the drawing, the 3.29 mm from the edge is derived | council item 1 | moved | P2047 #2905 (the record block is in `9d07e4157`) |
| 2 | after the move every rail row lies on an odd grid row | council item 2 | moved | P2047 #2905 (the rails do not move here) |
| 3 | the rail holes keep their old cells while the router rounds px | council item 3 | moved | P2047 #2905 |
| 4 | `test_breadboard_svg` pins the xiao picture | council item 4 | acted | the pin moved, in the changes below; the picture was looked at in the browser pane (`after3.jpg` in the builder's scratch) |
| 5 | the other xiao fixtures and the tests that read them may move | council item 5 | acted | `test_flow`, `test_mcp_server`, `test_breadboard_changes`, `test_keep_picture`, `test_make_picture`, `test_xiao_record` run green |
| 6 | keep the strength of the ring and no_cross checks | council item 6 | moved | the rails do not move here, so `test_wire_routing` keeps main's literals (rail y 196.3) |
| 7 | the dashed wires are accepted | council item 7 | acted | on the sheet's router wire 5 is dashed (it bends more than 4 times inside the body; main drew it solid); on one-pass wires 5 and 9 are |
| 8 | "body", "outline" and `box()` are one thing | council item 8 | acted | `docs/guide/words.md`: the row "outline" says "inside" means strictly within it; a new row "off-board pieces (P2029)" |
| 9 | P1892's row 23 ("P2029 keeps pills inside") | council item 9 | raised | destination: P2039 [#2896](https://github.com/xmejkal/spark/issues/2896). This PR keeps wires inside the body, not pills: the pill of wire 7 lies below the body (y 209.4) and the view box grows to hold it (257.915 to 324.867 high) |
| 10 | a comment on #2876 gives today's figures | council item 10 | dropped | dropped because spark-coordinator owns the card's comments and the figures are in this file; the card's comment 7658856387 on #2894 and 7659827061 on #2905 hold what moved |
| 11 | a router held inside the body refuses moves of the LED's pin A (round 2: four of nine, with the rails moved) | round 2 | acted | choice 3: with the rails at main's place all nine keep their way (`test_each_of_the_nine_moves_of_the_led_s_pin_a_keeps_its_way`); the four refused moves belong to the rail move, P2047 #2905 |
| 12 | no record: the same routes as today | the plan | acted | the table below |
| 13 | stroke past the edge | the plan | rejected | dropped because the done sentence names points, not the stroke |
| 14 | the 3D session's fixtures and merge order | council | raised | destination: #2894 (P2037, the viewer draws the key), whose comment 7658856387 names the order: whichever of P2029 and P1894a merges later records the fixtures again with `python3 tests/test_screens_contract.py --write` from its own merged tree, never by hand |
| 15 | a pill is turned where it was across, and a pill lies past the body | the build | raised | destination: P2039 #2896 (the pills of the LED project: pins below) |
| 16 | the tests' schema walker did not know `minimum` and `description` | the build | acted | `tests/test_show_layout.py` `WORDS` gains the two (`minimum` is checked, `description` is a note): the schema's new key uses both |

## Changed from main, with the why

Each value was recorded again from the tree by the repository's own command, never by hand. "Back to main" marks a value
that round 1 or 2 had moved and choice 3 gives back.

| where | main | now | why |
| --- | --- | --- | --- |
| `tests/golden-breadboard/breadboard-ok-xiao.txt` viewBox | `-17.2 -15.557 356.75 257.915` | `-9.15 -15.557 348.699 324.867` | the wires lie inside the body, so no wire reaches the left margin, and the pill of wire 7 lies below the body |
| `breadboard-ok-xiao-library.txt` viewBox | `-17.2 -15.557 356.75 238.715` | `-9.15 -15.557 348.699 305.667` | the same |
| `breadboard-ok-rebuild.txt` | | back to main | its picture does not change |
| `docs/guide/img/button-light-xiao-breadboard.svg` | | the golden's svg plus a newline | as the golden |
| `tests/golden-records/parts-index-passages-ok-dry-run.txt` | | back to main (333 passages) | the `rails_mm` block is not in the record |
| `screens/tests/fixtures/*` | | `joins[].off_board_pieces` (0 on the LED project) | the scene gains the key; the fingerprints are the same as main's (`3a785d92...` for xiao, `2bbfefea...` for the light); recorded with `--write` after merging origin/main (P2017) |
| `screens/schema/scene-1.json` | | the key and its description | the same as `SCENE_SCHEMA` |
| TS pins (`board_3d`, `scene`, `viewer_3d` tests) | view box `[-17.2, -15.557, 356.75, 257.915]`, `oy` 5.08, uv 0.0764 / 0.9462 / 0.1489 / 0.9256 | `[-9.15, -15.557, 348.699, 324.867]`, `oy` 5.08 (back to main), uv 0.0551 / 0.9449 / 0.3243 / 0.9409 | the picture's view box |
| `test_breadboard_svg` hole centres, rail y | | back to main (Wokwi's 12.3 ...) | the rails do not move |
| `test_breadboard_svg.test_the_bytes_are_the_ones_reviewed` | `786ef67dd615...` | `156b26f33a24...` | wires 5 and 9 bend more inside the body |
| `test_breadboard_svg.test_every_pill_finds_a_free_place_on_every_fixture` | | skips one pill, `("button-light-xiao", 7)` | pill 7 lies at y 209.4, off its wire: P2039 #2896; walk-c6 and epaper pills are checked as on main |
| `test_wire_pills` 11b.i pills of wires 7 and 8 (renamed `..._stand_turned`, it pinned `..._lie_across`) | `(False, False)` | `(True, True)` | the pills stand turned now; the test pins today's look until P2039 #2896 places them again |
| `test_wire_routing` xiao fallbacks (wire 7 test) | `{5: "", 6: "", 7: "", 8: "", 9: ""}` | `{5: "bends", 6: "", 7: "", 8: "", 9: "bends"}` | one-pass: wires 5 and 9 need more than 4 bends to stay inside |
| `test_wire_routing` states and numbers (xiao) | `20983`; `((20, 4, [], 1324), 20983)` | `23993`; `((26, 8, [5, 9], 1423), 23993)` | the same |
| `TheRailCrossingTest.TABLE` xiao | `("243f220fd6f0", (20, 0), (18, 0), 16997)` | `("d55751256f99", (26, 2), (20, 1), 9681)` | the same, with the member off and on |
| `RAIL_CROSSING_HASHES` xiao | `a10978762fb1` | `3e7ecb154eb3` | the same |
| "touches no rail keeps its bends" | equal shape for every fixture | equal shape, one explicit exception (xiao, 5): 8 bends off, 6 on | the XIAO's wire 5 takes fewer bends inside the body |
| `TheFallbackTest` walled end notes | `["wire 5 finds no way around the parts and is not drawn"]` | `["wire 9 bends more than 4 times to go around the parts and is drawn dashed, wire 5 finds no way", "around the parts and is not drawn"]` | wire 9 has an inside way on a later try and stays inside (the dashed sentence is new); wire 5 stays not drawn |
| `test_edit_layout`, `test_undo_layout_edit`, `test_breadboard_kind`, `test_wire_pills` inputs | | back to main | no move is refused |
| `test_breadboard_scene.TheUndrawnWordsTest` router | `TrackJumperRouter()` (one-pass) | the sheet's router (`TRACK_ROUTER_OF[DEFAULT_TRACK_ROUTING]`) | one-pass draws wire 9 dashed (it bends more than 4 times to stay inside), which adds a sentence the test's exact list does not hold; the sheet's router draws it solid |

## No record: the same routes as today

On a board with no record the grid, the routing and the scene are main's, and `off_board_pieces` is 0 on every join. Held by
`test_wire_routing` (the pins of `walk-c6`, `button-light`, `epaper` and `wake-button`, with no change) and by the
fingerprint of `button-light.scene.json`.

## The LED project, `off_board_pieces` per router

On `button-light-xiao`: one-pass `{5: 0, 6: 0, 7: 0, 8: 0, 9: 0}`, rail-crossing (the sheet's default) the same,
bus-together the same. Wire fallbacks (after the review fixes): one-pass `{5: bends, 9: bends}`, the other two `{5: bends}`. No move of the nine
holes is refused.

## Mutation rows

`tests/mutations/p2029-rails-inside.json`, six rows: the grid keeps its reach past the body, its low end and its high end
reach one cell past the body, the second routing never runs, the past-the-edge search runs inside every try, the count
always 0. Each was planted by hand once (edit, run the named test class, restore, `git status` clean), all six caught
(the review round planted the last three again on the reworked code: failing tests named in the report). The rail rows of
round 1 (rails_mm never read, a 0 accepted, the rails do not move, the nearer rail swapped, moves with no record, the record
says 7.6, the grid two cells before a rail's leg) are in `0888134ab` and `e26c4ffa7`, with the rail move, for P2047.
`--anchors` on every rows file is green.

## Review round (choice 3): the findings

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| R1 | the second routing widened every step and tried wide at every try, so a wire with an inside way on a later try left the body | architecture lens 1, PR refuter 1 (confirmed by a probe) | acted | `routing` widens only the steps with NO_WAY, `TrackRouting` searches past the edge only after every inside try, and the first routing stays unless the second draws a wire more; `test_a_wire_with_an_inside_way_on_a_later_try_stays_inside_in_the_second_routing`, `test_a_wire_with_no_way_inside_goes_past_the_edge_and_the_scene_counts_it` (a wall across the body: wires 6 and 9 go past the edge, counts 3 and 4) |
| R2 | the pill skip hid every pill past the body | PR lens 2, PR refuter 4 | acted | the skip is `("button-light-xiao", 7)` only, with the link |
| R3 | `..._lie_across` asserts turned | PR lens 1, PR refuter 5 | acted | renamed `..._stand_turned`; the comment and the changed table say it pins today's look until P2039 #2896 |
| R4 | "touches no rail" relaxed for every fixture | PR lens 3, PR refuter 5 | acted | `assertEqual` for all, one exception (xiao, 5) |
| R5 | the undrawn-words comment was wrong, and the router change was not in the table | PR lens 4, PR refuter 5 | acted | the comment says one-pass draws wire 9 dashed; the router change is in the changed table. The swap is still needed after R1: one-pass adds the dashed sentence for wire 9 |
| R6 | the joins row and the schema description | PR lens 5, architecture lens 5 | acted | `layout.md` joins row names `off_board_pieces`; the description says "0 when it runs inside or is not drawn" |
| R7 | the note's words are router words | PR lens 6, architecture lens 6 | acted | "wire N goes past the board's edge in K places: no room inside"; "past the edge" in the docstrings and words.md; words.md names "off-board supply" (`before_power.OFF_BOARD_SUPPLY`) as a different thing |
| R8 | "Retry" names the wide routing; `TrackGrid.reach` is `wide`; the scene repeats the inside test | architecture lens 2, 3, 4 | acted | the class is "Routing"; `TrackGrid.wide`; `wire_routing.strictly_in` (public now) is reused by `BreadboardScene.off_board_pieces` |
| R9 | the docstring was rewrapped on unrelated lines | PR lens 8 | acted | main's wrap, only the new sentences |
| R10 | findings 10 and 14 had no destination | PR lens 7 | acted | row 10 dropped because, row 14 raised to #2894 |
| R11 | which test fails for the fallback removed | PR refuter 7 | acted | rows planted again; the report names the failing lines |
| R12 | the card bodies of #2894 and #2905 should carry the key and the rail move | architecture lens 8 | rejected | dropped because #2894 holds the key in comment 7658856387 and #2905 the rail move in comment 7659827061; the bodies stay unchanged |
