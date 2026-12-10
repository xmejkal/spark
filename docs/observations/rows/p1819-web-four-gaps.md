# P1819: four small gaps of the --web server and page: rows

Card: [P1819 #2593](https://github.com/xmejkal/spark/issues/2593), the audit of 2026-12-09, findings 13 to 16. Rows 1 to 4 are the plan refuter's
findings (row 3 is raised), rows 5 and 6 the assertion and the mutation row that changed on purpose, row 7 the page's words. This file holds the acted, raised and rejected
findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a `BROWSER=false` subprocess test cannot work on macOS, because `webbrowser` keeps the default browser and a real one would open with a live token | plan refuter | acted | the stop is a pure decision, `HttpTransportSettings.web_start_line` returns `(line, stops)`, tested in `HttpTransportSettingsTest`; no subprocess test opens a browser, and `WebRoundTripTest` starts with `--url-file`, which opens none |
| 2 | the agent path (spark-artifact's looks read the URL from stderr) is open | plan refuter | acted | the opt-in `--url-file PATH` (spark-main's choice, delegated, on #2593): the address with its token goes to the file at mode 0600 and never to stderr; the `--help`, `docs/guide/agents/scripts.md` and `servers/mcp/README.md` name it; tests `test_the_url_file_is_private_and_holds_the_token_and_no_output_does_P1819` and `test_a_url_file_start_names_the_file_and_never_shows_the_token_even_in_a_terminal_P1819`; the lane tells spark-artifact before the merge |
| 3 | `--http` prints its secret path to stderr | plan refuter | raised | a comment on #2593 (outside this card) |
| 4 | gaps 14, 15 and 16 hold as planned | plan refuter | acted | `shell_word` in `_quoted_commands` (renamed from `_homed`) (the p1692 fixtures stay byte-equal), the help words from `WEB_DRY_ONLY`, `build` through `parseSvg` |
| 5 | `test_the_commands_of_a_dry_run_show_the_home_folder_as_HOME_and_the_agent_s_step_is_not_sent_P1692` expected `<project>/sim/x.bin` bare | test change | acted | it expects `'<project>/sim/x.bin'`, because `shell_word` quotes a `<`, the rule that the card chose (option A); the point of the test stays: the home folder shows as `"$HOME"` and the agent's step is not sent |
| 6 | the row of `p1692-look-deploy-web.json` on the home folder anchored `return '"$HOME"' + token[len(form):]`, which is gone | mutation row | acted | retargeted to `shell_word(token, homes) if isinstance(token, str)` replaced by `shell_word(token) if ...`; run by hand and killed by the same P1692 test |
| 7 | the page's "no token" words pointed at a line that a pipe no longer prints | refuter | acted | `web_bridge.ts` says "start python -m spark_mcp --web in your own terminal and open the address it prints"; the bundle is rebuilt |
| 8 | nothing tested `sys.exit(2)` or `shown` in `serve_web` itself | refuter | acted | `TheWebStartTest` runs `serve_web` in the venv with `webbrowser.open` false and uvicorn stubbed: exit 2, no "served", no `#` on stderr; two mutation rows (`shown = True`, the removed exit) are caught by it |
| 9 | a `--url-file` inside a git work tree could be committed | lens | acted | `main` refuses it with `store.inside_git`, naming the path only; `test_a_url_file_inside_a_git_work_tree_is_refused_naming_the_path_only_P1819` and a mutation row |
| 10 | `_homed` now quotes | lens | acted | renamed `_quoted_commands` (the plan's choice 3); the p1692 row anchors on text, so it did not move |
| 11 | `test_the_log_holds_no_token_after_the_start_line` repeats the whole-log test | lens | acted | pruned; `test_the_url_file_is_private_and_holds_the_token_and_no_output_does_P1819` holds the whole log |
| 12 | the stop line and the url-file line spoke of the mode and of a flag with no next step | lens | acted | the stop line says "or add --url-file PATH and open the address in that file"; the file line says "open the address in PATH. It holds this start's token and is private to you." |
| 13 | the page's "no token" words ran two colons together ("Not connected: no token: start ...") | Chrome look | acted | `web_bridge.ts` names both ways (a start in your own terminal, or the file of `--url-file`) with no second colon; bundle rebuilt |
| 14 | the names table and the README did not name the address words, and the file outlives the server | lens | acted | one row in `patterns-and-names.md`; `servers/mcp/README.md` says to delete the file |
| 15 | a symlink or a readable file at PATH is written through | refuter | rejected | `store.write_file` replaces the path with a new 0600 file and never writes through a link (`replace_file`); the refuter checked it on a scratch folder |
| 16 | the shown commands are joined by the page, so quoting may be doubled | refuter | rejected | only `deploy_view.ts` joins them, with spaces, and it quotes nothing |
| 17 | the bundle diff holds more than the gaps | refuter | rejected | the bundle diff was gaps 15 and 16 (preview_marks) and, after row 13, the no-token words only |
| 18 | the Chrome look of the page | Chrome look | acted | passed; spark-artifact starts `--web` with `--url-file` from now on |
