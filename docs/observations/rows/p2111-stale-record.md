# P2111: a record that changed after the build refuses the stale build: rows

Card: [P2111 #2981](https://github.com/xmejkal/spark/issues/2981). The plan had two council rounds (round 1 and round 2: the refuter on Opus) and spark-coordinator's decisions (delegated, the PO's to change). The build was reviewed by one lens on Sonnet and the refuter on Opus. This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the walk's rail is `logic`, not `3v3`: with `3v3` the build stops | plan round 1 refuter | acted | the walk sets the button's B leg to `logic`, and the sheet moves its jumper to the 3V3 rail |
| 2 | on main the walk already exits 2, for P1897's reason, so an exit code alone proves nothing | plan round 1 refuter | acted | the tests check the code `built_from_other_records` and its sentence |
| 3 | a store record takes its kind from its parent folder (`boards`), never from its first folder (`shelf`) | plan round 1 refuter | acted | `_kind_and_id`; test "a board record of the shelf that wins after the build is a board record" |
| 4 | check_all, check_physics, check_footprints, compare_design and check_bom read circuit.json with no freshness check | plan round 1 refuter | raised | P2120 [#2994](https://github.com/xmejkal/spark/issues/2994) |
| 5 | the flow's build phase compares the requirements only | plan decision 3 | raised | P2121 [#2995](https://github.com/xmejkal/spark/issues/2995) |
| 6 | the stamp crashes on the two overlays `led-only-xiao` and `button-only-xiao` | plan round 2 refuter (1) | acted | they are hashed inside a `button-light-xiao` copy |
| 7 | `walk-c6` and `button-light-xiao-library` were built from older records, so stamping them would call a stale circuit fresh | plan round 2 refuter (2) | acted | both rebuilt in full with their goldens; the moved pins are in the PR text |
| 8 | the next step of a could-not-run breadboard phase is `COULD_NOT_RUN_NOW`, not the build offer | plan round 2 refuter (4) | acted | a could-not-run phase's next is [] with the NOW line |
| 9 | three fixture READMEs said built-from.json comes from check_spine | plan round 2 refuter (6) | acted | amended |
| 10 | the rebuilt walk-c6 breaks 17 pinned routes in test_wire_routing | the build | acted | spark-coordinator (delegated): the old circuit stays as the router fixture `walk-c6-routes`, and its README says it is router input on purpose |
| 11 | the plain TrackJumperRouter finds no way at the new walk-c6's step 13 (SCLK to SCK), while the sheet draws a bend | the build | raised | P2123 [#3004](https://github.com/xmejkal/spark/issues/3004) |
| 12 | walk-c6-routes stamped today's e-paper record over a circuit built before P377 edited it: a stale circuit stamped fresh. Its README also said only the router reads it, but test_svg_vocabulary shows every folder | PR refuter (1) | acted | the fixture holds the e-paper record from `dd35b38ca^` and is stamped over it; the README says who reads it |
| 13 | two show-layout tests passed with no record in the fingerprint: the restamped built-from.json alone changed it | PR refuter (2) | acted | both now check that an edited part or board record of the project refuses the scene with `built_from_other_records` |
| 14 | "every existing project answers exit 2 until built once more" is not true: check_all answers 0, and the flow answers 0 when there is no breadboard.md | PR refuter (7) | acted | the PR text names breadboard.py, show-layout and the flow with a sheet, and says that check_all is not gated (P2120) |
| 15 | an unreadable record file made the flow's sheet reader say nothing, so the phase was "not judged" | PR lens (1) | acted | `why_records_differ` gives `built_from_unknown_records` with the cause; test |
| 16 | a hand-damaged `records_sha256` got the sentence "built before spark kept record fingerprints" | PR lens (2), spark-coordinator | acted | its own sentence, "has record fingerprints in built-from.json that cannot be read", with the same code; test |
| 17 | the test setups that restamp built-from.json after editing a record hide a refusal | PR lens (3), PR refuter (5) | rejected | dropped because each refusal is tested without a restamp (test_built_circuit, test_show_layout, test_flow); the restamps carry a P2111 comment |
| 18 | a record gone from every layer gives `board_unusable` in breadboard.py and show-layout, but `built_from_other_records` "(gone)" in the flow | PR refuter (3) | rejected | dropped because both refuse: the loader stops before the freshness check, and no answer passes |
| 19 | with no board id and the active board switched, the old board is named "(gone)" although its file is there | PR refuter (3) | rejected | dropped because the refusal and its code are right; only the layer word is loose |
| 20 | the flow carries no design code, only `stale` or `phase_could_not_run` | PR refuter (6) | rejected | dropped because a flow phase speaks in flow codes by design (plan round 2, item 4); the sentence is the same |
