# P2135 PR 3a: the viewer's note mode: rows

Card: [P2135 #3033](https://github.com/xmejkal/spark/issues/3033), PR [#3196](https://github.com/xmejkal/spark/pull/3196).
The rows are the independent review's (the refuter). This file holds the acted, raised and rejected findings only.
2026-12-31.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the note takes its screen and step at Save, so it can name another screen than the one its marks are on | review | acted | fixed: the first mark takes them; `note_mode.test.ts`, "a note says the screen its marks were drawn on" |
| 2 | a circle in the 3D view names no part | review | acted | fixed: the view names it (`partAt3d`); "in the 3D view" |
| 3 | a second finger cuts the stroke of the first | review | acted | fixed: a stroke keeps its pointer; "only the pointer that began a stroke" |
| 4 | six lines of the note mode have no test that fails without them | review | acted | tests in `note_mode.test.ts` and `tool_screen.test.ts` |
| 5 | on `--web`, Save is refused while another write runs | review | acted | documented in `servers/mcp/README.md`; the words and marks stay |
| 6 | a mutation row of P1661 lost its anchor | review | acted | fixed: the row has the new line |
| 7 | the tools' docstring, a reopen during a slow save, and a low window | review | acted | fixed |
| 8 | a picture path outside the project could be kept over HTTP | review | rejected | dropped because the server refuses that path |
