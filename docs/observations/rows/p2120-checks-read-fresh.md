# P2120: the checks refuse a stale build, with read_built's answer: rows

Card: [P2120 #2994](https://github.com/xmejkal/spark/issues/2994). The plan was revised after the plan lens (Sonnet), the
architecture lens (Opus) and the refuter (Opus). This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | check_all's refusal must print what the sheet prints for the same stale project | plan lens | acted | `AStaleBuildIsRefusedTest.test_a_stale_build_is_refused_by_check_all_in_one_sentence` runs both and compares the sentence (the sheet prints no separate fix line for a NotBuiltError) |
| 2 | a test must fail when a code a check refuses with says only "wire" | plan lens | acted | NOT_BUILT and BUILD_FAILED say "wire or check"; `test_each_code_a_check_refuses_with_says_check_where_it_says_wire` |
| 3 | `--help` must say a circuit with no requirements.json is read as given | plan lens | acted | `built_circuit.REFUSED_HELP` is in check_all's details and `--circuit`, and in each lone script's help |
| 4 | the stale codes need a page form with no command | architecture lens | acted | six rows in `UNCHECKED_ON_PAGE`; `test_the_page_form_of_each_refusal_names_no_command` |
| 5 | a third test class writes `[]` beside a requirements.json with no built-from.json | refuter | acted | `TheCheckRecordIsWrittenTest` holds a real build of the board and one part (`tactile-button`, its circuit holds `Mcu` and `TactileButton`) with built-from.json; the counts are `could_not_look` 2, first check physics; two tests write their ports into that circuit |
| 6 | `FORWARDED_CODES` needs the new forwarding sites | refuter | acted | `CheckDesign.run` and `rules_check.read_inputs` are added to the scan's allowed sites |
| 7 | p935-checks.json's anchor line is rewritten by S2 | refuter | acted | the row's find and replace follow the line |
| 8 | `test_the_nearest_project_wins` has a car folder that is its own project and holds no part record, so loader refuses it | build | acted | the test copies the parent's `parts/` into the car folder, so the car project holds the part |
| 9 | a record hashes raw bytes and the repo has no .gitattributes, so a CRLF checkout would refuse every fixture | refuter | rejected | dropped because spark runs on the PO's Mac today and P2111 made the rule |
| 10 | the check record hashes no part record, so an old ok record stays current after a part record edit | plan, refuter | raised | comment on P2121 [#2995](https://github.com/xmejkal/spark/issues/2995), blocking |
| 11 | the four lone checks call `build_refusal` until they are Operations | architecture lens | raised | comment on P2064 [#2927](https://github.com/xmejkal/spark/issues/2927) |
| 12 | `build_refusal`'s catch-and-convert and the other two wrappers of the exception | architecture lens | raised | comment on P1864 [#2672](https://github.com/xmejkal/spark/issues/2672) |
| 13 | a folder with only `car.requirements.json` gets no test | plan, O4 | raised | dropped because no card now (the PO's answer); a later card can test `record_refusal` there |
| 14 | init_project reads circuit.json by its path, with no freshness test | refuter | raised | P2133 [#3022](https://github.com/xmejkal/spark/issues/3022) |
| 15 | for a stale project the page never showed the six stale rows: `CheckDesign.run`'s refusal branch skipped the page words, so the envelope held the path and the command | review refuter | acted | the Finding gets `on_page` from `line_on_page` and `STALE_BUILD_FIX`; `test_the_refusal_has_the_page_s_words_and_no_command_or_path`; a mutation row drops them |
| 16 | `every_check`'s guard was dense and its docstring was reflowed | review lens | acted | `circuit = inputs.get("circuit")`, then the `if`; the docstring keeps its words and adds one clause. The `"circuit" not in ambiguous` test went because `discover` keeps an ambiguous input out of `inputs` |
| 17 | the `shortcut:` comments did not give the limit and when to upgrade | review lens | acted | all five sites say what the shortcut is and that P2064 #2927 ends it |
| 18 | check_bom's tuple trick | review lens | acted | `order_check.order_rows_after` holds the stale test in plain ifs and keeps `order_rows`' own refusal; main is as long as before (R1) |
| 19 | `build_refusal` repeated "dist" and `parents[2]` was unexplained | review lens | acted | the name comes from `CIRCUIT.parts[0]`, and a comment counts the parents |
| 20 | REFUSED_HELP was imported two ways | review lens | acted | `from spark.design import built_circuit` in all four scripts |
| 21 | wording: "not verified", "cannot be read whole" | review lens | acted | "its build is not checked", "the build is damaged" |
| 22 | json.md listed the six codes again | review lens | acted | it says "the code of `read_built`'s refusal" and points to the layout page, where they are listed |
| 23 | the push hook: `test_a_reference_design_build_records_that_it_wrote_dist` got `not_built` for a reference design's build (the folder holds a requirements.json, `dist/board/` holds only circuit.json, and build.json records `requirements: null`), so check_all refused and had no `resolved` | push hook | acted | `build_refusal` reads a build that records no requirements of its own as given, as O1 says for a circuit with no requirements.json; a project's own build, which records its file name, is still refused; test and a mutation row |
