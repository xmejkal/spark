# P1638: deploy reads the board's MAC again before the erase: rows

Card: [P1638 #2333](https://github.com/xmejkal/spark/issues/2333). Expedite, no plan file. Acted, raised and rejected findings only. 2026-12-05.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the card says verify lists the port with `find_row`; verify uses `finder.nodes()` (board_start.py) | builder, code check | acted | `require_same_board` uses `DeployService.find_row`, which the look's deploy already uses |
| 2 | the extra list shifts four tests that count `mpremote devs` calls | builder, hook-less run | acted | three setups get one more LISTED (and `answers_after_devs` + 1); the fourth skips the `devs` call by its argv; no assertion weakened |
| 3 | a bridge board's serial is no MAC, and an unlisted port gives no row, so the check cannot tell | the card's limit | raised | passes silently, the documented shortcut in `require_same_board`, deploy.py's help and json.md; whether the pinned esptool has a serial filter stays unchecked: dropped because the card names it unchecked |
