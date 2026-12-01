# P1467 F1: the true-scale 330 ohm resistor from one family picture maker: rows

Card: [P1467 #2093](https://github.com/xmejkal/spark/issues/2093). The plan (Opus) had a council of one lens (Sonnet) and the
refuter (Opus) on 2026-12-01. This file holds the acted, raised and rejected findings of that council and of the build. The
mutation table is `tests/mutations/p1450-p1467.json` (14 new rows and the anchors of `p956-features.json` and of the frame-gate
row rewritten).

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the open choices 1 to 5 (defer `CHAINS`, `chain_key` and the pins mode; the tolerance band gold and unverified; Yageo's swatches; the kept V.2 datasheet; the ohms as `PictureRequest.attrs`) | council (delegated, the PO's to change) | acted | built as recommended; `CHAINS`, `chain_key` and `PictureCheck`'s pins mode stay for the slice that adds `make-picture` and for L3 |
| 2 | (the lens, the refuter) regenerate the three goldens, the two screen fixtures and the guide image in step 3, so that every commit is green | council | acted | commit 3; `SPARK_ACCEPT=breadboard`, `test_screens_contract.py --write`; only R1's group and its title moved |
| 3 | never regenerate `docs/observations/2026-11-23-p960-wake-button.svg`, the old observation that still holds `scale(1.002 1.031)` | council | acted | not touched; it is the one file `git grep` still finds |
| 4 | gold #ffcc99 on the body #d6c094 is 1.21:1, so the bands need a thin dark outline | council | acted | `conventions.band_outline_color` #3a3a3a, 0.05 mm, with its reason in `data/part-families.json`; the Chrome look shows all four bands (gold, brown, orange, orange) |
| 5 | a test that the band x positions rise away from pin 1, and mutation rows for the band order and for the decline of a request that has a record | council | acted | `test_family_drawings.test_the_bands_rise_away_from_pin_1`; rows 8, 9 and 14 of the new rows |
| 6 | rename `FamilyPart` to `FamilyChoice`; keep `FamilyDrawing` | council | acted | `picture_makers.FamilyChoice`; `features_picture.FeaturesDrawing` is the precedent |
| 7 | fix the "thirty-three modules" comment above the breadboard list | council | acted | it says thirty-six now, with `family_drawings` named |
| 8 | (L2, L5) the test's chain comes from `BUILD_MAKERS`; the literals pin true scale | council | rejected | the card's test draws with the real `SCENE_MAKER`; its literal `scale(3.78 3.78)` is the pin |
| 9 | (L7) only R1 has no record, so a family guard for a part with a record is not a live defect | council | rejected | the maker declines a request with a record (row 14 proves it); a guard beyond that waits for F2 |
| 10 | (L3) the kept-picture note gains "the record names no family" until F2 adds `family` | council | raised | known: fixed in F2 (the record's `family` field); the note's test and the docs say it |
| 11 | the Chrome look: the lilac violet and the peach gold of the swatches look unreal (open choice 3) | build | acted | looked at in headless Chrome on `breadboard.svg` of button-light-xiao: all four bands show with the outline, so the swatches stay; the screenshot is in the store at `agents/p1467-f1-look/` |
| 12 | the docs image `docs/guide/img/button-light-xiao-breadboard.svg` was older than main's output (it lacked `class="part"` and the pad states), so copying the build's SVG moved more than R1's group | build | acted | it is now what the build writes; no test pins it |
| 13 | the mutation rows were proved with `tools/mutate.py --anchors` (every anchor present, once), and not run | build | raised | the rows run in the sweep; dropped as a PR step because the plan asks for the anchors proof only |
