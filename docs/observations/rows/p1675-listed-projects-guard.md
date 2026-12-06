# P1675: check-firmware over MCP runs a project's own code only for a listed project: rows

Card: [P1675 #2388](https://github.com/xmejkal/spark/issues/2388). This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | over MCP, `check-firmware` runs a folder's own code though the folder is not on the store's list | the card | acted | `Operation.runs_project_code` (True on `CheckFirmware`) read by `McpRunPolicy.why_not`, which asks `store.find_listed_name`; `test_check_firmware_of_a_folder_not_on_the_list_is_refused_before_any_program_starts_P1675` and four mutation rows |
| 2 | `init-project` over MCP should be refused too | the card's decision | rejected | dropped because spark-main decided it stays behind the client's ask, which names the folder |
