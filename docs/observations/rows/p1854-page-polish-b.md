# P1854: the build and design-check screens' words, PR B: rows

Card: [P1854 #2657](https://github.com/xmejkal/spark/issues/2657), built on `b120781ad` (origin/main).

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | add page rows in `FIX_ON_PAGE` for the two fixes that name `/spark:init` | plan | rejected | dropped because those are the fixes of codes, and the page's findings already say their own pair (`page_findings`); no problem's `fix` names `/spark:` |
| 2 | the `/spark:init` and `physics.rails` words reach the page as `unchecked` lines, which the plan did not name | build | acted | `check_design.line_on_page` and `unchecked_on_page`; the dry run's picture 11 |
| 3 | the maker's kept list keeps the rows that ask something (`changed`, `not written` and so on) | build | acted | only `wrote`, `replaced` and `unchanged` are left to the developer mode; `merged` stays, because the browser walk caught its loss (P1872) |
| 4 | the developer mode of `--web` also gets the short detail of an ok build and simulation row | build | rejected | dropped because the server puts the page's words in place for both modes (P1743); the CLI and stdio keep `detail` |
| 5 | a board's own "--offline but no cached header" line lost the board's name behind the general sentence | review, screen lens | acted | `line_on_page` keeps the name before the page's row |
| 6 | the maker's build page showed the rules file's own words ("a // note", "physics.rails") on the merged row | review, screen lens | acted | `kept_files.RAILS_WHY_ON_PAGE` |
| 7 | "another version of the board tool than spark was measured on" is unclear | review, screen lens | acted | `OTHER_CORE_ON_PAGE` says it plainly |
| 8 | the ok simulation row dropped that it has limits (P37) and that a test cannot read the board's prints (P190) | review, refuter | acted | the row keeps the count and the serial warning; the named limits stay in the CLI |
| 9 | a build with an unread board tool version said nothing (P51) | review, refuter | acted | `UNKNOWN_CORE_ON_PAGE` |
| 10 | an ambiguous input lost its name and files behind the general sentence | review, refuter | acted | `line_on_page` keeps them and drops only how the CLI chooses |
| 11 | any future "physics.rails:" line would take the no-power-line sentence | review, refuter | acted | keyed by `NO_RAIL_LINE`, tied to `physics_check` by a test |
| 12 | "Left open:" lines and the footprint chip stay technical | review, screen lens | raised | comment on #2657 |
| 13 | the simulation row's converter notes stay off the page (CLI and --json keep them) | build | raised | comment on #2657 |
