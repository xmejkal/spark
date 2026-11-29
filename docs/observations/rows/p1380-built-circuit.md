# P1380: the build's read and its ends per point move into spark.design: rows

Card: [P1380 #1984](https://github.com/xmejkal/spark/issues/1984). The plan was written by the plan writer (Opus) and
revised after the plan council (the everyday lens, the architecture lens and the refuter). This file holds the acted,
raised and rejected findings only. 2026-11-29.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `spark.design` importing `spark.layout` turns the area map upside down | plan council (architecture lens) | acted | `DisjointSets` moves to the core leaf `spark.core.disjoint_sets` (S1). A new test forbids `layout`, `breadboard` and `perfboard` in every design module |
| 2 | the area scan never reads a `NotBuiltError` raise, so a bare string passes | plan council (refuter, everyday lens) | acted | `"NotBuiltError": 1` joins `CODE_AT` in tests/test_json_contracts.py |
| 3 | a raised code must be a `Code` with a fix, and no test held that at run time | plan council (everyday lens) | acted | `test_each_refusal_of_the_read_names_a_design_code_with_a_fix`, four cases |
| 4 | the fix texts repeat `again` and name no command that Claude Code runs | plan council (architecture lens, everyday lens) | acted | each fix names /spark:build and `check_spine.py` with `--keep .` |
| 5 | `BuiltCircuit.built` held the loaded design, not something built | plan council | acted | the field is `design`. `sheet.Read` keeps `built` |
| 6 | `PURPOSE` and the `R%d` tags are how an end is said | plan council (architecture lens) | acted | `PURPOSE`, `passives` and `resistors_of` are in `circuit_ends` |
| 7 | every caller hands over `ends.end` and `ends.joined` | plan council (architecture lens) | acted | `CircuitEnds.of(point)` is there for a second caller. The one product caller, `wiring()` (wiring_steps.py:308), does not use it: it passes `ends.end` and `ends.joined` to `_said`, and only a test calls `of`. Wiring is unchanged |
| 8 | breadboard words came into `spark.design` with the moved lines | plan council (architecture lens) | acted | comments and docstrings reworded, no output byte moves |
| 9 | the words row did not tell an end's kind from a surface kind, nor `Point` from `StepPoint` | plan council (everyday lens) | acted | three rows in words.md |
| 10 | the old names are nine names with "a new card" | plan council (architecture lens) | acted | folded into N-K P1386 #1990 |
| 11 | the resistor test proved nothing on walk-c6 | plan council (refuter) | acted | the test reads button-light, whose read gives R1 |
| 12 | stale docstrings in sheet.py and breadboard_codes.py | plan council (refuter, everyday lens) | acted | edited in S3. tests/test_breadboard.py:256 goes to N-K |
| 13 | the count of old names was wrong in the test's text | plan council (everyday lens, refuter) | acted | the five are listed in the test |
| 14 | the claims table missed two `NotBuiltError` test sites | plan council (everyday lens) | acted | tests/test_flow_page.py:909 and tests/test_wiring_data.py:267 are in the plan |
| 15 | ruff flags sheet.py's `import re` after the move | plan council (refuter) | acted | the import is gone |
| 16 | the import test named only `breadboard` | plan council (architecture lens) | acted | the set is `layout`, `breadboard` and `perfboard` |
| 17 | the old names miss a caller | plan council (refuter, everyday lens) | rejected | no file reads `board_rail`, `part_rail`, `_natural`, `PURPOSE`, `_passives` or `_check_fresh` through its old module |
| 18 | the 32 rows of the first plan | plan council (refuter) | acted | 35 rows are re-anchored, and N1 to N3 are new |
| 19 | `NotBuiltError` has four codes, not the design's two (design.md:314) | plan check | acted | `_check_fresh`, which `_read_build` calls, raises the other two |
| 20 | the card's Done-when line changes | plan council | acted | delegated and the PO's to change |
| 21 | two modules, not one (Q1), and `DisjointSets` in the core (Q4); the design's diagram put it in the layout's library | plan council | acted | by the council's delegated answer |
| 22 | the design's line cites moved | plan check | acted | wiring_steps.py:417-477 is :416-476, and sheet.py:235-253 is :236-255 |
| 23 | the callers that read a moved name through its old name | plan council | raised | N-K P1386 #1990. Line for its Done-when: "`sheet.NotBuiltError`, `CIRCUIT`, `BUILT_FROM` and `BOARD_COMPONENT`, and `wiring_steps.End`, `Point`, `printed_label`, `pad_word` and `joined_as_one` go. The callers import them from `spark.design`. The docstring of tests/test_breadboard.py:256 names `design_codes` (P1380)." |
| 24 | a `NotBuiltError`'s message holds its own remedy text, which its Code's fix repeats | plan council | raised | a new card, which waits for PR 12, the first output that prints a fix: "A `NotBuiltError`'s message takes its remedy from its Code's fix, so the `again` text of `built_circuit` goes." |
| 25 | `role_of` and the lone board pad rule stay in the breadboard | plan council | raised | design PR 14 (P1359 #1949): the perfboard's planner moves them into `circuit_ends` with their second caller |
| 26 | test_layout_connected.py:50-54 pinned the union-find's file as layout/connected.py, which the plan did not name | build | acted | the expected file is now `scripts/spark/core/disjoint_sets.py`; the test still requires exactly one union-find. Approved by spark-main |
| 27 | tests/planted_tree.py `LEAF_NAMES` was red with the new leaf, and the plan did not name it | build | acted | `disjoint_sets` is added. Approved by spark-main |
| 28 | tests/planted_tree.py `LEAF_NAMES` copied tools/measure.py `LEAVES`, two places for one list | build | acted | it reads `measure.LEAVES` now. Found by the architecture lens |
| 29 | the identity test of `CIRCUIT` and `BUILT_FROM` is read by tests.test_self_confirmation as the code's own number | build | acted | the test compares the two names with the literal paths, so the old and the new name are both pinned |
| 30 | the p692 row 1 find holds the raise's continuation indent, which the move changed | build | acted | its find holds 28 spaces now, as built_circuit.py indents it |
| 31 | `_supplies` and the module docstrings read `points` and `off_board_supplies` through `wiring_steps` | PR review (architecture lens) | acted | sheet.py reads `circuit_ends`; so do wiring_steps.py's docstring and docs/guide/agents/breadboard-codes.md |
| 32 | the callers that still read through `wiring_steps`: bench_changes.py:56-105, drawing.py:424 and :528, wokwi_diagram.py:46, drawing_catalog.py:40 and :70 | PR review (architecture lens) | raised | N-K P1386 #1990, as a comment on the card, for `points`, `off_board_supplies`, `THE_BOARD`, `BOARD` and `RESISTOR` |
| 33 | the 38 rows on circuit_ends.py and built_circuit.py have near tests that miss them (`leg`, `pins[1:2]`, `wanted != built`, `recorded != current` are green on the near test and killed by test_breadboard) | PR review (refuter) | raised | the next sweep runs them fail-fast at full cost, until the ledger records test_breadboard as a catcher |
| 34 | `built-from.json` is written in the breadboard and read in design | PR review (architecture lens) | raised | P1400 #2007 |
| 35 | the string "Mcu" stands in six places | PR review (architecture lens) | raised | P1401 #2008 |
| 36 | pyright: a `set` against a `frozenset` at wiring_steps.py:444 | PR review (refuter) | rejected | it predates this PR |
| 37 | the literal paths in test_built_circuit hide the identity of the old and the new name | PR review (refuter) | rejected | each module is compared with the literal, so both names are pinned, and `assertIs` was flagged by test_self_confirmation |
