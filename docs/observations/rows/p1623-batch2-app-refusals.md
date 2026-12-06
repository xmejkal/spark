# Batch 2: a refusal said once and kept on screen, no grab on a part that only moves with another (P1623, P1621, P1646): rows

Cards: [P1623 #2306](https://github.com/xmejkal/spark/issues/2306) (with P1648 #2345 merged in), [P1621 #2304](https://github.com/xmejkal/spark/issues/2304),
[P1646 #2343](https://github.com/xmejkal/spark/issues/2343). This file holds the acted, raised and rejected findings of the plan check and of the build. 2026-12-06.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the repeated fix is fixed at the root in Python: `EDIT_REFUSED` ends before the fix, which stays in `fix`; no `endsWith` guard in TS | plan check | acted | `layout_codes.EDIT_REFUSED`, `test_edit_layout.TheRefusalNamesItsEditTest` |
| 2 | `EDIT_NOT_KEPT_MESSAGE` ends before its fix too | plan check | raised | not done: its only carrier is a `notes` entry `{subject, code, sentence}`, which has no `fix`, so the person would lose the fix; no interface repeats it today. Destination: dropped because it repeats nothing, and a card if a note gets a `fix` key |
| 3 | a refusal names its edit with the History line's words | plan | acted | `edit_layout.named_edit`, `why_not_standing(named=)`; Undo and Redo keep the default "this edit" (`undo_redo.restored_not_standing`) |
| 4 | a write's refusal and failure show in the strip only, and the catch goes through `say()` | plan check | acted | `keep.test.ts`, `history_step.test.ts` |
| 5 | `refuse()` stops the walk, with a null guard, and moves the focus from a disabled Next to the words; never touches the History line's buttons | plan check | acted | `screen.test.ts` |
| 6 | a redraw by P1579's re-check keeps the refusal and the focus | card #2304 | acted | `history_step.test.ts`; the cause is read from the code, not seen in a browser |
| 7 | a proof view (every hole) has its own why | card #2304 | acted | the shell's `data-listing` (the shell's words, as the other reasons are); the card said "from the core", so the words may move to Python later: raised, destination: a card if spark-artifact's look wants Python's words |
| 8 | every wokwi-resistor of the golden scenes has `moves_with` | plan check | acted | `test_breadboard_kind.TheSceneTest`: button-light, button-light-xiao and wake-button |
| 9 | a resistor with both legs on rails gets no `moves_with` and keeps a dead grab | plan risk | raised | destination: no golden project has one; a card if one turns up |
| 10 | the three R1 tests of `breadboard_drag.test.ts` built their grab from the scene, which now has none | build | acted | they take a mover from the scene with `moves_with` left out (`bare`), as a host that hands over an older scene would |
| 11 | review: the hole-that-stands row did not bite; a join's refusal said "the edit the join"; the sentence and fix ran together (P1656 #2360, folded in) | review | acted | `TheRefusalNamesItsEditTest` (hole 39b.k), `TheEditNameTest`, `envelope.test.ts` over the R1 answer fixture |
| 12 | look check: the re-check after a preview-opened App asked show-layout with part, pin and hole | spark-artifact | acted | `SceneRevalidator.use` keeps project, surface, holes and the kind settings; `revalidator.test.ts` |
| 13 | look check: R1 has no grab and nothing says why | spark-artifact | acted | R1's `words` end with `MOVES_WITH_WORDS`; `enterFor` drops the Enter hint; `test_breadboard_kind`, `breadboard_drag.test.ts` |
