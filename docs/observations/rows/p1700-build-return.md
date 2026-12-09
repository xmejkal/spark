# P1700 PR 3: after a reload, the page goes back to a running or ended build: rows

Card: [P1700 #2424](https://github.com/xmejkal/spark/issues/2424). The plan writer (Opus) wrote the plan, and the refuter
(Opus) checked it before the build. This file holds the plan council's findings and what the build did with them. The lane's
review rows are added by the lane.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a refused call held before any BEGIN has no `seconds`, so resuming it would show a dead "Wait" | plan refuter (R1) | acted | `BuildView.resume` gives null without `seconds`, so the home opens; a bun test, mutation row 13 |
| 2 | `startedAt` belongs in `began()`, so a switch to another tool and back keeps the count | plan refuter (R2) | acted | `began()` sets `startedAt = now - seconds * 1000` from the load-time answer; the busy paint no longer sets it; the existing away-and-back test still passes |
| 3 | `seconds` should come from monotonic differences, `now()` only for `ended_at` | plan refuter (R3) | acted | `StageProgressReporter.seconds()` uses `clock.monotonic()`; `ended_at` uses `clock.now()`; `TheTimesTest` |
| 4 | a refused call held between the build's end and the next poll can land as the resumed build's answer (no build id in `/progress`) | plan refuter (R4) | verified | recorded as a risk in the plan with the shortcut note: add a build id if Chrome or a person shows a mix-up; no code in PR 3 |
| 5 | outline step 4 (the page shows the running build in place of the `write_running` refusal) is dropped | plan O2, refuter agrees | closed | after PR 3 every page that loads during a build opens on it; PR 2's "Wait" words cover the two cases left |
| 6 | a WAIT before `keep_all`: the simulation chip reads `running` for about 5 s | plan, card comment 7548895767 | raised | to card P1792 [#2560](https://github.com/xmejkal/spark/issues/2560): the keep step after the simulation stage reports a WAIT, so the page and the CLI show that spark keeps the files; it moves the check-spine goldens and needs a page word the board lacks |
| 7 | fold the deploy's `StageTrackingReporter` into `StageProgressReporter` | plan, card comment 7548895767 | raised | to card P1793 [#2561](https://github.com/xmejkal/spark/issues/2561): a prune in the bench area; it touches `test_deploy_service.py:955` and `p476-deploy-why.json` |
| 8 | the words of frames 5 and 6 of the board (ViewerWebBuildLiveP1700Built) were not read by the builder | plan, "Not checked" | acted | the page now says the board's two lines word for word, with "(CET)" for "(Prague)" (row 10); spark-artifact read them in Chrome at 152420589 |
| 9 | the Chrome check against the board's frames was not run | brief | acted | spark-artifact looked in Chrome at 152420589: the running line, the ended line with the finished answer, and a tool switch and back match frames 5 and 6; no gaps. Not looked at: a failed build's reload, a reload after a server restart, a second Build press |
| 10 | the zone's name: the core's clock gives an offset and the machine's abbreviation, not a city | UX lens | rejected | the coordinator kept the abbreviation as a look detail: `/progress` carries `zone` as `tzname()`, so the page says "(CET)". A city needs a new source for a word that means the same. spark-artifact moves the board to "(CET)" as built |
| 11 | the ended `/progress` body holds no token | plan step 2 | acted | `LiveProgressTest.test_an_ended_build_s_progress_holds_no_token_text` dumps the ended answer and finds no `token`; the result holds the same paths that `/mcp` sent (README) |
| 12 | `held_call.py`'s "a reload loses it" sentence was true for every tool | build (prune) | acted | `held_call.ts` now says the build comes back from `/progress` (P1700) |
| 13 | the `Timers` seam is named `timeOfDay(iso)`, not `at(iso)` | build | closed | the browser-locale seam is gone: the page takes HH:MM from the server's ISO time |
