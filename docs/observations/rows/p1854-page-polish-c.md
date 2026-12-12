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
