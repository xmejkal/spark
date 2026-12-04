# P1587: the member bus-together of breadboard-track-routing: rows

Card: [P1587 #2254](https://github.com/xmejkal/spark/issues/2254). The plan was checked by a plan council (an
everyday-model lens and a refuter on Opus), whose Council section overrides the plan's text: pins as floors, the real
project checked within a range, the four readings named and tested, walk-c6 pinned too, `TRACK_ROUTER_OF`, the words
rows, the members-named-everywhere test, the moved mutation anchors, no home path committed. This file holds the acted,
raised and rejected findings only. 2026-12-04.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | pin the fixtures as floors, never exact numbers | council | acted | `TheBusTogetherFixturesTest`: no search cut short, no wire undrawn, no more dashed wires than rail-crossing, more bus wire beside a mate, on the epaper and walk-c6; the three no-bus fixtures keep rail-crossing's hash |
| 2 | the four readings are named and each is pinned by a `_moves` test | council | acted | the docstring of `TrackRouting._together`; `TheBusCostsTest` (beside = same bus, same axis, 2 cells across; the first wire pays on every cell; the box edge counts; the start legs and the goal move pay) |
| 3 | one table `TRACK_ROUTER_OF` replaces the comparison with `RAIL_CROSSING` | council | acted | `planned_layout.py`; `TRACK_ROUTINGS = tuple(TRACK_ROUTER_OF)` |
| 4 | a pull-up resistor in a module's row leaves the bus, and a jumper of role unknown never joins one | council | acted | `TheBusFinderTest` |
| 5 | every member is named in the means, the help, the agents' page and the MCP enum and README | council | acted | `test_every_member_is_named_in_the_means_the_help_and_the_agents_page` and `test_every_track_routing_member_is_in_the_listed_enum_and_in_the_readme` |
| 6 | the plan's mutation row 6 (`TrackWeights` defaulting to 4 and 6) fails the one-pass and rail-crossing hashes | build | acted | it cannot: with no finder given, no search has a bus and the two weights never apply. The `_asdict` pin of `TheWeightsTest` catches it, and the row names that test |
| 7 | the plan says the anchors of p1559-s2 rows 10, 13 and 14 and p1356 row 4 move | build | acted | `tools/mutate.py --anchors` refused five rows: p1350 two (`2.5, 5.8, 80000)`), p1351 one (`5.8, 80000)`), p1559-s2 two (`routing()` and `scene_maker_for`'s `rail_crossing=`). Each keeps its intent on the new text; p1356 row 4 was not refused |
| 8 | the tests were written after the code for steps 3 and 5, not before | build | raised | the red-first order held for steps 0, 1, 2; for 3 and 5 the code came first and the rows prove the tests: all 15 rows are CAUGHT by hand (below). Dropped because the rows are the proof and the order cannot be redone |
| 9 | `tools/mutate.py --copy` on the new table runs the whole suite first (28 minutes and more on a loaded Mac) | build | raised | dropped because the rows were run by hand against the test each names, in the worktree, one at a time, and the sweep runs them in its tiers |
| 10 | the spike's states for the best row (179154) differ from the build's (184764) on the same picture | build | raised | dropped because the SVG of the build is byte for byte the spike's best picture and its rail-crossing row has the same 234917 states; only the states of the bus-together run differ, and no test pins them (the council: never the exact state count) |

## The p934 numbers (his real project's copy, the store read only, 2026-12-04)

Measured on a copy of `p934-epaper` on the branch, through `layout.py show --svg --json`. Columns: dashed wires, bends
in all, most bends on one wire, px of bus wire beside a mate of all bus wire px, states, searches cut short, wires undrawn.
The bus is steps 5, 6, 9, 10, 11 and 12 (six signal wires between the board and the display).

```
member                       dashed            bends  most  beside a mate            states  cut short  undrawn
rail-crossing (the default)  4 (5, 6, 9, 10)   48     8     2150 of 4099 px, 52%     234917  0          none
one-pass                     4 (5, 6, 9, 10)   52     8     2150 of 4099 px, 52%     233402  0          none
bus-together                 3 (6, 9, 10)      46     8     2376 of 3245 px, 73%     184764  0          none
```

The Council's range holds: dashed at most 3, bends at most 48, the share at least 65%. The rail-crossing and one-pass SVGs
of the branch are byte for byte the SVGs of main 7ce855ab. The bus-together and rail-crossing SVGs are byte for byte the
spike's best and today pictures.

## Changed assertions (old, new)

- `tests/test_wire_routing.py`, `TheWeightsTest.test_each_default_is_today_s_number`: the `_asdict` gained `"bus_together": 0, "power_away": 0` (the two new fields, 0 by default); no value changed.
- `tests/test_wire_routing.py`, `TheRailCrossingTest.test_with_the_member_on_every_wire_keeps_the_rules`: it now loops over the rail-crossing routings and the bus-together routings; every assertion stays.
- `tests/test_show_layout.py`, `TheTrackRoutingTest.test_the_kind_declares_the_setting_with_its_members_and_the_default_rail_crossing`: the members `("one-pass", "rail-crossing")` became `("one-pass", "rail-crossing", "bus-together")`; the default stays.
- `tests/test_show_layout.py`, `TheTrackRoutingTest.test_a_member_that_is_none_is_refused_with_the_...`: the fix `"give --track-routing one of: one-pass, rail-crossing"` gained `, bus-together`, and the test is renamed from "two names" to "three names".
- `tests/mutations/p1350-end-clearance.json` (2 rows), `p1351-estimate.json` (1), `p1559-s2-rail-crossing.json` (2): the `find` and `replace` follow the new text of one line, with the same defect.
- No assertion was weakened. `docs/guide/map.md` is regenerated.
