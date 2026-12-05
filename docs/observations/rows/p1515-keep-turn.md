# P1515: a move with no --turn keeps the part's current turn: rows

Card: [P1515 #2154](https://github.com/xmejkal/spark/issues/2154). The plan was written by the plan writer (Opus) and checked by one refuter (Opus). This file holds the acted, raised and rejected findings only. 2026-12-05.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | an MCP call that sends `turn: 0` reaches the run only once `--turn` has no default (`cli.py` `_argv_of` drops a value that `is argument.default`) | plan check R-4 | acted | `tests/test_mcp_server.py` `test_a_preview_with_no_turn_keeps_the_turn_and_a_turn_0_turns_P1515`: no turn gives ok with turn 90, turn 0 gives problems with turn 0 |
| 2 | row 4 of the mutation file must be written in full | plan check R-5 | acted | `tests/mutations/p1515-keep-turn.json` row 4 holds the whole help string |
| 3 | a refused kept edit leaves the part where spark draws it, so `turn_now` gives that drawn turn | plan check R-6 | acted | the docstring of `turn_now` and `docs/guide/agents/layout.md` say why a refused kept edit gives the drawn turn; the default is worded "the turn it has now" in the help and the agents page (PR review finding: one phrase) |
| 4 | `turn_now` passes `part.rotate` through, so a turn outside TURNS would reach the record | plan check R-7 | raised | dropped because every fixture turn is in TURNS and no record gives another turn today |
| 5 | a part the scene lacks keeps turn 0 | delegated choice O1 | acted | `turn_now` returns 0; its test covers an unknown part and `parts: None` |
| 6 | a join move with an explicit `--turn 0` still passes silently | delegated choice O2 | raised | dropped because it is P1490's area (the editor over MCP) |
