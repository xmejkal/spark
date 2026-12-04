# P1566: the hole search by kind

Card: [P1566 #2227](https://github.com/xmejkal/spark/issues/2227). This file holds the acted, raised and rejected findings of the build. 2026-12-04.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | edit-layout holds a breadboard constant and, on a perfboard, reads every hole and matches none | plan council of P1527 slice 1, lens 9 | acted | `SurfaceKind.holes_that_may_stand` gives the names; the breadboard's member holds `TERMINAL_HOLE` and `MOST_TRIES` and keeps the logic as it was; the default (the perfboard) gives none and reads no hole |
| 2 | the mutation row of the farthest-first order anchored in edit_layout.py | the move | acted | moved to breadboard_kind.py with the same defect; a row for the default and one for the taken hole are new |
