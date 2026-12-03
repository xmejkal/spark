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
| 5 | the scene names the holes a wire passes over | refuter | acted | `JumperPath.passes_over`, and a join's optional `passes_over` in show-layout's scene with `--svg` (absent for the default, so no golden moves); the mark's look is the UX lens's and the PO's |
| 6 | the default switch (step 6) and the pictures (step 5) are not this build | refuter | raised | step 6 waits for the PO's yes: a card step, not this PR; step 5's gap mark goes to spark-artifact; the builder wrote the scenes for the PO's pictures outside the repo |
| 7 | the XIAO's states fall 20% with the member on, so "about the same" is a bound of 5% more, not 5% either way | build | acted | `test_the_states_rise_by_no_more_than_5_percent`; the measured states are pinned beside it |
| 8 | the XIAO's signal wire 5 moves with the member on (a tie in the search), with the same bends | build | acted | `test_a_wire_that_touches_no_rail_keeps_its_bends_with_the_member_on` compares bends and dashes, not points |
| 9 | the new `track_routing` argument changes the MCP tool list of edit-layout | build | acted | `tests/test_mcp_server.py` lists `track_routing` among its properties: one changed assertion (below), no other weakened |
| 10 | `CountingTrackJumperRouter` of test_breadboard_scene.py does not call `super().__init__` | build | acted | `TrackJumperRouter.rail_crossing` is a class attribute (False) too, so the subclass works and no test changes |
| 11 | the breadboard had no setting, and a test pinned `settings == ()` | build | acted | `tests/test_perfboard_kind.py` now pins the breadboard's one setting name: one changed assertion (below) |
| 12 | a wire with a Wokwi half board's rail holes off the column | plan risk | rejected | dropped because the walk's real fixture (the half board) was measured: wire 8 passes over `bp.7` and has 0 bends; the full-size board's rail holes are on the column by construction |

Changed assertions (old, new):

- `tests/test_perfboard_kind.py`, `test_the_kind_declares_the_setting...`: `SURFACE_KINDS["breadboard"].settings == ()` became `[one.name for one in ...settings] == ["track-routing"]`: the breadboard now has the setting the plan adds.
- `tests/test_mcp_server.py`, `test_edit_layout_is_listed_...`: the list of edit-layout's properties gained `"track_routing"`: the flag is built from the kind's setting, so the MCP tool follows.
- `tests/test_wire_routing.py`: the call `TrackJumperRouter.routing(layout, obstacles)` became `TrackJumperRouter().routing(layout, obstacles)` at the 2 call sites the plan names (the method is an instance method now).
