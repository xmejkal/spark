# P1577: Keep this move writes the shown preview from the App: rows

Card: [P1577 #2240](https://github.com/xmejkal/spark/issues/2240). This file holds the acted, raised and rejected findings of the build only. 2026-12-05.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the fingerprint is computed after `kind.read`, so a changed input is caught | plan check 1 | acted | `edit_layout.py`; `test_an_input_file_changed_between_the_preview_and_the_write_is_caught` |
| 2 | a newer draw drops only the drawing, never a kept move; the drag is off while Keep runs | plan check 2 | acted | `AppDrawer.keep`, `DragHost.busy`; keep.test |
| 3 | no fingerprint over an answer with a finding | plan check 4 | acted | `shown` in `EditLayout.run`; the finding test |
| 4 | one helper for the `seen` guard | plan check 5 | acted | `edit_layout.refusal_if_stale`, for P1629 to reuse |
| 5 | a written answer's fingerprint must not be the one before the write | build, then the review | acted | it is asked again after the save and is the kept board's (`kept_fingerprint`), which show-layout gives the same |
| 6 | `shell.test.ts` pinned the action row as the toggle alone | build | acted | the pinned markup now holds Keep first, as the plan's shell change says |
| 7 | the artboard's exact words (spark-artifact's comment on #2240) were not posted when this was built | coordinator | acted | fixed: the comment came later and its words are built (row 11) |
| 8 | whether Desktop honours `["model","app"]` and a `seen` outside the listed schema | plan, unchecked | raised | the PO's Desktop look on this PR; a note on card #2240 when he has looked, dropped if Desktop honours both |
| 9 | the "no fingerprint over a finding" rule must be one helper for show-layout and edit-layout; the guard takes a headline, code and fix for P1629's undo | spark-main, P1629 plan check | acted | `SceneFingerprint.unless_finding`; `edit_layout.refusal_if_stale(seen, fingerprint, headline, code, fix)` (it lives in edit_layout.py because `scene_fingerprint` may import no core) |
| 10 | on a preview with no fingerprint Keep must say why it cannot run, in the strip | spark-main | acted | a sentence in the Keep row (`#keepnote`, the shell's words), not the strip: the strip is rewritten by each step |
| 11 | the artboard's exact words (the comment of 2026-12-05) | spark-artifact | acted | the button, `Keeping…`, the Refused and Failed words and Claude's lines; three differences in the PR body |
| 12 | plan check 4 was unbuilt: a dry run over a finding carries no fingerprint | review 1 | acted | `test_a_dry_run_with_svg_on_a_board_with_a_finding_carries_no_fingerprint`, a row |
| 13 | Keep before the host's tool input has a project sends `{}` | review 2 | acted | `keep()` returns without a project; the limit (seen proves the inputs, the resend proves the move) is in layout.md |
| 14 | focus fell to the page after Keep, Refused and Failed | look check | acted | `aria-disabled` while running; the strip takes the focus after Kept and Refused; keep.test pins it |
| 15 | the Kept strip was amber; Refused and Failed strips said "Preview: nothing is kept yet." | look check | acted | `data-state` on the strip: teal, red; the strip carries the words |
| 16 | `TheSeenGuardTest` sat below `unittest.main()` | review | acted | moved above it |
| 17 | rows 2, 4 and 7 of the review | review | rejected | per spark-main |
