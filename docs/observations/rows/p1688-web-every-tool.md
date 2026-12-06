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
| 10 | Keep on the three new previews checks no fingerprint | plan decision 3 | raised | accepted for this slice; to be filed as its own card (the builder files no card) |
| 11 | one call blocks the server, so a build holds the page | plan risk | raised | slice 4 (P1686); written in the server's README |
| 12 | the page in a real Chrome, and the App in Claude Desktop after the bundle's change | plan, not checked | raised | the PR's headless Chrome look, and the PO's look in Claude Desktop |
| 13 | the journey dumped show-layout's whole scene (its svg text) above the drawn board | Chrome look | acted | a tool an App draws leaves its `data` to the board; the `tool_screen.test.ts` draw test; one row, caught |
| 14 | `cli.py` repeats the array test that `takes_many` holds | architecture lens 1 | acted | `_argv_of` calls `takes_many(argument)`; `test_core`, `test_values_one_line` |
| 15 | the page built a step's copy line itself, and offered a button for a step that needs the person | architecture lens 2 | acted | `WebRunPolicy.with_step_lines` adds `renderers.copy_line`'s text as each step's `line` (None for a masked argv, an env, a script outside home); the page shows it, and a step with `needs_person` or `needs_yes` gets no button; a Python and a bun test; four rows |
| 16 | `viewOf` kept only the text of each data key | architecture lens 3 | acted | each row holds `value` beside `text`; one row |
| 17 | `RunPolicy.why_not`'s docstring did not say `given` comes before the preset | architecture lens 4 | acted | the docstring says so in the core's `catalogue_runner.py` |
| 18 | `_place_value` special-cases `requirements` with no note | architecture lens 5 | acted | a `shortcut:` comment naming P1671 #2383 |
| 19 | `WEB_LEAVES` is no industry word | architecture lens 6 | acted | `WEB_EXCLUDED`, in code, README and rows |
| 20 | the README did not say that the server demands no Keep or yes card | refuter 7 | acted | one line under the server's `--web` section: the token holder can call a write directly (P1686 decision 1) |
| 21 | the tool's description showed twice and clipped at 1280 wide | Chrome look 8 | acted | a field whose help is the description shows no label of its own; the journey wraps (`overflow-wrap`, inputs at 100%) |
| 22 | needs-set's box said FILE while pick's took plain lines | Chrome look 9 | acted | one rule by schema: a string item says its metavar (NEED=ID, one per line), a payload item says JSON, never FILE; a bun test; one row |
| 23 | after Keep the button vanished with no kept line | Chrome look 10 | acted | `outcomeLine`: the shell's words of the press with the answer's own status, at the top, in the button's strength; a bun test; one row |
| 24 | the yes card repeated the description and did not say what it writes or where | Chrome look 11 | acted | the server lists each `--web` tool's effect words (`spark/effects`, the core's) and the project's name (`spark/project`); the card says them in the shell's words; Python and bun tests; two rows |
| 25 | switching the tool kept the last board under the next tool | Chrome look 12 | acted | `ToolScreen.open` calls `clear`, which sets the journey view; a bun test; one row |
| 26 | check-firmware showed the literal `<project>` | Chrome look 13 | acted | `viewOf` shows the mask's placeholder as the project's name; `PROJECT_PLACEHOLDER` pinned to Python's; bun tests; one row |
| 27 | the board's hidden parts stayed in the accessibility tree on a tool's page | Chrome look 14 | acted | `setView`: on the journey alone the board's parts are `inert` and `aria-hidden`; a bun test; one row |
