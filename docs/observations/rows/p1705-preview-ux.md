# P1705: the move preview's change list and look (S1.1, Python facts)

Cards: [P1705 #2432](https://github.com/xmejkal/spark/issues/2432) and [P1706 #2433](https://github.com/xmejkal/spark/issues/2433). 2026-12-06. The plan is
spark-main's `p1705-p1706-preview-ux.md`, with its decisions after the plan check; the look is the PO's yes to the board ViewerBreadboardP1705.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `PREVIEW_CHANGE_PART` and `PREVIEW_CHANGE_JOIN`, one template each | the plan, S1.1 | acted | one `PREVIEW_CHANGE` ("%s: was %s, now %s.") for both, since the plan gives both the same text (one word for one thing), and `PREVIEW_CHANGE_NEW` ("%s: new, now %s.") for a part or join with no old holes |
| 2 | the changes are written in rank order | spark-main's decision 1 | acted | `groups` holds them in rank order (Moved: ranks 1 and 2; Fitted: 4; Wires: 3 then 5), and `change-<i>` follows it. The `parts` and `joins` lists keep `changed`'s order, because the strip's count (`_followers`, `_own`) reads them by index against `changed["joins"]` |
| 3 | the ghost limit of 60 units | the plan, S1.1 | rejected | dropped because spark-main's decision 5 overrides it: 12 of the surface's pitches (`GHOST_PITCHES`), with no limit when the surface gives no pitch. On button-light the board (18 pitches) loses its ghost and R1 (7) keeps it |
| 4 | a part's words list every hole | build | raised | the board's words on led-a-20b name its 32 holes before and after, too long for a change list button. Destination: S1.2's look in Chrome, then a card if the PO wants a shorter part sentence (the first hole, or the edit's pin) |
| 5 | a join with ends on two parts moved to fit | build | acted | its `because` names the first of its ends' parts that moved to fit ("because board moves to fit" for board D3 to TactileButton A on led-a-20b) |
| 6 | the existing tests that the plan's changes move | build | acted | named changes only, none weaker: the fitted part's arrow is None (choice A); the dry-run strips of `TheStripSentenceTest` and `TheStoryTest` end with " Everything else stays." where the scene keeps a part or join; `TheTagTest.check` counts the drawn tags (parts, and joins of rank 1 or 5 with a way); the join tag test keeps its point with a join edit, since a rewired join has no tag now |
| 7 | not checked | build | raised | the bun tests and the App against the new keys run in S1.2. Destination: S1.2 |
| 8 | `tags_clear_of_parts.test.ts` wants more than 1 placed tag on the perfboard through-e9 answer | `test_screens_contract` after `--write` | raised | it has 1 now: the edited trail's; the rewired trail 10 has no `tag_at` by the plan. A test the plan does not name, so it is left red and unchanged. Destination: spark-main, for S1.2 (465 of 466 bun tests pass) |

