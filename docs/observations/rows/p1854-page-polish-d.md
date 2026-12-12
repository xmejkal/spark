# P1854: the last step of the wiring board, the stop after a refused drop, PR D: rows

Card: [P1854 #2657](https://github.com/xmejkal/spark/issues/2657), built on `e876bcaf8` (origin/main).

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the scene key must be in `SCENE_SCHEMA`, or `in_schema_order` drops it | plan, refuter fix 4 | acted | `surface_kind.SCENE_SCHEMA` holds `finished_words`, not required |
| 2 | the key is a plain one, not an `_on_page` sibling, because the App draws the scene too | plan, refuter fix 4 | acted | `layout_codes.FINISHED_WORDS`, named for the key and not `FINISHED_ON_PAGE` |
| 3 | a board of one step has no "Wire it step by step" button, so it gets no sentence | build | acted | `ShowLayout.run` gives the key only over one step |
| 4 | the kind's own scene test lists the keys that the Operation adds, so `finished_words` joins that list: a changed expectation that the plan did not name | build, spark-coordinator | acted | `tests/test_breadboard_kind.py` `TheSceneTest`; it still asserts that `kind.scene()` does not hold the key |
| 5 | "The board is complete" is untrue over a finding, so the key is held back as `fingerprint` is | build, spark-coordinator | acted | `ShowLayout.run`; `test_show_layout` `test_a_board_with_a_finding_is_not_called_complete` |
