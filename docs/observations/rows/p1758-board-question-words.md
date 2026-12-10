# P1758: the board question in page words, PR 3: rows

Card: [P1758 #2497](https://github.com/xmejkal/spark/issues/2497), built on `9319a8c5e` (origin/main). The look's new-board question showed raw rows, an empty "no line" box, a "could not run" header and "run the line below" twice (spark-artifact's look, `p1758-newboard-question-2026-12-10`).

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the raw rows `port`, `product` and `known_board` | spark-artifact's look | acted | `known_board.KnownBoardResult.says_on_page` and `data.board_says_on_page` (red first: `KeyError: 'board_says_on_page'`); `look_view.ts` draws `board_says` and leaves the three rows out (`look_view.test.ts` red first: `board-says` missing); the CLI's `data` keeps all keys |
| 2 | the empty "no line" box under "run the line below" | spark-artifact's look | acted | root: the look's step has `line: null` when the project is outside the home folder or the line is masked. `policy._with_step_lines` now leaves out a step with no line beside an answerable question, and its fix says only "press Yes below" (`PAGE_YES_ONLY_FIX`); the small line that points to a line goes too (red first: `Expected: 0 Received: 2`). The Python test was written after the code, so its red was not seen |
| 3 | "spark answers: could not run" over a question | spark-artifact's look | acted | `look_view.ts` passes no outcome while a question is open (red first: `Expected: 0 Received: 1`); no new word, the question's sentence heads the page |
| 4 | `test_the_open_question_has_the_page_s_words_and_the_flag_on_the_page_alone_P1727` pinned the old fix for a scratch project | own change | acted | changed on purpose: the scratch project has no line, so the fix is "press Yes below"; the fixture `look.needs_reply.web.json` was rewritten by its test (`SPARK_WRITE_FIXTURES=1`), and three look_view tests that needed a step now use `askedWithLine()` |
| 5 | the two rows of `p1758-look-record.json` that quoted `row.key !== "written"` | own change | acted | `find` changed to `!HIDDEN.has(row.key)`; anchors present once |
| 6 | no test for the question with a line in Python | own build | raised | no home-folder project in the bench tests; `look_view.test.ts` covers the line case with `askedWithLine()`; fix in the hook round if the doc blocks ask |
