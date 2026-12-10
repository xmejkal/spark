# P1831: a pressable station looks pressable, and Firmware opens the free check: rows

Card: [P1831 #2616](https://github.com/xmejkal/spark/issues/2616). The plan writer (Opus) and the refuter (Opus) checked the
plan before the build. This file holds their findings and what the build did with them.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the new `STEP_LABEL` rows add `spark/label` to the `show-layout` and `add-surface` tools in tools/list | refuter 1 | acted | `screens/tests/fixtures/web-tools.json` rewritten with `tests/test_screens_contract.py --write` |
| 2 | no third copy of the free-checks sentence | refuter 2 | acted | `FREE_CHECK_WHY` moved from `phase_steps.py` to `offer_steps.py`, which both import |
| 3 | Firmware holds its step when the project has a `firmware/` folder, not after a fresh build | refuter 3 | acted | `guide.station_steps`; test `test_the_firmware_station_holds_the_free_check_when_the_project_has_a_firmware_folder_only_P1831`; mutation row 2 |
| 4 | drop step 4 (muting the "·" mark) | refuter 4 | acted | not built; `stations.css` and the two pinned files are unchanged |
| 5 | drop "Press here to add one." from the no-perfboard words | refuter 5 | acted | `page_words.NO_PERFBOARD_SAYS_ON_PAGE` is "No perfboard yet."; test_flow, flow_view.test.ts and flow.md follow |
| 6 | open choice 4: the words are "Show the layout" and "Add a perfboard" (the first recommendation) | plan | acted | `page_words.STEP_LABEL` |
| 7 | the `stations_said` helper gives Firmware a step by a `firmware_step` parameter: a change of an expected value, not of an assertion's meaning | plan, step 1.4 | acted | `tests/test_flow.py`; the "every other station has null" assertion leaves out `firmware` |
| 8 | the P1823 mutation rows 1 and 2 anchored on the old one-line ternary of `with_steps`, which this change rewrote | build | acted | their `find` and `replace` follow the new dict (`flow_codes.PARTS: parts_step,`); the anchors check passes; the tests are untouched |
| 9 | the new bun and mutation work found the new Python test in `TheFirmwareOnTheWebTest`, not `WebRunPolicyTest`: the first by-hand run of rows 3 and 4 escaped there | build | acted | rows 3 and 4 name the right class and both are caught |
| 10 | the label line at 900 px and 601 px, the phone clip of `.station-go`, and the Chrome look | build | raised | the Chrome look is rows 13 and 14 |
| 11 | the Perfboard caption that wraps (open choice 3) is partly cut by row 5 | plan | raised | card P1844 #2638 (filed) |
| 12 | the Built board and the canvas artboard of the home need the new label line | plan | raised | a comment on P1836 #2627 (posted): they wait for the release end |
| 13 | Chrome look (frames in spark-looks/p1831-look-2026-12-10): at 375 px the `.station-go` lines show in 18 px cells, wrap into clipped pieces, overlap, and "Add a perfboard" runs over the divider | Chrome look | acted | `.stations .station-go` joins `.name` and `.note` in the phone clip of `stations.css`; the two pinned files, the bundle and the P1119 mutation row follow; `test_the_note_is_muted_and_clipped_on_a_phone_with_the_names` pins it |
| 14 | a second press on the Firmware station shows the held answer with no yes card | Chrome look | raised | a comment on P1828 #2609 (posted) |
| 15 | the "every other station has null" tuple of the P1770 test goes back to ("breadboard", "parts"): `a_built_project()` has no `firmware/` folder | refuter R1 | acted | `tests/test_flow.py` |
| 16 | mutation row 1 named the wrong test class | refuter R2 | acted | it names `test_flow.TheGuideTest` |
| 17 | two `where` lines of the label test could never fail | refuter R3 | acted | deleted from `test_mcp_server.py` |
| 18 | one check for the button, the `station-go` span pushed inside it | lens L1 | acted | `flow_view.ts` |
| 19 | the local `checks` is the Firmware step | lens L3 | acted | renamed `firmware_step` in `guide.station_steps` |
| 20 | `STEP_LABEL`'s comment does not say that a station button draws it | lens L5 | acted | the comment in `page_words.py` says so |
| 21 | "Check the firmware" against "free checks" | lens | rejected | the label names the action, the card names what it costs: free; one action, two words that do not clash |
| 22 | the Firmware gate, the yes card, the import cycle, the P1823 rows, the words and leaks (the refuter's points 4 to 8) | refuter | rejected | the refuter's own evidence shows each one holds |

## Mutation rows

`tests/mutations/p1831-pressable-stations.json`: six rows, no tier key. Each was run by hand against its one test file and
killed.

## What was not run

- No Chrome look, no `mutate.py --copy`, no full suite.
