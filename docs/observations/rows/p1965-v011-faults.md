# P1965, P1966, P1967: three faults of the web page: rows

Cards: [P1965 #2798](https://github.com/xmejkal/spark/issues/2798), [P1966 #2799](https://github.com/xmejkal/spark/issues/2799)
and [P1967 #2800](https://github.com/xmejkal/spark/issues/2800). Review of the built branch: a screen lens on Sonnet and
the refuter on Opus. This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the stale note sends the person Home, while "Build the board" stands right under it | lens, refuter | acted | the page sentence names the button under it, and `tests/test_show_layout.py` holds the new words |
| 2 | "not started" reaches a screen reader alone, so on screen the station looks like a step still to come | lens | acted | `with_words` draws the word under each not-done station, and a screen reader hears it once |
| 3 | a brief that cannot be read also shows "not started", which hides the fault | refuter | acted | `note_of` asks for the no-goal message, so a brief that cannot be read keeps its own state |
| 4 | the branch conflicts with main in the built `viewer.html` | refuter | acted | main was merged and `build_app.ts` built the file again |
| 5 | after Keep the view does not say that the sheet is out of date | refuter | raised | [P1980 #2816](https://github.com/xmejkal/spark/issues/2816). The gap is older than this change |
| 6 | a changed test weakens a check | refuter | rejected | each changed assertion follows from the fix, and a new test holds the word, the mark and `said` |
| 7 | the change breaks the layer rule of `layout` | refuter | rejected | `show_layout` imports core, layout and records only, and `test_architecture` passes |
| 8 | the 55vh rule reaches the MCP App too | refuter | rejected | only the web page gets the class that the rule keys on |
| 9 | a mutation row is not true | refuter | rejected | each anchor occurs once, and a new test catches each row |
