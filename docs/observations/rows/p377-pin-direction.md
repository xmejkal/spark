# P377: pins.py says who drives each signal, from the part record's `direction`: rows

Card: [P377 #482](https://github.com/xmejkal/spark/issues/482), release v0.11. Plan `~/.local/share/spark/plans/p377-pin-direction.md`
(its "Refuter's fixes" win over the text above them). This file holds the acted, raised and rejected findings only.

The seed (`project_setup.declared_inputs`) after the fix round: a pin is listed when its part record asks a pull-up or
pull-down for it (`host_parts`, or the board's own pull the firmware sets), and it is on no bus. A pin the board drives
needs no resistor, so `direction` does not seed it. Step 1's table on this rule, main to now (`declared_inputs([record])`
on each record; the store's two display records are read after their flip):

- `parts/l9110s-module`: main AIA AIB, now AIA AIB
- `parts/tactile-button`: main A, now A
- `tests/data/breadboard/wake-button`: main A, now A
- the PO's button-light parts (LED and button): main TactileButton.A, now TactileButton.A (unchanged)
- `parts/led-red-5mm`, `parts/dfr0534-module`, `parts/vl6180x-breakout`: main none, now none
- `parts/max98357a-dfr0954`: main BCLK DIN LRC SD, now none (no pull asked, three are bus lines)
- e-paper fixtures (2): main BUSY, now none
- TFT fixture and the store's TFT and e-paper: main MISO, BUSY, now none
- shelf `cjmcu-111-rotary-encoder`: main none, now GA GB (its record asks pull-ups)
- shelf `joystick-module-mh`: main none, now SW (its record asks a pull-up)
- shelf `inmp441-i2s-mic-round`: main SCK WS, now SD
- shelf `dfr0457-mosfet-power-controller`: main SIGNAL, now none
- shelf `ds3231-at24c32-rtc-module`: main SCL, now none (a bus line)

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the plan's step 1 table was wrong: MAX98357A goes from `BCLK DIN LRC SD` to `SD`, and the shelf's rotary encoder, joystick, INMP441 and DS3231 change too | plan refuter | acted | superseded by the table above, measured on the fix round's rule |
| 2 | `tests/mutations/sprint-6-p45.json` anchors the line that step 2 rewrites | plan refuter | acted | the row "every pin becomes a floating-input rule" is re-anchored twice (step 2, then the fix round) and proved with `tools/mutate.py --anchors` |
| 3 | the validator's function is `need_problems`, not `needs_problems` | plan refuter | acted | the sentence reads "expected in, out or bidirectional, from the part's side" (was "expected in, out or bidirectional"); `tests/test_parts.py:3619` follows on purpose |
| 4 | the `//must_not_float` note and `declared_inputs`'s docstring said the old rule | plan refuter | acted | both rewritten to the new rule in the fix round (the step 2 rewrite of the note had not applied); the docstring is short, because `project_setup.py` must stay under 600 lines |
| 5 | `pin_module` is at the 5-parameter cap | plan refuter | acted | one new keyword, `directions`, and no other parameter. The fold of `pulled_up` and `directions` into one call is dropped because the plan's open choice 3 left it to a later prune and no card is needed until a sixth parameter is wanted |
| 6 | the plan said `wake-button.json` has signal `A`; the signal is `BUTTON` on pin `A` | the build | acted | flipped by signal name |
| 7 | `docs/discovery/.../dfr0995-lcd-1in47.json` keeps the board's side | plan refuter | rejected | dropped because it is a discovery archive, a record of what was found then |
| 8 | the store's `shelf/dfr0664-tft-2in` and `shelf/epaper-2in9-bwr-mh-et-live` used the board's side | plan, the PO's yes of 2026-12-10 | acted | both flipped after the repo's tests were green, each copied first to `<name>.json.before-p377`; the PR lists every value |
| 9 | an existing project's `rules.json` is not rewritten, so a project set up before this keeps its old `must_not_float` | the build | rejected | dropped because `merged` keeps a project's entries on purpose and `not_yet_stated` names a new one as a note; a person runs `init_project.py --force` to take the new rule |
| 10 | the first rule also seeded every `in` pin with no series resistor: `rules_check.run` on the e-paper fixture gave 3 false `[floating-input] ... no resistor to a rail` lines (CS, DC, RESET) where main gave 1, and it seeded DFR0534 RXD, MAX98357A SD, INMP441 SCK and WS and the TFT's CS, DC, RES, BL, SDCS | refuter on the build | acted | the clause is gone; red tests `test_a_pin_the_board_drives_needs_no_resistor_so_it_is_not_seeded` (rules check on the e-paper fixture) and `test_a_module_input_the_board_drives_is_not_seeded_either` (DFR0534) |
| 11 | tests and fixtures changed on purpose, because `direction` now means the part's side | the build | acted | `tests/test_parts.py:3619` (the validator sentence); the inline BUTTON records `out` in `tests/test_design.py` and `tests/test_emit_board.py`; the fixtures `tests/data/parts/dfr0664-tft-2in.json`, both e-paper `epaper-2in9-bwr-mh-et-live.json` and `tests/data/breadboard/wake-button/parts/wake-button.json`; the golden `check-spine-ok-keep.txt` (two lines) and the ten `screens/tests/fixtures/button-light*` files (a record hash). Reason: a fixture that tests spark is part of the change, and no record in the repository keeps the old side. No assertion got weaker |
| 12 | refuter re-check of the new seed: the table holds | refuter re-check of 6fcab1751 | acted | no must-fix and no should-fix; the step 1 table above stands |
| 13 | `holds_level` leaves every bus line out, and only I2C has a pull rule (`i2c_lines`), so a pull asked on an SPI or I2S line would be dropped | refuter re-check | raised | dropped because no record asks a pull on an SPI or I2S line today (every record in `parts/`, `tests/data` and the shelf checked); the comment says so |
