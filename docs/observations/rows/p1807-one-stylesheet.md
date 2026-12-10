# P1807: one stylesheet for the home and the tool screens: rows

Card: [P1807 #2578](https://github.com/xmejkal/spark/issues/2578). The plan was written by the plan writer (Opus) and checked by the refuter; the
PO's answers of 2026-12-09 and the refuter's four findings are parts of the plan. This file holds the acted, raised and rejected findings only,
then each changed test expectation.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `, #journey .refusal` is in two rules, so a mutation row on it alone is ambiguous | plan refuter | acted | mutation row 7 anchors on the whole red-rule selector |
| 2 | the field and gap tests must check exact values, so that `margin-left: 0` or `border: 0` fails | plan refuter | acted | `shell.test.ts` checks `margin-left: var(--space-l)` and `border: 1px solid var(--edge);`; mutation rows 2 and 3 |
| 3 | a yes card with only "Not now" must stay light | plan refuter | acted | the dark rule is `.yes-card button:first-of-type:not(:last-of-type)` |
| 4 | `--red-ink` and `--bg` differ from the published page's values until P1810 | plan refuter | acted | the names are the page's; the viewer keeps its current values (#B00020, #FFFFFF), so no colour moves. P1810 sets the canvas colours |
| 5 | the rules stay in `viewer.css`, not a new file | delegated choice 1 | acted | no `build_app.ts` or `page.html` change |
| 6 | a field's border is `--edge` #8A8F99 (3.25:1), not the buttons' #C9C3B6 (1.76:1, fails WCAG 1.4.11) | delegated choice 2 | acted | `test_screens_contract.py` `TheOneStylesheetIsReadableTest` measures every pair |
| 7 | the text boxes use the 14 px system font, so the monospace textarea rule is gone | delegated choice 3 | acted | `#journey textarea { font: 13px ui-monospace }` deleted |
| 8 | every form submit, `.keep`, a yes card's first of two buttons and the removal's Remove are dark | delegated choice 4 | acted | one rule and its hover |
| 9 | the design checks screen's dark verdict box (P1790's board) is one rule | card comment | acted | `#journey .verdict-line` is filled `var(--ink)` with white text. Mutation row 9 |
| 10 | the removal question (P1821) has no box and Remove is not filled | card comment | acted | `#journey .removal` is a bordered box; `.removal button:first-of-type` is in the dark rule |
| 11 | P1809's `refusal-strip` line and class are not in this branch | PO's order | raised | the lane merges main after P1809; then `.outcome` and `.refusal` share the strip look already (rule one selector), and the plan's step 0 conflict near `#journey .outcome` is the lane's to resolve |
| 12 | the App's copied buttons (`#undo`, `#pickbar`, `#kept`, `nav`, `#faces`, `#changes`) keep their own values | plan | raised | P1548 [#2205](https://github.com/xmejkal/spark/issues/2205): comment that `--edge` and `--radius-button` now exist (the lane posts it) |
| 13 | the Chrome look at 900 px (home, `?dev` forms, refusal, deploy and look) was not run by the builder | build | raised | the session that started the build looks; a view whose board differs gets a scoped rule |

## Changed test expectations

- `screens/tests/shell.test.ts`: six new tests only. No expectation of an older test changed.
- `tests/test_screens_contract.py`: one new class, `TheOneStylesheetIsReadableTest`. No older expectation changed.
- `screens/app/viewer.html` and `viewer.sources.json`: rebuilt with `bun screens/build_app.ts`.
