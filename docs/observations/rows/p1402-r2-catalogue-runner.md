# P1402 R2: `CatalogueRunner`, the one core run of a frontend that is not the CLI: rows

Card: [P1402 #2009](https://github.com/xmejkal/spark/issues/2009). The story plan (Opus, version 2) was revised after
the plan council: the everyday-model lens (L, Sonnet), the architecture lens (A, Opus) and the refuter (R, Opus,
deciding). spark-main decided the seven open choices of version 1, the PO's to change. Rows 1 to 14 are the council's,
rows 15 to 24 the build's, and rows 25 on the review's (the architecture lens and the refuter, Opus). This file holds the acted, raised and rejected findings only. 2026-11-29.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | refusing every `asks` Operation blocks a grant-covered deploy and the look's `needs_reply`, and `NOT_SERVED_ASKS` repeats `no_terminal` | A1, R1 | acted | no `asks` refusal and no such code; the area's own consent stays |
| 2 | the relay's seam is built now: `RunPolicy.make_consent` None by default, put into the world only when the effects hold `asks` | A1, R2 | acted | step 4, `TheConsentSeamTest`'s three tests, rows M11 and M12 |
| 3 | an Operation that takes no preset key could run on a project its str positional names | A3, R4 | acted | step 3a refuses it with `not_served`; row M8 |
| 4 | four Code objects and one new word in `CODES`; json.md says three cases of `not_served` | L6, R6 | acted | step 2 |
| 5 | a core fix names no describe and no HTTP route; the write's fix says "set yes to true" | L7, A5, R7 | acted | step 2's test holds both |
| 6 | the Path rule's docstring names the registry as the real guard | A2, R3 | acted | `LocalServerRunPolicy`'s docstring; the two items for P1410 [#2023](https://github.com/xmejkal/spark/issues/2023) are spark-main's comment |
| 7 | the steps are 1, 2, 3a, 3b, 4, 5, 6a, 6b, and the fd 1 test is red first in 3b | L2 to L5, R5 | acted | 3b's first test was red: the child wrote on fd 1 |
| 8 | print `why_not`'s and the runner's bodies, each row with its exact `find` | L1, R7 | acted | the rows file p1402-catalogue-runner.json, every anchor once |
| 9 | a new words.md section for this area | L7, L8, R7 | acted | step 6a: "Words for a frontend's run", words.md 108 of 400 lines |
| 10 | the Reporter is shared and holds no run state, so no run calls `finish()` | A6, R8 | acted | the runner's docstring |
| 11 | check_firmware.py hands `build_tool_outside_world`, so the map has no exception | A4, R9 | acted | step 5, with a test that reads the script's own call |
| 12 | "the base raises `SparkError(NOT_SERVED_ASKS)` from `make_consent`" | A1 | rejected | the refuter: deploy calls `make_consent` before it looks for a grant, and issue-grant reads any SparkError |
| 13 | merge only the preset keys the Operation takes | A3 | rejected | the refuter: it lets an Operation run on a project the request names |
| 14 | the words.md rows at line 73 or line 93 | L7, L8 | rejected | the refuter: those are the layout's table and the editors' screens |
| 15 | test_core's pin of the core's words (`test_the_core_codes_are_its_own_...`) changes | build | acted | the plan's new word: the list gains `not_served`, and no word left it |
| 16 | json.md's sentence comes in step 6a | plan | acted | it came in step 2, because `test_agents_md_names_every_code` went red on `not_served` |
| 17 | the check_firmware test patches `run_cli` with `mock.patch` | build | acted | rule T2 counts a `mock.patch` in a test file, and the baseline holds none for test_operation_catalogue, so the test reads the call's `outside_builder` with `ast` |
| 18 | two rows of main lost their anchor: p59's "every outcome exits 0" and p737's "the builder's values lose the json flag" | build | acted | their line moved (check_firmware.py's builder, run_cli's lambda into `bound_builder`): each row's text follows, with the same defect |
| 19 | M18 plants a defect on the same line of `bound_builder` as p737's row "the builder's values lose the json flag" | build, review | rejected | M18 is dropped: it plants the same defect as p737's row, whose second killer is `test_core.TheBoundBuilderTest` (both turned red under M18 by hand, with `RunCliTest`). 17 rows stay |
| 20 | a `make_consent` function set as a class attribute binds as a method, and gets the policy as `line` | build | acted | fixed: `RunPolicy`'s docstring says to set it on the instance or as a staticmethod, as the tests do. Replaced by row 26 |
| 21 | the parity round trip's time is unmeasured, and an answer could hold a time | plan | acted | the 19 ran in about 1 s, and each answered the same on both roads. Four of them (kept, need, signals, unverified) crash on both roads with their own flag left out, so their sameness is no parity of a real answer: the test names the four and P1414 [#2030](https://github.com/xmejkal/spark/issues/2030), and holds every other op to an answer that is no crash (review) |
| 22 | M1 to M18 are critical rows | plan | rejected | the PO's cap of 50 critical rows is full; the 18 rows have no tier, as R1's did |
| 23 | a private `_refused(code, sentence)` builds each refusal | plan | acted | `EveryCodeHoldsItsFixTest` reads every `Finding.of` of the core and wants a Code of `codes` at the call, not a variable, so each refusal calls `Finding.of` itself and `_refused` is gone |
| 24 | the new tests take `codes.NOT_SERVED` and its fixes as their expectation | hook | acted | `test_self_confirmation` failed on 36 reads: the tests of the runner and the catalogue now write each word and fix as a literal, and test_core pins the four Codes to their literal word, meaning and fix in one assertion, so MAY_READ gains the four names with the reason PINNED |
| 25 | the parity round trip counts a crash on both roads as parity | review | acted | fixed (fbc7d076): the ops whose answer holds code `crash` must be exactly kept, need, signals and unverified, named with P1414 [#2030](https://github.com/xmejkal/spark/issues/2030), and every other op answers; row 21 corrected |
| 26 | `make_consent` as a class attribute binds as a method ("takes 1 positional argument but 2 were given") | review | acted | fixed (a61ba40d): `RunPolicy(preset=None, make_consent=None)` stores both on the instance, and `LocalServerRunPolicy(project, make_consent=None)` hands them on. Red first: `RunPolicy() takes no arguments`. The docstring's warning and the class-level `preset` are gone |
| 27 | the override of `why_not` has no annotation that matches the base | review | acted | fixed (5fb904b1): both are `-> Optional[Finding]` |
| 28 | the builder test reads check_firmware.py alone | review | acted | fixed (6869e007): every `scripts/*.py` that calls `run_cli` hands `outside_builder_for`'s builder for each op it serves, the default of run_scenario's `outside_builder or build_tool_outside_world` too. A planted bare builder for firmware turned check_firmware.py and run_scenario.py red |
| 29 | M18 repeats p737's row | review | acted | fixed (9b993f50): M18 is dropped, 17 rows stay, and row 19 is rejected. `--anchors`: 5789 rows, every anchor once |
| 30 | the no-preset and the beyond-writes refusals take `not_served`'s own fix, "pick one of the operations this frontend lists", for an op the frontend lists | review | acted | fixed (79d314f4): `NOT_SERVED_NO_PRESET` and `NOT_SERVED_BEYOND_WRITES`, red first in test_core's pin and in four runner tests |
| 31 | words.md's `not_served` row and json.md's sentence leave out cases | review | acted | fixed (4a789b40): words.md adds a run beyond reads and writes, and json.md names the five cases inside its line (427 of 427) |
| 32 | the runner, a core module, imports `core/cli.py`, which holds the CLI frontend | review | rejected | `core/cli.py` is a core module that holds `run_operation` for any frontend, beside `run_cli`, and R1 made `checked_values` its one public way for a frontend that is not the CLI |
