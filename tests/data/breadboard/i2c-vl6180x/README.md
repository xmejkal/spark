The vl6180x-breakout on the Seeed XIAO ESP32-C6, as the build writes it (P1981, #2817): the first built I2C board under `tests/data`.
Its two bus lines are in pin form (`Vl6180xBreakout.SDA`, `.SCL`), with a 4.7 kohm pull-up on each.

- `dist/board/circuit.json`: from `check_spine.py requirements.json --keep .` run on a copy of this folder (with an empty `.spark/`),
  tsci 0.0.2600. Nothing else is kept: a library-only project matches its design without `parts/` or `boards/`.
- `tests/test_check_all.py` (P1981): e1 reads it as built, with the one `could-not-run` it leaves, the missing VIN current of the part
  record. e2 copies it and writes that current into the project's own copy of the record as test input to prove the home moves on,
  not as a fact about the part. It is never in `parts/` of the repository.
