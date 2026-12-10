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
| 11 | P1809's strip (class `refusal-strip` after its review) is not in this branch | PO's order, review R3 | raised | the lane merges main after P1809 and keeps both sides' `viewer.css` lines (P1809's `#journey .outcome p { margin: 0; }` and the `.refusal-strip` margin), then rebuilds the bundle (review R4); this branch's `.refusal` shares the `.outcome` strip rule meanwhile |
| 12 | the App's copied buttons (`#undo`, `#pickbar`, `#kept`, `nav`, `#faces`, `#changes`) keep their own values | plan | raised | P1548 [#2205](https://github.com/xmejkal/spark/issues/2205): comment that `--edge` and `--radius-button` now exist (the lane posts it) |
| 13 | the Chrome look at 900 px was not run by the builder | build | acted | the lane ran it (spark-artifact); its findings are rows 23 to 26 |
| 14 | the refusal rule uses `var(--focus)` and `var(--radius-button)` | lens 1 | acted | `shell.test.ts` "the refusal and the buttons use the named values" |
| 15 | `#journey button` uses `--radius-button` and a new `--border-button` #C9C3B6; the App's copied buttons stay | lens 2 | acted | mutation row 13; P1548 [#2205](https://github.com/xmejkal/spark/issues/2205) still gets the comment from the lane (row 12) |
| 16 | `#journey .removal` joins the `.yes-card` rule and its own rule is gone | lens 3 | acted | a test pins the joined selector and that no `.removal {` rule starts a line |
| 17 | fields are listed by type (`text`, `number`, `search`; the forms build no other), not by `:not([type="checkbox"])` | lens 4 | acted | `tool_screen.ts:338`, `drawer_view.ts:203, 286` give only those types; a test pins the selector |
| 18 | the test checks exact values of `--edge`, `--focus`, `--ink`, `--red-ink`, the dark button's white text and hover | lens 5 | acted | `shell.test.ts` "the named values are exact" and "the dark button" |
| 19 | `patterns-and-names.md` names `--edge`, `--radius-button` and `--red-ink`, and that the viewer's `--red-ink` and `--bg` differ from the page's until P1810 | lens 6 | acted | added to the helper row's cell, not a new line: the page is at its budget of 272 |
| 20 | the removal's two buttons touched | refuter R1 | acted | `#journey .removal button + button { margin-left: 8px; }`; test and mutation row 10 |
| 21 | the drawer's count field shrank under the new padding | refuter R2 | acted | `#journey .drawer-step input { width: 4em; padding: 6px 4px; }`; test and mutation row 11 |
| 22 | a teal `#journey .keep` rule could come back | refuter R8 | acted | a test finds every `#journey .keep` rule and fails on teal |
| 23 | the verdict box held only the first line, and the counts line stood outside it | Chrome look L1 | acted | `design_check_view.ts` wraps both in `div.verdict-box`; the counts line is #C9CDD3. Mutation row 9 follows the new rule |
| 24 | a field's help (the label's hint) was black and 16 px | Chrome look L2 | acted | `tool_screen.ts` puts the hint in `span.hint`: muted, 13 px. Mutation row 12 |
| 25 | the check screens' run and yes buttons stay green while Preview, Keep and Remove are dark | Chrome look L3 | rejected | the P1790 board draws green there |
| 26 | the removal screen shows two dark buttons at once (Remove, and Keep requirements.json) | Chrome look L4 | rejected | each is the main action of its own box (the removal question and the page's Keep); the look gives it as a note only |
| 27 | merge main after P1809 merges | refuter R4 | acted | the lane merged main (P1809, #2614): `viewer.css` keeps both sides' lines (`.outcome p`, `.refusal-strip`, `.refusal-fix` beside `.description`), and the bundle is rebuilt |
| 28 | on needs-set the field label read "— JSON *": the label is empty there and the help added " — " anyway | Chrome re-look | acted | `formOf` writes the dash only when the field has a label. A `tool_screen.test.ts` test, failing first |
| 29 | the board draws the tool's description muted 13 px and a field's label in ink 14 px. The build drew both 16 px | Chrome re-look | acted | `#journey .description` gets 13 px, and `#journey .field label` gets ink 14 px. A `shell.test.ts` test, failing first |
| 30 | in `?dev` needs-set, Preview and Keep are both dark and stacked with no gap, so they read as one block | Chrome re-look 2 | raised | a comment on P1810 [#2581](https://github.com/xmejkal/spark/issues/2581) |

## Changed test expectations

- `screens/tests/shell.test.ts`: fourteen new tests only; `design_check_view.test.ts` has one more line (the verdict box). No expectation of an older test changed.
- `tests/test_screens_contract.py`: one new class, `TheOneStylesheetIsReadableTest`. No older expectation changed.
- `screens/app/viewer.html` and `viewer.sources.json`: rebuilt with `bun screens/build_app.ts`.
