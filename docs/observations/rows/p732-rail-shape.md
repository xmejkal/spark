# P732 #1002: physics in the wrong shape rows

Card: [P732 #1002](https://github.com/xmejkal/spark/issues/1002). The PR review of 2026-12-14: one lens and the refuter, both on the everyday model, one round (the coordinator's word). This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a rail's `nominal_volts` as text and its `capacitor_chemistry` as a number still crash check_physics (TypeError at physics_check.py:230, AttributeError at :228) | PR refuter | acted | `RAIL_SHAPES` checks both; test_fab names each field |
| 2 | `physics.trace_temperature_rise_c`, `i2c_hz` and `i2c_bus_capacitance_pf` as text are read as numbers | PR lens | acted | `PHYSICS_SHAPES` checks them; test_fab names each field |
| 3 | no mutation row drops the per-rail value checks | PR lens | acted | rows 4 to 6 of `tests/mutations/p732-rail-shape.json` |
| 4 | the `--help` of compare_design, emit_footprint and check_physics names only the number refusals | PR lens | acted | each says "physics of the wrong shape" too |
| 5 | the build changes: a rules file it used to ignore in part now exits 2 | PR lens | acted | the PR body says it; test_design pins `rules_refused` |
| 6 | `max_current_a: true` ran before and is refused now | PR refuter | acted | kept: a bool is no number (`is_finite_number`); the PR body says it |
| 7 | the new check refuses a rules file that `rules_for` writes or a test holds | PR refuter | rejected | `rules_for` writes each rail as an object with null values, its `//` keys inside a rail; no rules file in the tree holds a wrong shape |
| 8 | `rails` is read before the `physics` shape check | PR lens | acted | the table rewrite reads `physics` first |
