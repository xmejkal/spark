# P1872: the build names the rails, so nobody has to init again: rows

Card: [P1872 #2685](https://github.com/xmejkal/spark/issues/2685). Plan council: one lens on Sonnet and the refuter on
Opus, two rounds. PR review: one lens on Sonnet and the refuter on Opus (rows 14 to 23). This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | seeding only the rails leaves `must_not_float` and `i2c_buses` empty, and compare_design answers could-not-run | refuter | acted | `seed_rules` writes init's own merge `merged(was, rules_for(nets, parts))`; `TheBuildSeedsTheRulesTest` pins the lists; mutation row 2 drops the lists |
| 2 | seed only when this build wrote `dist/` and the build stage ended ok | refuter | acted | `keep_rails` reads the `dist` entry's `did == WROTE` and `_built(stages)`; test, mutation rows 7 and 8 |
| 3 | write only when the new rails are non-empty | refuter | acted | `seed_rules` returns `([], [])` for nets that are all buses; test, mutation row 5 |
| 4 | the physics fix text said to re-run init | refuter | acted | `physics_check.py` says "Build again: the build names the rails" |
| 5 | the kept entry must say how to undo the write and its two side effects | refuter | acted | `RAILS_WHY` names the file and the key, the rewritten `//` note and the refilled list |
| 6 | `MERGED` is a new `did` word beside `WROTE`; the walk expects the row, not any "merged" | lens | acted | `kept_files.MERGED`, `json.md` lists it, the walk expects `merged\s+rules\.json` |
| 7 | `has_no_rails` and `seed_rules` take the project | lens | acted | both take `project`; the path stays inside `project_setup` |
| 8 | the physics case asserts only that `rails-not-stated` is gone | lens | acted | `test_the_physics_check_no_longer_says_the_rails_are_not_stated` |
| 9 | in the walk requirements.json is written before init, so init fills the lists already | second refuter | acted | the walk keeps its init before the build; only the "init again" step goes |
| 10 | a build of a requirements file kept elsewhere seeds the rails but not the lists | second refuter | acted | said in the `--keep` help, `json.md` and `build.md`; `design_in`'s notes go into the entry's `why` |
| 11 | with `i2c_buses` filled and `i2c_hz` null, physics answers `i2c-rise-time` could-not-run on an I2C board | second refuter | raised | true as `init --force` gives today; the home stays on Check the design for such a board; not this card's to fix. Filed as [P1981 #2817](https://github.com/xmejkal/spark/issues/2817), under the checks epic #157 |
| 12 | the rails sentence of the build offer sits after the history sentence, not directly after `BUILD_MESSAGE` | build | acted | it reads with the other conditional sentences and every old `assertIn` holds; no page word moves |
| 13 | `keep_rails` takes `requirements_file` and `kept` beside the plan's `(destination, stages)` | build | acted | the gates of rows 2 and 9 of the councils need them |
| 14 | the `why` said "to undo, take the physics.rails key out", but a missing key names no rail, so the next build writes it back | lens, refuter | acted | `RAILS_WHY` now says to edit `physics.rails`, and that a file with no rail gets them again at the next build |
| 15 | a `physics` that is no object (`"see the wiki"`) re-seeds on every build and says it merged rails it never wrote | refuter | acted | `has_no_rails` is False for a `physics` that is no object and not null; test `test_a_physics_that_is_no_object_is_left_alone_on_every_build`, mutation row 11 |
| 16 | dropping `+ notes` from the entry's `why` fails no test | lens | acted | test `test_a_requirements_file_that_would_not_read_is_a_note_in_the_entry`, mutation row 12; rows 4, 11 and 12 run by hand: caught |
| 17 | `commands.md` still said init runs again after the first build, with `--force` | lens | acted | it now says the build names the rails when `rules.json` names none |
| 18 | `json.md:32` and `build.md:45` show the old init line | lens, refuter | rejected | both are recorded runs of 2026-10-05 (spark 0.6.0) under a dated `output:` comment; the plan keeps recorded runs as they were recorded |
| 19 | the XIAO bullet in `build.md` is re-wrapped | lens | rejected | the join keeps `build.md` within its line budget (209) |
| 20 | no blank lines before `class TheBuildSeedsTheRulesTest` | lens | acted | two blank lines added |
| 21 | `test_flow.py` should read `flow_codes.RAILS_MESSAGE` through the module | lens | rejected | `test_flow.py` does not import `flow_codes` as a module; the direct import is the file's own form |
| 22 | `keep_rails` writes the whole rules file but is named for rails | lens | rejected | the plan chose the name beside `keep_pins`; its docstring says it merges the rules file |
| 23 | the walk without `init --force`, three mutation rows, imports and interfaces | refuter | rejected | `tests.test_browser_walk` 28 tests OK; rows 4, 7, 8 caught; `test_architecture` 102 OK; CLI, MCP and `--web` all run `keep_all` |
| 24 | the look in Chrome (1280 px): a project inited before its build, built on `--web`, then Check the design | lane session | verified | the build screen shows `merged  rules.json` with its sentence; physics answers OK; the home's next step is Check the firmware. The window did not narrow to 375 px, so the narrow row grid was not seen (older than this change) |
| 25 | the `--web` yes card shows the Operation's effect words, not the build offer's effect sentences, so the rails sentence reaches the chat and page.html but not that card | lane session | raised | older than this change. Put as a comment on [P1740 #2476](https://github.com/xmejkal/spark/issues/2476), which holds the yes card's words |
