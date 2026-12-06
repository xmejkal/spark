# P1661: init-project, flash-image, look and deploy over the MCP server: rows

Card: [P1661 #2368](https://github.com/xmejkal/spark/issues/2368). Rows 1 to 8 are the plan checks' (an Opus architecture lens and an
Opus refuter, decided by spark-main, 2026-12-06). This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | "no terminal" is a fact of the run, not a consent class that the MCP frontend hands | plan check (architecture) | acted | `cli.bound_builder` binds `TERMINAL_DEST`: true from `run_cli`, false under `CatalogueRunner`; the bench builder hands `TerminalConsentStrategy` an input that is no tty, so the yes answers `no_terminal` with the line. No new class; `McpRunPolicy` hands no consent. A test with stdin and stderr a tty and `yes` waiting proves the yes is never read |
| 2 | `is_inside` belongs in the core, and the inside rule is declared, not hand-written | plan check (architecture, refuter 6) | acted | `Operation.inside_project` (a dest and its glob) and `core.operation.resolves_inside`; run-scenario declares `{"scenario": "**"}` and loses its `step_refusal` and `is_inside`; `McpRunPolicy.why_not` checks it |
| 3 | flash-image "inside the project" still writes any file: the refuter wrote `<dir>/.zshrc` | plan check (refuter 1) | acted | `output` must be a `sim/*.bin` and the project must hold `requirements.json`; `test_the_refuter_s_zshrc_write_is_refused` reproduces the write and shows it refused, and the project's own `.zshrc` is refused by the glob |
| 4 | a deploy grant reaches claude.ai over `--http` with no ask | plan check (refuter 3) | acted | accepted (decision 3); servers/mcp/README.md quotes the grant's own words and says to give none while a web chat is connected |
| 5 | a SIGTERM mid-flash leaves no "flash not finished" record, and esptool dies of SIGPIPE | plan check (refuter 4) | acted | `__main__.quit_as_interrupt` in `serve_stdio`; a test sends SIGTERM inside the counter's write and reads the board log |
| 6 | the counter tests pass with zero commands when esptool is not found, and the positive control waits on real clocks | plan check (refuter 7) | acted | each negative case asserts its reason (`needs_reply`, `no_known_board`, `no_terminal`, `token_missing`, `token_stale`); the counter raises after it records the write |
| 7 | a board write without the person's yes | plan check (refuter 2) | rejected | dropped because the refuter found no path, and the tests agree: only a planted grant reaches the erase |
| 8 | `replies` and `micropython` stay unrestricted paths: `RepliesStore.clear` rewrites a replies-shaped file anywhere | plan check (refuter 8), decision 6 | raised | a card (to file after the build) |
| 9 | a first look from the chat: a relayed yes for the read, which restarts the board and erases nothing | plan, decision 6 | raised | a card (the PO's design, D19, P675 decision 6) |
| 10 | init-project's `answers` and its name reply as objects over MCP | plan, decision 6 | raised | a card |
| 11 | init-project over MCP makes a missing folder, or names the step that makes it | plan, decision 6 | raised | a card |
| 12 | a long look or deploy blocks uvicorn's loop over `--http` | plan check (refuter 5), decision 6 | raised | a card |
| 13 | `data.run_in_terminal` over MCP shows the project as `<project>` (the run's mask), so the line is not pasteable as it stands; `next[0].argv` holds the whole path | build | raised | a card; unchecked whether the CLI's `--json` line masks it the same way |
| 14 | the P1534 rows anchored on `RunScenario.is_inside` and the old ALLOW line, the P1402 M6 row and the P737 builder row | build | acted | retargeted to `inside_project`, `resolves_inside`, the new ALLOW line and the bound `terminal`; `tools/mutate.py --anchors` passes |
