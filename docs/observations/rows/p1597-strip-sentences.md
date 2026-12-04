# P1597: the strip's sentences that misled, rows

Card: [P1597 #2273](https://github.com/xmejkal/spark/issues/2273). Built on P1593 #2272. 2026-12-04.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a kept edit where nothing moved said "Kept. This move is now the layout." beside "stayed where it was" | card | acted | the strip's word is `PREVIEW_NOTHING_MOVED` ("Nothing moved.") when a kept edit has no changed part and no changed join; a dry run keeps its word |
| 2 | a turn in place said "moves to 18b.f, turned 180°" though the pin was in 18b.f | card | acted | `PREVIEW_TURN_IN_PLACE`, both tenses, when the part turned and the pin's hole in the scene before is the edit's hole; the sentence is the same on a perfboard |
| 3 | the old assertion `test_a_part_that_does_not_move_stays_where_it_is` pinned `KEPT + "A stayed where it was."` | build | acted | that was the defect: now `"Nothing moved. A stayed where it was."`; the dry-run and join assertions are unchanged |
| 4 | a kept clear that moved nothing read "Nothing changed. LedRed5mm went back to where spark placed it." | refuter | acted | a `--clear` keeps `PREVIEW_CLEARED` ("Put back. This is now the layout."); the "nothing moved" word is for a kept edit only; test `test_a_kept_edit_that_moved_nothing_says_nothing_moved_and_a_dry_run_and_a_put_back_keep_their_words`, one row |
| 5 | words.md quotes none of these sentences | build | rejected | dropped because only `docs/guide/agents/layout.md` quotes them, and it is updated |
| 6 | no sentence in TypeScript | card | acted | `screens/` is unchanged |
| 7 | 6 mutation rows in `tests/mutations/p1597-strip-sentences.json` | build | acted | proven with `tools/mutate.py --anchors` |
| 8 | a turn in place by the pin's old name (Wokwi name) read "moves to 38b.f, turned 180°", by the new name "turns 180°, pin K stays in 38b.f" | refuter | acted | `MovePreview` compares holes in the changed row of the edited part (a hole that is the edit's hole before and after), never pin names; `_pin_hole` and `in_place` are gone; test with the old name `C` |
| 9 | "Nothing changed." is untrue after a write that keeps an edit (the record holds it, history.undo is 1) | refuter | acted | the word is `PREVIEW_NOTHING_MOVED` ("Nothing moved."); tests, rows and `layout.md` follow |
| 10 | the P1593 row "the sentence leaves out the move itself" anchored `self._own(parts, joins, rows, now)`, which row 8 renamed | hook | acted | re-anchored to `changed` in `p1593-strip-words.json`; same mutant, same test |
