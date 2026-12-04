# P1595: a refusal over an open preview keeps the unkept picture's label: rows

Card: [P1595 #2269](https://github.com/xmejkal/spark/issues/2269). Found by the refuter on #2268 (P1594), 2026-12-04. This file holds the hand-run bun mutation rows of `refuse` in `screens/src/screen.ts`, each planted by hand and run against `screens/tests/screen.test.ts`.

| # | mutation | status | evidence |
| --- | --- | --- | --- |
| 1 | `refuse` always hides the strip (the old code) | caught | "a refusal over an unkept preview keeps the strip and the Preview line" fails |
| 2 | `refuse` never hides the strip | caught | "a refusal over a kept move hides the strip" fails |
| 3 | the guard reads "Step" instead of the Preview label | caught | the unkept test fails |
