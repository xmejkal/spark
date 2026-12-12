# P2049: the LED's glass keeps its red on both draw paths: rows

Card: [P2049 #2908](https://github.com/xmejkal/spark/issues/2908). The plan (v2, after the plan council), then the build. This file holds the acted, raised and rejected findings only. 2026-12-12.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the composer blends the see-through glass in a linear half-float target, so the dome turns pink; the plain draw to the canvas does not | plan refuter | acted | `draw()` renders the plain world, then `OutlinePass.render` with null buffers adds the ring; no composer is left; the dome crop at close gives 180,70,71 on the whole board and on the outlined step (before: 183,123,121); `switch_3d.test` pins the order and the mutation rows `p2049-led-glass.json` |
| 2 | v1's opaque lens | plan v1 | rejected | the review found a fix that keeps the see-through lens |
| 3 | the ring loses the 4-sample anti-aliasing and the OutputPass | plan risks | raised | for the PO's eye in the PR's before-and-after shots; the ring looks as clean in the close and angle shots; destination named before the merge |
| 4 | P2050 #2909: the fix removes the composer, most of P2050's cost | plan | raised | comment on #2909 with the measured work times (outlined step 8.0 to 3.9 ms at pixel ratio 1, 21.9 to 7.5 ms at 2); spark-coordinator decides whether P2050 is met |
