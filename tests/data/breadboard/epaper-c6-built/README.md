The e-paper project of the walk P934 (#1323) on the DFRobot FireBeetle 2 ESP32-C6, as the build writes it (P1717, #2448), a
second folder beside `../walk-c6/` on purpose: it holds the newer board record of `../epaper-c6/` and the pin map that
the assigner writes today, and its steps run to 13. Its jumper of step 13, board SCK to the e-paper's SCLK, found no way
on the track router before the retry of P1717.

- `requirements.json` and `boards/firebeetle2-esp32c6.json`: those of `../epaper-c6/`. `boards/active.json`: that of `../walk-c6/`.
- `parts/epaper-2in9-bwr-mh-et-live.json`: the record of `../epaper/parts/`.
- `dist/board/circuit.json`: from `check_spine.py requirements.json --keep .` run on a copy of this folder (with an empty
  `.spark/`), tsci 0.0.2600. `pcb.svg` and `schematic.svg` are not kept. `built-from.json` was written again with
  `sheet.record_built_from`, which adds the sha256 of each record (P2111); the circuit was left as it was.
