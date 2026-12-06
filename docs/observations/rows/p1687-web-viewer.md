# P1687: the board viewer and editor in a browser through spark_mcp --web: rows

Card: [P1687 #2409](https://github.com/xmejkal/spark/issues/2409), slice 1 of the epic P1686 #2408. Plan: the store's
`plans/p1686-web-first.md` with spark-main's decisions 1 to 14. This file holds the acted, raised and rejected findings only. 2026-12-06.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the page needs `project` as a string, so a page with no path breaks Keep, Undo, Redo and the drag | plan check 1 | acted | `WebBridge` sends `project: ""`; `WebRunPolicy.values_for` fills the start's project; `WebRunPolicyTest` and `WebRoundTripTest` run Keep and Undo with `project: ""` |
| 2 | from slice 1 the server side could write outside the project | plan check 2 | acted | `WEB_SERVED` (APP_FOR and APP_WRITES) only; `WebRunPolicy.why_not` refuses any path of `paths_of` outside the project, after `Path.resolve` |
| 3 | `WebRunPolicy` cannot be added by wiring alone | plan check 3 | acted | `policy()`, `runner()`, `listed()` and `result_of` take the host's `make_policy`; `McpRunPolicy.serves` is the default; stdio and --http unchanged |
| 4 | the tool list would repeat `project` as required | plan check 4 | acted | `WebRunPolicy.hidden` adds `project`, and `listed_required` drops a hidden required path (no stdio change: no required path is hidden there) |
| 5 | an `MCP-Protocol-Version` header of the Apps version gets 400 | plan check 5 | acted | `WebBridge` sends none and `Accept: application/json, text/event-stream`; `web_bridge.test.ts` pins the header keys, and `WebRoundTripTest` pins the 400 |
| 6 | Tell Claude stays a dead button in a browser | plan check 6 | acted | `app.ts` passes `send` only for `McpAppBridge`; no test drives `app.ts` (it is the bundle's entry), so the hidden button is for the Chrome look |
| 7 | an unresolved compare lets `project/boards/../../elsewhere` through the outside check | mutation row | acted | the row escaped its first test; `test_any_path_outside_the_project_is_refused` now holds that path, and the row is caught |
| 8 | the browser could open before the port listens | build | acted | `serve_web` binds the socket first, then opens the browser, then hands the socket to uvicorn |
| 9 | the base's guards (P1675's listed projects, PR #2415) must hold in the browser | plan decision 15 | acted | `WebRunPolicy.why_not` calls `super().why_not` first; `--web` refuses a project not on the store's list with the `init_project.py --project` line; `test_the_base_s_rules_come_first`, the round trip's refusal test, two rows. Two of this PR's own tests now give build-board's `requirements` so they reach their rule |
| 10 | the page in a real Chrome and the App in Claude Desktop after the CSP word and `chooseBridge` | plan, not checked | raised | the PR's look in Chrome on button-light, and the PO's look in Claude Desktop (no agent drives Claude Desktop) |
| 11 | `web_refusal` is logic in `main`, with a second requirements.json check and the folder resolved twice | architecture lens 1 | acted | `WebProject(folder)` in `http_settings.py` beside `HttpTransportSettings.refusal()`: `folder` resolved once, `refusal()`; `is_project` in `policy.py` is the one check, which `McpRunPolicy` uses too; `--allow-host` stays a parse check in `main`; `WebProjectTest`; three rows re-anchored and caught |
| 12 | `serve_web` repeats `serve_http`'s app building, and `page_url` and `local_url` each bracket an IPv6 host | architecture lens 3 | acted | one `http_app(server, settings, hosts, origins, **transport)` that both call; `_netloc()` serves `local_url` and `web_url` |
| 13 | one list has three names (`WebRunPolicy.ops`, `app_ops`, `calls.policy()`'s `ops`), and `page_hosts` names no transport | architecture lens 4 | acted | the served list is `served` (`WebRunPolicy.served`, `WEB_SERVED`); `calls.policy()`'s local is `app_ops`, the parameter it fills; `web_hosts`, `web_origins`, `web_url`; three rows re-anchored and caught |
| 14 | a literal `project=` in `values_for` | architecture lens 5 | acted | `REQUIRED_PATHS[0]` |
| 15 | the `WEB_OPS` comment does not say when the derivation ends | architecture lens 7 | acted | `WEB_SERVED`'s comment says slice 2 replaces it with `ALLOW` |
