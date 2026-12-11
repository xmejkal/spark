# P1942: over --http and --online the MCP server serves deploy as its dry run alone: rows

Card: [P1942 #2771](https://github.com/xmejkal/spark/issues/2771), an expedite security fix. Plan council: one lens on
Sonnet and the refuter on Opus. This file holds the acted, raised and rejected findings only. It reverses the part of
P1661's row 4 (`p1661-mcp-bench-tools.md`) that accepted a deploy grant over `--http`; that history stays as it is.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the refusal's line for the person's terminal must name the look first, then the deploy with the look's token | lens, refuter | acted | the `deploy` entry of `HTTP_DRY_ONLY` holds `look.py --project PROJECT`, then `deploy.py --project PROJECT --token TOKEN`, each by its whole path; the bench test pins it; `--web` gets the same line |
| 2 | the docstrings must tell `http_policy` (a client over HTTP) from `WebPolicy` (the page) | lens | acted | the docstrings of `http_policy`, `policy`, `list_tools` and `call_tool` name the three factories |
| 3 | the plan said `_meta` stays empty, and a probe showed it holds the visibility | refuter | acted | the README says that `_meta` carries `ui.visibility` `["model"]` and the hints say reads and runs |
| 4 | over HTTP a chat's real deploy no longer answers `no_terminal` with `data.run_in_terminal` | refuter | acted | named in the PR as what a person loses; the line comes from the look's next step and from the refusal |
| 5 | the `TheBoardOverMcpTest` docstring, a test name that says `--http` over a stdio policy, and the README line on uvicorn's handler were stale | lens | acted | the docstring and the README say stdio; the test's docstring says it runs stdio's policy (its name never said `--http`) |
| 6 | the dry run with `no_simulation` only compiles `firmware/` and runs none of it | refuter | acted | the comment on `HTTP_DRY_ONLY` and the README say so |
| 7 | the map's name: `WEB_DRY_ONLY` serves every HTTP start | council, delegated | acted | renamed `HTTP_DRY_ONLY` with its two older mutation anchors and its words row |
| 8 | the two HTTP listing tests and `CALLING_PROBE`'s stub premise changed | build | acted | the listing tests assert that every tool but `deploy` equals stdio's, and that HTTP's `deploy` is `const` true and required; the stub takes the policy; no assertion was bent |
| 9 | `look` stays served whole over HTTP | lens | rejected | the card names `deploy`; a look erases nothing |
| 10 | the `--http` help did not say that deploy is its dry run there, while `--web`'s did | final refuter | acted | the `--http` help names the dry-only tools from `HTTP_DRY_ONLY` |
| 11 | the new `--http` help line made a P1819 row's anchor occur twice | the hook | acted | the row in `p1819-web-four-gaps.json` anchors on the `--web` help's own line |
