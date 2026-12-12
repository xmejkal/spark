# P2049: the LED's glass keeps its red on both draw paths: rows

Card: [P2049 #2908](https://github.com/xmejkal/spark/issues/2908). The plan (v2, after the plan council), then the build. This file holds the acted, raised and rejected findings only. 2026-12-12.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the composer blends the see-through glass in a linear half-float target, so the dome turns pink; the plain draw to the canvas does not | plan refuter | acted | `draw()` renders the plain world, then `OutlinePass.render` with null buffers adds the ring; no composer is left; the dome crop at close gives 180,70,71 on the whole board and on the outlined step (before: 183,123,121); `switch_3d.test` pins the order and the mutation rows `p2049-led-glass.json` |
| 2 | v1's opaque lens | plan v1 | rejected | the review found a fix that keeps the see-through lens |
| 3 | the ring loses the 4-sample anti-aliasing and the OutputPass | plan risks | raised | a comment on P2037 #2894, the realistic look (https://github.com/xmejkal/spark/issues/2894#issuecomment-7659869736); spark-coordinator showed the PO the before-and-after shots on 2026-12-12; the PR refuter saw the halo as clean at pixel ratio 1, pixel ratio 2 not seen |
| 4 | P2050 #2909: the fix removes the composer, most of P2050's cost | plan | acted | folded in on spark-coordinator's word: the outlined step's work at v=angle went from 8.0 / 21.9 ms to 3.9 / 7.5 ms at pixel ratio 1 / 2, under the kept looks' 5.3 / 9.2 (findings-cost.md, the same kit), so this PR closes #2909 too |
| 5 | the ring's colour goes to the sRGB canvas with no encode, so it can look darker | PR lens | rejected | the PR refuter's shots (refute2-p2049-*.jpg) show the same halo side by side; the canvas keeps its own anti-aliasing (`antialias: true`) |
| 6 | `outline.setSize` takes fractional sizes at pixel ratio 1.25 or 1.5 | PR lens | rejected | the composer passed the same unrounded `width * pixelRatio` to its passes before, so nothing changed |
| 7 | the test does not pin the `selectedObjects.length > 0` guard | PR lens | rejected | dropping the guard changes nothing: `OutlinePass.render` itself does no work with nothing selected (OutlinePass.js:310) |
| 8 | nothing tests `fit()`'s `outline.setSize`, so the ring's buffers could stay 1x1 | PR refuter | acted | one more check in the P2049 test and a third mutation row; the row applied by hand gives 29 pass, 1 fail |
| 9 | the README's P2049 parenthesis is dense, mid-sentence | PR lens | acted | its own sentences in `screens/README.md` |
