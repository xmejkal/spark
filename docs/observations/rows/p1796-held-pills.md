# P1796: the pills on the needs parts are cut at the card edge: rows

Card: [P1796 #2564](https://github.com/xmejkal/spark/issues/2564). No plan: one CSS rule, no new logic.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | "Held by ..." and "Picked for ..." names are cut, because `.pill` never wraps | journey look 2026-12-09; the PO: "Yes, wrap all names" | acted | `#journey .cards .pill` wraps; the pills outside the part cards keep one line |
