# P1597: the strip's sentences that misled, rows

Card: [P1597 #2273](https://github.com/xmejkal/spark/issues/2273). Built on P1593 #2272. 2026-12-04.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a kept edit where nothing moved said "Kept. This move is now the layout." beside "stayed where it was" | card | acted | the strip's word is `PREVIEW_UNCHANGED` ("Nothing changed.") when a kept edit has no changed part and no changed join; a dry run keeps its word |
| 2 | a turn in place said "moves to 18b.f, turned 180°" though the pin was in 18b.f | card | acted | `PREVIEW_TURN_IN_PLACE`, both tenses, when the part turned and the pin's hole in the scene before is the edit's hole; the sentence is the same on a perfboard |
| 3 | the old assertion `test_a_part_that_does_not_move_stays_where_it_is` pinned `KEPT + "A stayed where it was."` | build | acted | that was the defect: now `"Nothing changed. A stayed where it was."`; the dry-run and join assertions are unchanged |
| 4 | a kept clear that changed nothing still says "Put back. This is now the layout." | build | rejected | dropped because edit-layout refuses a clear with no kept edit (`no_kept_edit`), so it cannot reach the strip |
| 5 | words.md quotes none of these sentences | build | rejected | dropped because only `docs/guide/agents/layout.md` quotes them, and it is updated |
| 6 | no sentence in TypeScript | card | acted | `screens/` is unchanged |
| 7 | 5 mutation rows in `tests/mutations/p1597-strip-sentences.json` | build | acted | proven with `tools/mutate.py --anchors` |
