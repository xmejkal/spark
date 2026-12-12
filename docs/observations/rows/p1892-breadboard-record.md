# P1892: one breadboard record that the sheet and the 3D view read: rows

Card: [P1892 #2709](https://github.com/xmejkal/spark/issues/2709), item 1 of the frozen v0.12 list "The board turns". The
plan council (the everyday lens L1 to L10, the architecture lens A1 to A8 on Opus and the refuter on Opus, with its round 2),
then the build. This file holds the acted, raised and rejected findings only. 2026-12-12.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | row 8's test fed the walker its own schema, so the row survived | plan lens L1 | acted | `test_show_layout.test_a_real_scene_with_a_thickness_of_0_breaks_the_scene_schema` checks a real scene against `SCENE_SCHEMA`; row 8, planted by hand and caught |
| 2 | the golden stop rule did not match what changes: the svg is one line in each golden | plan lens L2, refuter fix 5 | acted | a script in the builder's scratch compared every wire, pill and part group byte for byte; it stopped the build (rows 21 and 22) |
| 3 | moving the numbers on the 63-column board buys nothing | plan lens L3 | acted | the numbers move only on a board with a record; `test_board_marks.test_a_pin_the_63_column_board_keeps_its_body_and_its_numbers` pins the old place |
| 4 | the notes in the caption from the 2D sheet are a card of their own | plan lens L4 | acted | out of this card: [P2028 #2875](https://github.com/xmejkal/spark/issues/2875) |
| 5 | some TS expected values were computed, and the fixture's `view_box` x is -17.2, not 0 | plan lens L5 | acted | every TS literal is written from the rewritten fixture |
| 6 | the words do not say that the make is a stand-in | plan lens L6 | acted | the record's note and `surface.record` name the stand-in; the done sentence's new words go to the PO through spark-coordinator |
| 7 | does 8.3 include the pad | plan lens L7, the refuter | acted | the drawing's 8.3 [0.33] runs to the top of the pad strip, the pad is the 1.0 [0.04] with note 1: `physical.thickness_mm` 8.3, the note quotes both |
| 8 | the name and a cache | plan lens L8, A2 | acted | `SurfaceRecord` stays; no cache: one load a plan |
| 9 | risk 5's figure | plan lens L9 | acted | 8.66 px, 2.29 mm, in the plan |
| 10 | the reader belongs to every board of holes | architecture lens A1 | acted | `scripts/spark/layout/surface_record.py`; the perfboard moves onto it in [P2016 #2863](https://github.com/xmejkal/spark/issues/2863) |
| 11 | the project layer is missing | architecture lens A2 | acted | `planned_layout.record_of` loads with `read.built.project`; `test_surface_record.test_a_project_s_own_copy_of_another_width_changes_the_body_in_the_same_process` (377.95 px), row 4 |
| 12 | a broken shelf or project record stops every half-board build | architecture lens A3 | acted | its own code `surface_record_broken` in `layout_codes.SURFACE_RECORD_CODES`, out of `EDIT_CODES`; `test_a_broken_copy_in_the_project_stops_the_plan_with_surface_record_broken`, row 17 |
| 13 | `surface.record` gains a second meaning | architecture lens A5 | acted | one meaning, written in `surface_kind.py` (`SurfaceRef`), `breadboard_json_scene.py`, `docs/guide/agents/layout.md` and `docs/guide/words.md` |
| 14 | `BoardMarks` should not grow a fourth field | architecture lens A6 | acted | the record rides on the surface (`BreadboardSurface.record`) |
| 15 | the names `outline`, `body_mm`, the board's body and `BoardLook.outline` | architecture lens A8 | acted | `words.md` names the first three as one thing and sets `BoardLook.outline` apart |
| 16 | the outline claim of 4.15 mm is not on the drawing | plan refuter R1 | acted | gone; the note says the outline leaves out the pad, the pegs and the keys |
| 17 | the moved numbers block the straight way into rows a and j | plan refuter R2 | acted | `number_boxes()` leaves the wire obstacles; `test_wire_routing.TheNumbersInsideTheBodyTest`, row 7 |
| 18 | `parts.py --need` offers the record by its name | plan refuter R3 | acted | it does, now "[breadboard: in functions]"; `parts-match-ok` (`--match` on the golden needs) does not change |
| 19 | `not_published` | plan refuter R4 | acted | `["header"]` only |
| 20 | risk 6, wires off the body on a record board | plan round 2 | acted | the 3D session (delegated): keep today's routing area; in-body routing is [P2029 #2876](https://github.com/xmejkal/spark/issues/2876) |
| 21 | the golden compare shows no route change with the sheet's router (rail-crossing on), but pills move (xiao and xiao-library: 7, 8, 9; rebuild: 3, 5) and one caption in each | the build | acted | the 3D session (delegated) allowed them: they follow from the numbers inside the body. Every old and new value is in commit `1c39405c8` |
| 22 | the plan's two allowed route changes (step 5 and step 9 of the xiao) happen only with rail-crossing off, the router of `test_wire_routing` | the build | acted | the routing pins follow them: states 20111 -> 20983, (1344 px) -> (1324 px), hash 72fee7855f89 -> 243f220fd6f0, rail-crossing states 16161 -> 16997 |
| 23 | on button-light, pill 9 moves from y 41.5 (inside) to y -6.5 (above the body), because the row-a numbers now take its old place | the build, the look | acted | accepted by the 3D session (delegated); [P2029 #2876](https://github.com/xmejkal/spark/issues/2876) keeps pills inside. In 3D it lies on the table, half under the slab's edge from above |
| 24 | a library record of kind breadboard breaks the rules that set only the perfboard apart | the build | acted | `part_facts.BOARDS_OF_HOLES` (perfboard, breadboard), read by `skeleton()` and `test_parts.does_something_for_the_board` |
| 25 | the record says nothing of what it does | the build | acted | `"function": [{"does": "mount", "what": "breadboard"}]`, the FIT0193's shape; the owed-rows count 26 -> 27 is one more library record that owes what the FIT0193 owes |
| 26 | `board_marks` cannot import `PX_PER_MM` from `part_shape` without an import cycle | the build | acted | the constant moved to `spark.layout.surface_record`; `part_shape` keeps the name by import |
| 27 | row 17's find and row 9's find differ from the plan's text | the build | acted | the wrap reuses `surface_record.broken`, and the pills and captions read one `printed` local |
| 28 | the P1891 row "a guess fills the breadboard's unknown thickness" lost its find text | the plan | acted | removed from `p1891-scene-3d-keys.json`; rows 1 and 10 of this card take its job |
| 29 | eight rows of other cards lost their find text to this change (P1358 two, P1528 two, P1668, P1891, P953 pills, P969 gap) | `tools/mutate.py --anchors` | acted | each retargeted to the new text with the same defect; every anchor present, once |
| 30 | row 14 (a slab with no thickness) survived: the flat copy has both keys null | hand kill | acted | `viewer_3d.test.ts` "an outline with no thickness builds no slab" kills it |
| 31 | two `switch_3d` tests that the plan did not name read "Board flat." on the xiao | the build | acted | they run on the flat copy, as the named ones do; a new line says the fixture itself has no board sentence |
| 32 | every fixture's fingerprint changes | `test_screens_contract.py --write` | acted | the fingerprint reads every layer of part records, and the library holds one more |
