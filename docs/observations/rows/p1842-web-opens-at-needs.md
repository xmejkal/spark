# P1842: `--web` also opens a listed project with no requirements.json: rows

Card: [P1842 #2634](https://github.com/xmejkal/spark/issues/2634). The plan is by the plan writer (Opus); rows 1 to 4 are the refuter's fixes, which override the plan, and rows 5 to 9 are the build's. This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the new gate must also refuse the home folder or one above it, the store and spark's checkout | refuter | acted | `WebProject._shared_place`; `WebProjectTest.test_the_home_folder_a_folder_above_it_the_store_and_the_checkout_are_refused_P1842`; mutation rows 4 and 5 |
| 2 | "every write stays inside the project" is wrong: `drawer-set` and `pick` write the store | refuter | acted | the table test compares the store before and after: only drawer and projects files may change; the README no longer says it |
| 3 | `has_brief` must refuse a `.spark` that is a symlink, and written paths must resolve inside the project | refuter | acted | `has_brief` and `HasBriefTest`; the table test checks `resolve()` of every changed or new path; mutation row 7 |
| 4 | the needs screen opens only from the Parts station, which looks like a later step | refuter | raised | to P1257 or P1831 (which decides whether the Needs station gets the step): the release walk presses it; no screen changed here |
| 5 | `__main__.main()` (L236) prints `project.refusal()` through `parser().error`, so the new sentences fit; only the `--project` help changed | build | verified | read in `__main__.py`; the `--project` help now says "a spark project" |
| 6 | `kept_files._is_project` (L523, used at L231, L389, L498) is another function: it asks whether a folder is its own `project_root` for a build's kept files | build | verified | untouched; it neither reads requirements.json nor serves `--web` |
| 7 | the plan's `has_brief` was a copy of the path in two other modules | build | acted | `BRIEF_FILE` and `has_brief` live in `spark.records.brief`; `project_setup` and `scene_fingerprint` import `BRIEF_FILE`, so the path is written once |
| 8 | the plan said `init-project` with `{}` writes nothing on a brief-only project; in the build it writes AGENTS.md, CLAUDE.md and the like inside the project | build | acted | the table test asserts "inside the project" (resolved), not "only under `.spark/`" |
| 9 | the Graphify tools were not in the builder's session, so no caller or test was found by Graphify | build | raised | to the lane: the lane's Graphify result stands; grep found the same two `is_project` callers |
