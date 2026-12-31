# P2135 PR 3b: the picture in a note: rows

Card: [P2135 #3033](https://github.com/xmejkal/spark/issues/3033).
The rows are the independent review's (the refuter). This file holds the acted, raised and rejected findings only.
2026-12-31.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the picture can be of a board that changed after the marks | review | acted | fixed: no picture then; `note_mode.test.ts`, "a board that changed under the marks" |
| 2 | a mark on a sticky row lies on another thing in the picture | review | acted | fixed: the row keeps its place (`stuckBy`); `page_picture.test.ts`, "a sticky row"; seen in Chromium |
| 3 | a menu shows its first choice in the picture | review | acted | fixed: it shows its own choice; seen in Chromium. A field stays blank on purpose |
| 4 | the docs say that nothing typed is in the picture, and the page can repeat typed words | review | acted | fixed in `docs/guide/agents/feedback.md` |
| 5 | the drawing itself has no automatic check | review | acted | a step in `tools/browser_walk.ts` reads the picture that the page sends |
| 6 | the docs leave out two reasons for no picture | review | acted | fixed in `docs/guide/agents/feedback.md` |
| 7 | a box that scrolls inside the page is drawn from its top | review | raised | a `shortcut:` comment in `page_picture.ts`: only the raw answer scrolls so |
| 8 | the picture leaks to Claude's text, a log or the project, or holds the page's token | review | rejected | dropped because the answer holds only true or false, and no log or project file held the test's words |
