# P1595: a refusal over an open preview keeps the unkept picture's label: rows

Card: [P1595 #2269](https://github.com/xmejkal/spark/issues/2269). Found by the refuter on #2268 (P1594), 2026-12-04. 2026-12-04.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `refuse` hid the strip but left the unkept picture, so it showed with no label | card | acted | `refuse` in `screens/src/screen.ts` keeps the strip when the step line says `UNKEPT_LABEL`; the line is not touched by a refusal, so picture, label and strip stay; no new word (the strip is Python's `PREVIEW_STRIP`). Chosen over clearing the picture: it is one guard, and a clear would need the sheet and the revalidator told |
| 2 | mutation: `refuse` always hides the strip (the old code) | build | acted | hand-run on `screens/tests/screen.test.ts`, caught by "a refusal over an unkept preview keeps the strip and the Preview line" |
| 3 | mutation: `refuse` never hides the strip | build | acted | hand-run, caught by "a refusal over a kept move hides the strip" |
| 4 | mutation: the guard reads "Step" instead of the label | build | acted | hand-run, caught by the unkept test |
| 5 | the guard read the old `#step` text, so a draw that throws (an unsafe picture empties the sheet, or `drawMarks` throws) left the strip over an empty sheet, or an old plain line over a new unkept preview | PR refuter (Opus) | acted | `open` clears `#step` and hides `#strip` before `mount`; test "a refusal after a draw that throws hides the strip" (the no-svg throw; the unsafe and marks throws run the same clear); row: removing the clear is caught |
| 6 | "Preview" meant both the Preview type and the unkept label | PR refuter (Opus) | acted | the constant is `UNKEPT_LABEL` |
| 7 | layout.md and the MCP README do not name the refusal | PR refuter (Opus) | rejected | dropped because they never described what a refusal keeps, so nothing in them became untrue |
| 8 | after a refusal, Back, Next and the arrow keys overwrite the refusal's words and leave the refused class on (older, on main) | PR refuter (Opus) | raised | a card filed by spark-main |
