# P1638: deploy reads the board's MAC again before the erase: rows

Card: [P1638 #2333](https://github.com/xmejkal/spark/issues/2333). Expedite, no plan file. Acted, raised and rejected findings only. 2026-12-05.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the card says verify lists the port with `find_row`; verify uses `finder.nodes()` (board_start.py) | builder, code check | acted | `require_same_board` uses `DeployService.find_row`, which the look's deploy already uses |
| 2 | the extra list shifts four tests that count `mpremote devs` calls | builder, hook-less run | acted | three setups get one more LISTED (and `answers_after_devs` + 1); the fourth skips the `devs` call by its argv; no assertion weakened |
| 3 | a bridge board's serial is no MAC, and an unlisted port gives no row, so the check cannot tell | the card's limit | raised | passes silently, the documented shortcut in `require_same_board`, deploy.py's help and json.md; whether the pinned esptool has a serial filter stays unchecked: dropped because the card names it unchecked |
| R1 | the erase retry (`_run_flash`) skips the check, so a board swapped in during the 5 s wait is erased | review of #2338 | acted | `require_same_board(look)` after `consent.require_ready()` in the retry; `test_a_board_swapped_in_during_the_erase_retry_wait_is_refused_and_no_second_erase_runs`; a third mutation row |
| R2 | the shortcut comment names no race | review of #2338 | acted | it names the swap between the list and esptool opening the port, and P290's re-enumeration as the reason a port not listed passes |
| R3 | never-assume.md says nothing of the limit | review of #2338 | acted | one paragraph before section 2 |
| R4-R7 | no other flash path, no weakened test, the rows bite, no false refusals | review of #2338 | rejected | checked: `deploy` is the one caller of `_run_flash`; the changed tests keep their assertions; each row fails its test by hand; a bridge or an unlisted port never refuses |

