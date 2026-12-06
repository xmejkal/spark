# P1534 PR 2: check-firmware and run-scenario (dry run only) over the MCP server: rows

Card: [P1534 #2188](https://github.com/xmejkal/spark/issues/2188). Rows 1 to 6 are the plan check's (an Opus refuter, decided by
spark-main, 2026-12-06). This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a paid Wokwi run over MCP is the PO's money decision, and the token is no gate (`claude mcp add` inherits the shell's) | plan check | acted | `McpRunPolicy.why_not` refuses a `dry_run` that is not true for each Operation in `calls.DRY_ONLY` (fix review: it moved from the area to the server's policy, one refusal text, the CLI line by its whole path); a test proves no program starts, on a project the free checks reach; a mutation row drops the refusal |
| 2 | a missing `dry_run` is a paid run | plan check | acted | `given.get("dry_run") is not True` on the raw values |
| 3 | listing the step's required must not change add-surface's | plan check | acted | fix review: `Operation.required_in_step` is gone; the listed `required` is the required paths plus each Argument marked `required` and not hidden, and add-surface's `["project", "record"]` is pinned as the proven change |
| 4 | the tool lists the hints of a dry run, and a help says only the dry run is served | plan check | acted | `calls.DRY_ONLY` and `DRY_RUN_PRESET` (hints); `dry_run` is listed required with `const` true, and the one sentence `policy.DRY_ONLY_SAYS` says it once |
| 5 | the scenario must resolve inside the project | plan check | acted | `RunScenario.is_inside`, in `step_refusal`; a value that cannot resolve (a NUL) is not inside |
| 6 | check-firmware's children run with spark's secrets in their environment | plan check | acted | `IsolatedPython(run, environ)` passed an environment without `SECRET_NAME` variables, a block list that P1678 replaced by an allow-list (the argument defaults to `os.environ`). Raised: the project's own tests are the project's Python, guarded only by Desktop's ask: a card |
| 7 | `openWorldHint` of a Wokwi run | plan | raised | a card for declaring that a run reaches the internet (not served over MCP here) |
| 8 | the plan's row on `scenario_run.py:280` (the token test) | plan | rejected | dropped because the token is no gate over MCP now, and the area's own token test is not this PR's |
| 9 | the PO's word on whether a chat may ever start a paid run | spark-main | raised | the PR body asks him |
| 10 | the cost effect of a Wokwi run: no effect says SPENDS | fix review | raised | card P1677 [#2393](https://github.com/xmejkal/spark/issues/2393) |
| 11 | an env allow-list for the child instead of a name pattern | fix review | raised | card P1678 [#2394](https://github.com/xmejkal/spark/issues/2394) |
| 12 | `ModuleReader.probe` | fix review | raised | card P1679 [#2395](https://github.com/xmejkal/spark/issues/2395) |
| 13 | two sources of required (`required_in_step`) | fix review | acted | row 3 |
| 14 | the dry-only gate in the area, with Wokwi words in the frontend, repeated three times | fix review | acted | the gate is the policy's; `step_help` of run-scenario, `PAID_SENTENCE` and `PAID_FIX` are gone |
| 15 | the refusal's next step was a relative `python3 scripts/run_scenario.py` | fix review | acted | the fix names the script by its whole path |
| 16 | the "no program starts" test passed on `no_sim_project` alone | fix review | acted | the test copy has a `sim/` with its two files, so only the gate stops the call |
