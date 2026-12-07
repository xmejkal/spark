# P1708: on the web page a drag works on a scene with no holes: rows

Card: [P1708 #2437](https://github.com/xmejkal/spark/issues/2437). This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a drag on the `--web` page does nothing on the default `show-layout` run | spark-artifact's Chrome look of #2436 | acted | `breadboardKit` returned null when the scene held no holes, before it asked the host for every hole (`drag_view.ts`), and `BreadboardMover` kept only the grabs whose hole the snap knew when it was built. The kit is now built when the host can fetch the holes, and the mover reads its grabs from the snap each time |
| 2 | the App's `everyHole` needs a second copy for the web page | the card | rejected | the web page draws through the same `AppDrawer`, so its `holes` hook already serves it; the cause was the early return |
