# P1592: show the kept board on a move's preview: rows

Card: [P1592 #2265](https://github.com/xmejkal/spark/issues/2265). Plan council and the archived artboard's look, 2026-12-04. This file holds the acted,
raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the button is built on press from the tool input, and shown from the envelope and `available()`, so a tool input that comes after the result does not hide it for good | plan council | acted | `keptShown`, `keptCall`; test "a tool-input that arrives after the result still lets the press build its call" |
| 2 | the epoch rises on every draw and every press, so a late kept-board answer never draws | plan council | acted | `AppDrawer.epoch`; tests "a new result while the kept board's run is out" and "a second press while the first run is out wins" |
| 3 | `switchBoard` wraps `open` in the same try/catch-to-refuse as `draw` | plan council | acted | test "an open that throws is a refusal too" |
| 4 | `data-failed` and the README controls list are cut | plan council | acted | the fallback sentence is `NO_FINDING`, the one `draw` already had; no README list |
| 5 | the kept board shows no marks (the `kept` flag and the `after_box` path are dropped) | the archived artboard, look B | acted | `open` is called with a null preview on the kept board; the plan's mutation row "`open` ignores `kept`" has no code left to plant |
| 6 | the shell's two context lines and the pressed look (`#EEF0F3`, border `#15181D`, not Keep's fill) | the artboard | acted | `shells/app.html`; `shell.test.ts` pins the row, the button, its two attributes and the pressed rule |
| 7 | a revalidated redraw of a show-layout never shows the button, so nothing revalidates the kept board | plan, "left out" | rejected | the plan leaves out a revalidator on the kept board |
| 8 | the look in Chrome (the two pictures share one frame, the pressed button reads unlike Keep) and row 11 of p1579-scene-fingerprint.md (tool-input after initialized, an App `tools/call` to stdio) | plan | raised | not checked here: the plan's look check and the PO's Desktop test; the coordinator names the destination |
| 9 | hand-run mutation, planted in `screens/src` and restored: `keptCall` takes the default surface (`breadboard`) when the move names none | `bun test screens/tests/kept_board.test.ts` | acted | caught by "keptCall takes the project ...". TS only, so no `tests/mutations` JSON (the bundle's sha check catches any change of the TS) |
| 10 | hand-run mutation, planted in `screens/src` and restored: `contextLine` drops the board line | `bun test screens/tests/kept_board.test.ts` | acted | caught by "contextLine joins ..." and "a press runs show-layout once ...". TS only, so no `tests/mutations` JSON (the bundle's sha check catches any change of the TS) |
| 11 | hand-run mutation, planted in `screens/src` and restored: no epoch guard after the run | `bun test screens/tests/kept_board.test.ts` | acted | caught by "a new result while the kept board's run is out ..." and "a second press ...". TS only, so no `tests/mutations` JSON (the bundle's sha check catches any change of the TS) |
| 12 | hand-run mutation, planted in `screens/src` and restored: the button shows on a written edit (`previewOf(envelope) !== null`) | `bun test screens/tests/kept_board.test.ts` | acted | caught by "the button shows for an unkept preview ..." and "the button is hidden on a show-layout answer, on a written edit ...". TS only, so no `tests/mutations` JSON (the bundle's sha check catches any change of the TS) |
| 13 | hand-run mutation, planted in `screens/src` and restored: the press always goes to the kept board (no press back) | `bun test screens/tests/kept_board.test.ts` | acted | caught by "a press runs show-layout once ... the press back runs nothing". TS only, so no `tests/mutations` JSON (the bundle's sha check catches any change of the TS) |
