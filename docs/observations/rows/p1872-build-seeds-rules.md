# P1872: the build names the rails, so nobody has to init again: rows

Card: [P1872 #2685](https://github.com/xmejkal/spark/issues/2685). Plan council: one lens on Sonnet and the refuter on
Opus, two rounds. This file holds the acted, raised and rejected findings only.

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
| 11 | with `i2c_buses` filled and `i2c_hz` null, physics answers `i2c-rise-time` could-not-run on an I2C board | second refuter | raised | true as `init --force` gives today; the home stays on Check the design for such a board; not this card's to fix. Destination to name before the merge: a card or a comment on an open card (the builder filed none) |
| 12 | the rails sentence of the build offer sits after the history sentence, not directly after `BUILD_MESSAGE` | build | acted | it reads with the other conditional sentences and every old `assertIn` holds; no page word moves |
| 13 | `keep_rails` takes `requirements_file` and `kept` beside the plan's `(destination, stages)` | build | acted | the gates of rows 2 and 9 of the councils need them |
