# P1708: on the web page a drag works on a scene with no holes: rows

Card: [P1708 #2437](https://github.com/xmejkal/spark/issues/2437). This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a drag on the `--web` page does nothing on the default `show-layout` run | spark-artifact's Chrome look of #2436 | acted | `breadboardKit` returned null when the scene held no holes, before it asked the host for every hole (`drag_view.ts`), and `BreadboardMover` kept only the grabs whose hole the snap knew when it was built. The kit is now built when the host can fetch the holes, and the mover reads its grabs from the snap each time |
| 2 | the App's `everyHole` needs a second copy for the web page | the card | rejected | the web page draws through the same `AppDrawer`, so its `holes` hook already serves it; the cause was the early return |
| 3 | the fix in `drag_view.ts` has no test: putting the early return back passes every test | lens, refuter | acted | `breadboardKit` is exported and a test builds it for a scene with no holes and a host that fetches them; a second mutation row plants the old return, and the test catches it (1 fail) |
| 4 | the mover's `every` means all grabs, while "every" elsewhere means every hole | lens | acted | renamed `allGrabs` |
| 5 | when the host's fetch of every hole fails, the kit stays empty and the readout still tells how to move a part | lens, refuter | rejected | the same server answered `show-layout` the moment before, so the fetch of the same call with holes "all" failing is rare, and `everyHole` asks again at the next open. A sentence for it would be a viewer's own words |
| 6 | the getter filters on every pointer move | lens, refuter | rejected | about 30 grabs against a Map, microseconds (the refuter's count) |
| 7 | a grab 125 ms after a cold draw, before the holes arrive, is held with no dot and no preview until the next pointer move | spark-artifact's Chrome look (frame `spark-looks/p1708-chrome-look/03_cold-grab_at-125ms_held_no-answer.jpg`) | rejected | a person reaches the breadboard's step 9 after eight Next presses, so a grab inside the first 222 ms cannot come by hand; the next move after the holes arrive gives the dot and the preview |
