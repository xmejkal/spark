# P1490: edit-layout over spark's MCP server: rows

Card: [P1490 #2121](https://github.com/xmejkal/spark/issues/2121), the slice of [P1394 #1998](https://github.com/xmejkal/spark/issues/1998).
Plan: the plan writer's, with its Council rounds 1 and 2. This file holds the acted, raised and rejected findings only. 2026-12-01.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the try says "Allow once": a dry run asks too, so "Always allow" lets a later write run with no ask | lens L1 | acted | in the servers README, `docs/guide/agents/layout.md` and the PR's try |
| 2 | the try's second dry run (no "including what else moves") | lens L2 | acted | in the PR's try. `tell` counting the other parts that move: raised, [P1496 #2127](https://github.com/xmejkal/spark/issues/2127) |
| 3 | `destructiveHint` true for `writes` or `deletes` | architecture lens A1 | acted | `hints_of`; `test_the_hints_and_the_visibility_follow_the_effect_words`; row 3 of `tests/mutations/p1394-edit-layout-over-mcp.json` |
| 4 | a tool that is not read-only gets `_meta.ui.visibility` `["model"]` | A2 | acted | `visibility_of` beside `hints_of`; the key is the SDK's (`mcp/server/apps.py`, `ui["visibility"]`); row 4 |
| 5 | the relative-project test asserts the code and the sentence and names its file check | lens L6 | acted | `test_a_write_with_no_absolute_project_is_refused_before_any_run_and_writes_no_file`. The code is `bad_argument` (`BAD_ARGUMENT_VALUES` is a `Code` whose string is its parent's), not `bad_argument_values` as the plan said |
| 6 | the rows: P1302 row 1 retired, P1302 row 8 and P1466 row 1 renamed | lens L7 | acted | the P1302 row "the tool no longer links the App" anchored on the `_meta` line, which the visibility key changed, so its `find` moved to `ui["resourceUri"] = ...` (same defect) |
| 7 | the home path in `next[0].argv` stays; Desktop's log holds it | L8, A5 | acted | said in the servers README; no commit holds it. Masking `next` under MCP: raised, [P1493 #2124](https://github.com/xmejkal/spark/issues/2124) |
| 8 | `docs/guide/map.md` is generated | R6 | acted | `python3 tools/map.py --write` |
| 9 | the flow says the build is current after an edit | R10 | raised | [P1413 #2028](https://github.com/xmejkal/spark/issues/2028) |
| 10 | C against K for the cathode | R10 | raised | [P1482 #2111](https://github.com/xmejkal/spark/issues/2111) |
| 11 | a core fact that lets a frontend list a dry run as read-only | A3 | raised | [P1491 #2122](https://github.com/xmejkal/spark/issues/2122) |
| 12 | `NextStep` gains `values`, summaries worded for every frontend (the CLI's words in a result) | A4, L3 | raised | [P1492 #2123](https://github.com/xmejkal/spark/issues/2123) |
| 13 | `McpRunPolicy.why_not` refuses effects beyond reads and writes | A6 | raised | [P1494 #2125](https://github.com/xmejkal/spark/issues/2125) |
| 14 | `APP_SAYS` and the `--svg` help say "drawn from the sheet's breadboard.svg", stale after a kept move | R8 | raised | [P1495 #2126](https://github.com/xmejkal/spark/issues/2126) |
| 15 | the docstring at `tests/test_mcp_server.py:2` | R7 | acted | now names two tools |
| 16 | the journey table and `tools/journey.py` | open choice D | rejected | no change here: written after the PO's try, once the output is seen |
| 17 | `if visibility:` to `if True:` is caught; `if ui:` to `if True:` is not | lens L1 | rejected | in part: the refuter planted `if visibility:` to `if True:` and 2 tests failed. `if ui:` to `if True:` cannot be caught: dropped because no served tool lacks a ui today |
| 18 | the PR closes #2121 before the PO's try | lens L2 | acted | the PR says "Part of #2121"; the card stays open until the PO's try |
| 19 | the docs state client behaviour (the ask, the model-only call) as fact | lens L3, refuter R2 | acted | the three docs say the host is expected to do both, spark's server does not, and both are unchecked until the PO's try; `call_tool` serves any name in `ALLOW` to any caller |
| 20 | "about 6 KB" is wrong | lens L4 | rejected | measured 5,986 bytes for a dry run and 6,198 for a kept move |
| 21 | the `hints_of` docstring says nothing of a dry run | lens L5 | acted | one line: a dry run still counts as destructive; see P1491 |
| 22 | `idempotentHint` for `edit-layout` | lens L6 | rejected | dropped because no client acts on `idempotentHint` today; a later card may add it |
| 23 | the PR body holds the PO's try | refuter R1 | acted | the PR body has the try as a checklist |
