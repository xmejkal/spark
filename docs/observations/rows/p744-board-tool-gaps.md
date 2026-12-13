# P744: the board tools' two gaps: rows

Card: [P744 #1020](https://github.com/xmejkal/spark/issues/1020). The plan council's findings (the everyday lens on
Sonnet, the refuter on Opus) and the spark-coordinator's decisions. This file holds the acted, raised and rejected
findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a label that is its own GPIO number must not pass when the vendor header names `D<N>` as another GPIO | refuter | acted | `compare` returns `unclear`; the board ends `could-not-run` with `number_label_unclear` (`ANumberLabelBesideADNameTest`) |
| 2 | "Wokwi file", "Wokwi document" and "Wokwi definition" name one thing | everyday lens | acted | one word, "Wokwi definition", in the sentences, the docs and the words table |
| 3 | the `by_number` note must say what to do | everyday lens | acted | the CLI note ends "Look at the board to make sure that the silkscreen prints numbers." |
| 4 | the `--validate` sentence holds the problem and the next step | everyday lens | acted | two sentences; `kept: false` says the definition is cited but not kept |
| 5 | `wokwi_power_pin_problems` moves to `SIMULATION_RULES` | everyday lens | raised | card P2122 [#2999](https://github.com/xmejkal/spark/issues/2999); moving it changes what `load` accepts, which the decision rules out |
| 6 | no simulation rule reads `validation.path` | everyday lens | acted | the rule's docstring, and a test calls `simulation_problems(board, None)` |
| 7 | the new sentences are asserted in full | everyday lens | acted | the `number_label_unclear` test, the stage test and the `--validate` tests assert the text |
| 8 | a `kept: false` entry is refused too | refuter | acted | `stand_in_definition_problems`; `test_validate_refuses_a_definition_kept_false` |
| 9 | the T-Display fixture of `test_flow` keeps its answer | refuter, decision 1 | acted | `load` is unchanged; `test_load_still_takes_a_stand_in_with_no_definition` pins it |
| 10 | `test_json_contracts` pins the key lists and the codes | refuter | acted | `by_number`, `number_label_unclear` and `stand_in_definition_missing` join them; two new fixes go to the PO to read |
| 11 | the closing line of a build skipped for `stand_in_definition_missing` does not open with the code's meaning (`build_board.MEANING_FIRST` holds only `pin_not_in_wokwi_part`) | builder | raised | not in the plan; the line reads "the chain runs end to end; not simulated: ...", as for `board_not_in_wokwi`. Left to the PO |

## Mutation rows (tests/mutations/p744-board-tool-gaps.json)

All 15 rows were planted one at a time and run against their test module: 15 caught, 0 escaped.
