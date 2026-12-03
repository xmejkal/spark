# P1528: the FIT0193 perfboard record in spark's library: rows

Card: [P1528 #2173](https://github.com/xmejkal/spark/issues/2173). The plan is in the store's
`plans/p1528-fit0193-library-record.md`, with its Council section (C-1 to C-8). The mutation table is
`tests/mutations/p1528-fit0193-library-record.json` (3 rows, each run once by hand by the builder: all killed).

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `parts/dfrobot-fit0193.json` holds the facts the code reads (pitch, holes, body, board colour), each with its source and the documents' url and sha256, `function`, `simulation`, and the existing top-level `short_name` with a `//short_name` note naming the PO's choice of 2026-12-03 on P1539 | plan, C-1 | acted | `TheLibraryRecordTest` in `test_perfboard_surface.py`; `top-drawing` left out (C-6) |
| 2 | the library file is the one fixture: eight test modules read or copy it, the old `tests/data/perfboard/dfrobot-fit0193.json` is deleted | plan, C-4 | acted | the plan named five modules; the greps found three more users (`test_svg_perfboard`, `test_perfboard_trails`, `test_screens_contract`), all pointed at `parts/` |
| 3 | the library's `board_colour` note is the test record's (it names the photo only, P1522), not the shelf record's, which says "photos" and which `TheBoardColourTest` refuses | build | acted | the shelf record differs from the library one in this note only |
| 4 | the shelf record has an older `board_colour` note than the P1522 one | build | raised | destination: the PO's store, his to change (the build does not write the store); named in the PR |
| 5 | assertion changed (forced by the library row): `test_perfboard_kind.py` "a record that is gone" cases used the id `dfrobot-fit0193` with no copy in the project; the library holds it now, so they name `gone-board`, an id nobody holds. Same assertions (`no_such_part`) | build | acted | `GONE_ID`; `project_with_a_perfboard`, `empty_project` |
| 6 | assertion changed (the plan names it): `test_the_owed_rows_page_from_the_item_asked_for` total 25 becomes 26, and the page from 20 starts at `x-19` (the library row sorts first) | plan step 3 | acted | `test_parts.py` |
| 7 | "does something for the board" is a helper `does_something_for_the_board(definition)` with a perfboard exemption keyed on `kind`, and a two-case test (a perfboard passes, a sensor with no need and no rail fails) | plan, C-2, C-3 | acted | `test_parts.py`; mutation rows 1 to 3 |
| 8 | `UNDRAWN_BODIES` gains `dfrobot-fit0193` with the comment "a board of holes, drawn by the perfboard surface" (the reason string is the code's `NO_ROAD`) | plan, C-5 | acted | `test_breadboard_layout.py` |
| 9 | goldens rewritten with `SPARK_ACCEPT=parts python3 -m unittest tests.test_golden_records`: `parts-list-ok.txt`, `parts-audit-ok.txt`, `parts-index-passages-ok-dry-run.txt`, `parts-show-problems-no-such-part.json`, `parts-validate-problems-contract.txt`; each diff read, the one library row (and its count) is the whole difference | plan step 3 | acted | `tests/golden-records/` |
| 10 | `parts.py --audit` says the library record owes `footprint, pin_order, pin_order_proof`: a board of holes has no pins, so the debt can never be paid | build | raised | destination: card [P1553 #2212](https://github.com/xmejkal/spark/issues/2212), the audit's owed facts for a perfboard (not this card: it is logic in `record_kind.owes`) |
| 11 | the mutation row of the plan, "the pin test's equality with the fixture is dropped" | plan | rejected | dropped because C-4 removed the second copy, so there is nothing to compare |
| 12 | `docs/guide/commands.md` lists no library parts by name | plan, C-8 | rejected | dropped because there is no row to add; `layout.md` and `words.md` carry the new sentence |
| 13 | the shelf copy shadows the library one on the PO's machine (`parts.py --list`, the layer column) | plan, C-7 | acted | named in the PR |
| 14 | the shelf record's `top-drawing` has a null url and a sha256 of 65 characters | plan, C-6 | raised | destination: the PO's store, his to change; not copied |
