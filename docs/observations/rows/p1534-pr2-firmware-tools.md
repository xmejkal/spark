# P1534 PR 2: check-firmware and run-scenario (dry run only) over the MCP server: rows

Card: [P1534 #2188](https://github.com/xmejkal/spark/issues/2188). Rows 1 to 6 are the plan check's (an Opus refuter, decided by
spark-main, 2026-12-06). This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a paid Wokwi run over MCP is the PO's money decision, and the token is no gate (`claude mcp add` inherits the shell's) | plan check | acted | `RunScenario.step_refusal` refuses a missing or false `dry_run`; a test proves no program starts; a mutation row drops the refusal |
| 2 | a missing `dry_run` is a paid run | plan check | acted | `not values.get("dry_run")` on the raw values |
| 3 | listing the step's required must not change add-surface's | plan check | acted | `Operation.required_in_step`, set on `RunScenario` only; add-surface's listed `required` is pinned |
| 4 | the tool lists the hints of a dry run, and a help says only the dry run is served | plan check | acted | `calls.DRY_ONLY`, `RunScenario.step_help` |
| 5 | the scenario must resolve inside the project | plan check | acted | `RunScenario.inside`, in `step_refusal` |
| 6 | check-firmware's children run with spark's secrets in their environment | plan check | acted | `IsolatedPython` passes an environment without `SECRET_NAME` variables. Raised: the project's own tests are the project's Python, guarded only by Desktop's ask: a card |
| 7 | `openWorldHint` of a Wokwi run | plan | raised | a card for declaring that a run reaches the internet (not served over MCP here) |
| 8 | the plan's row on `scenario_run.py:280` (the token test) | plan | rejected | dropped because the token is no gate over MCP now, and the area's own token test is not this PR's |
| 9 | the PO's word on whether a chat may ever start a paid run | spark-main | raised | the PR body asks him |
