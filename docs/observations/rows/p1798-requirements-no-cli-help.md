# P1798: the requirements page shows no CLI help: rows

Card: [P1798 #2566](https://github.com/xmejkal/spark/issues/2566). The PO approved the board
ViewerWebRequirementsHelpP1798Proposed on 2026-12-09. Rows 1 to 3 are the plan's refuter and risks, rows 4 to 9 the review's. This file holds the
acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the preview's steps name `--replies`, so a maker still reads CLI words | plan refuter | acted | the maker's page passes `steps: []` (`requirements_view.ts`); a test and a mutation row hold it |
| 2 | after a refusal, a problems preview or a Keep a maker has no way to preview again | plan refuter | acted | the view draws its own Preview on every stage, disabled only while a call runs |
| 3 | without the step, the maker's page cannot answer the removal question | plan risks | raised | [#2596](https://github.com/xmejkal/spark/issues/2596), a page Yes for it |
| 4 | the maker's fallback rewrite of `MAKER_VIEW` is copied in `requirements_view.ts` | review | acted | the view calls `screen.mode.fallback.paint` with `outcome: null` and `steps: []` |
| 5 | the view rebuilds the page after `paintScreen` drew it | review | acted | `paintScreen` draws the heading and sentence; the view inserts only Preview and the link |
| 6 | the "For developers" link is built twice (`requirements_view.ts`, `flow_view.ts`) | review | acted | one `developerLink` in `tool_screen.ts` |
| 7 | the problem sentences with `--needs-set` (`scripts/spark/design/needs.py:251,254`) show on the maker's page | review | raised | [P1824 #2602](https://github.com/xmejkal/spark/issues/2602) |
| 8 | a tool with no `_meta` words draws an empty `h2` and sentence | review | acted | both are drawn only when the label and the sentence are non-empty; a test and a mutation row hold it |
| 9 | "For developers" opens the developer start page, not the requirements form | review | rejected | the home's link does the same, and the approved board shows this link |
| 10 | from the home the preview is already shown, so "Press Preview to see what it would write" reads late | Chrome look | rejected | the sentence is the PO's approved text, and the home button ran the preview before this PR too |
