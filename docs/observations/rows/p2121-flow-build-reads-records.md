# P2121: the flow's build phase and the check record see a changed part record: rows

Card: [P2121 #2995](https://github.com/xmejkal/spark/issues/2995), v0.11.1. The plan went through a lens (Sonnet) and the refuter (Opus), whose section wins.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `why_build_stale` should ask `build_refusal`, so the build phase reads the records | plan S1 | rejected | the breadboard phase calls `why_build_stale` too and would say "other requirements", which is false. The check is `why_records_changed`, only in `BuildReader`, only for `built_from_other_records` (refuter) |
| 2 | a build with no fingerprints, or no built-from.json, should make the build phase stale | plan open question | rejected | the build record says the build ran; the breadboard phase already says could-not-run for them. `test_a_build_that_kept_no_record_hashes_leaves_the_build_phase_as_it_was_P2121` |
| 3 | the check record should hash the part records themselves | plan S2 alternative | rejected | a list fixed at check time misses a project copy that shadows a store record later. The record hashes `built-from.json` instead |
| 4 | an old check record comes back as a step after this change | plan risk | rejected | an old record re-hashes only its stored inputs, so it stays current (refuter) |
| 5 | two tests pinned the old behaviour | refuter | acted | test_flow's record test now expects build `stale` and stands at `build`; test_check_all's input list gains `dist/board/built-from.json` |
| 6 | no end-to-end show-flow run through a real rebuild | plan lens | acted | the refuter's run on a real copy of button-light-xiao: `check_spine --keep`, `check_all`, then an edit of parts/tactile-button.json. The build phase said stale, "a part or board record changed after the build", and the breadboard kept P2111's sentence. After a rebuild `design_step_first` was True; after `check_all` the build was ok |
| 7 | the plan's one tuple of codes shared by the build and breadboard phases | plan lens | rejected | not built: each phase tests one code (`BUILT_FROM_OTHER_RECORDS` here, `BUILT_FROM_UNKNOWN_RECORDS` in the breadboard phase), so a tuple adds nothing |
| 8 | 10 fixtures under tests/data/breadboard pin `spark:` record shas, so an edit to a library part record now makes their build phase stale too | review | raised | dropped because P2111 already makes their breadboard stale on the same edit |
| 9 | the push hook's story run: 5 errors in test_flow_page, a damaged circuit.json (no name, a type that is no text, nested past the recursion limit) stopped the build phase's record check | push hook | acted | fixed in `built_circuit.build_refusal` (P2120's shared entry): those errors give BUILD_UNREADABLE. read_built stays as it is, because the page keeps its fixed sentence for such a file; a unit test and mutation row 4 |
