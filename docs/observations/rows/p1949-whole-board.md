# P1949: a whole-board view beside "This step", in 2D and 3D: rows

Card: [P1949 #2778](https://github.com/xmejkal/spark/issues/2778). The plan (the 3D session, Opus) went through its
council: the UX lens (Sonnet) and the refuter (Opus), both folded in before the build. The canvas session's two findings
came while it drew the proposed frame, and the coordinator's while the build ran. This file holds the acted, raised and
rejected findings only. 2026-12-11.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the choice has no home: a setting, `localStorage` or the viewer's own state | plan council, UX lens | acted | viewer state in `sessionStorage` (the tab), with a variable when the storage throws; no setting and no `localStorage`; `view_focus.ts` and its test with a throwing storage |
| 2 | a press must not run `stepped()`, `showPreview` or `writeReadout`, which drop a held keyboard drag, hide a refused drop's strip and rewrite the readout | plan council, refuter | acted | `paint()` is split out of `render()`; a press calls it only; two source-text tests in `switch_3d.test.ts` pin both |
| 3 | the focus must stay on the pressed button | plan council, UX lens | acted | `paint()` rebuilds no button; `view_focus.ts` only sets attributes |
| 4 | the group needs a reason on a step with no veil, as 3D has one, and the word "dim" must not show | plan council, UX lens | acted | both buttons `aria-disabled` with `data-no-veil` ("Both views look the same on this step.") in `#reasonFocus`; the grey style covers `#focus` |
| 5 | at 375 px the group needs its own line and 44 px targets | plan council, UX lens | acted | `viewer.css`: `@media (max-width: 600px) { #focus { margin-right: auto; } }`; seen at 375 px in Chrome |
| 6 | the App's frame can refuse `sessionStorage` with a `SecurityError` | plan council, refuter | acted | the read and the write are in try/catch and fall back to a page variable; `view_focus.test.ts` |
| 7 | the arrow keys must stay the walk's, so the group is no radiogroup | plan council, UX lens | acted | the group is `role="group"` with two buttons; no key handler of its own |
| 8 | the step's groups still sit above the other parts in Whole board (the raise in `drawVeil`) | plan council, refuter | rejected | harmless: the rings and the raise stay as they are; no change |
| 9 | in 3D at 375 px the step's jumper has no label and its two rings are too thin to find, so the 3D Whole board needs a glow | canvas session, frame version 1796996725-f902 | acted | the plan's glow (`GLOW_3D` 0.35) was built, tried and did not find the jumper at a glance at 375 px, so the outline of row 10 replaced it |
| 10 | at 375 px the step's part is hard to find in 3D in both views: the dimming of "This step" is weak and the board is small; the P1970 trial's OutlinePass found it at once | canvas session, through the coordinator | acted | `viewer_3d.ts`: `outlined()` and an `OutlinePass` round the step's own meshes in both views, drawn only when `draw` runs and only while something is outlined; seen at 375 px for step 6's jumper and step 3's LED. Cost: three's composer, outline and output passes add about 25 KB to the bundle (748 KB to 774 KB) and about 30 ms a frame in the trial's figure, not measured again here |
| 11 | the reason names step 1, but `veilAt` also has no veil on a preview's last step and on a step with no spotlight, so the App shows "Step 1" beside "Preview · step 9 of 9" | PR review, refuter (Opus) | acted | the shells' `data-no-veil` is "Both views look the same on this step." |
| 12 | one boolean has four names (focused, wholeBoard, dim, veiled), and `focused()` is true for the Whole board, the opposite of its name | PR review, refuter | acted | `wireFocus` returns `whole()`; `screen.ts`'s `wholeBoard` reads it; `dim` stays the drawing's own word and `veiled` the step's |
| 13 | nothing tests the outline wiring: deleting the outline's set or its reset in `clear()` survived the tests | PR review, refuter | acted | two source-text checks in `switch_3d.test.ts` and two mutation rows |
