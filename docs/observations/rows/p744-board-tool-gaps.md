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
| 11 | the closing line of a build skipped for `stand_in_definition_missing` does not open with the code's meaning (`build_board.MEANING_FIRST` holds only `pin_not_in_wokwi_part`) | builder, PR lens | rejected | dropped because the line reads "the chain runs end to end; not simulated: ...", as for `board_not_in_wokwi`, a skip of the same kind; `MEANING_FIRST` is for a code that means the design is wrong |
| 12 | a cited Wokwi definition with no sha256 and no file (never kept) passed `--validate` and the build guard | PR lens (1) | acted | it counts as kept only when `kept_document.names_a_kept_file` holds; test and mutation row |
| 13 | a number label with a leading zero ("04") looked up `D04`, so a header with `D4` on another GPIO was missed | PR lens (2), PR refuter (2) | acted | the lookup is `D<GPIO>`, and the unclear sentence names `D4`; test and mutation row |
| 14 | the "look at the board" note reached only the CLI: check_all and the MCP server passed DFR1117 with no word on its 11 number labels | PR refuter (3) | acted | the vendor-truth check gives the note as an `unmeasured` line ("look at this yourself"); test and mutation row |
| 15 | the note and json.md said the vendor's header names none of the labels, which is false for `D21 = 21` | PR lens (3), PR refuter (7) | acted | "names none of them for another GPIO" |
| 16 | the `number_label_unclear` fix always said D3 | PR refuter (7) | acted | "If it prints a D before the number (D3 for 3), name the label so and run again. If it prints the bare number, compare that pin with the vendor's pinout by hand"; the contract test follows the sentence |
| 17 | a board whose silkscreen prints the bare number stays could-not-run for good: nothing in the record can say that a person looked | PR refuter (7) | raised | P2126 [#3011](https://github.com/xmejkal/spark/issues/3011) |
| 18 | boards/README said only a stand-in that names no definition is skipped | PR lens (5) | acted | it names the three cases |
| 19 | the kept-false row escaped once the kept-file test came in: its test entry had no sha256 or file | the rows' proof | acted | the test keeps the real entry and sets `kept` false; the row is caught |
| 20 | `{"3": 17}` with `D3 = 17` reads as a mismatch, and a second unclear label is hidden while a problem exists | PR lens (4) | rejected | dropped because the sentence's second clause, "name the label as the silkscreen prints it", leads to D3, and the first problem is fixed first |
| 21 | `DESCRIPTION` in check_vendor_pins.py is moved for one use | PR lens (6) | rejected | dropped because it keeps `main` under rule R1's length cap |
| 22 | the row "a label with a digit in it counts as a number" is caught only by a ValueError, not an assertion | PR refuter (6) | rejected | dropped because a mutant that crashes the module's tests is caught; no pass hides it |

## Mutation rows (tests/mutations/p744-board-tool-gaps.json)

All 15 rows were planted one at a time and run against their test module: 15 caught, 0 escaped. After the PR review, two rows were retargeted to the changed lines and three were added: 18 rows, each caught.
