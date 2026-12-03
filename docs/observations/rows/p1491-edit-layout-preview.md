# P1491: edit-layout-preview, the read-only MCP tool of edit-layout's dry run: rows

Card: [P1491 #2122](https://github.com/xmejkal/spark/issues/2122). The plan had a plan check: the refuter on Opus, and the
small council on the PO's night delegation (his to change). This file holds the acted, raised and rejected findings of that
check and of the build. 2026-12-04.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | only edit-layout gets a preview now; `add-surface-preview` has no caller | refuter | acted | `PREVIEWED = ("edit-layout",)` in `calls.py`; a guard test checks each entry is in ALLOW with a `dry_run` and no `apply` row |
| 2 | the preview carries its picture: edit-layout takes a hidden `svg` and draws the plan after the edit | council | acted | `--svg` of `EditLayout` (step 1), set by the server on the preview runner only; `data.scene.svg` |
| 3 | `show-layout` gets no preview flag | council | acted | no change to `show-layout`; the edit's eight arguments stay in one place |
| 4 | the lookups go by two names: APP_FOR, APP_SAYS and `result_of` by tool name, `app_ops` and `hidden` by `operation.name` | refuter | acted | one test per lookup in `SparkSideTest` |
| 5 | the preview envelope equals the CLI's `--json` apart from `tool`, and the preset masks each next step's argv differently | refuter | acted | the comparison test leaves `argv` and `env` out of `next` and compares the argv's last two words |
| 6 | the word "preview" in `words.md` | council | acted | one row, checked against take-back's sense (a read before the yes) |
| 7 | the picture sits in `data.scene.svg`, so `_for_claude` and `drawn` had to look there as well as in `data.svg` | build | acted | `_scene_of` and `_without_svg` in `calls.py` |
| 8 | a call's own `svg` reached any Operation that no App draws | build | acted | `values_for` drops it; a test calls `edit-layout` with `svg` true |
| 9 | the viewer reads only an answer whose `op` is `show-layout` (`sceneOf`), so a preview linked to it would show a refusal, and its App sentence would tell Claude the person sees a picture | review | acted | the preview has no `APP_FOR` and no `APP_SAYS` entry; its picture stays in `data.scene.svg`, out of Claude's text; P1575 #2238 adds both once the viewer reads `data.scene` (P1504 #2138 opens it on changed) |
| 10 | whether Claude Desktop skips its ask for a `readOnlyHint` true tool, and whether it lets the viewer call it | plan | raised | the PO's try; the README says so |
| 11 | `PREVIEWED` is a tuple, not derived from the catalogue's `dry_run` | council | rejected | dropped because: a derived list would list `add-surface-preview`, which has no caller; the guard test keeps the tuple honest |
