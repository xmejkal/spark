The project of `button-light-xiao` on spark's own library board `xiao-esp32-c6` (P1719, R3): it has no copy of the board, so the
build draws the library record's kept top view (`pictures.breadboard-top`). `dist/board/circuit.json` and `built-from.json` were built again with `check_spine.py requirements.json --keep .` on a
copy of this folder (with an empty `.spark/`) for P2111 (#2981), at main 437a4e499: P377 had edited the button and LED
records after the first build, so the sheet's pins moved.
