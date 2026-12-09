# P1727: the web page answers the look's board question: rows

Card: [P1727 #2459](https://github.com/xmejkal/spark/issues/2459). The plan writer (Opus) wrote the plan, the refuter and
the architecture lens (Opus) checked it. This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | on `--web` the look's person step is `pressable`, so the page shows a button that opens the look again, asks the same question again and hides the line to run | plan refuter (round 1, item 3) | acted | step 0: `LookView` draws every step as a line to copy when `data.open` holds a question; `look_view.ts:4` and `screens/README.md` say so; a test with a pressable fixture and a mutation row |
