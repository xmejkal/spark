# P1534: the chat reaches needs and the build through the MCP server: rows

Card: [P1534 #2188](https://github.com/xmejkal/spark/issues/2188). Rows 1 to 9 are the plan check's (an Opus refuter and the
architecture lens, decided by spark-main), rows 10 on the build's. This file holds the acted, raised and rejected findings
only. 2026-12-06.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | one core reader says which argument is a path | plan check | acted | `Operation.path_arguments()` (a `Path` kind, or a `path_token` index) and `paths_of(values)`; both policies, the schema and the `~` expansion read them |
| 2 | the field is `path_token`, not `path` | plan check | acted | `Argument.path_token`, commented beside `payload` |
| 3 | `move-hold`'s `move` is a path too | plan check | acted | `path_token=(0, 1)`: both FROM and TO are project folders, so a tuple of indexes, not the plan's `1` alone. The test reads the catalogue, so no list argument is missed (`step`'s `project_and_step` was one) |
| 4 | `PROJECT_DESTS` is `REQUIRED_PATHS` | plan check | acted | `policy.REQUIRED_PATHS`, its comment says it repeats what `written_project` knows |
| 5 | the privacy mask reads `written_project` | plan check | acted | `CatalogueRunner.run`; a test with an Operation whose `keep` is the folder it writes to |
| 6 | `scenario` is relative to the project | plan check | raised | PR 2 of the card (check-firmware, run-scenario): `scenario` is a `Path` kind, so `path_arguments` lists it, and MCP would ask it absolute. PR 2 gives it its own rule before it joins `ALLOW`; no test of this PR names it |
| 7 | build-board over MCP builds in the flow's form | plan check | acted | `requirements` must be `<keep>/requirements.json`, `sim_dir` hidden and refused; a test for each refusal |
| 8 | the end-to-end test needs the real engine and never takes `could-not-run` | plan check | acted | `TheBuildOverMcpTest.test_a_kept_move_changes_the_sheet_the_next_build_writes_P1534`; run with `PATH=/usr/bin:/bin` it fails with `tool_missing` |
| 9 | a test for `~` in pick's item 0 | plan check | acted | `TheThreeWritesTest.test_a_tilde_in_pick_s_item_0_runs_on_the_expanded_project` |
| 10 | the plan's end-to-end test (a move after a build) cannot move the LED: after a build the resistor is placed, so `19b.f` is refused (`pin-off-row`) | build | acted | the test moves on one copy of the golden project, builds both copies, and compares their `breadboard.md` |
| 11 | the old row-anchors of the policy and the runner moved | build | acted | ten rows of five tables were retargeted to the new lines (same mutation, same test); `--anchors` finds every anchor once |
| 12 | `build-board`'s own description says "omit for the reference design" | build | raised | the schema now requires `requirements`, so the sentence misleads a model that reads only the description; fixed: `BuildBoard.step_help` is the help that a frontend serving the build step lists, and the Argument's help stays the CLI's |
| 13 | claude.ai asked nothing before a write | plan | raised | P1517 [#2156](https://github.com/xmejkal/spark/issues/2156), already open |
| 14 | a model's `build-board` call blocks stdio; Desktop's time limit is unknown | plan | raised | P1443 [#2068](https://github.com/xmejkal/spark/issues/2068): to time a model's call too |
| 15 | `requirements` cannot finish a removal in a chat, because its yes comes through a `--replies` file | plan check | raised | the card's own line; the README says it |
| 16 | the plan's `values_for(operation, given)` would change the policy's test calls | build | acted | `values_for(name, given)` stays and finds the Operation in `operation_catalogue.CATALOGUE`, so the present tests stay unchanged |
| 17 | a dry run of the three writes still asks in Desktop | plan | rejected | the hints are static, accepted in the plan; the README says it |
| 18 | a next step of `show-flow` carries the store's path in `env` unmasked | fix pass, refuter | acted | `calls._without_store` leaves `SPARK_HOME` out of a step's env over MCP; a test |
| 19 | the other path arguments (`keep.file`, `keep-picture.file`, `read.datasheet`, `features-set.file`, `check-design` circuit, rules and package, `assign-pins` requirements) are no path | fix pass, refuter | acted | `path_token=0`; a catalogue test walks every `str` whose help says file or folder, with a reason for each that is not one |
| 20 | `check-design --boards` is a list of files of any length | fix pass | raised | a `path_token` marks one index, so its files stay unmarked: a card to let a path token mean every item |
| 21 | the policy asked `if operation.name == "build-board"`, and the schema and `values_for` took their own lookups | fix pass, architecture lens | acted | `Operation.step_refusal`, `unset_in_step` and `step_help`, read by the policy for every Operation; `values_for` takes the served Operation; `listed_schema` and `_tool` take it too |
