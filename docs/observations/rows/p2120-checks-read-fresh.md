# P2120: the checks refuse a stale build, with read_built's answer: rows

Card: [P2120 #2994](https://github.com/xmejkal/spark/issues/2994). The plan was revised after the plan lens (Sonnet), the
architecture lens (Opus) and the refuter (Opus). This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | check_all's refusal must print what the sheet prints for the same stale project | plan lens | acted | `AStaleBuildIsRefusedTest.test_a_stale_build_is_refused_by_check_all_in_one_sentence` runs both and compares the sentence (the sheet prints no separate fix line for a NotBuiltError) |
| 2 | a test must fail when a code a check refuses with says only "wire" | plan lens | acted | NOT_BUILT and BUILD_FAILED say "wire or check"; `test_each_code_a_check_refuses_with_says_check_where_it_says_wire` |
| 3 | `--help` must say a circuit with no requirements.json is read as given | plan lens | acted | `built_circuit.REFUSED_HELP` is in check_all's details and `--circuit`, and in each lone script's help |
| 4 | the stale codes need a page form with no command | architecture lens | acted | six rows in `UNCHECKED_ON_PAGE`; `test_the_page_form_of_each_refusal_names_no_command` |
| 5 | a third test class writes `[]` beside a requirements.json with no built-from.json | refuter | acted | `TheCheckRecordIsWrittenTest` holds a recorded build of the board alone; the counts are now `could_not_look` 2, first check physics; two tests name `Mcu` for the one chip those requirements build |
| 6 | `FORWARDED_CODES` needs the new forwarding sites | refuter | acted | `CheckDesign.run` and `rules_check.read_inputs` are added to the scan's allowed sites |
| 7 | p935-checks.json's anchor line is rewritten by S2 | refuter | acted | the row's find and replace follow the line |
| 8 | `test_the_nearest_project_wins` has a car folder that is its own project and holds no part record, so loader refuses it | build | acted | the test copies the parent's `parts/` into the car folder, so the car project holds the part |
| 9 | a record hashes raw bytes and the repo has no .gitattributes, so a CRLF checkout would refuse every fixture | refuter | raised | dropped because spark runs on the PO's Mac today and P2111 made the rule; the init_project reader is P2133 [#3022](https://github.com/xmejkal/spark/issues/3022) |
| 10 | the check record hashes no part record, so an old ok record stays current after a part record edit | plan, refuter | raised | comment on P2121 [#2995](https://github.com/xmejkal/spark/issues/2995), blocking |
| 11 | the four lone checks call `build_refusal` until they are Operations | architecture lens | raised | comment on P2064 [#2927](https://github.com/xmejkal/spark/issues/2927) |
| 12 | `build_refusal`'s catch-and-convert and the other two wrappers of the exception | architecture lens | raised | comment on P1864 [#2672](https://github.com/xmejkal/spark/issues/2672) |
| 13 | a folder with only `car.requirements.json` gets no test | plan, O4 | raised | dropped because no card now (the PO's answer); a later card can test `record_refusal` there |
