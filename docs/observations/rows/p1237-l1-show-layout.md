# P1237 L1: show-layout, the read half of design row 12: rows

Card: [P1237 #1790](https://github.com/xmejkal/spark/issues/1790). The plan's council (the everyday lens, the
architecture lens and the refuter) ran on 2026-11-29; its acted and dropped rows are in the plan's Council section.
This file holds the builder's own acted, raised and rejected rows only, before the PR's review.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `paths_privacy` cannot live in records/store.py: the module is at its 600-line budget (R1), and the hook refuses 608 | builder | acted | it is its own module, records/paths_privacy.py, which audit_records, show_flow and show_layout import; p985 rows 1 and 2 re-anchor on it |
| 2 | the plan's audit test patched `Path.home`, which T2 (no new mock.patch in a test file) refuses | builder | acted | tests/test_privacy.py's PathsPrivacyTest builds its paths under the real home and sets only SPARK_HOME |
| 3 | the plan's findings test planted a stop and a difference through a patch on `planned_layout.plan_layout` (T2 again) | builder | acted | tests/test_breadboard_kind.py hands the kind a PlannedLayout made by hand, checked with the same DrawnNets the plan uses |
| 4 | the builder: D9 is wrong, a NotBuiltError names no absolute path, so the mask has nothing to hide | builder | rejected | dropped: the claim was wrong, the masked envelope hid the path. `BreadboardSurfaceKind().read` on an absolute project raises "nothing is built at /.../dist/board/circuit.json" (built_circuit.py:74-76), and the masked envelope hid the path (the review of #2014). D9 stands: the mask is needed |
| 5 | D2's test runs "through ShowLayout with the real kind_for", but ShowLayout comes in step 8 | builder | acted | test_breadboard_kind runs the kind itself; test_show_layout runs the real kind through layout.py show --svg --json |
| 6 | `SurfaceKind` needs a way to give the envelope's notes, which the plan's four methods do not have | builder | acted | a fifth method, `notes(plan)`, beside `findings(plan)` |
| 7 | mutation row 11 (`len(scene.notes())` in `view_box`) is not caught by TheViewBoxTest, because `text` reads the same box | builder | acted | the row names test_breadboard_scene's canvas test, which adds 9.6 px a note line |
| 8 | the six golden scenes of D6 (tests/golden-layout/) | builder | raised | not written in this PR, for the time limit: [P1403 #2015](https://github.com/xmejkal/spark/issues/2015) |
| 9 | the hand run of each new mutation row | builder | raised | `--anchors` proves every anchor; the rows run in the next sweep |
| 10 | D11 puts `UNKNOWN_SURFACE` in `layout_codes.CODES`, but tests/test_layout_connected.py:98 held CODES to the same-pins check's three, and test_json_contracts holds every Code of the module in CODES | the hook, then the review of #2014 | acted | `SAME_PINS_CODES` holds the three, and CODES holds all four. The test changed, on the coordinator's order: old `sorted(CODES) == ["joined_to_other", "joined_to_unused", "not_joined"]`, new the same assertion on `sorted(SAME_PINS_CODES)`, and `sorted(CODES) == sorted(SAME_PINS_CODES + (UNKNOWN_SURFACE,))` |
| 11 | the two critical rows of p1237-show-layout.json would put the ledger at 52, over the PO's cap of 50 (tests/test_ledger.py) | the hook | acted | both rows have no tier; the coordinator may mark them critical after dropping two others |
| 12 | link layout.md from docs/guide/agents.md | lens (review of #2014) | rejected | rejected by the refuter. The builder checked: scripts.md:104 and json.md:297, the two pages agents.md sends a reader to, link layout.md |
| 13 | say in layout.md that `joins[].kind` is not `surface.kind` | lens (review of #2014) | rejected | rejected by the refuter. The builder checked: layout.md's `joins` row says that `kind` is the sort of join, and words.md's surface kind row names a join's kind as another thing |
| 14 | move one sentence in commands/build.md:177 | lens (review of #2014) | rejected | rejected by the refuter. Its reason did not reach the builder: the coordinator holds it |
| 15 | the SVG's caption, pad labels and pin dots carry `data-part` (F6) | plan | raised | [P1404 #2016](https://github.com/xmejkal/spark/issues/2016) |
