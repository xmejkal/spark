# P1965, P1966, P1967: three faults of the web page: rows

Cards [#2798](https://github.com/xmejkal/spark/issues/2798), [#2799](https://github.com/xmejkal/spark/issues/2799), [#2800](https://github.com/xmejkal/spark/issues/2800).
Plan written, then reviewed by a refuter (Opus) and a UX lens (Sonnet). Acted, raised and rejected findings only. 2026-12-11.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | "later, not started" reads as a step to come | refuter, UX lens | acted | a not-done station is said as "not started" |
| 2 | `kind.read` does not hand over the requirements, and `--seen` runs before it | refuter | acted | `why_sheet_stale` reads `requirements.json` itself |
| 3 | with no built-from file the planned form raises TypeError | refuter | acted | `(built_from(project) or {})`; a test covers it |
| 4 | the Claude Desktop App draws no `notes`, so it does not show the stale sheet | refuter | raised | a card of its own, which the coordinator files |
| 5 | a `vh` cap on the sheet is wrong in the App, whose frame grows with `vh` | refuter | acted | the rule is scoped to `body[data-host="page"]` |
| 6 | after Keep, the view does not show the stale-sheet note until it is opened again | build, Chrome look | raised | new card (spark-artifact files it) |
