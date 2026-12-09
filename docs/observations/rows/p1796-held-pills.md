# P1796: the pills on the needs parts are cut at the card edge: rows

Card: [P1796 #2564](https://github.com/xmejkal/spark/issues/2564). No plan: one CSS rule, no new logic.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | "Held by ..." and "Picked for ..." names are cut, because `.pill` never wraps | journey look 2026-12-09; the PO: "Yes, wrap all names" | acted | `#journey .cards .pill` wraps; the pills outside the part cards keep one line |
| 2 | the --web page serves the built `screens/app/viewer.html`, so the commit changed nothing there | spark-artifact's Chrome look, head d888c7313 | acted | the bundle rebuilt with `bun screens/build_app.ts`; the look saw both long pills wrap on a rebuild of that head, at 900 px and 1138 px |
| 3 | the drawer table's holding pills keep one line | refuter, 4 | rejected | each holds one project, not a joined list, so it is not the cut of the card |
