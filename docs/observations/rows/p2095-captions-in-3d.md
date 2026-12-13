# P2095: the 3D view keeps each part's caption: rows

Card: [P2095 #2961](https://github.com/xmejkal/spark/issues/2961). This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `trimPlate` removed every `[data-part]` of a shaped part, and the caption carries `data-part`, so 3D lost the names of the LED, the resistor and the button | card #2961 | acted | `trimPlate` keeps an element whose class is `caption`; `screens/tests/viewer_3d.test.ts` fails without it; the mutation row `p2095-captions-in-3d.json` proves it |
| 2 | a caption that sits over a shaped part's body may be hidden by the 3D body | build | raised | not built: a later PR may lift the caption; no 3D label now |
