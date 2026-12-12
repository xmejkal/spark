# P1854: the last step of the wiring board, the stop after a refused drop, PR D: rows

Card: [P1854 #2657](https://github.com/xmejkal/spark/issues/2657), built on `e876bcaf8` (origin/main).

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the scene key must be in `SCENE_SCHEMA`, or `in_schema_order` drops it | plan, refuter fix 4 | acted | `surface_kind.SCENE_SCHEMA` holds `finished_words`, not required |
| 2 | the key is a plain one, not an `_on_page` sibling, because the App draws the scene too | plan, refuter fix 4 | acted | `layout_codes.FINISHED_WORDS`, named for the key and not `FINISHED_ON_PAGE` |
| 3 | a board of one step has no "Wire it step by step" button, so it gets no sentence | build | acted | `ShowLayout.run` gives the key only over one step |
