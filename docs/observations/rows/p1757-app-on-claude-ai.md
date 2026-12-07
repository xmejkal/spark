# P1757: the App's flat key, its resource `_meta` and the true App sentence: rows

Card: [P1757 #2496](https://github.com/xmejkal/spark/issues/2496). claude.ai drew no App for spark's tools. This file holds the
acted, raised and rejected findings of the plan check. 2026-12-07.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the P1302 row anchors on `ui["resourceUri"] = APP_FOR[name]`, which the change rewrites | refuter | acted | the row's `find` follows the new line; the test keeps its name `test_the_tool_links_the_app` |
| 2 | "Say that the viewer shows it only after ..." is an order, and "Claude cannot see the host's screen" is false where Claude sees it | refuter | acted | `APP_UNSEEN` is " Claude cannot tell whether it did." |
| 3 | the toy's `resources/list` probably carried the resource `_meta`; spark's carried none | refuter | acted | `list_resources` passes `meta=calls.APP_META` (fallback F1, one look per cause costs the PO time) |
| 4 | fallbacks F2 (csp, prefersBorder) and F3 (server version) | plan | raised | not built: after the online look, a card only if the look still shows no App |
| 5 | a perfboard's `structuredContent` (153,720 bytes) is over claude.ai's limit | plan | raised | a card to be proposed by spark-main (R3 of the plan) |
