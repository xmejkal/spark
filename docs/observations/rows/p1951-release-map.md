# P1951: the release map names the board's cards for v0.11, v0.12 and v0.14: rows

Card: [P1951 #2780](https://github.com/xmejkal/spark/issues/2780). Docs only. One refuter (Opus) read commit d41f916d0
against the board's slices through the REST Projects API. This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | STORY_MAP's v0.14 row says "P347 (#442) is parked", but #442 is closed as not planned (2026-12-10) | refuter | acted | the row says "P347 (#442) is closed as not planned" |
| 2 | VISION's v0.12 row files P1949 under "3D does everything 2D does", but P1949 is a normal full view in 2D and 3D, and the done-when leaves the full view out | refuter | acted | the row names P1948 and P1949 apart, and its done-when adds "with a normal full view beside the dimmed one in 2D and 3D" |
| 3 | the order of the cards inside a slice is not checked against the board's own position order | refuter | rejected | dropped because the rows follow spark-main's order of 2026-12-11, and the board's position order is not a release decision |
