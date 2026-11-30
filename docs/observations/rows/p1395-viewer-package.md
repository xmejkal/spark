# P1395: the viewer package screens/, step A1: rows

Card: [P1395 #1999](https://github.com/xmejkal/spark/issues/1999), PR #2061. The plan had a plan check: one lens on
Sonnet and the refuter on Opus, last. This file holds the acted, raised and rejected findings of that check and of the
PR's review. 2026-11-30.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | D2's key test is wrong: the fixtures carry 10 keys and `SCENE_SCHEMA["required"]` holds 8 | lens, refuter | acted | a bun test asserts the keys of `readScene(fixture)` equal the `properties` keys of `scene-1.json`; the claim that `readScene` rejects an unknown key is gone |
| 2 | `nameAt` made a sentence in TypeScript, against "writes no sentence" | lens, refuter | acted | `nameAt(scene, partId)` returns the part or join record; words for it wait for A2 (P1404 #2016) |
| 3 | the plan promised a name under the pointer or the focus, with no listener | lens | acted | A1 adds one pointer listener (`watch`); keyboard focus goes to A3 (P1302 #1872) |
| 4 | D5's gate table is a second copy of the tsc gate | lens, refuter | acted | `SCREENS_FOLDER` in `story_tests.py` maps to the contract test, as the converter's folder does |
| 5 | `SPARK_REGENERATE` is no convention of spark | lens | acted | a mismatch fails with the one command that rewrites the files |
| 6 | `tsconfig.json` includes only `src` | lens | acted | the README says tsc checks `src`, bun runs the tests, and bun runs from `screens/` |
| 7 | both fixtures have `edits: []` | lens, refuter | acted | the `Edit` type stays, and one in-test edit object is in `scene.test.ts` |
| 8 | a TypeScript mutation row can never be caught | refuter | acted | the rows stay on the Python side; a card for TypeScript rows only if a later slice needs it |
| 9 | `walk.test.ts` needs no DOM | refuter | rejected | the refuter's check held: 29 passed on the prototype; the test stays |
| 10 | "key" means a schema key and a `data-part` id | lens | acted | the second is `partId`; one names-table line |
| 11 | the viewer artboard of spark-artifact | plan | raised | the design step, drawn once after the PR (spark-main's card) |
| 12 | a missing bun or tsc passes the hook: the contract test skips, `OK (skipped=2)` exits 0, and `measure` counts exit 0 as a pass | PR review | acted | fixed: `check_commit.screens_refusal`, wired into `gate` beside `node_refusal` and `shell_refusal`, tested as those two are |
| 13 | a change to svg_diagram.py, show_layout.py or the steps does not select the contract test | PR review | acted | fixed: `story_tests.SCENE_WRITERS` adds it; a test per file, and one that each file exists |
| 14 | the contract test runs whichever tsc is first on PATH (7.0 and 4.9.5 are installed) | PR review | acted | fixed: the test fails unless `tsc --version` starts with `check_commit.TSC_VERSION` |
| 15 | player.ts's step rule reads the scene's own `step` field, and nothing said so | PR review | acted | fixed: one README sentence and a comment beside `partsAt` and `joinsAt` |
| 16 | page.ts took `last` from the end of `scene.steps`, which player.ts sorts | PR review | acted | fixed: `lastStep` in player.ts, a bun test with the steps reversed |
| 17 | nits: developing.md paragraph and width, the helper row, one README line | PR review | acted | fixed: a new paragraph wrapped near 120 characters, the row shortened, the README line on `watch` and `mount` |
