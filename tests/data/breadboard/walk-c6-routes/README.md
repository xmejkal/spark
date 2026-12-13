The walk-c6 project (`../walk-c6/`) as it was built on 2026-11-20 (P953, main 7c82991b), kept for `tests/test_wire_routing.py`, which pins the
routes, the wire counts and the search states of that circuit (the board's SCL and SDA wired to the e-paper's Busy and Reset).
`../walk-c6/` was built again for P2111 (#2981) and its pins moved (SCL and SDA to D11 and MISO), so its routes are not these.

`dist/board/circuit.json` is the old build, kept as it was. `parts/` holds the e-paper record as it was before P377
(dd35b38ca) edited it, the record that this circuit was built from. `built-from.json` was stamped with
`sheet.record_built_from` over that record, so the fingerprints say the truth. It is NOT a build of today's assigner.
The router tests read it, and `tests/test_svg_vocabulary.py` shows it like every folder here. Do not use it for a golden or a sheet.

This folder is router input on purpose, not a project to build: the router tests need a fixed input, so their
assertions stay as they were (spark-coordinator, 2026-12-13, delegated, the PO's to change). The gap that the new walk-c6
shows, no way for step 13 (SCLK to SCK), is P2123 [#3004](https://github.com/xmejkal/spark/issues/3004).
