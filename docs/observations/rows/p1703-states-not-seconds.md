# P1703: the perfboard router's speed check counts states, not seconds: rows

Card: [P1703 #2428](https://github.com/xmejkal/spark/issues/2428). This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `ThePassLineTest` fails a push on a loaded Mac: wall-clock 1.07 s, 1.84 s, 2.0 s and 2.70 s against a 1 s bound | the card, the P1688 and P1697 pushes | acted | the check reads `router.expanded`, a count that is the same on every machine, against a bound per project (today's count and 10%) |
| 2 | CPU time (`time.process_time`) is enough | spark-main | rejected | it read 1.08 s for button-light-xiao under memory pressure 2, so it fails on load too |
| 3 | the bound still catches a slower router | spark-main | acted | with the order memory off the counts are 50 143 and 49 009, over 39 400 and 48 800: both tests fail. One mutation row, proved with `--anchors` |
