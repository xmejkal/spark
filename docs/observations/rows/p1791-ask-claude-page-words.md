# P1791: three "Ask Claude" sentences on the --web page say what to do on the page: rows

Card: [P1791 #2556](https://github.com/xmejkal/spark/issues/2556). The plan writer (Opus) wrote the plan, the architecture lens
(Opus) and the refuter (Opus) checked it before the build. This file holds their findings and what the build did with them.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the P1696 overlap was wrong: `stale_refusal` returns before any `Answer`, so P1791 adds the `to_result` carry alone | lens L1 | acted | `Answer.to_result` gives `Finding.on_page` from a problem's `sentence_on_page` and `fix_on_page`; mutation rows 5 and 6 |
| 2 | `add-surface --record` becomes optional, taking the nearest record that a surface kind accepts, for every interface | lens L2, the PO | acted | `add_surface.nearest_surface_record`, `surface_kind_of`; `NO_SURFACE_RECORD`; mutation rows 7 and 8 |
| 3 | one shell rule for one fact: `data-<key>-on-page` takes the place of `data-<key>` | lens L3 | acted | `applyPageWords` is one loop; a row in `docs/guide/words.md`; mutation row 14 |
| 4 | `Answer.from_result` loses `on_page` | lens L4 | acted | `from_result` gives the two keys back; mutation row 6 |
| 5 | the PO chose "Open an add screen", so it gets a view of its own | refuter R1, the PO | acted | `screens/src/add_surface_view.ts`, `AddSurfaceView`; mutation row 15 |
| 6 | the add step only on a built project; with no fresh build the page says the Wiring step's sentence | refuter R2, delegated to spark-main | acted | `guide.perfboard_station`; mutation rows 12 and 13 |
| 7 | the short-count words and the joined needs wait on the PO | refuter R8 | acted | both approved on #2556 and built as `needs._page_words` |
| 8 | `tests/test_flow.py:980` and `:1056` use fresh builds, so their Perfboard station gets the add step | refuter, this revision, 1 | acted | `NO_PERFBOARD_FRESH`; an intended test change, named in the PR |
| 9 | `tests/test_mcp_server.py:156` read `calls.listed()[4]` as make-picture | refuter, this revision, 2 | acted | looked up by name; an intended test change, named in the PR |
| 10 | `screens/tests/tool_screen.test.ts:26` expected add-surface to press as "yes" | refuter, this revision, 3 | acted | add-surface moved to the "preview" line; an intended test change, named in the PR |
| 11 | `docs/guide/design-basis.json` holds add-surface's `data_keys` | refuter, this revision, 4 | acted | `tools/design_basis.py --write` |
| 12 | `docs/mcp.md` and `docs/guide/agents/scripts.md` list the served tools | refuter, this revision, 5 | acted | both name `add-surface-preview` |
| 13 | the names table lists `SHORT_ONE_ON_PAGE` and its plural constant by name | refuter, this revision, 6 | acted | `SHORT_ONE_ON_PAGE`, `SHORT_MANY_ON_PAGE` in `needs.py`; mutation row 4 anchors on the first |
| 14 | state 5's recipe needs `from spark.layout.layout_edits import LayoutEdits, PartEdit` | refuter, this revision, 7 | raised | to step 7, the Chrome look, which another session runs |
| 15 | the Chrome look (steps 7): the scenario row, the Perfboard press and the add screen, the two refused picks, and P1730's Keep row live | plan step 7 | raised | to the Chrome look of this card, before the PR is marked ready; not done by the builder |
| 16 | P1730's row 9 (the Keep row not seen live) | P1730 rows | raised | to the same Chrome look, state 5 |
| 17 | the nearest record wins with no choice on the screen: in the PO's store that is his shelf's ProtoBoard Pro, not a drawer perfboard | plan risk | raised | to a later card (a choice, or a record for a drawer perfboard by P1358's path) |
| 18 | the fingerprint does not hash spark's library | plan | rejected | `# shortcut` comment in `add_surface.py`: the library changes only with a spark update; add `spark:parts` if a stale Keep is ever missed |
| 19 | the refuter's R4 to R7 (the yes rule, `to_result` and goldens, the swap on the App) | refuter | rejected | rejected by the refuter with proof, in the plan; the numbers are not in the plan and were not re-checked here |
| 20 | the artboard `ViewerWebAskClaudeP1791Proposed` becomes a Built artboard after the merge | plan | raised | to spark-artifact's board move after the merge |
| 21 | `nearest_surface_record` takes a nearer record that fails the part contract, so the add refuses though the library has a good board | refuter R1 | acted | each candidate goes through `part_records.load_or_refuse`, a `SparkError` skips it; test in `TheNearestBoardTest` |
| 22 | a dry run with a stale `--seen` is refused, against json.md and `answer_operation.py` | refuter R2 | acted | `stale_refusal` gets `None` on a dry run; test `test_a_dry_run_is_never_refused_for_its_seen` |
| 23 | `plan_holds` line 391 is one dense line and `paths or {}` | lens L2 | acted | `needs_here` is a named variable, `paths` has its default |
| 24 | the page words belong in `needs.py` or a new module | lens L1 | rejected | they stay in `sourcing/drawer.py`: `needs.py`, `part_records.py` and `map.md` are each at their line budget, and `drawer.py` holds the drawer's words "Open Your drawer" |
| 25 | the fingerprint should hash spark's library | lens L3 | rejected | an unhashed library board changed by a spark update between Preview and Keep is a harmless miss, named in the shortcut comment |
| 26 | the add screen shows "PerfboardProtoBoard Pro...": label and name touch | Chrome look A | acted | `.add-surface-line .label` has a margin in `viewer.css`; the CSS is not unit-tested |
| 27 | opened from the station press, the add screen shows the tool's form, a second Preview and the outcome strip | Chrome look B | acted | `AddSurfaceView` paints with `fields: []` and no outcome; `RequirementsView` still shows its form, which is for P1798 #2566 if the PO wants it gone |
| 28 | a Keep after a no-fingerprint edit-layout preview says "Ask Claude for a fresh preview." on the page | Chrome look C | acted | `scene_changed` gets `fix_on_page` "Press Preview to see the move again, then Keep." (`SCENE_CHANGED_ON_PAGE`): P1696's `PAGE_FIX` says a new preview is below, and this refusal shows none; test in `WebRunPolicyTest` |
| 29 | the own-count-short sentence was not seen on the page | Chrome look | raised | dropped because a page state that refuses on own count was not found; the unit test pins the words |
| 30 | R1's change left `import json` unused in `add_surface.py`, which Ruff's F401 refuses | refuter on the fixes | acted | the import and the loop's unused `path` are gone; `tests.test_lint` OK |
| 31 | R1's loop no longer skips a file it cannot read (`OSError`), so a dangling link crashes the add | refuter on the fixes | acted | the loop skips `(SparkError, OSError)`, and the docstring says so |
| 32 | the SCENE_CHANGED page words are a new choice no PO answer covers | lane | acted | delegated to spark-main under full auto, the PO's to change; comment on #2556 |
| 33 | in ?dev edit-layout, the refused Keep's sentence shows twice (plain and red) | Chrome re-look, d40f5079a | raised | comment on P1809 #2580, which draws the refused answer's strip |
| 34 | in ?dev edit-layout, the form's Keep stays visible beside the note that says Keep is not available | Chrome re-look, d40f5079a | raised | comment on P1809 #2580 |
| 35 | the hook refused a 51st critical mutation row (the PO's cap is 50) | the hook | acted | the add-surface stale-guard row lost its critical mark: the guard is P1696's `stale_refusal`, whose rows stay critical, and the sweep still runs this row as a new one |
