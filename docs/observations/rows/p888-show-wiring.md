# P888: the before-power items as JSON, on show-layout's answer: rows

Card: [P888 #1258](https://github.com/xmejkal/spark/issues/1258). The plan read origin/main `a5495f948`; its architecture lens
(Opus) and the refuter's fixes override its first shape (a new Operation `show-wiring`). This file holds the acted, raised and
rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a second Operation `show-wiring` would give the steps that `show-layout` already gives (three loops that build a step with its holes) | architecture lens | acted | no Operation, no catalogue table, no `ALLOW` word: `show-layout`'s answer gains `before_power`; the steps stay where they were |
| 2 | the key must not sit in `kind.scene()`, which `edit-layout`, undo, redo and `holes_that_may_stand` also call, so every drag would repeat 2 to 5 KB | refuter | acted | `SurfaceKind.before_power(read)` (None by default) is called once, in `ShowLayout.run`; the plan named `build_of(read)`, but the layout library cannot import the breadboard's `sheet`, so each kind returns the finished dict instead |
| 3 | both kinds add the key: `BeforePower.of` reads the design's parts and supplies, never the surface | refuter | acted | `BreadboardSurfaceKind` and `PerfboardSurfaceKind` both call `sheet.before_power_of`; `test_perfboard_kind` checks the perfboard's key equals the sheet's |
| 4 | the motor answers could-not-run (a drawing fact is missing), so its items come only inside that answer | refuter | acted | `test_show_layout.TheBeforePowerTest` shows motor exit 2 with `data.before_power` equal to `wiring_data`'s; `layout.md` says it |
| 5 | the card asks for every refusal, and only `not_built` was tested | refuter | acted | the same class tests `not_built`, `build_unreadable`, `build_failed` and `built_from_other_requirements`, each with the project's files byte-equal before and after |
| 6 | `layout.md` "4.8 to 8.3 KB" becomes untrue | refuter | acted | re-measured after the change: 5.5 to 14.9 KB on the eight built fixtures of `tests/data/breadboard` |
| 7 | the generated files hold `show-layout`'s keys and summary | refuter | acted | `test_screens_contract.py --write` (schema, 4 scene fixtures, `web-tools.json`), `design_basis.py --write`, the viewer bundle rebuilt; the drag answers and the two hand-kept preview answers did not change |
| 8 | `test_breadboard_kind` pins the scene's keys apart from the four that show-layout adds | build | acted | `before_power` joins that list: the kind's scene does not hold it, which is the point of row 2; no assertion weakened |
| 9 | the task text asks for an Operation `show-wiring` in the catalogue, the MCP tool list and `json.md`/`scripts.md` | the task | rejected | the brief says the lens and the refuter's fixes override the plan; the MCP tool, the CLI `--json` and `layout.md` already serve `show-layout` with the new key, so no interface needs a new name |
| 10 | P1267 PR 2 (from/to on a step) merged after the plan was read | build | acted | the steps are untouched here, so nothing to rebase; the scene's `from` and `to` stay as they are |
| 11 | whether a before-power sentence is wrong on a perfboard | plan, unchecked | acted | the refuter found none; the one surface word, "this sheet", is in the sheet's template and not in the data |
| 12 | the MCP text to Claude now holds the items on every `show-layout` call | build | raised | dropped because the refuter measured 2 to 5 KB (under 4k tokens) and chose it; a later view flag is a card only if Claude's context shows a cost |
