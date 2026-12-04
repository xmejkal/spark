# P1545: the board's title in the scene and at the left of the App's top row: rows

Card: [P1545 #2201](https://github.com/xmejkal/spark/issues/2201). The PO chose "Breadboard" over the step line on 2026-12-04, and the coordinator asked for the smallest change. This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a perfboard's title is its record's `short_name`, but the kind holds only the record's long name at that point | the build | raised | a follow-up card, which the PR names: spark-main files it; the perfboard scene has no `title` and the App hides the h1 |
| 2 | the card asks for `-webkit-line-clamp: 2`, but `shell.test.ts` says no shell holds `line-clamp` | the build | acted | the h1 clamps with `max-height: 2.6em; overflow: hidden`, two lines; no existing test changed |
| 3 | two assertions on the surface object (`test_breadboard_kind.py` and `scene.test.ts`) lack the new key | the build | acted | each gains `"title": "Breadboard"`, so each is stronger |
| 4 | the p1549-step-veil branch changes `screen.ts` too | coordinator | raised | dropped because the change is small (one function and one call): the PR says it may need a merge |
