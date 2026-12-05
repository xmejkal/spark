# Batch 1, Python words: P1647, P1598, P1539, P1563

Cards: [P1647 #2344](https://github.com/xmejkal/spark/issues/2344), [P1598 #2274](https://github.com/xmejkal/spark/issues/2274), [P1539 #2194](https://github.com/xmejkal/spark/issues/2194), [P1563 #2223](https://github.com/xmejkal/spark/issues/2223). 2026-12-05.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the strip counted 4 jumpers where the tell said 2 (the button's own joins counted) | card P1647 | acted | `move_preview.followers(edit, changed)` is the one list; `also_moved` and the strip read it; the tell's rule wins (P1496), so the strip says 2 |
| 2 | an undrawn jumper was "rewired" | card P1598 | acted | tag `not drawn` (`PREVIEW_NOT_DRAWN`), read from a `ways[1]` key with no points; a surface with no ways of its own has no key and is never "not drawn"; the integration case on button-light was not reproduced (P1586 changed the room), the unit tests pin the rule |
| 3 | step 1 and the title named the board by its record's long name and id | card P1539 | acted | `part_records.short_name_of` (`short_name or id`) is the one rule of `picture_makers`, `part_shape` and the perfboard surface's `title`, which step 1 and the scene's `title` use |
| 4 | "turning at pads o12" | card P1539 | acted | `pad_words(pieces, count)` in `perfboard_steps.py`; the list is the layout's `names_list`; `name_list` is gone |
| 5 | one GND net had two names and "runs under" its own end part | card P1563 | acted | `Trail.net` set where the planner routes `wanted` (board end's pin); `_under` leaves out the parts holding an end pad |
| 6 | choice D: step 10 loses "board" in "runs under" | plan | raised | the card's rule is built; if the artboard keeps "runs under the FireBeetle", a bigger rule gets its own card (spark-artifact checks the artboard) |
| 7 | P1563's Done-when line "the module carries its title in the trail words" | plan choice E | raised | not built: the trail words keep the key ("board GND"), the PO's P1538 spec; the card line is dropped with this reason |
| 8 | the hand-kept `screens/tests/fixtures/edit-layout-move-preview.answer.json` still says "4 jumpers" | review | raised | a recorded TS fixture, not made by `--write`; destination: batch 2 (TypeScript) |
| 9 | the other copies of the list helper (`part_captions._listed`, `pad_order._listed`, `pin_assigner`, `breadboard_scene`) | plan | raised | stay for P1550 #2208 |
| 10 | 13 mutation rows in `tests/mutations/batch1-python-words.json`; 7 older rows re-anchored | build | acted | `tools/mutate.py --anchors tests/mutations/*.json`: every anchor present, once; the rows were not run by hand (a run takes the whole suite for each row) |
| 11 | P1598 reproduces on the card's move (LedRed5mm pin A to 18b.f, turn 180: join 8 is not drawn) and the strip did not say it | review, look check | acted | a jumper not drawn is counted over every join of the move; test on that move; the strip reads "board, TactileButton and R1 move to fit. 4 jumpers are rewired, and 1 is not drawn."; the tell is unchanged (choice B) |
| 12 | P1647 on the card's own move (pin to 16t.e): the tell and the strip agree | review | acted | test: the tell's 3 jumpers are the strip's 2 rewired and 1 not drawn |
| 13 | step 1 and the title showed the record id on the shelf record with no `short_name` | look check | acted | one rule `short_name or name or id` in `part_records.short_name_of`, which `board_components.record_short_name` and the perfboard surface use; test with a record that has no `short_name` |
| 14 | review rows 4, 5, 6, 7 and 8 | review | rejected | dropped by spark-main's decision; the stale hand-kept fixture `edit-layout-move-preview.answer.json` moves to batch 2 |
| 15 | `picture_makers._named` and `part_shape` still read `short_name or id`: `test_features_picture.test_features_note_when_refused` pins the record id there ("synthetic-board: measured features not shown") and no test may change | build | raised | left as they were on main; destination: spark-main decides whether the note moves to `name` (then that test changes by decision) |
