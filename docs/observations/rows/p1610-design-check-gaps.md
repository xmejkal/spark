# P1610: three design checks that let a wrong board through: rows

Card: [P1610 #2287](https://github.com/xmejkal/spark/issues/2287). The plan was written by the plan writer and revised
after its refuter (rows 1 to 6). Rows 7 on are the build's. This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `SparkError(POWER_ON_GROUND_MESSAGE, ...)` with a named template is a new V1 breach | plan refuter | acted | the template is a string literal in the raise, and the constant is dropped |
| 2 | `SHARED_LINES` also holds SCK, MOSI and MISO, so two SPI devices on a board with no SPI labels also get separate pins | plan refuter | acted | `test_two_spi_devices_on_a_board_with_no_spi_labels_share_sck_and_mosi_and_not_the_select`; the claim "no board hits this" holds for I2C only |
| 3 | the any-pin reuse skips the signal's `needs`, which the named path checks | plan refuter | acted | the reuse needs `needs <= capability_of(board, first["gpio"])`; `test_a_bus_line_does_not_share_a_pin_that_lacks_what_it_needs` |
| 4 | a point that joins two different power rails is also a short, but rail names that differ can mean one supply (`5v` and `motor` from VIN) | plan refuter | raised | a new card, one line (the lane files it; a comment on the closed P1610 does not fit) |
| 5 | the NXP UM10204 URL returned an HTML page of 745 bytes, not the PDF | plan refuter | acted | no citation in the code, the docs or the PR: the change adds no fact |
| 6 | with a compact `_any_pin_why`, `pin_assigner.py` is 595 of 600 lines and `assign` falls to 114 | plan refuter | acted | the measured numbers are in the PR; `assign`'s baseline is written with `--accept` |
| 7 | the `_bus` fixture of `I2cRiseTimeTest` puts only `pin1` of each resistor on `SDA`, which under the shared definition is no pull-up | build | acted | the fixture gives each pull-up a `pin2` on a power net `V33` and takes a `series` argument. The three existing assertions are unchanged; only the circuit now says what a pull-up is |
| 8 | P141's note (`check_what_no_rule_examined`) leaves out an I2C bus that `rules.physics.i2c_buses` names, and the card's choice 4 (the pin form of `i2c_buses` in physics) was left as it is | P141's comment on #2287 | rejected | choice 4 stays "leave it", so `i2c` stays in P141's note and no line of it changes |
| 9 | a pull-up of 0 ohm, or with no value, on a line with another usable pull-up also stops the check of that line | build | acted | the line is `could-not-run` and the finding names the resistor: the rise time of a partly unknown pull-up is not a pass |
| 10 | `layout_edits.LayoutRecordError` is no longer named in `REFUSALS`; it is a `SparkError` | build | acted | `REFUSALS` ends with `(SparkError,)`; P692 row 5 holds |
