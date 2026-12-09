# P1730: the Keep row on the --web page names what the person can do there: rows

Card: [P1730 #2463](https://github.com/xmejkal/spark/issues/2463). The plan writer (Opus) wrote the plan and the refuter (Opus)
checked it before the build. This file holds their findings and what the build did with them.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the host fact comes from Python: the `--web` start serves `/` with `<body data-host="page">`, the App's resource stays unmarked | plan | acted | `calls.web_html`, `calls.PAGE_BODY`; a test in test_mcp_server and mutation row 1 |
| 2 | the shell holds both sentences, TS only applies the page's where the body is marked | plan | acted | `data-on-page` on `#keepnote`, `applyPageWords` in `host_bridge.ts`; two bun tests and mutation rows 2 and 3 |
| 3 | the first recommended words are partly false: after a drop the part is in its new place, and a board with an earlier finding never gets a fingerprint | refuter F1 | acted | the words are the PO's of 2026-12-09 on #2463: "... Nothing is kept yet: press Show the kept board to see it where it was." The button is labelled "Show the kept board" in `screens/shells/app.html` |
| 4 | Esc does not put a dropped part back (drag.ts:422) | plan | closed | the approved words do not name Esc; no new behaviour |
| 5 | the only test of the `__main__.page` wiring is `WebRoundTripTest`, which is `skipUnless(VENV_PYTHON)` | refuter F5 | acted | `__main__` imports the MCP SDK, so no test of it runs outside the venv; only `WebRoundTripTest`, in the venv, pins the wiring: it asserts that `/` equals `calls.web_html()`, and mutation row 4 removes the mark there. A skip there is not a pass: the hook's `check_commit.mcp_refusal` stops the gate without the venv |
| 6 | a board that already holds a finding shows the note on every drop | plan risk | raised | to card P1803 [#2573](https://github.com/xmejkal/spark/issues/2573) |
| 7 | the second host fact (`chooseBridge` reads `window.parent`, the words read Python's mark) can disagree in a framed `--web` page | plan risk | rejected | nobody runs it that way; only `/` is marked and only `/` is top-level |
| 8 | the Chrome look of the row on `--web` | plan step 4 | acted | spark-artifact's look of 749237426 in Chrome on the real `--web` page: the body holds `data-host="page"`, `#keepnote` holds the approved sentence word for word, and the button reads "Show the kept board". The App's bundle stays unmarked |
| 8a | the Keep row itself did not show live in that look: no project at hand gave a move whose preview has no fingerprint | Chrome look | raised | to [P1791 #2556](https://github.com/xmejkal/spark/issues/2556), whose Chrome look covers the same page: it shows the row live on a board with a standing finding. Until then the string compare and the unit tests check it |
| 9 | the PO's yes on ViewerWebRefusalP1730Proposed | plan | verified | approved 2026-12-09 per the brief |
| 10 | the artboard becomes a Built artboard after the merge | plan | raised | to spark-artifact's board move after the merge (ViewerWebRefusalP1730Proposed to as built, and Built.dc.html) |
| 11 | deleting `applyPageWords(document);` in `screens/src/app.ts` fails no test | refuter fix 2 | acted | named here as unpinned: the call is one line of wiring at the App's start, and a bun test of it would need the whole App in a fake DOM. The Chrome look of row 8 shows the page's words on the `--web` page, which only this call puts there |
| 12 | the lens says the words closed and verified are not allowed in this file | lens | rejected | the lane's status words are raised, verified, acted, rejected and closed |
