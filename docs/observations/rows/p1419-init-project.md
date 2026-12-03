# P1419 PR 1: init-project is an Operation, with a dry run and the yes: rows

Card: [P1419 #2036](https://github.com/xmejkal/spark/issues/2036), under epic P1422 #2039. The plan (version 2) had a
council: the everyday lens, the architecture lens and the refuter last. Its part "The dry run" (P1143 #1678) had no
reviewer. This file holds the acted, raised and rejected findings of the council and the build of PR 1. The PR's review
adds its own rows. 2026-11-30.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the `Finding.of` code scan fails on init's forwarded codes | council | acted | `FORWARDED_CODES` gains `refused_answer` and `InitProject._answer` |
| 2 | `test_flow` cannot resolve an imported `InitProject.name` in `phase_steps` | council | acted | `project_init.init_step` builds the step; `brief_step` calls it |
| 3 | the design basis goes stale | council | acted | `tools/design_basis.py --write` in steps 1, 3 and 5 |
| 4 | `--json` and the runner lose init's notes | council | acted | `notes=` carries them; they keep their PastedLines, so an action line keeps its path in `--json` as in the text (step 4) |
| 5 | a `str` `--circuit` passes the local server's path rule | council | acted | `--circuit` and `--answers` have the kind `Path` |
| 6 | more lines than two get masked | council | acted | the AI files' action lines are PastedLines; "already links your rules in" is no action line and is masked |
| 7 | the crash lines in agents.md (102-138) were half changed in the plan | council | acted | agents.md: init's crash exits 2 with the code `crash`, in the three places that named exit 1 |
| 8 | a seventh parameter on `project_setup.write` breaks R3 (6 in the baseline) | build, tools/measure.py | acted | `unstated` folds into `merge` (a list merges and gets the fields not yet stated), so `write` keeps 6; the row `if merge:` re-anchored |
| 9 | the plan's one-line package write leaves package.json out of `data.written` | build | acted | the write returns `(did, note)` on its own line; the two sprint-5-i9 rows anchor on it |
| 10 | step 2 and step 3 moved four more anchors than the plan's 10 (p1027 brief step yes, p1078 script_of, sprint-5-i9[1], sprint-7-p53[0]) | build, `mutate.py --anchors` | acted | each re-anchored to the code it guards, its intent unchanged |
| 11 | the plan's golden `init-project-dry-run.json` has no status word, unlike every golden name | build | acted | `init-project-ok-dry-run.json` |
| 12 | the renderers docstring said 16 Operations print `JsonEnvelope`'s; the catalogue gives 18 with init | build (prune) | acted | the count says 18 |
| 13 | a dry run lists no unanswered fields in a fresh folder, since it reads the files on disk, which it did not write | build | raised | the PR names it as an assumption for the review |
| 14 | `data.would_write` names the files under the project, not the store's `projects.json` | build | raised | the PR names it as an assumption; the notes say the projects list line |
| 15 | `AiFiles.changed` names `CLAUDE.local.md` when only the exclude line was added for a link already there | build | raised | the PR names it as an assumption for the review |
| 16 | `ProjectCommit` starts git itself | council | raised | new card A of the plan, filed by the coordinator |
| 17 | `InitProject.run` does the whole flow; the target design names a Service | council | raised | new card C of the plan (`ProjectSetupService`), filed by the coordinator |
| 18 | a raw refusal on stderr sends a home path to an agent | council | rejected | the raw line rule (`privacy.py:8-11`): the person opens the file it names |
