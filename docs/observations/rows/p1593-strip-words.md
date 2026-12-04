# P1593: the strip's own sentence rows

Card: [P1593 #2266](https://github.com/xmejkal/spark/issues/2266). Found by spark-artifact's run of the App on a copy of a real project (4 Dec). 2026-12-04.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the strip read edit-layout's `tell`, written for Claude ("Keep ...", "I kept ...", "turned 90") | card | acted | `MovePreview._sentence` writes the person's sentence from the edit and the tagged parts and joins; templates `PREVIEW_*` in `layout_codes.py`; `of()` has no `tell` parameter any more; the tell for Claude is unchanged |
| 2 | no sentence in TypeScript: `screen.ts` already shows `preview.words` | card | acted | `screens/` is unchanged, so `viewer.html` is not rebuilt |
| 3 | four old assertions pinned the strip as word + `tell`, which was the defect | build | acted | `test_a_dry_run_says...` and `test_the_strip_is_its_word_and_the_edit_s_own_tell...` (renamed `...the_sentence_for_the_person...`), and the two in `TheStoryTest` that joined `data.tell` to the word; each now pins the new sentence in full, and the story tests also assert the tell is not in the strip |
| 4 | the look in the App on a copy of a real project | card | raised | not done by this builder (no host here); destination: spark-artifact |
| 5 | 11 mutation rows in `tests/mutations/p1593-strip-words.json`: anchors proven, and each run by hand against `tests.test_move_preview`, all caught | build | acted | hand run |
| 6 | the P1504 row "the strip leaves out the edit's own tell" asserted the defect and its code is gone | hook | acted | removed from `p1504-move-preview.json` (21 rows left); the put-back row now names the renamed test |
