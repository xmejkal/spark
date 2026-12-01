# Spike: two faces, several boards and 3D: rows

Card: [P1497 #2128](https://github.com/xmejkal/spark/issues/2128), an Idea until a card in flight finishes. The finding is
[finding.md](../../discovery/2026-12-01-faces-boards-3d/finding.md). One refuter (Opus) reviewed it on 2026-12-01.
This file holds the acted, raised and rejected findings of that review.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | The height names contradict P1197's Q14 (`z_max_mm`, `z_min_mm`, a socket height apart) | refuter | acted | the table in section 3 and section 4 use P1197's names |
| 2 | Section 7 names built PRs (8, 11) and misses PR 19, "The perfboard's two faces" | refuter | acted | section 7, steps 2 and 3 |
| 3 | No rule says when a hole claim meets a cover claim, and `holes[].taken_by` holds one object | refuter | acted | section 3: the third rule and `holes[].covers`, a key added in schema 1 |
| 4 | The setting names use dots, but P1352's design writes them with hyphens | refuter | acted | section 4: `perfboard-join-faces`, `perfboard-part-faces` |
| 5 | ViewerPerfboard is not in the tree, D13 is misread, the Q13 date is not in the tree, the App is about 14 KB | refuter | acted | sections 1, 2, 5 and 6 |
| 6 | Six line numbers are off | refuter | acted | section 2 |
| 7 | The connector between two surfaces is open in P1367, not settled | refuter | acted | the `Join` row of section 4 |
| 8 | The no-crossing claim holds only for trails along the grid | refuter | acted | section 1 cites P1352's "never diagonally" |
| 9 | None of the six outside sources were fetched to check them | refuter | rejected | dropped because the finding marks them as read from search summaries, and no fact here enters a record |
