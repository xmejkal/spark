# P1703: the perfboard router's speed check counts states, not seconds: rows

Card: [P1703 #2428](https://github.com/xmejkal/spark/issues/2428). This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `ThePassLineTest` fails a push on a loaded Mac: wall-clock 1.07 s, 1.84 s, 2.0 s and 2.70 s against a 1 s bound | the card, the P1688 and P1697 pushes | acted | the clock line is gone. The speed stays held in states by `test_perfboard_numbers` (`test_the_states_taken_stay_under_a_tenth_over_what_the_build_saw`, P1523 rows row 8), which the same input counts the same on every machine |
| 2 | CPU time (`time.process_time`) is enough | spark-main | rejected | it read 1.08 s for button-light-xiao under memory pressure 2, so it fails on load too |
| 3 | a new state bound in `ThePassLineTest` repeats the P1523 test (39 371 and 48 798 on the same projects) | refuter | acted | the new bound and its mutation row are dropped: one place for one job |
| 4 | the state count is the same on every machine and hash order | refuter | acted | the same 35 792 and 44 362 under `PYTHONHASHSEED` 0, 1, 12345 and random. The heap breaks ties by `tie_key` |
| 5 | a state count cannot see a router that gets slower per state, or time outside the search, and no test now reads the clock | refuter | raised | dropped because: a clock bound cannot hold on this 8 GB Mac under load (row 1), and per-state cost changes show in review. A timing check outside the gate is a choice for a later card if it is ever needed |
