# P1610: three design checks that let a wrong board through: rows

Card: [P1610 #2287](https://github.com/xmejkal/spark/issues/2287). The plan was written by the plan writer and revised
after its refuter (rows 1 to 6). Rows 7 on are the build's. This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `SparkError(POWER_ON_GROUND_MESSAGE, ...)` with a named template is a new V1 breach | plan refuter | acted | the template is a string literal in the raise, and the constant is dropped |
| 2 | `SHARED_LINES` also holds SCK, MOSI and MISO, so two SPI devices on a board with no SPI labels also get separate pins | plan refuter | acted | `test_two_spi_devices_on_a_board_with_no_spi_labels_share_sck_and_mosi_and_not_the_select`; the claim "no board hits this" holds for I2C only |
| 3 | the any-pin reuse skips the signal's `needs`, which the named path checks | plan refuter | acted | the reuse needs `needs <= capability_of(board, first["gpio"])`; `test_a_bus_line_does_not_share_a_pin_that_lacks_what_it_needs` |
| 4 | a point that joins two different power rails is also a short, but rail names that differ can mean one supply (`5v` and `motor` from VIN) | plan refuter | raised | [P1897 #2716](https://github.com/xmejkal/spark/issues/2716) |
| 5 | the NXP UM10204 URL returned an HTML page of 745 bytes, not the PDF | plan refuter | acted | no citation in the code, the docs or the PR: the change adds no fact |
| 6 | with a compact `_any_pin_why`, `pin_assigner.py` is 595 of 600 lines and `assign` falls to 114 | plan refuter | acted | measured: `pin_assigner.py` is 595 of 600 lines before the split sentence and 598 after it, and `assign` is 114 (115 before), written with `--accept` |
| 7 | the `_bus` fixture of `I2cRiseTimeTest` puts only `pin1` of each resistor on `SDA`, which under the shared definition is no pull-up | build | acted | the fixture gives each pull-up a `pin2` on a power net `V33` and takes a `series` argument. The three existing assertions are unchanged; only the circuit now says what a pull-up is |
| 8 | P141's note (`check_what_no_rule_examined`) leaves out an I2C bus that `rules.physics.i2c_buses` names, and the card's choice 4 (the pin form of `i2c_buses` in physics) was left as it is | P141's comment on #2287 | rejected | choice 4 stays "leave it", so `i2c` stays in P141's note and no line of it changes |
| 9 | a pull-up of 0 ohm, or with no value, on a line with another usable pull-up also stops the check of that line | build | acted | the line is `could-not-run` and the finding names the resistor: the rise time of a partly unknown pull-up is not a pass |
| 10 | `layout_edits.LayoutRecordError` is no longer named in `REFUSALS`; it is a `SparkError` | build | acted | `REFUSALS` ends with `(SparkError,)`; P692 row 5 (a store problem keeps its own code in `OUTSIDE_CODES`) still holds |
| 11 | the any-pin change moved code that `sprint-5-p26.json` row 4 anchors | lens | acted | the why prefixes moved into `_any_pin_why` and the `difficulty` function became a `key=` lambda; row 4 of `sprint-5-p26.json` is re-anchored on the new place |
| 12 | the findings and the refusal named no next step: which of the two pins is wrong, and where a resistor's value lives | lens | acted | the code's fix and the sentence say to decide which of the two pins is wrong; the rise-time finding says "R1 is 0 ohm or has no value" and where `resistance` is read |
| 13 | when two devices' needs are disjoint, the bus splits onto two pins and the second pin's why said "any pin serves" | refuter | acted | `BUS_LINE_SPLIT_WHY`; `test_a_bus_split_onto_two_pins_by_disjoint_needs_says_so` |
| 14 | a pull-up to a rail that tscircuit does not flag as power is not seen: `pull_ups_on` reads `is_power` only | refuter | raised | [P1898 #2717](https://github.com/xmejkal/spark/issues/2717) |
