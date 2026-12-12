# P1943: --http and --online serve one project, named by --project, as --web does: rows

Card: [P1943 #2772](https://github.com/xmejkal/spark/issues/2772), an expedite fix. Plan council: the architecture lens on Opus and the
refuter on Opus. This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a project place that is not the start's project must get the one refusal before the base's rules, which look at the folder | refuter | acted | `OneProjectRunPolicy.why_not` checks the project places first when every path of the call is absolute; a relative path is refused by the base's first check, which reads no folder, so decision 15's test holds unchanged; `HttpOneProjectTest` sends an outside folder with and without requirements.json and gets the same sentence and fix |
| 2 | a missing or relative `project` must get a fix that names no folder | lens, refuter | acted | `OneProjectRunPolicy._fix_for` gives `OTHER_PROJECT_FIX % "project"`, on `--web` too; a test and a mutation row pin it |
| 3 | `--retarget` moves only a row's `file`, so P1942's rows 1 and 2 need their `find`, `replace` and `name` edited by hand | refuter | acted | both rows edited, row 4's name says `HttpPolicy`; `tools/mutate.py --anchors` passes |
| 4 | the plan's new mutation row 3 is the same mutant as P1942's row 2 | refuter | acted | dropped; the listing test is renamed `test_tools_list_over_http_is_the_one_project_s_list_with_deploy_as_its_dry_run`, and P1942 row 2's name with it |
| 5 | a start through `run_without_a_token` exits 2 with "no token" past the project check, not 1 | lens, refuter | acted | the start test and its mutation row assert the `NOT_LISTED` line for `--online` and that "no token" is absent |
| 6 | the test of a host that is not loopback starts `--http` with no `--project` | refuter | acted | the `OneProject` check runs after `settings.refusal()`, so that test is unchanged |
| 7 | `LocalServerRunPolicy` in the core is a second one-project policy that no frontend uses | lens, refuter | raised | left as it is in this PR (its rules refuse every path and need a yes for every write); Filed as P1988 #2825 |
| 8 | `list-projects`' summary said a name works as `project` in every other tool, which a one-project start does not take | refuter | acted | the summary says a name works where a call names its project; the design basis and the web listing fixture are written again from it |
| 9 | the fifth start message, the store's error, still said `--web` | lens | acted | `OneProject.refusal` gives every message with the start's own flag |
| 10 | the `--project` rule should read as "refused unless --web, --http or --online" | lens | acted | `main` says "--project is refused unless --web, --http or --online" |
| 11 | over a one-project start `flash-image` lists no `output` or `files`, which the server fills | lens | acted | the README's `flash-image` paragraph says so |
| 12 | step 1's reason for the order of `listed_schema` was wrong | lens | acted | no reason is given; the web listing fixture is unchanged by step 1 |
| 13 | a list place's first item is always the server's on a one-project start, so a call cannot put another project there | build | acted | the write test names another project through `edit-layout`'s `project`; `needs-set` with another folder first is refused by its type, and that project's tree stays |
| 14 | the HTTP round trip calls `show-layout` on the golden project | build | acted | the class starts `--http --project` on the golden project, listed in its scratch store, so that test is unchanged |
| 15 | an HTTP start could answer `list-projects` with its one project alone | plan, review | acted | over one project, the tools read and list only that project: the one-project policy's `store_view` holds `project_view.only_project` over each call, so `list-projects` and every reader of `drawer.linkable` (drawer, match and pick through `PickPlan`, offer, requirements, drawer-set, record_path's link check) see the start's project alone; stdio and the CLI read every listed project, and the list's writers still read the whole list; `ProjectsInViewTest` and five mutation rows pin it |
| 16 | row 7 is raised but names no destination | review | acted | it names P1988 #2825 |
| 17 | `list-projects`' summary held a host word | review | acted | the summary names no host; the design basis and the web listing fixture are written again by `tools/design_basis.py --write` and `tests/test_screens_contract.py --write` |
| 18 | the README's refusal of `project` that names a checkout folder holds over stdio only | review | acted | the sentence starts "Over stdio" |
| 19 | `WebPolicy` and `HttpPolicy` both pass the HTTP dry-only map with nothing to tie them | review | acted | a comment on each `__call__` names the other |
| 20 | the HTTP listing test took its expected value from `calls.listed(calls.HttpPolicy(...))`, the code under test | review | acted | each tool over HTTP equals stdio's less the places the server fills (the project places, and flash-image's `output` and, when the project has `firmware/`, `files`); a list place loses its first item; the P1942 deploy and the no-`project` assertions stay |
| 21 | a comment and two mutation row names said more than the fix | review | acted | they name the fix only; `tools/mutate.py --anchors` passes |
| 22 | commands.md said `/spark:online` serves spark's tools on this machine | review | acted | it says one project, named by `--project` |
| 23 | row 15's reason was wrong: `drawer-set` reads every listed project's records through `drawer.linkable()`, and `list-projects` gives every project | review | acted | the reason is corrected, and row 15 is acted in this PR |
| 24 | the records area's module list in `test_architecture` missed the new `project_view` | refuter, round 2 | acted | `project_view` is in `TheRecordsAreaTest.MODULES` |
| 25 | the HTTP listing test compared `properties` only, never `required` | refuter, round 2 | acted | each tool's `required` over HTTP equals stdio's less the places the server fills |
| 26 | the README said a drawer's link reads no record of another listed project, but a shelf copy in the store still links | refuter, round 2 | acted | the README says "except a shelf copy in the store"; the shelf is a store layer, so it stays |
| 27 | `record_path`'s shelf lookup and `orphan_home` read the whole project list | refuter, round 2 | rejected | no served Operation reaches the shelf lookup (fact-set over HTTP is refused `not_served`), and `orphan_home` only checks which listed project holds a file and writes the shelf; narrowing it would adopt another project's copy |
| 28 | the view is set in the server's `calls.result_of`, not in the core's runner, so `LocalServerRunPolicy` does not get it | refuter, round 2 | raised | a comment on P1988 #2825, the card that joins the two policies |
