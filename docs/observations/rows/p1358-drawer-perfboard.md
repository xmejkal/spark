# P1358: a perfboard with no record gets one that fact-set fills: rows

Card: [P1358 #1948](https://github.com/xmejkal/spark/issues/1948). The plan writer (Opus) wrote the plan, and the
refuter (Opus) checked it. Rows 1 to 5 are the plan refuter's fixes, rows 6 and 7 come from the build, and rows 8 on
come from the review of the branch (lenses 1 to 6, the refuter 1 to 7). All rows are from 2026-12-09. This file holds the
acted, raised and rejected findings only (a dropped one is rejected, with its reason).

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the hole facts nest in the fact write: `facts` holds `hole_pitch_mm` and `holes`; sibling keys are `bad_argument` | plan refuter | acted | test A and the docs example write them under `facts` |
| 2 | a person must reach the route | plan refuter | acted | `commands/build.md` names the recipe and `--skeleton` joins its allowed tools |
| 3 | the word "perfboard" needs one home | plan refuter | acted | `part_facts.PERFBOARD`; `perfboard_kind.NAME` imports it, so test B has no string match |
| 4 | the `no_hole_facts` next step must say the facts sit under `facts` | plan refuter | acted | `perfboard_codes.NO_HOLE_FACTS` says both are under "facts" in the payload |
| 5 | the route narrows the card: no layout code reads the drawer, and "cut smaller, never bigger" is unchecked | plan refuter | acted | spark-main retitled the card; "cut smaller, never bigger" is [P1788 #2548](https://github.com/xmejkal/spark/issues/2548); the PR body says it |
| 6 | the plan's mutation row 2 (`BOARDS_OF_HOLES = ("perf-board",)`) no longer exists after fix 3 | builder | acted | row 2 mutates `PERFBOARD`; test A kills it (test B follows the constant) |
| 7 | the recipe's `--drawer-set` step needs `--drawer-set` in build.md's allowed tools | builder | acted | added beside `--skeleton` |
| 8 | the drawer step is refused for a new entry ("a new entry needs a label") | lens | acted | the docs example and build.md give a `label`; the docs say this step makes the drawer show the record |
| 9 | drawer-set copies the record to the shelf; later project edits do not reach the copy | refuter 7 | acted | one sentence in `layout.md` and `build.md` |
| 10 | the docs' drawer step is not proved by a test | lens 3, refuter 4 | acted | test A runs `--drawer-set` with a labelled new entry |
| 11 | "five commands" counts four steps | lens | acted | "four steps" |
| 12 | row 2's name claims test B kills it, and row 3's find may be a KeyError | lens | acted | row 2 says test A only; `unused_pins` is a key of the skeleton, so row 3 is killed by an assertion |
| 13 | `BOARDS_OF_HOLES` is a one-member tuple used once | lens 5 | acted | replaced by `kind == PERFBOARD`; row 1's find follows |
| 14 | the refuter's findings 1 to 4 against the route | refuter | rejected | refuted: each was checked against the code and the chain works end to end (test A); no change |
