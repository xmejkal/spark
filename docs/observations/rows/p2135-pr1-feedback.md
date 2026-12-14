# P2135 PR 1: the feedback area's core and CLI: rows

Card: [P2135 #3033](https://github.com/xmejkal/spark/issues/3033), PR [#3051](https://github.com/xmejkal/spark/pull/3051).
The rows are the PR review's: a lens (Sonnet) and the refuter (Opus). This file holds the acted, raised and rejected
findings only. 2026-12-14.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `close-feedback` crashes on a `feedback.json` that is broken, gone or holds an extra key | review | acted | fixed: `CloseFeedback.run` refuses it `feedback_unreadable` (could-not-run) and writes nothing; `test_a_note_that_cannot_be_read_is_refused_by_close_and_nothing_is_written` |
| 2 | a note made in the home folder shows the user's name as `project_name` | review | acted | fixed: `list_feedback.project_name` gives null, and the text row `-`; `test_a_note_made_in_the_home_folder_names_no_project` |
| 3 | `add --picture` reads a file of any size whole | review | acted | fixed: it reads at most `PICTURE_MAX_BYTES + 1` bytes, and the sentence says "more than"; `test_a_picture_file_is_read_no_further_than_one_byte_past_the_cap` |
| 4 | `--id`'s help does not say that `--all` and `--since` do not apply | review | acted | fixed: the help says so; the doc block is written again |
| 5 | one blank line before `TheFlowAreaTest` | review | acted | fixed: two blank lines |
| 6 | `all_notes` should be another name | review | rejected | dropped because the refuter kept it: `filter_by` avoids the built-in `filter` the same way |
| 7 | the `%r` echoes of a refused value | review | rejected | dropped because the refuter kept them: `ValueMessageError` keeps each value on one line |
| 8 | the id's time and `made` could differ | review | rejected | dropped because `zone_time.stamp` and the id read the same `outside.clock.now()` moment |
| 9 | a note's text and project hold the home path, which must not reach a public card | review | raised | to PR 4's design (`designs/p2135/design.md`, PR order): the triage masks the home path first |
