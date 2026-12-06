# P1680: undo and redo say an undrawn jumper: rows

Card: [P1680 #2396](https://github.com/xmejkal/spark/issues/2396). This file holds the acted, raised and rejected findings of the build only. 2026-12-06.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | undo and redo, on a dry run and a write, add the `STILL_HOLDS` sentence of each finding the plan after holds, through the one `still_holds` of edit-layout | card, refuter row 9 of #2392 | acted | `TheUndrawnJumperIsSaidTest` in `tests/test_undo_layout_edit.py` |
| 2 | the strip of a written undo or redo already counts the undrawn jumper once (`not drawn` tag) | checked | acted | the same test asserts it |
| 3 | undo and redo still write a plan that holds a problem, as edit-layout does; the tell says it and the fingerprint is null | plan of P1662 (allow and say it) | acted | the same test |
| 4 | two rows of `p1662-old-no-way.json` re-anchored (the sentence moved into `still_holds`; the undo gate reads `remaining`), their mutations unchanged | the hook | acted | `tools/mutate.py --anchors` |
