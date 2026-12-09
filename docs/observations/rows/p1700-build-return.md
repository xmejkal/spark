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
| 6 | a WAIT before `keep_all`: the simulation chip reads `running` for about 5 s | plan, card comment 7548895767 | raised | to a card (filed by the lane): the keep step after the simulation stage reports a WAIT, so the page and the CLI show that spark keeps the files; it moves the check-spine goldens and needs a page word the board lacks |
| 7 | fold the deploy's `StageTrackingReporter` into `StageProgressReporter` | plan, card comment 7548895767 | raised | to a card (filed by the lane): a prune in the bench area; it touches `test_deploy_service.py:955` and `p476-deploy-why.json` |
| 8 | the words of frames 6 and 7 of the board (how the ended time is worded, whether seconds show on an ended build, whether "held in memory only" is said) were not read | plan, "Not checked" | raised | the builder had no board: `data-build-ended="Finished at {time}"` is a stand-in worded by the builder, no seconds are drawn on an ended build and the page does not say "held in memory"; the lane compares them with frames 6 and 7 in Chrome and words them from the board |
| 9 | the Chrome check against frames 6 and 7 was not run | brief | raised | the builder has no browser; to the lane's Chrome session |
| 10 | the `Timers` seam is named `timeOfDay(iso)`, not `at(iso)` | build | acted | the test's `FakeTimers` already has a clock field named `at`, so the plan's name would collide; one word for one thing: `timeOfDay` |
| 11 | the ended body holds no token (a `WebRoundTripTest`) | plan step 2 | raised | not built: a real build over the route needs a project and a long run; `/progress` takes the token-free held envelope that `/mcp` already sent, and `test_progress_is_behind_the_token...` still pins the none body; the lane may add the real-build check at the Chrome run |
| 12 | `held_call.py`'s "a reload loses it" sentence was true for every tool | build (prune) | acted | `held_call.ts` now says the build comes back from `/progress` (P1700) |
