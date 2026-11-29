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
| 8 | the design's `differences(points)`, the scene's `_joined_groups` (:306) and the missing `ConnectedGroups.net_of` (:231) differ from the code | plan council (refuter, lens) | raised | PR 7, which brings `Footprint.contacts`. Until then the perfboard path must not copy the unnamed-pin rule: `DrawnNets` keeps it |
