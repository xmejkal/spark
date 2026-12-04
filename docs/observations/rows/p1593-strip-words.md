# P1593: the strip's own sentence rows

Card: [P1593 #2266](https://github.com/xmejkal/spark/issues/2266). Found by spark-artifact's run of the App on a copy of a real project (4 Dec). 2026-12-04.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the strip read edit-layout's `tell`, written for Claude ("Keep ...", "I kept ...", "turned 90") | card | acted | `MovePreview._sentence` writes the person's sentence from the edit and the tagged parts and joins; templates `PREVIEW_*` in `layout_codes.py`; `of()` has no `tell` parameter any more; the tell for Claude is unchanged |
| 2 | no sentence in TypeScript: `screen.ts` already shows `preview.words` | card | acted | `screens/` is unchanged, so `viewer.html` is not rebuilt |
| 3 | four old assertions pinned the strip as word + `tell`, which was the defect | build | acted | `test_a_dry_run_says...` and `test_the_strip_is_its_word_and_the_edit_s_own_tell...` (renamed `...the_sentence_for_the_person...`), and the two in `TheStoryTest` that joined `data.tell` to the word; each now pins the new sentence in full, and the story tests also assert the tell is not in the strip |
| 4 | the look in the App on a copy of a real project | card | raised | not done by this builder (no host here); destination: spark-artifact |
| 5 | 22 mutation rows (after the review fixes; 11 before) in `tests/mutations/p1593-strip-words.json`: anchors proven, and each run by hand against `tests.test_move_preview`, all caught | build | acted | hand run |
| 6 | the P1504 row "the strip leaves out the edit's own tell" asserted the defect and its code is gone | hook | acted | removed from `p1504-move-preview.json` (21 rows left); the put-back row now names the renamed test |
| 7 | the look in the App on a copy of a real project, at 90e03ccb | spark-artifact | acted | passed (recorded as told by spark-main) |
| 8 | the refuter: "turned 90" read the turn the part ends at, so a part that already stood at 90 was said to turn | refuter | fixed | "turned N°" only when the moved part's own `turned` in `data.preview.parts` is true (a turn to 0 too); the golden story now says no turn, and the docs example follows; tests `test_a_turn_the_part_keeps_is_not_a_turn_and_a_turn_to_0_is`, two rows |
| 9 | the refuter: an edit to the place a part already has gave "moves to" | refuter | fixed | "A stays where it is." (a join too); test and two rows |
| 10 | the refuter: a perfboard's joins are trails, not jumpers | refuter | fixed | `SurfaceKind.join_noun` ("jumper"), `PerfboardSurfaceKind.join_noun` ("trail"), passed to `MovePreview` by edit-layout; tests on a real perfboard move and the kinds, two rows |
| 11 | the viewer's fixture and check still held Claude's "Keep TactileButton..." | refuter | fixed | `edit-layout-move-preview.answer.json` has the new words (marks unchanged), `preview_marks.test.ts` pins them; bun test 222 pass; no `screens/src` source changed, so no rebuild |
| 12 | "moves to 16t.e" left out which leg | refuter | fixed | "TactileButton, pin A, moves to 16t.e" when the edit names a pin |
| 13 | spark words in the put-back ("spark's place"), and the parts that follow a put-back read as going back | refuter | fixed | "goes back to where spark placed it", "Every move goes back ...", and "also move to fit" after a put-back |
| 14 | a clear of one part counts the rewired joins, a clear of everything does not | refuter | acted | kept on purpose (everything put back leaves no join to follow); pinned by `test_a_clear_of_one_part_counts_the_joins_that_follow_...`, one comment line in `_followers` |
| 15 | "moves to a and b", and a join given with one end read "The jumper x1" | refuter | fixed | "moves to holes a and b"; both ends come from the record's changed row, and a one-end join with no row reads "The jumper at x1"; tests |
| 16 | a real `--join` move and a real turn through the CLI were refused, so the refuter did not see them | refuter | raised | spark-artifact's look check after this fix pass |
