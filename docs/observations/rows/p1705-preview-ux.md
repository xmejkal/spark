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
