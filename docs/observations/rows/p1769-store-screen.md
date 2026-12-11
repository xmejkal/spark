# P1769: the store screen "Your drawer": rows

Card: [P1769 #2511](https://github.com/xmejkal/spark/issues/2511). PR [#2534](https://github.com/xmejkal/spark/pull/2534). Plan
`p1769-store-screen.md` (two council rounds). The review had a lens on Sonnet, the refuter on Opus and the coordinator's look in
Chrome. This file holds the acted, raised and rejected findings only (rules.md). 2026-12-08.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | with no search, the summary and the chips count `held`, `known`, `unsure` and `skipped` over gone rows too, and the Held and Known filters list gone rows that All leaves out | PR review | acted | fixed: with no search every filter but `gone` needs a count that is not 0 (`DrawerQuery.select`), `test_a_gone_row_that_is_held_and_known_leaves_every_filter_but_gone_with_no_search`, and the json.md sentence. Reversed in part by [P1869 #2678](https://github.com/xmejkal/spark/issues/2678) (the PO's delegated choice 1, A1, 2026-12-11): a held part at 0 now stays in All and Held, the summary's owned, known and held counts stay owned-only, and the test is `test_a_gone_row_that_is_held_stays_in_all_and_held_but_is_not_counted_as_owned` |
| 2 | a row with no picture puts its label into the 64px column of `.drawer-part`, so labels wrap one word per line | PR review (Chrome) | acted | fixed: `.label` and `.key` are in grid column 2 (viewer.css) |
| 3 | `DrawerView`'s `runner` and `isCurrent` fields are set and never read | PR review | acted | fixed: both fields are gone |
| 4 | the `q.no !== null` guard, the `no: null` test and its row are stale, because `question()` always sends `no` | PR review | acted | fixed: the guard, the test, its mutation row and the stale comment are gone |
| 5 | after a No the page says "1 → 0" and "you have 0", and the Yes does not say that the mark goes | PR review | acted | fixed: "you do not own it (1 → 0), so it is no longer “maybe owned”" and "Kept. ... you do not own it", and the Yes says the mark goes, one test each |
| 6 | a refused write's `says_on_page` takes the place of `says`, so the page loses "not written" | PR review | acted | fixed: `page_sentence` gives none for a refused write, `test_a_refused_write_keeps_not_written_on_the_page` |
| 7 | "0 free" is drawn green | PR review (Chrome) | acted | fixed: the class `none` from Python's free of 0, drawn grey, with a test |
| 8 | `PREVIEW_MS` and `SEARCH_MS` are imported by the view's test and not used | PR review | acted | fixed: the fake clock keeps each pause, and the two pause tests assert them |
| 9 | commands/drawer.md lists the `--filter` values without `gone` | PR review | acted | fixed: `gone` (a count of 0) is listed |
| 10 | on the full list the preview bar with Keep and Cancel is drawn after the table, about 116 rows down, so after No or an early Change nothing visible happens | the Chrome look | acted | fixed: `.drawer-preview` sticks to the bottom of the window, with a white background and a top shadow, and Keep takes the focus when it first shows, with a test and a mutation row |
| 11 | the proposal turns the row in change pale yellow | the Chrome look | acted | fixed: the row in change has the class `editing`, drawn #FFF8DB, with a test |
| 12 | in a row being changed, at a 1350 px window, "many" and "Preview" break inside their words, because the You have column is narrow | the Chrome look | acted | fixed: the stepper in `.drawer-step` is one line, and its buttons do not wrap, so the column grows |
