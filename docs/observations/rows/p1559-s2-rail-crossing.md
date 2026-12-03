# P1559 stage 2: a wire to a rail may pass straight over the other rail's hole: rows

Card: [P1559 #2219](https://github.com/xmejkal/spark/issues/2219). The plan was checked by one refuter on Opus, whose
verdict was build after changes; the plan's Council section decided the rows 1 to 6 on the PO's delegation (his to change).
Rows 7 on are the build's. This file holds the acted, raised and rejected findings only. 2026-12-03.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | "not in rings of another jumper" refuses nothing, because `_ring` leaves out the hole's own cell | refuter | acted | `TrackRouting.ends` holds the cell of every jumper's hole, and `_passes_over` refuses it; the unit test `test_open_refuses_the_hole_when_another_wire_ends_on_it` calls `_open` directly, and two mutation rows kill dropping it |
| 2 | a part's pin is never on a rail (`pin_holes`), so no part-pin check | refuter | acted | no pin check is written; a body that covers a rail hole is kept out by `grid.blocked` |
| 3 | the setting is named `track-routing`, the flag `--track-routing`, the key `breadboard-track-routing` | refuter | acted | `Setting("track-routing", ...)` in `breadboard_kind.py`, as perfboard's `trail-spacing` |
| 4 | the flag does not reach the sheet | refuter | acted | `--help`, `docs/guide/agents/layout.md` and the setting's `means` say that breadboard.svg and the Wokwi diagram keep the default until it switches; the sheet's `SCENE_MAKER` is `scene_maker_for(DEFAULT_TRACK_ROUTING)` |
| 5 | the scene names the holes a wire passes over | refuter | acted | The PO chose no mark (2026-12-03), so the scene's `passes_over` key, its schema entry, its code and `JumperPath.passes_over` are all dropped: no reader needs them |
| 6 | the default switch (step 6) and the pictures (step 5) are not this build | refuter | acted | the PO said yes, default, no mark (2026-12-03): step 6 is in this PR, no gap mark is drawn |
| 7 | the XIAO's states fall 20% with the member on, so "about the same" is a bound of 5% more, not 5% either way | build | acted | `test_the_states_rise_by_no_more_than_5_percent`; the measured states are pinned beside it |
| 8 | the XIAO's signal wire 5 moves with the member on (a tie in the search), with the same bends | build | acted | `test_a_wire_that_touches_no_rail_keeps_its_bends_with_the_member_on` compares bends and dashes, not points |
| 9 | the new `track_routing` argument changes the MCP tool list of edit-layout | build | acted | `tests/test_mcp_server.py` lists `track_routing` among its properties: one changed assertion (below), no other weakened |
| 10 | `CountingTrackJumperRouter` of test_breadboard_scene.py does not call `super().__init__` | build | acted | `TrackJumperRouter.rail_crossing` is a class attribute (False) too, so the subclass works and no test changes |
| 11 | the breadboard had no setting, and a test pinned `settings == ()` | build | acted | `tests/test_perfboard_kind.py` now pins the breadboard's one setting name: one changed assertion (below) |
| 12 | a wire with a Wokwi half board's rail holes off the column | plan risk | rejected | dropped because the walk's real fixture (the half board) was measured: wire 8 passes over `bp.7` and has 0 bends; the full-size board's rail holes are on the column by construction |
| 13 | the mutation row "a hole of the goal's own rail is open" survives | build | rejected | dropped because it is equivalent: a rail has one hole per column, so the only own-rail hole in the goal's column is the goal, a held end that `ends` already refuses; the test `test_open_refuses_a_hole_of_the_goal_s_own_rail` stays |
| 14 | `_passes_over` read only the search's goal, so a wire listed rail-first fell back to one-pass (walk 50 to 58, epaper 48 to 52) | review refuter | acted | the rule reads both ends of the search (the one that is a rail hole, in its column); `test_ends_listed_the_other_way_round_pass_over_the_hole_all_the_same` |
| 15 | `JumperPath.passes_over` has no reader outside tests | review | acted | dropped, with its tests' use (they now find the holes a wire touches by geometry) |
| 16 | docstrings: drawing.py's pipeline comment, TheRailCrossingTest's "off by default", a long line | review | acted | fixed |

Changed assertions (old, new):

- `tests/test_perfboard_kind.py`, `test_the_kind_declares_the_setting...`: `SURFACE_KINDS["breadboard"].settings == ()` became `[one.name for one in ...settings] == ["track-routing"]`: the breadboard now has the setting the plan adds.
- `tests/test_mcp_server.py`, `test_edit_layout_is_listed_...`: the list of edit-layout's properties gained `"track_routing"`: the flag is built from the kind's setting, so the MCP tool follows.
- `tests/test_wire_routing.py`: the call `TrackJumperRouter.routing(layout, obstacles)` became `TrackJumperRouter().routing(layout, obstacles)` at the 2 call sites the plan names (the method is an instance method now).

Step 6 (the PO's decision, 2026-12-03: "Yes, default, no mark"): `DEFAULT_TRACK_ROUTING` is `rail-crossing`; `one-pass` stays as a member.

- Goldens: `tests/golden-breadboard/breadboard-ok-{c6,firebeetle-edit,firebeetle,module,rebuild,xiao}.txt` each change in one line, the wire paths in breadboard.svg (xiao's svg height 269.1 to 260.8); no hole, no step text and no Wokwi line moves.
- `screens/tests/fixtures/button-light{,-xiao}.scene.json`, `screens/schema/scene-1.json`, `docs/guide/map.md`: regenerated.
- `screens/tests/scene.test.ts`: the xiao's view_box height 269.1 became 260.8 (the picture is shorter, its wires have fewer bends).
- `tests/test_show_layout.py`: the TheTrackRoutingTest tests follow the new default (old: default one-pass, `--track-routing rail-crossing` adds `passes_over`; new: default rail-crossing, `--track-routing one-pass` is the way back, no `passes_over` anywhere). The bends and states tests of `test_wire_routing.py` pin `TrackJumperRouter()` alone, which stays one-pass: no number changed there.
- Review: no assertion was replaced. The one-pass pins stay and the rail-crossing numbers sit beside them in `TheRailCrossingTest.TABLE`; the class default of `TrackJumperRouter()` stays one-pass as a test convenience, and every user path goes through `scene_maker_for`.
