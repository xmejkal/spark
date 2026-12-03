# Spike: two faces, several boards and 3D: rows

Card: [P1497 #2128](https://github.com/xmejkal/spark/issues/2128), an Idea until a card in flight finishes. The finding is
[finding.md](../../discovery/2026-12-01-faces-boards-3d/finding.md). One refuter (Opus) reviewed it on 2026-12-01, and a second on 2026-12-03 against main at 424ddd3e (rows 10 to 17).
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
| 10 | Section 2 and section 3's baseline say one ledger holds body holes on both faces and goldens stay byte for byte, but the perfboard's ledger holds pin pads only (`perfboard_planner.py:138`) and `Trail.under` records the body a trail passes under | refuter (Opus, 2026-12-03) | acted | section 2 (two ledgers, two uses) and section 3 (the baseline by kind, `Trail.under` read as the cover claim) |
| 11 | Turn over is called design-only, but main has "face (of a perfboard)", "face box" and "chosen face" in words.md, `BoardFace` and `screens/src/faces.ts`; step 7.1 asks for a face row | refuter (Opus, 2026-12-03) | acted | section 2, section 5 and step 1 of section 7: they cite the built parts, and the face row is dropped |
| 12 | "A stated default height marked as a guess" contradicts D13 and the P1551 finding's "height not checked" | refuter (Opus, 2026-12-03) | acted | section 6 and section 8: refuse and ask, as D13 says |
| 13 | `viewer.renderer: svg | 3d` breaks the hyphen rule | refuter (Opus, 2026-12-03) | acted | section 6 names `export-forms` with `viewer` and decision 13 (three.js) from docs/guide/3d-and-space.md |
| 14 | The cover claim and "height band" are not related to P1551's `SurfaceLimits`, ledger seam and "height zone" | refuter (Opus, 2026-12-03) | acted | one paragraph in section 3: a band belongs to a part, a zone to a space, and they meet in `SurfaceLimitsMaker` |
| 15 | The first PR that writes a perfboard entry is not named | refuter (Opus, 2026-12-03) | acted | step 2 of section 7 names P1527 #2172, slice 1, PR #2229 |
| 16 | Line numbers drifted (surface_kind.py, joins.py, layout.md, the App's size) | refuter (Opus, 2026-12-03) | acted | re-read on main at 424ddd3e: `:13`, `:14`, `:83`, `:84`, joins `:5` to `:15` and `:26`, layout.md `:25`, 17,458 bytes |
| 17 | The follow-up cards of section 7 are not marked | refuter (Opus, 2026-12-03) | acted | each is "to file" in section 7; spark-main files them after the merge |
