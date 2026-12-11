# P1939: the MCP server refuses init-project on a folder that is not listed: rows

Card: [P1939 #2768](https://github.com/xmejkal/spark/issues/2768), an expedite security fix. Plan council: one lens on
Sonnet and the refuter on Opus. This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the plan cited the docstring for the dry run's git calls | refuter | acted | the calls are `project_init.py` `IgnoreList.write` (`git ls-files`) and `write_brief` (`held_as_is`); the plan's council section names them |
| 2 | `docs/guide/agents/scripts.md` lists `init-project` as served with no word on the projects list | refuter | acted | it says the folder must be on the store's projects list, its dry run too, and names the terminal line |
| 3 | `docs/mcp.md` says `init-project` is the way a folder joins the list | build | acted | it says that a folder joins in the person's own terminal |
| 4 | the bench test must list its copy before it takes the tree snapshot | lens, refuter | acted | `store.add_project(project)` comes before `before = tree_of(...)`; the test's premise changed (a listed copy), and its assertions are the same |
| 5 | the new test must cover a missing `dry_run` and say the folder stays unlisted | lens | acted | three calls (`true`, `false`, absent); after each, `store.find_listed_name` is None |
| 6 | "git reads the folder's config" is stronger than what was checked | lens | acted | the code comment and the docs say "can read" |
| 7 | a listed project typed in another letter case is refused on macOS, and an agent that follows `show-flow`'s init step on an unlisted folder is refused | refuter | acted | named in the PR as what a person loses; the terminal line is the fix in each refusal |
| 8 | over stdio a new project now starts with a line in the person's own terminal | lens | acted | named in the PR as the trade-off (open choice 3, one policy for every transport) |
| 9 | a further rule for served writes | lens, refuter | raised | a comment on P1941 #2770 (every writing Operation names its project); the detail is in the private advisory |
| 10 | `runs_project_code` for git stretches the word "code" | lens | rejected | the docstring names git and its config, and one flag keeps one guard; a new flag would be a second word for the same refusal |
| 11 | row 9 named open gaps in a public file | final refuter (must-fix) | acted | row 9 names only the rule and its card |
