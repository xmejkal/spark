# P1980 #2816, point 5: the App inside Claude shows the notes: rows

Card: [P1980 #2816](https://github.com/xmejkal/spark/issues/2816). Points 1 to 4 are in [its first rows](p1980-sheet-freshness.md). The mutation table is
`tests/mutations/p1980-app-notes.json`.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the App draws each note of the answer on screen over the board, and the web page's shell keeps its own | card, point 5 | acted | `screens/src/board_notes.ts`, `board_notes.test.ts` |
| 2 | the App may not run `build-board` (`APP_RUNS`), so its button asks Claude in the chat | builder | acted | the press sends the shell's words by `ui/message`, as Tell Claude does |
| 3 | the message goes into the chat, so it names the project's folder and no path | builder | acted | `board_notes.test.ts`, the press |
| 4 | a re-check that spark refuses gave the drawer only its words, so the build it offers was lost | builder | acted | `SceneRevalidator` hands the envelope on; `board_notes.test.ts` |
| 5 | a "current" answer of the re-check changes no note | builder | rejected | every build writes `built-from.json`, which the fingerprint holds, so a build always gives a new scene |
