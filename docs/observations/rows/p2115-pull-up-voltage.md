# P2115 #2987: a pull-up above the board's logic voltage rows

Card: [P2115 #2987](https://github.com/xmejkal/spark/issues/2987). The plan council and the PR review of 2026-12-14: each a lens on the everyday model and the refuter on Opus, one round. This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a new walk helper would be a third wrapper over `resistor_far_ends` | plan lens | acted | `pull_up_voltages` calls `resistor_far_ends`; `pull_ups_on` stays for physics |
| 2 | `rails` and `rail_volts` collide with `rail_loads`' words | plan lens | acted | `supply_volts` beside `supply_nets`, and two arguments `io_volts` and `net_volts` |
| 3 | the unchecked line changes scope from unflagged to every supply net | plan lens | acted | the docstring says so; a test covers a flagged net with no voltage |
| 4 | one line with a known and an unknown pull-up has no test | plan lens | acted | `test_one_line_pulled_to_a_known_and_an_unknown_net_gets_both` |
| 5 | the XIAO record test compares the record with the bench fixture | plan refuter | acted | `ADDED_FOR_PULL_UPS` names the fact and the pad key; the bench record is unedited |
| 6 | check_all with a project but no matched design passes silently | plan refuter | acted | every pulled-up line is unchecked: "no requirements file of the project describes this circuit" |
| 7 | an input's `volts` would make a net known for a pass | plan refuter | acted | `held` comes only from an output; `expected` only raises a net for a refusal |
| 8 | the level-shifter advice can still be refused | plan refuter | acted | the fix says to move the pull-up to V33 |
| 9 | the net names or a reader of `volts` break | plan refuter | rejected | rail 5v is net V5V in the board file and the circuit; only outputs' `volts` are read elsewhere |
| 10 | the new fact makes the fixtures built from the XIAO record stale | neighbouring run | acted | button-light-xiao-library's built-from.json takes the record's new hash; a rebuild changed only that hash and tscircuit's supplier numbers; i2c-vl6180x keeps no built-from.json |
| 11 | the fix text names V33, which the board may not have | PR lens | rejected | the logic rail's net is always V33 (`KNOWN_RAIL_NETS["logic"]`, power_rails.py); the refuter checked four fixtures |
| 12 | the unverified note shows a key, not a reason | PR lens | acted | "(no record verifies it: Mcu.5V's vbus_volts)" |
| 13 | the guards for no logic voltage, no voltages and no project have no mutation row | PR lens | acted | rows 8 to 10, and the tests that kill them (a V33 net with no `io_volts`, check_all without a project) |
| 14 | two pins on one net are untested in `supply_volts` | PR lens | acted | a sensor's input on V33 at 5 V gives held 3.3 and expected 5.0 |
| 15 | the check_all test is not on a XIAO fixture | PR lens | rejected | button-light-xiao-library builds on boards/xiao-esp32-c6.json |
| 16 | a `must_not_float` pin pulled up to V5V still passes | PR refuter | raised | a comment on P2116 #2989, which moves the same floating-input rule |
| 17 | the VCC test's comment names the FireBeetle, whose VCC is net V5V | PR refuter | acted | the comment names a flagged net with no stated voltage |
| 18 | the mutation row 2's name says "passes", but the mutant is unchecked | PR refuter | acted | renamed |
| 19 | the rows file is missing | PR refuter | acted | this file; P1898's row 17 said P2115 replaces `unread_supply_voltages`, and it does |
| 20 | the new fact changes the fingerprint of 11 screens fixtures and the passage count of one parts golden | the push hook | acted | rewritten on purpose (`test_screens_contract.py --write`, `SPARK_ACCEPT=parts`): one line each, the fingerprint and 333 to 334 passages |
