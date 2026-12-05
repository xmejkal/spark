# P1629: Undo and Redo on the App's History line: rows

Card: [P1629 #2313](https://github.com/xmejkal/spark/issues/2313). This file holds the acted, raised and rejected findings of the build only. 2026-12-05.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the guard must hash the text that was saved, not the file read after, so another session's write in between is not taken for ours | plan check 6 | acted | `SceneFingerprint.of(..., record_text)` and `after_write`; `test_the_record_text_stands_for_the_file_in_the_fingerprint` |
| 2 | one helper for "no fingerprint over a finding", used by show-layout, edit-layout and the steps | plan check 4 | acted | `SceneFingerprint.unless_finding` through `after_write`; `test_a_board_with_a_finding_gives_no_fingerprint_on_a_write_or_a_dry_run` and a row |
| 3 | a refused undo must not say the viewer shows the layout after it | plan check 2 | acted | `calls.result_of`: `PREVIEW_TOOLS + APP_WRITES`; `test_an_undo_from_the_app_asks_for_the_picture_hides_seen_and_a_stale_seen_writes_nothing` |
| 4 | `refusal_if_stale` takes a sentence besides headline and fix; Keep's words stay its default | plan check 3 | acted | `edit_layout.refusal_if_stale(..., sentence=None)` |
| 5 | a button that cannot run because the answer has no fingerprint says why, not only the empty one | plan check 4 | acted | the shell's `data-proof` words; `history_step.test` |
| 6 | the plan's `after_write` race: the guard undoes only what the person saw last, the history is shared | plan check 6 | acted | said in layout.md (`--seen` paragraph) |
| 7 | the plan said `SceneFingerprint.refusal_if_stale`, the code has `edit_layout.refusal_if_stale` (scene_fingerprint may import no core) | build | acted | reused where it is |
| 8 | the artboard's `…` words for Claude's refused and failed lines, the busy and why words, and the guard's fix were not in the card's comments | build | raised | built as Keep's mirror ("Undo refused (scene_changed): the layout changed since the view. Nothing undone.", "Look at the layout as it is now, then press again."); spark-artifact to compare with `ViewerBreadboardP1629` and the words change in `screens/shells/app.html` and `layout_codes.py` if they differ |
| 9 | the plan's second tell sentence for an empty undo side ("Nothing is left to undo.") | plan, open choice 1 | rejected | the card's decided tell is the neutral one alone; the History line says what is left |
| 10 | `batch1-python-words` also touches `move_preview.py` and `edit_layout.py` | brief | raised | only an appended class at the end of `move_preview.py`, and in `edit_layout.py` the `--seen` Argument, `refusal_if_stale`'s `sentence` and the `now` lambda: a textual merge of the two branches is the check |
| 11 | six older rows lost their anchor in code this change moved (p1485 row 22, p1504 rows 14 and 16, p1575 rows 1 and 2, p1577 row 14) | the hook | acted | re-anchored on the new text, same mutation; `--anchors` on every table is clean |
| 12 | review fix pass: every kind setting is sent, a proof view says so, a dry run of an undo is not drawn, the refusal's re-read keeps the step, a failure keeps the focus on the button | spark-main | acted | `app_draw.ts`, `calls.py`; history_step.test and test_mcp_server |
