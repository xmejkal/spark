# P1852: the yes card draws a live Yes button while a run is still out: rows

Card: [P1852 #2651](https://github.com/xmejkal/spark/issues/2651). The plan writer (Opus) wrote the plan and the refuter (Opus)
and a Sonnet lens revised it. This file holds the acted, raised and rejected findings only. 2026-12-10.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the image and check views drew a live Yes and Cancel at a yes stage while their own call was out (Home, then the tool's button during a run) | P1828 refuter, fix 2 | acted | `HeldCall.shown` gives `asking`; both views draw the yes card on it only, so the disabled working button shows. P1828's refuter fix 2 is closed here. Tests: "P1852: a press that opens the check while it runs ..." (`check_view.test.ts`), the same for the image (`image_view.test.ts`), and the `held_call.test.ts` test; mutation rows 1 to 4 |
| 2 | the first run's answer stays hidden under a stale refusal after a second press (not that "Waiting" stays stuck: the first run landing replaces `landed`, so a live "Check again" shows beside the old refusal, with no answer blocks) | council | acted | the press that causes it is no longer drawn, so nothing sets it off; `HeldCall.running` stays a boolean |
| 3 | the pin at `check_view.test.ts:119` counted 1 only through the reserved blocks row (`data-check-working` on `check-blocks`); it was loose from its first commit (0f183b3bb) | council | acted | a wrong pin, corrected, not a test changed to make it pass: it now counts buttons only (1) and `yes-says` (0). On today's code the new form failed with `[0, 1]` (no working button, one yes card); with the fix it passes. For the refuter to judge |
| 4 | build, deploy and look held the same rule as local copies; build also drew the yes words above a disabled Build while a build was out (choice B) | plan | acted | all five views read `asking`; the rule is in one place. Build's yes words now show only on `asking`; no build test pinned it |
| 5 | `flash-image` takes no project lock outside `--web`, so a second press could start two image builds | plan | raised | card [P1853 #2653](https://github.com/xmejkal/spark/issues/2653) |
| 6 | a generic view (no `HeldCall`) knows nothing of a call out: in developer mode a switch away and back during a generic write shows a live yes card again | plan, choice D | raised | dropped because the server refuses the press `write_running` and the maker mode reaches no generic yes card (line cards, `tool_screen.ts:440`); no card |
| 7 | `ToolScreen.yes` could refuse while a call is out | plan, choice C | rejected | dropped because the button is no longer drawn live, and `ToolScreen` holds no per-tool count (a second flag would repeat `HeldCall`) |
