# P1869: the drawer says what a project holds that is gone (PR 1): rows

Card: [P1869 #2678](https://github.com/xmejkal/spark/issues/2678). Plan `p1869-drawer-held-and-counts.md` and its refuter. This file
holds the acted, raised and rejected findings only (rules.md). 2026-12-11.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the plan's Gone chip (option A2) keeps P1769's review finding 1 but adds a chip the PO's option A of 2026-12-08 left out | plan, choice 1 | acted | the delegated choice 1 is option C (no chip) and A1: a held part at 0 stays in All and Held, so P1769's finding 1 is reversed in part, with its test and its mutation row 19 changed in the same commit |
| 2 | "PR 1 adds no line to drawer.py" is wrong, because the filter is in `DrawerQuery.select` | refuter fix 2 | acted | way (a): `select` keeps a held row at 0 in All and Held, and `summary` and the `SUMMARY_*` words moved to list_drawer.py (drawer.py 586 of 600 lines) |
| 3 | "N parts you own" would count a part you do not own | refuter fix 2 | acted | the summary's owned, known and held counts read only the rows with a count that is not 0, and `gone_held_says` adds the gone sentence, so the two add up to the rows |
| 4 | help, docs and the comment still say that a held part at 0 leaves the list | refuter fix 4 | acted | the `--filter` help and web-tools.json, json.md, commands/drawer.md line 29 and the comment at the filters changed |
| 5 | the row needs its own "none left, held by <project>" words | refuter fix 5 | acted | `none_left` on the row, built in list_drawer.py, printed as-is by `DrawerView` |
| 6 | the dry run's gap 5 (the step between rows, a few pixels off) | the card | raised | card P1854 #2657, which holds the page's polish: it is a layout fix, so it is not built here |
