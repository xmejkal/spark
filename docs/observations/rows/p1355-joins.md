# P1355: the joins and the same-pins check: rows

Card: [P1355 #1944](https://github.com/xmejkal/spark/issues/1944). The plan was written by the plan writer (Opus) and
revised after the plan council (the everyday lens and the refuter). This file holds the acted, raised and rejected
findings only. 2026-11-29.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the brief's wiring_steps.py:318-323 is `find` alone, and the union-find is :316-330 | plan check | acted | S1 replaces the whole span with `DisjointSets` |
| 2 | the base held a stray `-E` file | plan council (lens, refuter) | acted | fb0b6e05 removed it; the base is main after P1378 |
| 3 | "the three-hole test fails on main" is no proof, the module does not exist there | plan council (lens) | rejected | the plan never says it; mutation row N1 is the proof |
| 4 | a test for N6 (a trace of three members) | plan council (lens) | rejected | tests/test_breadboard.py:352-364 (a trace of 5 members) catches it |
| 5 | `drawing_match.py`'s `DrawingDiffersResult` docstring named the old `CODES` | plan council (refuter) | acted | it names `layout_codes.CODES` |
| 6 | `TABLES_OUTSIDE_THE_SCAN`'s comment named only the flow | plan council (refuter) | acted | the comment names the layout area |
| 7 | AGENTS.md:40 lacks the joins | plan council (refuter) | acted | one line in the code-structure paragraph, named in the PR |
| 8 | the design's `differences(points)`, the scene's `_joined_groups` (:306) and the missing `ConnectedGroups.net_of` (:231) differ from the code | plan council (refuter, lens) | raised | the design's PR 8 (P1237 #1790 PR 1), which brings `Footprint.contacts`. Until then the perfboard path must not copy the unnamed-pin rule: `DrawnNets` keeps it |
| 9 | F2: `DrawnNets.differences` must keep its NotDrawnError sentence | plan council (refuter) | acted | drawing_match.py:52-53 keeps it |
| 10 | the design's "8 rows" against the plan's 7 moved rows | plan council (lens #3) | acted | a note: the 8 include row 13, which stays on drawing_match.py |
| 11 | `parent\[` is a brittle regex for the one-union-find test | plan council (lens #9) | rejected | rejected in part: it does not match `parents[`; the test stays |
| 12 | the raised row named PR 7 for `Footprint.contacts`; it is the design's PR 8 | final review (lens 1, refuter) | acted | fixed in row 8 |
| 13 | the rows file lacked F2, #3 and #9 | final review (lens 2, refuter) | acted | rows 9 to 11 |
| 14 | scripts.md lines of 200+ characters, and a cut clause | final review (lens 3) | rejected | dropped because 113 of the base's 308 lines already exceed 120, and wrapping breaks the 308-line budget; `Join` and words.md carry the clause |
| 15 | "net" means a union-find set in drawing_match.py and scripts.md | final review (lens 4) | acted | both say "set" |
| 16 | p279 row 2 still names `net_of` | final review (lens 5) | acted | renamed to `DisjointSets.find` |
| 17 | `layout/__init__.py:4` and AGENTS.md:40 pass 120 characters | final review (lens 6, refuter) | acted | both rewrapped |
| 18 | the local `contacts` holds (part, pins) pairs, `ConnectedGroups` reads lists of holes | final review (lens 7) | acted | renamed `joined`; row N5 re-anchored |
