# P1353: one point for an end's clearance, and every crossing a pitch from every end: rows

Card: [P1353 #1940](https://github.com/xmejkal/spark/issues/1940). The plan council chose variant B (keep the legs) on
2026-11-28; the choice was delegated and is the PO's to change. This file holds the acted, raised and rejected findings
only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | Two docs went stale off the grid: `breadboard-codes.md` ("a turn at a diagonal spot is allowed") and the `is_beside_an_end` docstring ("never a diagonal") | plan council, refuter | acted | both say "on the grid" for the 4 spots and the diagonal, and the end's own column spot off the grid |
| 2 | R2's nesting limit is 3, not 4 | plan council, refuter | acted | `_no_cross_near` is two plain lines and one comprehension; `__init__` stays at depth 3 |
| 3 | Row 1's find could not exist once `_ring` returns a set; row 5's mutant also adds (0, +-2) | plan council, refuter | acted | exact code in the plan; rows use whole lines |
| 4 | With a 7x7 window, end 5's set gains (3, 0) from step 6's end | plan council, refuter | acted | the Unrouted test reads a 5x5 window |
| 5 | Done-when line 2 (a crossing stays a pitch from every end) is held only by the Unrouted test's literal sets and rows 3 to 6 | plan council, lens | acted | no behaviour test fails without the guard; no routed fixture reaches it |
| 6 | Pin XIAO wires 7 and 9 as literals | plan council, lens | rejected | dropped because P1352's PR 2 pins `expanded` per fixture and the goldens pin the paths |
| 7 | A shifted corner beside an off-grid hole is drawn at the hole's x, so a wire's own crossing 2 cells from it can lie 8.0 px from it | plan council | raised | [P1369 #1962](https://github.com/xmejkal/spark/issues/1962) |
| 8 | The module's docstring said a run "never lies within half a pitch of a rail's line" (and its second copy, "may cross but not lie along"), but `_moves` only adds BESIDE_A_LINE's cost | plan, final refuter | acted | both copies now say a run beside a rail's line costs `BESIDE_A_LINE` more |
| 9 | Wire order by float noise (8, 9, 7 on the XIAO) | plan | raised | P1352's PR 2, which pins `expanded` per fixture; the XIAO's is 22151 now (22141 on main) |
| 10 | P1350's row 4 anchored on the removed line | plan council | acted | deleted; its inverse is row 1 of `tests/mutations/p1353-off-grid-ends.json` |
| 11 | Names: one word for one thing (an end, its hole, the hole's cell, its legs) | plan council, lens | acted | the code and docs use the same words in all places |
| 12 | Keep the legs as their own named set, so they are not read as clearance | plan council, lens | acted | `_ring` holds a local `legs` with its own comment |
| 13 | `is_beside_an_end`'s new sentence said "these" with nothing before it; `breadboard-codes.md:33-34` ran past 120 | final lens | acted | the first sentence ends, the next says "the cells it is True for are"; both rewrapped under 120 |
| 14 | "each end hole" in the TrackRouting docstring | final lens | acted | now "each hole". "An end's cell" (a taken wire's end cells) and "round it" stay: they name other things, dropped because they are correct |
| 15 | Three copies of the `BoardMarks(...)` line in the tests | final lens, refuter | acted | one test helper, `_obstacles(layout, bodies)`; no assert changed |
| 16 | A `_legs(cell)` helper for the two places that build legs | final lens | rejected | dropped because the two sets differ (a search's two holes against one hole), and the helper would move row 2's anchor |
| 17 | A crossing can lie under a pitch from an end only in a tie: a hole exactly 2.4 px off its cell on both axes scores 9.6, which `< pitch` lets through, on the close try only | final refuter | raised | one line added to [P1369 #1962](https://github.com/xmejkal/spark/issues/1962); no fixture is near it (the XIAO is off by 1.6 and 1.3 px) |

## The measured choice

Each variant, with the XIAO's `expanded`:
- main: no route moves, both tests hold, 22141.
- A, the ring from the hole only: XIAO 6, 7 and 9 move, the crossing test fails (9.3 px), 21119.
- A plus the crossing guard: XIAO 6, 7 and 9 move, both tests hold, 21109.
- B, the ring from the hole plus the legs: no route moves, both tests hold, 22151.
- B plus the crossing guard (built): no route moves, both tests hold, 22151.

Done-when line 2 is held only by the Unrouted test's literal sets and rows 3 to 6. No behaviour test fails without the
guard.
