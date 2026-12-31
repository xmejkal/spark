# P1980 #2816, point 5: the App inside Claude shows the notes: rows

Card: [P1980 #2816](https://github.com/xmejkal/spark/issues/2816). Points 1 to 4 are in [its first rows](p1980-sheet-freshness.md). The mutation table is
`tests/mutations/p1980-app-notes.json`.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the App draws each note of the answer on screen over the board, and the web page's shell keeps its own | card, point 5 | acted | `screens/src/board_notes.ts`, `board_notes.test.ts` |
| 2 | the App may not run `build-board` (`APP_RUNS`), so its button asks Claude in the chat | builder | acted | the press sends the shell's words by `ui/message`, as Tell Claude does |
| 3 | the message goes into the chat, so it names the project's folder and no path | builder | acted | `board_notes.test.ts`, the press |
| 4 | a re-check that spark refuses gave the drawer only its words, so the build it offers was lost | builder | acted | `SceneRevalidator` hands the envelope on; `board_notes.test.ts` |
| 5 | a "current" answer of the re-check changes no note | builder, refuter | rejected | a build writes `built-from.json`, which the fingerprint holds, so "current" is never the answer after a build. Only a `breadboard.md` removed by hand leaves its note until the next scene |
| 6 | a board with a finding has no fingerprint, so its re-check drew nothing and the note stayed after the build | refuter | acted | `SceneRevalidator`'s `still` and `AppDrawer.still`; `board_notes.test.ts` |
| 7 | edit-layout, its preview and undo refuse a build from other requirements with no build step, so the App shows no button there | refuter | raised | it waits for [P2150 #3056](https://github.com/xmejkal/spark/issues/3056), which changes that step; Claude reads the refusal and its fix |
| 8 | two presses before the host answers sent two messages | refuter | acted | one press at a time; `board_notes.test.ts` |
| 9 | the guard that keeps the notes off the browser's page had no test | refuter | acted | `notesIn`; `board_notes.test.ts` |
| 10 | a preview over a board with an old sheet shows no note | refuter | rejected | Python gives a dry run none, and the note comes with the kept board |
| 11 | a note that a re-check adds was not read aloud | refuter | acted | the list is a `status` region, as the strip is |
