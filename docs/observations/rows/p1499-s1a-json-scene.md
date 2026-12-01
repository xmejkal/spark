# P1499 S1a: one JsonScene and one map of surface kinds in spark.layout: rows

Card: [P1499 #2133](https://github.com/xmejkal/spark/issues/2133). The plan is release B's (S1a), with the architecture
lens's findings 1 and 6 as its council. The mutation table is `tests/mutations/p1499-json-scene.json` (5 new rows); the
rows of `p1237-show-layout.json`, `p1237-why-not-here.json` and `p1464-pin-steps.json` that mutate the scene writer follow
it to `layout/json_scene.py`.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the map is keyed by kind name (kind name to `SurfaceKind`), and the kind of a surface id is read from the layout record | council (finding 1) | acted | `kind_for.SURFACE_KINDS`, `kind_for.kind_name_of(edits, surface_id)`; an id with no entry is its kind's name, so `breadboard` works as before |
| 2 | name the layout shape that `JsonScene` reads | council (finding 6) | acted | `json_scene.SceneLayout(surface, parts, joins)`; `BreadboardJsonScene` builds it from its layout's `geometry.surface`, `parts` and `jumpers` |
| 3 | the plan says `kind_for(project, id)` | brief | rejected | `kind_for(kind_name)` stays one argument, because the tests inject `kind_for=lambda surface: kind` into `ShowLayout` and `EditLayout`; the two Operations read the record first and call `kind_name_of(edits, id)` |
| 4 | the plan says `planned_layout.RECORD_KINDS` becomes the map | brief | acted another way | the breadboard cannot import the top, so `read_layout_edits(folder, known_kinds=None)` takes no map there: the build keeps to the breadboard's entry, and the top passes `SURFACE_KINDS` to refuse an entry of an unknown kind; the old test that pinned `RECORD_KINDS` to the top's map is replaced by one that a perfboard entry does not stop the build |
| 5 | two files named `json_scene.py` break the unique file name rule (C1) | build | acted | the breadboard's is now `breadboard_json_scene.py`, like `breadboard_kind.py`; its mutation rows, the story tests' scene writers, the architecture list and the map follow |
| 6 | `show-layout` and `edit-layout` read the layout record before the build, so a project with both an unreadable record and no build now says the record's code first | build | raised | fixed by nothing: both are could-not-run, and the record's refusal is the earlier one a person can fix; no test pinned the old order |
| 7 | tests changed | build | acted | `test_show_layout` (the `RECORD_KINDS` pin replaced), `test_self_confirmation` (its entry for `RECORD_KINDS` removed), `test_breadboard_kind` (the import path), `test_story_tests` (the scene writers' stems in its fixture string), `test_architecture` (the module lists); none was changed to pass, each follows a name that moved |
| 8 | the two scene fixtures and the 9 goldens keep their bytes | build | acted | no fixture and no golden file is in the diff |
