# P1732: the home screen of the web page: rows

Card: [P1732 #2466](https://github.com/xmejkal/spark/issues/2466). The plan writer (Opus) wrote the plan, and the plan council (the architecture lens and the refuter, both Opus) gave A1 to A7. This file holds the acted, raised and rejected findings only. 2026-12-07.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `ToolScreen.open` should go on at once when no field is required (A1) | plan council | acted | `open(name, go)`: the home's button, The board, Build again and the requirements' Build pass `go`; the copies in `build_view.ts` and `requirements_view.ts` are gone |
| 2 | A1 as written (every open) breaks `look`, `flash-image` and `deploy`, whose optional fields (`port`, `config`) the person fills in | build, 12 tests of look_view and image_view went red | acted | `go` is a parameter of the press that names the tool; a plain open still stops at a form with a field |
| 3 | the maker mode is chosen once in `app.ts` and injected (A2) | plan council | acted | `ToolScreenDeps.toolbar` and `.fallback`; no `BoardView` |
| 4 | `missing_facts` and `unserved` stand in words in both modes (A3) | plan council | acted | `BuildView` draws both; `unserved` is `{need, why, picks?}` (`kept_files.left_off`) |
| 5 | a step with no view of its own is a line card in `paintScreen`'s step loop (A4) | plan council | acted | `ToolScreen.hasOwnView`, in the maker mode |
| 6 | the station key is `shown_mark`, and the readers move beside `MARKS` (A5) | plan council | acted | `shown_phase`, `word_of`, `TICK` and `ShownPhase` moved to `guide.py`, not `phase_readers.py`: that module is at its 600-line limit (R1), and a module of its own is not in the flow area's list in `test_architecture`; `page_sections` imports them |
| 7 | the exact-dict asserts of `tests/test_flow.py` change for the new keys (A6) | plan council | acted | `button_says` in each `now` dict, and the `stations_said` helper for the three whole-guide asserts |
| 8 | a test the council did not name goes red: `test_a_new_record_of_a_board_wokwi_has_no_model_of_gives_the_same_guide_and_exits_0` compares two guides whose stations now differ by status | build | acted | the test drops `shown_mark` and `word` from both guides before it compares them: the two records differ in a build's status on purpose, so only these two keys leave the comparison |
| 9 | `StationsHtmlLine` should read the station keys and compute nothing (plan step 1) | plan | raised | not done: its tests build guides by hand with no new keys. The page and the guide share one rule in `phase_readers` (`shown_phase`). A card can move the page onto the keys |
| 10 | a recorded show-flow answer as a fixture, written by `tests/test_screens_contract.py` (plan step 3) | plan | raised | not done: `flow_view.test.ts` holds a hand-made answer. A card for the recorded fixture |
| 11 | `docs/guide/agents/json.md:143` has no room: its table cell is at the 300-character cap | build | acted | the keys are in `flow.md` only, which `json.md` links |
| 12 | `data.guide.now.button_says` is the page script's own sentence (`flow_codes.NOW_BUTTON`), so `test_flow_reading` exempts the key | build | acted | `EXEMPT` gains the path, with its reason |
