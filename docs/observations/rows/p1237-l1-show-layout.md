# P1237 L1: show-layout, the read half of design row 12: rows

Card: [P1237 #1790](https://github.com/xmejkal/spark/issues/1790). The plan's council (the everyday lens, the
architecture lens and the refuter) ran on 2026-11-29; its acted and dropped rows are in the plan's Council section.
This file holds the builder's own acted, raised and rejected rows only, before the PR's review.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `paths_privacy` cannot live in records/store.py: the module is at its 600-line budget (R1), and the hook refuses 608 | builder | acted | it is its own module, records/paths_privacy.py, which audit_records, show_flow and show_layout import; p985 rows 1 and 2 re-anchor on it |
| 2 | the plan's audit test patched `Path.home`, which T2 (no new mock.patch in a test file) refuses | builder | acted | tests/test_privacy.py's PathsPrivacyTest builds its paths under the real home and sets only SPARK_HOME |
| 3 | the plan's findings test planted a stop and a difference through a patch on `planned_layout.plan_layout` (T2 again) | builder | acted | tests/test_breadboard_kind.py hands the kind a PlannedLayout made by hand, checked with the same DrawnNets the plan uses |
| 4 | D9 says that a NotBuiltError names an absolute path, so the mask test can find `<project>` in the envelope | builder | rejected | measured at 44fe8563: not_built, build_unreadable and requirements_unusable all say paths relative to the project. The test holds that `privacy_for` is `paths_privacy`, that no home path and no project path is printed, and what the mask makes of a project path |
| 5 | D2's test runs "through ShowLayout with the real kind_for", but ShowLayout comes in step 8 | builder | acted | test_breadboard_kind runs the kind itself; test_show_layout runs the real kind through layout.py show --svg --json |
| 6 | `SurfaceKind` needs a way to give the envelope's notes, which the plan's four methods do not have | builder | acted | a fifth method, `notes(plan)`, beside `findings(plan)` |
| 7 | mutation row 11 (`len(scene.notes())` in `view_box`) is not caught by TheViewBoxTest, because `text` reads the same box | builder | acted | the row names test_breadboard_scene's canvas test, which adds 9.6 px a note line |
| 8 | the six golden scenes of D6 (tests/golden-layout/) | builder | raised | not written in this PR, for the time limit: a follow-up card in P1237's slice |
| 9 | the hand run of each new mutation row | builder | raised | `--anchors` proves every anchor; the rows run in the next sweep |
