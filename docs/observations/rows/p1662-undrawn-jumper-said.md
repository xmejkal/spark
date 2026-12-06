# P1662: an edit over an old undrawn jumper says so: rows

Card: [P1662 #2371](https://github.com/xmejkal/spark/issues/2371). This file holds the acted, raised and rejected findings of the build only. 2026-12-06.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | one fingerprint rule for every answer: none over a finding of the scene the answer draws; a standing dry run gates on the plan after, also in `undo_redo.py` | plan check 1 | acted | `SceneFingerprint.unless_finding` docstring; `test_the_fixing_preview_...`, `test_no_seen_steps_as_before_and_a_dry_run_answers_the_fingerprint_of_the_preview_with_no_preview` |
| 2 | a preview's fingerprint hashes the edit's values, so `show-layout --seen` never hides `join_no_way` and another edit cannot use it | plan check 2 | acted | `SceneFingerprint.previewed`; `test_the_fixing_preview_fingerprint_is_not_the_broken_boards_...`, `test_the_fingerprint_hashes_the_edits_values_...` |
| 3 | 20b.j is not a fixing edit | plan check 3 | acted | the tests use 12b.i, `--clear` and `--clear --part LedRed5mm` |
| 4 | the strip and `preview.joins` agree on an undrawn jumper no edit moved, counted once | plan check 4 | acted | `MovePreview._joins`, `_followers`; the strip test asserts "1 jumper is rewired, and 1 is not drawn" |
| 5 | the remaining-problem sentence never starts a fix in lower case | plan check 5 | acted | `STILL_HOLDS = "...: %s; %s."` |
| 6 | a clear always asks findings(after) | plan check 6 | acted | `remaining = kind.findings(after[0])` for every edit; `test_a_fixing_edit_and_a_clear_stand_...` |
| 7 | Keep never writes a plan that still holds `join_no_way`, and a stale fingerprint is refused | the task | acted | a late guard after the plan (`refusal_if_stale(..., previewed=shown)`); `test_keep_never_writes_...rebuilt_by_hand`, `test_a_stale_preview_fingerprint_is_still_refused` |
| 8 | a dry run whose remaining problem is only in the text (`problems: []` with the tell) wants a `notes` entry for agents | plan check | raised | a card, filed by spark-main (not filed by the builder) |
| 9 | undo or redo that lands on an undrawn jumper is not checked | plan, Risks | raised | card [P1680 #2396](https://github.com/xmejkal/spark/issues/2396): undo and redo from the CLI write `join_no_way` silently |
