# P1744: the firmware view says each fact once and marks the used pins: rows

Card: [P1744 #2481](https://github.com/xmejkal/spark/issues/2481). The plan was checked by the architecture lens and the plan refuter, whose
points override the plan's text. This file holds the acted, raised and rejected findings only, then each changed test expectation.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the no-tests note is dropped in the core, with no empty `_on_page` convention | architecture lens | acted | `firmware_check.py` sends no note; `data.tests.state` and the line say it once; `test_no_tests_folder_is_said_once_and_no_finding` expects `notes` None |
| 2 | `plural` moves into `core/text_guards.py`, both users import it | architecture lens, refuter | acted | the p1790 row "the counts are always singular" now anchors on `text_guards.py` |
| 3 | the key on each used name is `in_map`, and Python sends `unused_names` beside `unused_on_page` | architecture lens | acted | `pin_map_uses.py`; the page filters and counts nothing |
| 4 | the built button-light `pins.py` holds 7 names, so the fold holds 5 | refuter | acted | the fixture and `check_view.test.ts` say 5 |
| 5 | `reaction-game.json` and `p934-epaper.json` are a pre-P1744 answer shape | refuter | acted | not captured again; the test says so and asserts that the pin block then holds only its title |
| 6 | the CLI's double (Note section plus the line) | refuter | rejected | the CLI prints the no-tests line once and no Note section; with the note gone nothing is left to say twice |
| 7 | the p1208 row "no tests/ folder is a problem" named the removed `NO_TESTS_NOTE` in its replace | builder | acted | the replace now holds the literal `"no tests"`; its find is unchanged |
| 8 | `check_view.ts` grew from 122 to 136 lines and `pin_map_uses.py` from 311 to 325 | builder | acted | `tests.test_architecture` passes with no `--accept-new`; no module became a new breach |
| 9 | the no-tests test kept the name "is_a_note" | refuter | acted | renamed `test_no_tests_folder_is_said_once_and_no_finding`, in the test, mutation row 7 and row 1 here |
| 10 | json.md and firmware-codes.md did not define `in_map` or say which keys are answer only | Sonnet lens | acted | both name `used_names` (kept in the record) and `heading_on_page`, `unused_names`, `unused_on_page` (answer only); `test_json_contracts.py` pins no `pin_map` keys, so it has nothing to change |
| 11 | the fold said "other names" where the heading says "pin names" | Sonnet lens | acted | "N other pin name(s) in pins.py" in `pin_map_uses.py`, its tests, the fixtures and the golden |
| 12 | the heading assertion at `test_check_firmware.py:263` repeated the whole-dict check | Sonnet lens | acted | dropped; the exact `pin_map` test compares it |
| 13 | drop the `found` mark | Sonnet lens | rejected | because the Chrome look matches the chosen board, which marks each used chip (row 17) |
| 14 | a `with_page_words` helper for the answer | Sonnet lens | rejected | dropped because the two lines are correct and covered by `test_the_answer_has_the_pin_maps_page_words_and_the_record_has_none` |
| 15 | anything reads `data-check-used` | refuter | rejected | a search finds no reader left in `screens/`, the docs or the tests |
| 16 | "Firmware uses 0 pin names" with no `pins.py` | refuter | rejected | not a regression: the page said "0 used" before; the plan's choice 4 names these words |
| 17 | the Chrome look on `feb2aa23f` | spark-artifact | acted | passed and matches the chosen board; the frames are in spark-looks/p1744-look-2026-12-10 |
| 18 | the firmware red lines still say `check_firmware.py` and `--keep` on `--web` | Chrome look | raised | a comment on P1832 [#2619](https://github.com/xmejkal/spark/issues/2619) |
| 19 | the hook's quick run failed `test_import_firmware.WhenItCannotLookTest.test_the_json_keeps_its_shape` | hook | acted | its project has no `tests/` folder, so its one note was the dropped one; the key list loses `notes`, the same contract change as `test_json_contracts.py` |

## Changed test expectations

- `tests/test_pin_map_uses.py`: the exact `to_data` dict gains `used_names` (the card orders the contract change).
- `tests/test_check_firmware.py`: the no-tests test expects `notes` None (was the note); the exact `pin_map` gains the page words; the record test compares the answer's `pin_map` without the page words (the record never holds them).
- `screens/tests/check_view.test.ts`: the "2 used" assertions become the heading "Firmware uses 2 pin names" and the marked chips; the `missing` list assertion becomes "no second list"; the old reaction-game fixture's test asserts the pin block holds only its title.
- `tests/test_json_contracts.py`: the two `check_firmware` shape tests drop `notes` from the top-level keys, because a project with no `tests/` no longer has a note (row 1). It is a contract change that the PR names.
