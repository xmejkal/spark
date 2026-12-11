# P1908: the team agents get the skills and the browser their jobs need: rows

Card: [P1908 #2734](https://github.com/xmejkal/spark/issues/2734). The change sits on P1906 #2732's commit `ff72e7a98`.
One refuter on Opus reviewed it, because it adds no code path. This file holds the acted, raised and rejected
findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | 9 of the 13 skills that the files name cannot load: `lattice:*`, `coding-skills:*`, `deep-refactor:*` and `design:*` have no SKILL.md under `~/.claude`, and `design@synced` is false | refuter | rejected | a Haiku probe in a subagent of the desktop session loaded `lattice:refactor-safely`, `coding-skills:module-depth`, `deep-refactor:deep-refactor` and `design:design-critique` with no error. They come from the PO's synced claude.ai plugins |
| 2 | a session outside the desktop app (`claude --bg`, `claude -p`) does not load the synced plugins, so those skills are missing there | build, from row 1 | acted | `spark-agent-basics` says: if a skill does not load, say so in the report and carry on without it |
| 3 | nothing says that a subagent's `tools` list without `ToolSearch` gets its MCP tools as deferred names | refuter | raised | two Haiku probes saw deferred names; `ToolSearch` costs nothing where tools load up front. P1906 #2732's PR proves that its agents call Graphify, and this PR carries that card with it. Put as a comment on P1906: https://github.com/xmejkal/spark/issues/2732#issuecomment-7615800688 |
