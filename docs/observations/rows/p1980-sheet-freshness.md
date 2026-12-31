# v0.11.2: the layout view says when the sheet is out of date (P1980 #2816, P1857 #2661): rows

Cards: [P1980 #2816](https://github.com/xmejkal/spark/issues/2816), [P1857 #2661](https://github.com/xmejkal/spark/issues/2661). The plan
and its Council are the store's `plans/v0112-sheet-freshness.md`. The mutation table is `tests/mutations/v0112-sheet-freshness.json` (9 rows).

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | edit-layout's, undo's and redo's written answer reads the sheet with `SurfaceKind.stale`: a note and the build while it differs, nothing when current, NOT_REBUILT with no kept sheet | plan, step 1 | acted | `test_undo_layout_edit.TheSheetFreshnessOfAWriteTest`, `test_perfboard_kind` (the kind's rebuild note); mutation rows 1 to 3 |
| 2 | `BUILD_AGAIN_CODES` holds four codes: `build_failed` keeps its own fix, and `not_built` is left out because its answer is held by `test_show_layout` (lines 475 and 878) to carry no project path and a build step's argv does (the PO, on #2816) | council, then the builder's finding | acted | `design_codes.BUILD_AGAIN_CODES`; `test_show_layout.TheStaleSheetNoteTest` |
| 3 | a show-layout refusal of those codes offers the build and the page's words; a layout record that cannot be read offers none | plan, step 2 | acted | same test; mutation row 4 |
| 4 | `?surface=` opens show-layout through the journey (`open` in `connect`'s answer), so a reload paints notes, steps and a refusal | plan, step 3 | acted | `web_bridge.test.ts` (old direct-draw assertions replaced on purpose), `tool_screen.test.ts`; mutation row 5 |
| 5 | a write from the board (`onWritten`) updates the journey's notes and steps, minus the step of the screen's own tool | plan, step 4 | acted | `history_step.test.ts`, `tool_screen.test.ts`; mutation rows 6 and 7 |
| 6 | the build's asking button says `words.yes` | plan, step 5 | acted | `build_view.test.ts`; mutation row 8 |
| 7 | `WebBridge.handler` and `inputHandler` are no longer called on the web page (the Bridge interface still asks for them) | review of my own diff | raised | a card if the interface is narrowed; left because McpAppBridge uses them |
| 8 | the page might show a refusal twice (the drawer's strip and the journey's findings) | plan, risks | raised | checked in Chrome before the PR; see the PR body |
| 9 | the Chrome check found that a refused show-layout drew the refusal's words but not the build step (pressable on `--web`, but `paintScreen` drew steps only of an ok answer) | Chrome check | acted | `paintScreen` draws the refused answer's steps; `tool_screen.test.ts`; mutation row 9 |
| 10 | three older mutation rows no longer anchored: p1573 row 3 and p1688 row 23 are re-anchored to the new neighbours (`rebuild_notes(self, project)`, the new `took` comment); p1687 row 16 is removed, because `connect` no longer sends show-layout, so `project: ""` is no longer in `web_bridge.ts` (the empty project is added in `app.ts`'s `draw`, which no unit test reaches) | hook | acted | `tools/mutate.py --anchors` |
