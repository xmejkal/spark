# P1688: every served tool has a screen in the browser, from show-flow: rows

Card: [P1688 #2410](https://github.com/xmejkal/spark/issues/2410), slice 2 of the epic P1686 #2408. Plan: the store's
`plans/p1688-web-every-tool.md` with spark-main's decisions 1 to 10. This file holds the acted, raised and rejected findings only. 2026-12-06.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `build-board`'s `requirements` is a string with `nargs: "?"`, so a rule keyed on the token's index puts it in the wrong class | plan check 1 | acted | `WebRunPolicy._is_list` reads the Argument (`takes_many`, the core's one rule of an array schema, now shared with `_argument_schema`); `keep` gets the project and `requirements` `kept_requirements(project)`; `test_the_server_fills_every_project_place`, two rows |
| 2 | a subfolder passes as the project, so `needs-set` could write in `<project>/firmware` | plan check 2 | acted | every place must equal its value after `Path.resolve`; `test_a_subfolder_in_any_project_place_is_refused` (each place, in-process) and `test_a_subfolder_sent_by_the_page_never_reaches_a_write`, and the round trip's `check-firmware` with `<project>/firmware`; one row |
| 3 | a preview policy sets `svg` on every PREVIEWED Operation, which `needs-set`, `pick` and `requirements` refuse, on stdio too | plan check 3 | acted | `app_ops` keeps the PREVIEWED ones whose preview tool `APP_FOR` draws; `test_each_new_preview_runs_on_stdio_with_no_svg_and_writes_nothing_P1688`; one row |
| 4 | `pick-preview` of a folder not on the list was refused as a listing, though a dry run lists nothing | build | acted | the core hands `why_not` the call without the preset; `McpRunPolicy.why_not` now reads the preset as part of the call, so the preview's `dry_run` holds; the same stdio test; one row |
| 5 | the README's tool count and list, the `PREVIEWED` row and the agents' tool list go untrue | plan check 4 | acted | `servers/mcp/README.md` (twenty-five tools), `docs/guide/agents/scripts.md`, `docs/mcp.md`, `README.md` |
| 6 | the check-firmware test proved only a refusal | plan check 5 | acted | the round trip's copy has a two-file `firmware/`; `test_check_firmware_on_its_yes_checks_the_project_s_firmware` asserts ok or problems |
| 7 | `project_and_picks` and `project_and_items` must stay required | plan check 8 | acted | only single places are hidden; `test_a_list_s_token_0_is_not_listed_and_the_list_stays_required` |
| 8 | with no `?surface` the bridge ran `show-layout` at connect | build | acted | `WebBridge.connect` answers `board: false` and calls nothing; five `web_bridge.test.ts` tests now give a surface, and the no-surface test asserts no call; one row |
| 9 | old rows anchored on lines this PR changed | build | acted | P726 and P804 (`takes_many`), P1491 (`PREVIEWED`) and P1687 (the policy's lines, two of `WebBridge`) re-anchored, each planted by hand and caught; P1687's `WEB_SERVED = ALLOW` row retired, as the plan says, for P1688's own |
| 13 | the journey dumped show-layout's whole scene (its svg text) above the drawn board | Chrome look | acted | a tool an App draws leaves its `data` to the board; the `tool_screen.test.ts` draw test; one row, caught |
| 10 | Keep on the three new previews checks no fingerprint | plan decision 3 | raised | accepted for this slice; to be filed as its own card (the builder files no card) |
| 11 | one call blocks the server, so a build holds the page | plan risk | raised | slice 4 (P1686); written in the server's README |
| 12 | the page in a real Chrome, and the App in Claude Desktop after the bundle's change | plan, not checked | raised | the PR's headless Chrome look, and the PO's look in Claude Desktop |
