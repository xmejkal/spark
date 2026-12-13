# P2095: the 3D view keeps each part's caption: rows

Card: [P2095 #2961](https://github.com/xmejkal/spark/issues/2961). This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `trimPlate` removed every `[data-part]` of a shaped part, and the caption carries `data-part`, so 3D lost the names of the LED, the resistor and the button | card #2961 | acted | `trimPlate` keeps an element whose class is `caption`; `screens/tests/viewer_3d.test.ts` fails without it; the mutation row `p2095-captions-in-3d.json` proves it |
| 2 | a caption that sits over a shaped part's body may be hidden by the 3D body | build | rejected | the refuter's look in the browser (`--web` on a copy of button-light, 3D at step 9): the LED's, the button's and R1's names all show clear of the 3D bodies from the default camera; other camera angles are not checked, and P2037's checklist on #2894 holds the parts' names (row 14) |
| 3 | the `class` test needs `classList` or `matches`, in case a caption carries a second class | review (refuter) | rejected | one writer, `svg_diagram.py:174`, writes `class="caption"` alone; 28 of 28 fixture captions match; `board_3d.ts:65` and `drag_view.ts:168` test it the same way |
