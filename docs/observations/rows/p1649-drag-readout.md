# P1649: the trail drag never leaves a dry run waiting, keeps words on its own pad and names the trail first: rows

Card: [P1649 #2347](https://github.com/xmejkal/spark/issues/2347). This file holds the acted and rejected findings of the review only. 2026-12-05.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a run that never settles keeps `busy` set after a cancel, so every later pad waits (the dev page's fetch has no limit, `McpHostRunner` gives up after 30 s) | review | acted | each run has a token; `cancel()` clears `busy` and a run that settles after it frees and tells nothing; a pad change (`supersede`) keeps one run at a time; bun tests and two mutation rows |
| 2 | a runner that throws at once is not a shipped path | review | rejected | both runners are async, so the guard in `result()` is harmless and not the real fix; it stays as a guard and is named so in its test and row |
| 3 | an asker (`done`) that throws hangs the next run | review | rejected | it does not hang: `busy` is cleared before `done` runs |
| 5 | the hover line has no Enter hint | review | rejected | a mouse has no Enter; the pick line has it |
| 7 | the lateAt tests skipped the wait until the late answer arrived | review | acted | the assertion now runs after every arrow, with the late answer arriving after 0 to 4 arrows or never |
