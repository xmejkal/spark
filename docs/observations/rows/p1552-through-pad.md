# P1552: a perfboard trail through a pad, kept by `edit-layout --through`: rows

Card: [P1552 #2210](https://github.com/xmejkal/spark/issues/2210). The plan and its Plan check are in the store's `plans/p1552-through-pad.md`.
The mutation table is `tests/mutations/p1552-through-pad.json` (T1 to T10); row J11 of `p1237-join-edits.json` is removed with its code.

| # | claim | source | status | evidence / where it went |
|---|---|---|---|---|
| 1 | the plan's `trail_pads` code is `through_one_pad`, and `--holes` with `--join` on a perfboard is refused by it | Plan check 4 | acted | `test_edit_layout.TheJoinEditTest`, `ATrailThroughAPadTest`; `test_kept_trails` |
| 2 | `rest` takes out the later end only; the earlier end keeps the kept trail's pads as its contact | Plan check 1 | acted | `test_kept_trails.TheRestTest` (three and four ends) |
| 3 | `join_edit_not_kept` is removed with row J11 | open choice 3 | acted | `test_layout_connected` lists the four join edit codes; `TheJoinEditOnAPerfboardTest` |
| 4 | the App bundle `screens/app/viewer.html` is rebuilt (`bun screens/build_app.ts`) because `svg_vocabulary.ts` gains `data-ends`; the plan did not name it | the build | acted | `test_screens_contract` went red until the rebuild |
| 5 | a pad that no free way reaches has no real case on button-light (every free pad has two free neighbours once the other trails are not laid), so `no_trail_through` is tested on the rules (`test_kept_trails`), and no CLI test stubs it: T2 of the architecture rules bars a new `mock.patch` | the build | acted | `test_kept_trails.TheHeldTrailTest` |
| 6 | a trail whose ends change because another trail is kept shows as new with `before` null | plan risk | raised | dropped because the plan names it as not fixed here; a later card can match a point's trails by the point |
| 7 | the speed of the dry run (the order search runs twice, about 0.85 s on button-light) | plan risk | raised | belongs to P1636 (#2331), the drag, which measures it |
