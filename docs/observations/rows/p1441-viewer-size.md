# P1441: the App reports its size, and the step words keep one height: rows

Card: [P1441 #2066](https://github.com/xmejkal/spark/issues/2066), use cases 1 and 2 of the PO's viewer feedback of
2026-11-30, under P1438 #2060. The review: the everyday lens on Sonnet, a look in Chrome against the ViewerWidget
artboard by spark-artifact, and the refuter on Opus. This file holds the acted, raised and rejected findings. 2026-11-30.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the height leaves out the body's margins, so the frame cuts the Back/Next bar | lens | acted | the size is read on the root element (bb19047d), then as the ext-apps SDK reads it (3fef7868) |
| 2 | the "Not connected" text gets no size report | lens | acted | `reportSize` also runs after `refuse` in `app.ts` |
| 3 | the 3-line clamp cuts spark's own instruction: step 8 at 300 px loses "to the GND rail" | Chrome look | acted | no clamp; `fitWords` sizes the box once per width to the tallest step |
| 4 | the measuring copy lost the words' font: 54 px against 96 px | refuter | acted | the ghost keeps the words' class; `fit_words.test.ts` |
| 5 | the reported height never shrinks: the root's scrollHeight is never less than the frame | refuter | acted | `max-content` read of the root, width from `window.innerWidth`, root and body observed; a test sends a smaller height for smaller content |
| 6 | the shell test rejects only line-clamp or ellipsis | refuter | acted | `shell.test.ts` also rejects max-height with overflow hidden |
| 7 | app.html and page.html repeat the step and words CSS | lens, Chrome look | raised | P1460 #2085 (one stylesheet), comment of 2026-11-30 |
| 8 | the step line is 0.85rem #666; the design is 13 px, weight 600, #5B6270 | Chrome look | raised | P1460 #2085, comment of 2026-11-30 |
| 9 | the size report can loop | refuter | rejected | growing the frame does not resize the root element, so the observer does not fire again |
| 10 | a 0 measure or an empty scene breaks the sizing | refuter | rejected | an empty scene throws before `fitWords`; a hidden frame measures again when its width changes |
| 11 | the bundle is stale | refuter, lens | rejected | every source sha256 and the bundle's match `viewer.sources.json` |
| 12 | the viewer writes a sentence of its own | lens, refuter | rejected | the only new words are "Step N of M", a label from the numbers |

Not tested: how Claude Desktop handles `ui/notifications/size-changed`. The PO's look at the frame is that test.
