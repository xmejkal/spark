# P2135 PR 3b: the picture in a note: rows

Card: [P2135 #3033](https://github.com/xmejkal/spark/issues/3033).
Rows 1 to 8 are the independent review's (the refuter), rows 9 to 15 those of a second one over the fixes and the privacy. Row 16 is the push gate's, 2027-01-02. This file holds the acted, raised and rejected findings only.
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
| 9 | the labels and the arrow of a previewed move are not in the picture | review | acted | fixed: the copy has no animation, which started again unseen; seen in Chromium |
| 10 | no check holds that a field and the note's own row stay out, or that the marks are in | review | acted | the walk's step draws a line and fills a field, and reads all three in the picture |
| 11 | the picture is the whole page, and the words say "this screen" | review | acted | fixed in the hint, the line after Save and `docs/guide/agents/feedback.md` |
| 12 | text that the page wrote into a field, and a placeholder under typed words, are in the picture | review | acted | fixed: both are left out, though no screen of spark has the first |
| 13 | a menu with more than one choice shows only the first | review | acted | fixed: each choice is copied; no screen of spark has one |
| 14 | the picture reaches a tool answer, a log, the project or another reader | review | rejected | dropped because no answer or log at any level held it, over `--web`, `--http` and stdio |
| 15 | measuring a sticky row disturbs the person's page | review | rejected | dropped because each row stood where it was right after Save |
| 16 | in WebKit the 3D view is missing from the picture | review | acted | fixed: WebKit draws an image inside the copy only after several draws, so the canvas is drawn itself, between the page and the marks; the walk's step fails without it |
