# P1794: the --web home draws from a could-not-run show-flow answer: rows

Card: [P1794 #2562](https://github.com/xmejkal/spark/issues/2562) (expedite). The plan writer (Opus) wrote the plan, and the
refuter (Opus) checked it before the build. This file holds the plan's findings and what the build did with them.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the break is in the view, not the core: the server sends the `could-not-run` answer as `state.partial` and `FlowView` drew only the refusal | plan | acted | `FlowView` reads `state.answer ?? state.partial` when the partial holds a guide with stations; a bun test with a could-not-run envelope and mutation rows 1 to 2 |
| 2 | a real refusal (no structured content, or an envelope with no guide) keeps its line | plan step 2 | acted | two bun tests assert the `.refusal` line and no station; mutation rows 3 and 4 |
| 3 | `objOf({}, "guide")` throws, because `{}` has no `data` | plan refuter (R1) | acted | the view calls `objOf(state.partial ?? null, "guide")` |
| 4 | `set` merges the state, so a show-flow run again without `open()` would draw the old `partial` | plan refuter (R5) | raised | dropped because no path runs show-flow again without `open()` |
| 5 | the plan's "could not run": the `?` mark is aria-hidden, so the readable words come from Python's `said` and `note_says` | lens | verified | spark-artifact read the page text "Board files: done, could not run" in Chrome at e0a8cdb29; a bun test pins the readable text |
| 6 | plan open choice 2: a visible "could not run" word in the station line | plan | raised | the PO, on ViewerWebHomePastBuildP1794Proposed |
| 7 | `--web` keeps `data.guide` on could-not-run | plan refuter | verified | `calls.py:200, 233`, `policy.py:259-262`, and a run on a scratch copy of p934 |
| 8 | the core contract stays: exit 2 and `phase_could_not_run` for agents | plan, open choice 1 | closed | no Python change; reversing it reverses P825 row 6 |
| 9 | a rebuild of p934 for a new record | plan, open choice 3 | raised | to the PO: it writes to his project, so it is his decision; the code fix works without it |
| 10 | the Chrome look of the home on a copy of p934, compared with the frame | brief | acted | spark-artifact at e0a8cdb29: past could-not-run draws the whole home with "? Board files" and "no simulation"; a real refusal (an unreadable .spark) is one red line alone; an ok project's home equals main's. 56b4cc2f7 changed only tests and docs |
| 11 | the PO's yes on ViewerWebHomePastBuildP1794Proposed | plan | raised | the PO, before the merge |
| 12 | an unreadable project's refusal on the page is the core's crash sentence for developers ("PermissionError: the traceback is on stderr. Report this to the spark maintainers…") | Chrome look | raised | to card P1802 [#2571](https://github.com/xmejkal/spark/issues/2571); not P1794's words |
