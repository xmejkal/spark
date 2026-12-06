# P1293: the image-build line alone on its own line: rows

Card: [P1293 #1860](https://github.com/xmejkal/spark/issues/1860). The rows come from the plan council's refuter and the PR review's architecture lens and refuter (all Opus, 2026-11-27), and from the coordinator's blockers on PR #2385. This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a line break in a value (the toml's image name, the project, a log, the image's file name) fakes a line in the look once `findings_block` keeps line breaks | plan refuter 1, review refuter 1 and 2, architecture lens 1 | acted | P1320 (#1918) made each value flat at its source (`ValueMessageError`, `flat_line`, `why_outside_sim` with the whole image); this PR adds the tests that pin it: `TheCarriageReturnTest` (`\r` in `why_untested` and `why_other_runs`) and a look sentence for an image name with a line break (`test_image_evidence`); the toml name and the relative project were pinned by P1320's tests |
| 2 | the deploy gate puts ". not flashed." after a sentence that ends in a pasted line | plan refuter 2 | acted | `deploy_gate.py` now says "not flashed: no token: <sentence>", and a test pins that the line is the message's last line |
| 3 | with an own build, the "Or," sentence repeats the build line in the middle of a sentence | plan refuter 3 | acted | `own_build_hint_for` has no `image` parameter (the architecture lens's 4): the hint ends with "build the image again", and the build line stands once, alone |
| 4 | `findings_block` keeps a line break in any finding of any Operation, so a sentence built as a plain string with a raw value fakes a line | review refuter 3, architecture lens 2 | raised | V1 follow-up card (the inventory below); json.md says the text keeps a text's own line breaks, and the values are flat where P1320 has been |
| 5 | `forms_of` in privacy.py misses the printable form of a path | architecture lens 6 | raised | a comment on P1320 #1897 |
| 6 | the deploy headline on stdout ends "build it with this line" and the line is only on stderr | review refuter 4 | raised | dropped because the headline is cut at the first line break by design, and the deploy's stderr carries the line; a card if the PO wants the line on stdout |
| 7 | `LINE_ALONE` as one constant in `spark.core.text_guards` | architecture lens 5 | rejected | the DeployError template must be a constant string (rule V1), so the build's words stay one literal in `project_image.py` |
| 8 | a board's raw output in a Finding sentence (`board_reach.py`) fakes a fix line | PR refuter | acted | `flat_line`, with a test |
| 9 | a sentence's later lines are as deep as a `fix:` line | PR refuter | acted | later lines are indented 8, a `fix:` line 6; `test_no_line_of_a_sentence_is_as_deep_as_a_fix_line` |

## The inventory: every Finding sentence that holds a value

Checked in this PR, each value on one line at its source (the test beside it):

- `ProjectImage.__init__` and `read_run_logs` (a `DeployError`, a `ValueMessageError`): `test_project_image`.
- `why_outside_sim` (`flat_line` of the whole image): `test_project_image`.
- `why_untested` and `why_other_runs` (`flat_line`): `TheCarriageReturnTest`.
- `_why_image_differs`, `_why_no_main`, `_why_run_failed` and the compile sentences (`flat_line`): `test_image_evidence`.
- `board_reach.py`'s "answered without printing reached" (the board's raw output): `flat_line` now, `test_board_reach`.
- `known_board.py`'s question text (the port and the board's product): `printable` now, `test_known_board`.
- `breadboard_kind.py`'s `differs.why`, made in `drawing_match.py` from the end names: `flat_line` now. No test with a line break in an end name: the names come from the project's own requirements, and the fixture of `test_breadboard_match` has no such end.
- The gate's no-token line (`GateClosedError.of_lines` over a flat sentence): `test_deploy_gate`.

Not checked here, left to the V1 follow-up card: the sentences that other areas build as plain strings and that reach `findings_block` (the architecture lens named `image_builder.py` `make_image`'s Refusal sentences, `import_probe.py` and a move-hold sentence in the layout area). Some may be flat since P1320.

The V1 follow-up card, in one line: "Every sentence that reaches a Finding holds its values on one line (`flat_line` or a `ValueMessageError`), since `findings_block` keeps a sentence's line breaks (P1293): check the plain-string sentences of image_builder, import_probe and the layout area, and make `GateClosedError` a `ValueMessageError` too."
