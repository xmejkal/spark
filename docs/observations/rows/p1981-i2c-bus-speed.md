# P1981: an I2C board with a null bus speed stays on Check the design: rows

Card: [P1981 #2817](https://github.com/xmejkal/spark/issues/2817), expedite, a v0.11 bug, raised by row 11 of
`docs/observations/rows/p1872-build-seeds-rules.md`. This file holds the acted, raised and rejected findings only. 2026-12-12.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the bus speed is a firmware setting, so a named bus with a null waits on a `?` line, not a `could-not-run` that nothing can change | the card | acted | `physics_check.run`: `waits_for` names each null of `physics.i2c_hz` and `physics.i2c_bus_capacitance_pf`; one `needs-measurement` finding. Rows 1 to 3 and 5 of `tests/mutations/p1981-i2c-bus-speed.json`, each planted by hand and caught |
| 2 | steps 1 and 2 go in one PR: a stated bus speed with a null capacitance crashes (net-named board), and on a pin-form board the lookup skips the line before it multiplies | plan refuter (Opus), fix 1 | acted | the capacitance is part of `waits_for`; `check_i2c_rise_time` reads the line with `rules_check.nets_for_line` (P122). Rows 2, 4 and 5 |
| 3 | the `?` line says to decide the bus speed with the person now, in one word "bus speed" | plan refuter, fixes 2 and 3 | acted | the finding's fix text, `commands/init.md`, GLOSSARY |
| 4 | `commands/init.md` and `never-assume.md` still said a null capacitance stops check_physics and that a pin-form bus is not checked | plan refuter, fix 4 | acted | both pages, and `docs/guide/agents.md`, say the new state |
| 5 | the fixture holds only `requirements.json`, `dist/board/circuit.json` and a README; a library-only project matches its design | plan refuter, fix 5 (the lens's L2 rejected) | acted | `tests/data/breadboard/i2c-vl6180x/`, 232 KB on disk |
| 6 | tests b and f use text literals, e also asserts `design_now_line` | plan refuter, fix 7 | acted | `ANamedBusWaitsForItsBusSpeedTest`, `AnI2cBoardWithNoBusSpeedIsCheckedTest` |
| 7 | the plan assumed no other `could-not-run` on a real vl6180x board, but the record states no VIN current, so physics still could not look at the V33 rail | the build | acted | test e is split. e1 reads the fixture as built: the `?` line plus the one `could-not-run` of the VIN current. e2 copies it and writes the VIN current in the project's own copy of the record as test input, not as a fact about the part: physics `ok`, `unchecked` empty, the home goes on |
| 8 | the vl6180x-breakout record states no VIN current | the build | raised | research fills it from the kept datasheet: a comment on [P2027 #2874](https://github.com/xmejkal/spark/issues/2874) |
| 9 | on a physics `could-not-run` for a rail load, the NOW line names the check, not the part and its missing current (`check_design.py:256`: physics gives no `unchecked_parts`, so `first_part` is None) | the build, e1 | raised | a comment on [P2027 #2874](https://github.com/xmejkal/spark/issues/2874); e1 pins the line as it is |
