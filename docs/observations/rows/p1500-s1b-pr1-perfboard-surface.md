# P1500 S1b PR 1: the perfboard surface as data and `layout.py add`: rows

Card: [P1500 #2134](https://github.com/xmejkal/spark/issues/2134). The plan is release B's (S1b, PR 1), with the plan
council's six corrections. The mutation table is `tests/mutations/p1500-perfboard-surface.json` (12 rows, PR 1's; the
plan's two picture rows come with PR 2).

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `PerfboardSurfaceKind.read` re-raises a `PartError` as a `SparkError`, so show-layout and edit-layout refuse when the board's record is gone | council (1, blocker) | acted | `perfboard_kind.read` (`SparkError.of_error(broken, code=broken.code, fix=broken.fix)`); `test_perfboard_kind.TheRefusalsTest` pins both verbs; mutation row 10 |
| 2 | cells count whole pitches from 0: `a1` is (0, 1), `+1` is (1, 0), `-1` is (1, 27) | council (2, rejected claim) | acted | `PerfboardSurfaceMaker.make`, `test_perfboard_surface.ThePadsTest.test_the_cells_count_whole_pitches_from_the_least_x_and_y` |
| 3 | drop `needs_record`; `surface_of` gives `SurfaceRef(id, id, None)` for an id with no entry, and the perfboard's `read` raises `unknown_surface` (fix: `layout.py add`) when `record` is `None` | council (3) | acted | `kind_for.surface_of`, `perfboard_kind.read`; mutation row 9 |
| 4 | `accepts` is a classmethod and `AddSurface` asks the classes in `SURFACE_KINDS` | council (4) | acted | `SurfaceKind.accepts`, `PerfboardSurfaceKind.accepts`, `AddSurface.run`; mutation row 6 |
| 5 | the import test also asserts that `breadboard` never imports `perfboard` | council (5) | acted | `test_architecture.ThePerfboardAreaTest.test_only_the_layout_s_kind_for_imports_it_and_the_breadboard_never_does` |
| 6 | line numbers at main: `ALLOW` calls.py:23, `APP_SAYS` :29, `runner()` :53 | council (6) | acted | `ALLOW` gains `add-surface` (open choice A, one tuple entry) |
| 7 | the plan says to change `TheLayoutAreaTest` and the MCP tool list | plan | acted | `TOP` and `TOP_IMPORTS` gain `add_surface` and `kind_for` gains `perfboard`; `test_mcp_server` lists three tools |
| 8 | tests changed: two old tests of `test_show_layout` held that `perfboard` is no kind the project knows | build | acted | `test_the_top_refuses_an_entry_of_a_kind_it_has_not_in_its_map` now plants the kind `stripboard`, and `test_kind_for_gives_the_breadboard_and_refuses_another_id` asks `kind_for("stripboard")` and expects the fix `give --surface one of: breadboard, perfboard`; the assertions are the same, the unknown kind is another word. `kind_name_of`'s test is `surface_of`'s (plan). `FakeKind.read` takes `surface`, and `test_breadboard_kind`'s five `kind.read(project)` calls pass a breadboard `SurfaceRef`. The `OPERATIONS` pin gains `add-surface`; `test_operation_catalogue`'s builder table gains `add-surface` |
| 9 | `add-surface` over the MCP server now (open choice A) | plan, delegated | acted | `calls.ALLOW`; an add with no `--record` over MCP is `bad_argument`, because the listed schema marks only `project` required |
| 10 | the rail holes' names `+1` to `+34`, each its own group; the label "pad e12" waits for S2's step words (open choice D, P1487) | plan, delegated | acted | `perfboard_surface.py`; P1487's stored names and decision are in the PR body |
| 11 | the verb is `add` (open choice E), and the card title says `add-surface` | plan, delegated | raised | the card is retitled by spark-main after the merge |
| 12 | the `edit-layout` refusal's fix on a perfboard says "the perfboard holds no part yet" | plan (risk) | acted | `perfboard_codes.NO_PART_YET_FIX`; `HOLE_UNKNOWN`'s fix on a perfboard still names breadboard rows, but `part_not_in_plan` refuses first, so it is never reached until S2 |
| 13 | `show-layout --svg` on a perfboard gives `view_box` and `svg` as `null` in PR 1 | build | raised | PR 2 draws the picture; until then the App would show nothing for a perfboard, which no tool offers yet |
| 14 | the scene fixtures and the 9 goldens keep their bytes | build | acted | no fixture and no golden file is in the diff; `surfaces` stays `[]` on a project with no perfboard entry |
| 15 | two old mutation rows were anchored to code this PR changed (the hook refused them) | build | acted | `p1394-edit-layout-over-mcp.json[0]` now anchors `ALLOW` with `add-surface` in it, and `p1499-json-scene.json[0]` anchors `surface_of`'s return; each mutation and its test are the same, only the `find` and `replace` text moved |
