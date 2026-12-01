# P1502 S3b: the jumper fallback on the perfboard: rows

Card: [P1502 #2136](https://github.com/xmejkal/spark/issues/2136). The plan (Opus) is in the store's
`plans/p1502-s3b-jumper-fallback.md`, with the PO's choice B and its Council section. The mutation table is
`tests/mutations/p1502-jumper-fallback.json` (9 rows).

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `JumperFallback` gives one `jumper` on the nearest pair of pin joints, never on a trail's pad | plan, step 1 | acted | `TheJumperFallbackTest` (six tests: nearest pair, a held trail pad nearer is not taken, the nearer leg of a contact, a tie takes the smaller cells, the ledger unchanged, the same answer) |
| 2 | the contract holds for the fallback | plan, step 2 | acted | `PERFBOARD_MEMBERS` gains the router with `JumperFallback()` on a walled perfboard case; every shared clause passes |
| 3 | assertions replaced: `TheCrowdedBoardTest` | plan, step 3 | acted | old: exit 1, one `no_trail` on "TactileButton A", 4 joins, 4 parts. New (`test_a_connection_with_no_way_is_a_jumper_and_the_check_passes`): exit 0, status `ok`, no problem, 5 joins, 4 parts, the last join a `jumper` on pads a25 and j18 for the ends "TactileButton A" and "board D3", step 10, with its words. A change of behaviour that the plan names, not a test bent to pass |
| 4 | `no_trail` is pruned (choice C) | plan, step 4, council 1 and 2 | acted | `NO_TRAIL` and its mapping gone, the `NOT_JOINED` import gone, `findings` writes `found.code`, the docstrings of `perfboard_kind.py`, `test_perfboard_kind.py`, `commands/build.md` reworded; row 10 of `p1501-solder-trails.json` dropped (that table has 10 rows now) |
| 5 | the front view draws a jumper faint and dashed like a trail, in its own colour (the PO's choice B) | plan, the PO's choice B | acted | `g.jumper[data-step]`, the palette's blue wire `#1668c7`, the trails' width, dash and opacity 0.85, after the trails and under the parts; `TheJumpersTest`. The argument `trails` of `SvgPerfboardDiagram.text` is `joins` (council 4). The colour is the palette's blue wire (finding 3) |
| 6 | the two projects need no jumper; their scene fixtures keep their bytes | plan, step 6 | acted | `test_neither_project_needs_a_jumper`; `tests/test_screens_contract.py` without `--write` passes, no fixture changed |
| 7 | the tie-break is one tuple key; `OrderRun._point` calls `end_nodes` (the router's pad lookup), the method `_nodes` is gone | council 6 and 7 | acted | `trail_router.py` |
| 8 | docs: help, `layout.md`, `words.md` (a jumper row, "a jumper" out of the trail row's "not" column), `patterns-and-names.md` (the S3b clause and the `no_trail` sentence replaced), `commands/build.md` | plan, council 1, 3 and 5 | acted | the README table and `tools/journey.py` need no change |
| 9 | the 9 rows are proven | the build | acted | `tools/mutate.py --anchors tests/mutations/*.json`: every anchor present, once. Each row applied by hand and its named test run: all 9 red, each file restored |
| 10 | a look at the crowded board's page in Chrome | plan, step 6 | raised | done by spark-artifact's Chrome look, which gave rows 16 and 20 |
| 11 | the viewer test (TypeScript) was not run | plan, step 6 | raised | dropped because the viewer and its fixtures did not change; the Python contract test over the fixtures passes |
| 12 | a person's soldering of a second wire on one joint is not checked | plan, risks | raised | dropped because the plan accepts it; the step says "the joint" plainly |
| 13 | S4 draws the back face; the jumper is drawn through the front face until then | plan | raised | S4 (the back face) is its own slice: fixed there |
| 14 | a duplicate jumper when two ends of one contact are walled in | refuter, should (a bug) | acted | `OrderRun._point` keeps the pads of an end left open and skips a later end whose node touches them; `test_two_ends_of_one_walled_in_contact_get_one_jumper`, mutation row 9 |
| 15 | the open end's cell in the tie key had no test | refuter, should | acted | `test_a_tie_between_two_legs_of_the_open_end_takes_the_smaller_cell`, mutation row 8 |
| 16 | the jumper colour | the canvas's PbMvp, Chrome look | acted | the blue of `palette.wires` in `data/breadboards.json` (`#1668c7`), read through `BoardPalette`, no hex in the code |
| 17 | `end_nodes` said to be shared by the router and the fallback | lens | acted | `patterns-and-names.md` and row 7 say it is the router's pad lookup |
| 18 | the `no_trail` clause in `patterns-and-names.md` | lens | acted | the sentence ends at "so no connection stays open" |
| 19 | `_join_words(self, trail)` and its loop variable | lens | acted | renamed `join`; `self.trails` keeps its name, with a comment that it holds joins |
| 20 | two gaps for S4: a jumper end under a module, and arc against line | spark-artifact's Chrome look | raised | filed as a comment on P1385 #1989 |
