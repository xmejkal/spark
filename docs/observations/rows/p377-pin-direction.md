# P377: pins.py says who drives each signal, from the part record's `direction`: rows

Card: [P377 #482](https://github.com/xmejkal/spark/issues/482), release v0.11. Plan `~/.local/share/spark/plans/p377-pin-direction.md`
(its "Refuter's fixes" win over the text above them). This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the plan's step 1 table was wrong: MAX98357A goes from `BCLK DIN LRC SD` to `SD`, and the shelf's rotary encoder, joystick, INMP441 and DS3231 change too | plan refuter | acted | the measured table is in the PR; no row beyond the refuter's list moved |
| 2 | `tests/mutations/sprint-6-p45.json` anchors the line that step 2 rewrites | plan refuter | acted | the row "every pin becomes a floating-input rule" is re-anchored on the new rule's line and proved with `tools/mutate.py --anchors` |
| 3 | the validator's function is `need_problems`, not `needs_problems` | plan refuter | acted | the sentence at `part_records.py` names both sides |
| 4 | the `//must_not_float` note and `declared_inputs`'s docstring said the old rule | plan refuter | acted | both rewritten; the docstring is shorter, because `project_setup.py` would have passed 600 lines |
| 5 | `pin_module` is at the 5-parameter cap | plan refuter | acted | one new keyword, `directions`, and no other parameter; the fold of `pulled_up` and `directions` into one call is a later prune |
| 6 | the plan said `wake-button.json` has signal `A`; the signal is `BUTTON` on pin `A` | the build | acted | flipped by signal name |
| 7 | `docs/discovery/.../dfr0995-lcd-1in47.json` keeps the board's side | plan refuter | rejected | dropped because it is a discovery archive, a record of what was found then |
| 8 | the store's `shelf/dfr0664-tft-2in` and `shelf/epaper-2in9-bwr-mh-et-live` used the board's side | plan, the PO's yes of 2026-12-10 | acted | both flipped after the repo's tests were green, each copied first to `<name>.json.before-p377`; the PR lists every value |
| 9 | an existing project's `rules.json` is not rewritten, so a DFR0534 project set up before this keeps no `RXD` rule | the build | raised | fixed: not needed, `not_yet_stated` names the new entry as a note for a project that is set up again |