## The fix pass (the refuter, the lens and the Chrome look, spark-main's decisions of 2026-12-06)

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 9 | R1: the rest marks copy the picture's wires, which stand where the old ones did | refuter | acted | `restMarksOf` passes no wires: a rider's rest mark draws Python's new way (`drag_marks.test`) |
| 10 | R2: the overlay is built twice and the built elements are not checked | refuter | acted | `safeGroup` builds once and runs `unsafeIn` on the built group, markup included; `drawMarks` uses it too. The test uses a plain-object document: bun has no `DOMParser`, so a bad ghost's markup is tested through a bad mark; the ghost that does not parse is the same throw, untested here and checked in Chrome |
| 11 | R3: the undo of a clear of everything says "because None moves" | refuter | acted | a join ranks `rider` only when the edit has a part; `because` is null with no subject (`test_move_preview`) |
| 12 | R4: `tags_clear_of_parts.test.ts` dropped the perfboard answer | refuter | acted | a least for each fixture (led-a-20b 2, led-a 2, perfboard 1), none dropped |
| 13 | R5: `change_list.ts` cuts a sentence at the colon | refuter | acted | Python writes `subject` for each change |
| 14 | L1: docs for `tag_extent`, the "Looking at" line | lens | acted | `docs/guide/agents/layout.md`, `servers/mcp/README.md:138`, `screens/README.md` |
| 15 | L3: `tag_box` and the TS `ChangeList` control | lens | acted | `tag_extent` everywhere, `ChangeFocus` for the control |
| 16 | L4: `rides` repeats rank 2, group words written by the viewer's era | lens | acted | `rides` dropped; groups "Moved", "Moved to fit", and the surface's noun in the plural ("Jumpers", "Trails"); the viewer's `RANK_OWN` is pinned to Python's `OWN` by `TheRanksAreOnePlaceTest` |
| 17 | L5: a part's words name pin 1 | lens | acted | the pin the person moved; a fitted part its first pin |
| 18 | L6, L7, L8: the Claude line, the aria, the clear of the look | lens | acted | "Looking at (preview, not kept): <words> <because>", sent for a preview that is not kept; `aria-live`, `role=group`, the dot `aria-hidden`; the look clears on a click that began and ended on the sheet or its svg; the hint shows once; `escapeLooks` pinned |
| 19 | C1: no teal on the board | Chrome look | acted | spark-main accepted ink for a trail (2026-12-06), so the trail's own color from COLORS is dropped. Was: acted in part. The drag's halo, band, ring and faint path, and a trail's casing in the preview, are ink; the red crossed ring is gone. Not done: "the trail's own color from svg_perfboard COLORS". A scene's join holds no color and a trail's solder gray is almost invisible as a halo. Destination: spark-main's call (a scene `color` or ink for a trail) |
| 20 | C5: a join's tag first beside the end that moved | Chrome look | acted | `PreviewTags._along` tries the moved ends first |
| 21 | C6: the tag and the list use the same words for a join | Chrome look | acted | spark-main decided: the word drawn on the board is the change's `subject` (the list button's name). Python places and measures the tag by it (`tag_at`, `tag_extent`); `tag` stays the kind for the strip's count; the viewer draws `subject`, else `tag` for an older preview. Hole names stay: readable rail names are a later card |
| 22 | C7: the arrow runs from edge to edge of the two boxes | Chrome look | acted | `arrow_of` clips the centre line at each box and gives none when the boxes overlap or touch; the four directions, a slant and the overlap are tested |
| 23 | C4 tag stacking, C3 the refusal as a place, C8 tag width estimate, C9 a first-rest delay | Chrome look | raised | dropped here by spark-main's order: C4 P1683 #2404 and P1684 #2405, C3 a later card, C8 and C9 not reproduced |
| 24 | the tests this pass changed | build | acted | `preview_marks.test` animations 5 to 7 (S2), the trail casing and the group words; `test_move_preview`: the arrow, "pin 1" and the groups, the fixture of "the edit's part has an arrow" moves its part far; `drag_marks.test`: the ring and the refused cross; none weaker |
| 25 | L2-1: a drag on the `--web` page does nothing on the default run, because the page asks for no holes | Chrome look 2 | raised | not this PR's code: the web page's draw path from P1687 has no `holes` hook, while the App asks for every hole (`app_draw.ts:106-117`). Destination: card P1708 #2437 |
| 26 | L2-2: "Moved 2" where the PR said "Moved 1" | Chrome look 2 | rejected | "Moved" holds the part and its rider jumper by design (`GROUP_OF`, OWN and RIDER in one group). The PR text was wrong and is fixed |
| 27 | L2-3 to L2-7: the list below the fold, a narrow pill, R1 shown twice, the arrow head inside the drawn part, hole codes in the look line | Chrome look 2 | raised | Destination: card P1709 #2438 |
| 28 | L2-8: the earlier "fade-in 0.9 s late" | Chrome look 2 | rejected | the browser pane ran at 1 frame per second; the delay was the pane's, not spark's |
