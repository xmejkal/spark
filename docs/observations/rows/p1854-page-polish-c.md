# P1854: the firmware check's next button, the image screen, a step's press, PR C: rows

Card: [P1854 #2657](https://github.com/xmejkal/spark/issues/2657), built on `0bcea4f5a` (origin/main).

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `next` only for an ok check whose image no run passed or failed on, read inside the guard of `image_fact` | plan, refuter fix 1 | acted | `free_path.step_after_check`; with no `sim/wokwi.toml`, a bad firmware line or an unread log there is no step |
| 2 | `free_path` must import nothing of `spark.flow`, so `LOOK_WHY` moves into it and `older` is a bool | plan, refuter fix 2 | acted | `tests/test_flow.py` imports `LOOK_WHY` from its new place; no assertion changed |
| 3 | the page words of a missing tool name no tool: littlefs can be the missing one, not MicroPython | plan, refuter fix 6 | acted | `make_flash_image.IMAGE_REFUSED_ON_PAGE` |
| 4 | the page words are a sentence and a fix, not one sentence | build | acted | `Finding.on_page` takes the pair; the screen draws them as the planned two sentences |
| 5 | the refusals `no_interpreter`, `config_not_json` and `interpreter_unusable` keep the chat's words on the page | build | raised | comment on #2657 |
| 6 | a board that Wokwi has no model of has no `sim/wokwi.toml`, so its ok check names no next step | build | raised | comment on #2657 |
| 7 | the check screen's green button drops the reason that says to wire the board first | lens, refuter confirmed | acted | `check_view.ts` says each offered step's `why`; `LOOK_WHY` names no "the person" |
| 8 | a passed run with newer firmware offers nothing, though the flow offers the image | lens, refuter confirmed, refuter's order | acted | `free_path.step_after_check` reads the image in `guide.image_fact`'s order |
| 9 | the deploy record is not read, so a board seen ready is still offered the look | lens, refuter confirmed | rejected | the look asks first and changes nothing; a `shortcut:` comment in `free_path` |
| 10 | an ok simulation row's page words drop its notes (merged PR B) | lens, refuter confirmed | acted | `build_board.NOTE_LINE` |
| 11 | with no current design check the flow names it first, and the check's `next` did not | refuter | acted | `design_step` and its why moved to `free_path`; `check_design` imports check-firmware, so the op is named by name |

