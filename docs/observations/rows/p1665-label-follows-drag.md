# P1665: a part's label follows a drag and picks its part: rows

Card: [P1665 #2375](https://github.com/xmejkal/spark/issues/2375). Filed from the architecture lens on PR #2372. This file holds the acted, raised and rejected findings only. 2026-12-06.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a drag leaves the old label over the ghost | card | acted | the label carries `data-part`, so `mounted.parts` already lifts it with the part by the same translate (upright, as it has no turn); `oldPlace` now leaves no faint copy of a `label` or `leader`, as for a caption (P1652); `drag_marks.test.ts` |
| 2 | a click on a label picks nothing | card | acted | `picker.ts` `ofPart` reads `.label[data-part]` after `g[data-part]` for click, key and hover; `picker.test.ts` |
| 3 | Enter on a label: a label is focusable only if parts are picked by focus | card | acted | a label is no radio and no tab stop (one radio per part, and a ring rect cannot sit inside a `text`); Space and Enter that reach it pick the part, and a focused part's Enter is unchanged |
| 4 | the perfboard's drag moves a trail only, so no part's label moves there today | code | raised | nothing to lift until the perfboard editor drags parts (epic P1438 #2060); the lift is the breadboard kit's and works for any `data-part` element; no card, as the editor's own card covers it |
| 5 | refuter: two docs still say the picker never picks a label | refuter | acted | svg_perfboard.py `_labels` and layout.md say a click on a label picks its part |
| 6 | refuter: Space and Enter on a label never happen in a browser (a label takes no focus) | refuter | acted | the test and the README claim dropped; a click is the way |
| 7 | refuter and look: the label moving with a drag shows on no board today (the breadboard draws no part labels, the perfboard drags trails only) | refuter | raised | card P1685 #2407 |
