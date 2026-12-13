# P2052: the 2D resistor reads "4.7k" through ohms_of: rows

Card: [P2052 #2914](https://github.com/xmejkal/spark/issues/2914). A one-line fix with one test. One refuter on Opus. 2026-12-13.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the 2D drawing passed the raw value to `ResistorColorCode.bands`, so "4.7k" raised while 3D drew its bands | card | acted | `AxialResistorDrawing.svg` reads the value through `part_families.ohms_of`, as `PartFamily.bands` does; the test draws "4.7k" and "4700" to the same bytes; the old line, planted by hand, fails it |
