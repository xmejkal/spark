# P1981: an I2C board with a null bus speed stays on Check the design: rows

Card: [P1981 #2817](https://github.com/xmejkal/spark/issues/2817), expedite, a v0.11 bug, raised by row 11 of
`docs/observations/rows/p1872-build-seeds-rules.md`. This file holds the acted, raised and rejected findings only. 2026-12-12.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the bus speed is a firmware setting, so a named bus with a null waits on a `?` line, not a `could-not-run` that nothing can change | the card | acted | `physics_check.run`: `waits_for` names each null of `physics.i2c_hz` and `physics.i2c_bus_capacitance_pf`; one `needs-measurement` finding. Rows 1 to 3 and 5 of `tests/mutations/p1981-i2c-bus-speed.json`, each planted by hand and caught |
| 2 | steps 1 and 2 go in one PR: a stated bus speed with a null capacitance crashes (net-named board), and on a pin-form board the lookup skips the line before it multiplies | plan refuter (Opus), fix 1 | acted | the capacitance is part of `waits_for`; `check_i2c_rise_time` reads the line with `rules_check.nets_for_line` (P122). Rows 2, 4 and 5 |
| 3 | the `?` line says to decide the bus speed with the person now, in one word "bus speed" | plan refuter, fixes 2 and 3 | acted | the finding's fix text, `commands/init.md`, GLOSSARY |
| 4 | `commands/init.md` and `never-assume.md` still said a null capacitance stops check_physics and that a pin-form bus is not checked | plan refuter, fix 4 | acted | both pages, and `docs/guide/agents.md`, say the new state |
| 5 | the fixture holds only `requirements.json`, `dist/board/circuit.json` and a README; a library-only project matches its design | plan refuter, fix 5 (the lens's L2 rejected) | acted | `tests/data/breadboard/i2c-vl6180x/`, 232 KB on disk (`du -sk`), `circuit.json` 226,341 bytes, one real build of 264 elements, no home path |
| 6 | tests b and f use text literals, e also asserts `design_now_line` | plan refuter, fix 7 | acted | `ANamedBusWaitsForItsBusSpeedTest`, `AnI2cBoardWithNoBusSpeedIsCheckedTest` |
| 7 | the plan assumed no other `could-not-run` on a real vl6180x board, but the record states no VIN current, so physics still could not look at the V33 rail | the build | acted | test e is split. e1 reads the fixture as built: the `?` line plus the one `could-not-run` of the VIN current. e2 copies it and writes the VIN current in the project's own copy of the record as test input, not as a fact about the part: physics `ok`, `unchecked` empty, the home goes on |
| 8 | the vl6180x-breakout record states no VIN current | the build | raised | research fills it from the kept datasheet: a comment on [P2027 #2874](https://github.com/xmejkal/spark/issues/2874) |
| 9 | on a physics `could-not-run` for a rail load, the NOW line names the check, not the part and its missing current (`check_design.py:256`: physics gives no `unchecked_parts`, so `first_part` is None) | the build, e1 | raised | a comment on [P2027 #2874](https://github.com/xmejkal/spark/issues/2874); e1 pins the line as it is |
| 10 | `run` in `physics_check.py` rose from 62 to 73 lines: `tests.test_architecture` R1 failed | the architecture test | acted | the I2C branch moved into `check_i2c_bus`; the rule's limit and stored count are unchanged |
| 11 | the `?` line is one text for two causes: with only the capacitance null it still said "decide the bus speed" | PR lens R1, PR refuter 1 | acted | the detail and the fix are built from `waits_for`, and name `.spark/rules.json`; tests a and b assert the fix. Rows 1 and 3 of the mutation table follow the new lines |
| 12 | `never-assume.md` said check_all names the pin-form I2C line on a P141 `?` line | PR lens R2, PR refuter 7 | acted | the sentence says an I2C bus that `i2c_buses` names is not named there |
| 13 | the docstring of `check_what_no_rule_examined` said every physics rule reads a net by name | PR lens R3 | acted | "every physics rule but the I2C rise-time rule" |
| 14 | `how-it-works.md` listed the physics nulls without the I2C `?` line | PR lens R4 | acted | one bullet |
| 15 | e1 pins the VIN current gap, and breaks when P2027 #2874 fills it | PR lens R5 | raised | in the comment on [P2027 #2874](https://github.com/xmejkal/spark/issues/2874): e1's two literals (the 354 mA line and the NOW line) change with it |
| 16 | the fixture size must be the one measured | PR lens R6 | acted | row 5 holds the measured size |
| 17 | the mutant `physics.get("i2c_bus_capacitance_pf", 50)` without its default survived both modules | PR refuter 5 | acted | `test_an_absent_capacitance_key_is_taken_as_50_pf_P107` and row 6 of the mutation table, killed by hand (`failures=1`) |
| 18 | on the real vl6180x board the home still stops on Check the design for the VIN current | PR refuter 3 | raised | the PR body says so, and P2027 #2874 holds the fix |
