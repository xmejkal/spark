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
| 7 | A shifted corner beside an off-grid hole is drawn at the hole's x, so a wire's own crossing 2 cells from it can lie 8.0 px from it | plan council | raised | a one-line card under P953's epic, filed by spark-main |
| 8 | The module's docstring says a run "never lies within half a pitch of a rail's line", but `_moves` only adds BESIDE_A_LINE's cost | plan | raised | a one-line card, filed by spark-main |
| 9 | Wire order by float noise (8, 9, 7 on the XIAO) | plan | raised | P1352's PR 2, which pins `expanded` per fixture; the XIAO's is 22151 now (22141 on main) |
| 10 | P1350's row 4 anchored on the removed line | plan council | acted | deleted; its inverse is row 1 of `tests/mutations/p1353-off-grid-ends.json` |

## The measured choice

| variant | routes that move | crossing test | beside test | XIAO expanded |
| --- | --- | --- | --- | --- |
| main | none | holds | holds | 22141 |
| A: ring from the hole only | XIAO 6, 7, 9 | fails (9.3 px) | holds | 21119 |
| A plus the crossing guard | XIAO 6, 7, 9 | holds | holds | 21109 |
| B: ring from the hole plus the legs | none | holds | holds | 22151 |
| B plus the crossing guard (built) | none | holds | holds | 22151 |

Done-when line 2 is held only by the Unrouted test's literal sets and rows 3 to 6. No behaviour test fails without the
guard.
