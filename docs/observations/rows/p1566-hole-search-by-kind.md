# P1566: the hole search by kind

Rows: acted, raised and rejected findings only.

| # | Finding | From | Destination | What |
|---|---------|------|-------------|------|
| 1 | edit-layout holds a breadboard constant and, on a perfboard, reads every hole and matches none | plan council of P1527 slice 1, lens 9 | acted | `SurfaceKind.holes_that_may_stand` gives the names; the breadboard's member holds `TERMINAL_HOLE` and `MOST_TRIES` and keeps the logic as it was; the default (the perfboard) gives none and reads no hole |
| 2 | The mutation row of the farthest-first order anchored in edit_layout.py | the move | acted | moved to breadboard_kind.py, same defect; a row for the default and one for the taken hole are new |
