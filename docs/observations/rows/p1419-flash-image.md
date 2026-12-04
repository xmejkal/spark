# P1419 PR 2: flash-image is an Operation: rows

Card: [P1419 #2036](https://github.com/xmejkal/spark/issues/2036), under epic P1422 #2039. The plan (version 2) had a
council; PR 1 (init-project) merged in #2148. This file holds the acted, raised and rejected findings of the build of PR 2.
The PR's review adds its own rows. 2026-12-04.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `board_records.py` is at its 600-line module budget, so `project_here` (8 lines) breaks R1 | build, `tools/measure.py --rules` | acted | `project_or_library` takes a `fallback` and `project_here` is its 3 lines; the long `RESOLVED_NAME` comment and the `project_or_library` docstring shrink by 6 lines. The module is 599 lines |
| 2 | `tool_finder.py` is at 600 lines: the two-line builder breaks R1 | build | acted | the builder is one line |
| 3 | `docs/guide/map.md` is generated at exactly 400 lines, and the two new rows (the CLI and the module) make 402 | build, `test_docs` | acted | `tools/map.py` no longer prints a blank line between an area's heading and its table: 389 lines, 11 spare |
| 4 | three more mutation rows than the plan's 17 move their anchor: `p1078-run-scenario[last]`, `p442-core-look[88]` anchor on the builder's line, `sprint-4-p22[0]` on `return PLUGIN_ROOT` | build, `mutate.py --anchors` | acted | each re-anchored to the code it guards, its intent unchanged |
| 5 | the plan's last line of `run` ends `interpreter.offset + len(build)`; `make_image` hands the bytes as `micropython` and `end` is used twice | build | acted | the p335 row anchors on `interpreter.offset, end, FILESYSTEM_OFFSET))` |
| 6 | the two JSON goldens' names: `flash-image-ok.json` and `flash-image-could-not-run-no-interpreter.json`; the three text goldens stay and pass byte for byte | build | acted | `golden_firmware.CASES`; `git status` shows no changed golden |
| 7 | with no `--project`, a path under the project prints in short form (`wrote out.bin: ...`, `data.image` `sim/f.bin`) | build | acted | the words that change, named in the PR |
| 8 | the renderers docstring said 32 and 18 Operations print `FullEnvelope` and `JsonEnvelope`; the catalogue gives 35 and 21 with `--json` | build (prune) | acted | the counts say 35 and 21 |
| 9 | `tests.test_board_look.RenamesTest.test_old_names_are_gone` fails on main too (`test_hole_search_by_kind.py:25 still names Reading`), so `test_json_contracts`'s table test is red there | build | raised | not from this change; the PR names it, no card filed here |
| 10 | `FLASH_IMAGE_SCRIPT` and `build_command` are a CLI fact in a library | council | raised | new card B of the plan, filed by the coordinator |
