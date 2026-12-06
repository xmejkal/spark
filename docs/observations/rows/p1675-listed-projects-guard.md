# P1675: check-firmware over MCP runs a project's own code only for a listed project: rows

Card: [P1675 #2388](https://github.com/xmejkal/spark/issues/2388). This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | over MCP, `check-firmware` runs a folder's own code though the folder is not on the store's list | the card | acted | `Operation.runs_project_code` (True on `CheckFirmware`) read by `McpRunPolicy.why_not`, which asks `store.find_listed_name`; `test_check_firmware_of_a_folder_not_on_the_list_is_refused_before_any_program_starts_P1675` and four mutation rows |
| 2 | `init-project` is not served, so the text that names it is untrue | refuter | acted | it is served since P1661 (spark-main's decision keeps it behind the client's ask, which names the folder). The refusal's fix, `servers/mcp/README.md` and `docs/mcp.md` now say the person lists the folder with `scripts/init_project.py --project FOLDER` in their own terminal, and that over MCP only `init-project` lists a folder |
| 3 | `pick` lists any folder, so pick then check-firmware goes round the guard | refuter (security) | acted | `Operation.lists_project` (True on `pick`, `step`, `move-hold`) is read by `McpRunPolicy.why_not` beside `runs_project_code`: an unlisted folder is refused before a write (a dry run is not); `test_pick_of_a_folder_not_on_the_list_is_refused_and_lists_nothing_so_check_firmware_stays_refused_P1675`; the CLI is unchanged |
| 4 | a broken `projects.json` escapes `why_not` as a raw StoreError (an internal server error) | lens 1, refuter | acted | `CatalogueRunner._checked` catches a policy that raises: a could-not-run Finding with the error's own code (`record_file_broken`) and its sentence, else `crash`; `test_a_broken_projects_list_refuses_with_its_own_code_not_a_crash_P1675` and two rows |
| 5 | the policy derives the script name again | lens 2 | acted | `renderers.script_of` |
| 6 | a bare `next()` raises StopIteration with no project path | lens 3 | acted | the folder is the first found path, and the check is skipped when there is none (the required-path refusal comes first) |
| 7 | the new block sits inline in `why_not` | lens 4 | acted | `McpRunPolicy._unlisted_refusal` beside `_refusal` |
| 8 | `init-project` over MCP lists any folder too | this fix pass | raised | dropped because: spark-main, 2026-12-06, keeps the P1675 decision. `init-project` lists a folder only behind the client's ask, which is the person's own yes in Claude Desktop |
