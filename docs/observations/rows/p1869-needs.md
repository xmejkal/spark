# P1869: the needs screen says To get, and free means one thing (PR 2): rows

Card: [P1869 #2678](https://github.com/xmejkal/spark/issues/2678). Plan `p1869-drawer-held-and-counts.md`, with the refuter's fixes.
This file holds the acted, raised and rejected findings only (rules.md).

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the drawer said "19 free" and the needs screen "20 of 20 free" for one bag | dry run 2026-12-10, gap 4 | acted | `drawer.counts` has one meaning, held by no project; the needs screen adds "1 held by this project" |
| 2 | a held part at 0 showed "0 of 0 free" and "Picked for board" | dry run, gap 3 | acted | `to_get` on a picked candidate, a "To get" pill, no free pill at an owned of 0 |
| 3 | `test_flow.test_a_part_held_by_another_project_and_by_this_one_is_counted_as_refused` pinned "too few free" under the old rule | the build | acted | the plan's risk named this edge; the assert says "none free" (free 0 of 2 with both pieces held), by the decided rule |
| 4 | the `--match` help says nothing of `free`, and its copies (describe golden, json.md, design-basis, web-tools.json) would all move | the build | rejected | dropped because no help line was wrong; `--drawer`'s help already says `free` |
| 5 | the drawer's "the step between rows" (gap 5) | refuter fix 8 | raised | goes to card P1854 #2657, the page polish card |
