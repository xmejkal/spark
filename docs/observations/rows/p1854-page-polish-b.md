# P1854: the build and design-check screens' words, PR B: rows

Card: [P1854 #2657](https://github.com/xmejkal/spark/issues/2657), built on `b120781ad` (origin/main).

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | add page rows in `FIX_ON_PAGE` for the two fixes that name `/spark:init` | plan | rejected | dropped because those are the fixes of codes, and the page's findings already say their own pair (`page_findings`); no problem's `fix` names `/spark:` |
| 2 | the `/spark:init` and `physics.rails` words reach the page as `unchecked` lines, which the plan did not name | build | acted | `check_design.line_on_page` and `unchecked_on_page`; the dry run's picture 11 |
| 3 | the maker's kept list keeps the rows that ask something (`changed`, `not written` and so on) | build | acted | only `wrote`, `replaced` and `unchanged` are left to the developer mode; `merged` stays, because the browser walk caught its loss (P1872) |
| 4 | the developer mode of `--web` also gets the short detail of an ok build and simulation row | build | rejected | dropped because the server puts the page's words in place for both modes (P1743); the CLI and stdio keep `detail` |
