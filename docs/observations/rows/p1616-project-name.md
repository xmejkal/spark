# P1616: the project's name: rows

Card: [P1616 #2293](https://github.com/xmejkal/spark/issues/2293). Built in the PO's strictest smallest-change mode. This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | "init asks if the name is missing" would make every plain `init` exit 2: 61 existing init tests run a plain init and expect exit 0 or 1 | build | acted | init asks only with `--ask-name` or `--replies`; a plain run asks nothing, as before. The PO may want the plain run to ask: that changes those tests, so it is his word first |
| 2 | adding `name: null` to PROJECT_TEMPLATE changes the count of unanswered fields that 6 existing tests pin | build | acted | the template is unchanged; `name` is a field `--answers` accepts, and it is no null field to list |
| 3 | ASKS in init's effects breaks the catalogue test that pins `("reads", "runs", "writes")` | build | acted | init reads the `--replies` file itself (`RepliesStore.load`) and asks no terminal |
| 4 | a live terminal could ask the name | build | raised | dropped because the card says needs_reply and the replies file; a terminal ask is a later card if the PO wants it |
| 5 | `data.open` is new in init's envelope, so two golden files gain `"open":[]` | build | acted | `tests/golden-design/init-project-ok*.json` written with `SPARK_ACCEPT=init-project`; the diff is that key alone |
| 6 | the scene's fingerprint must change with the name, else a held scene shows the old title as current | build | acted | `.spark/project.json` is a fingerprint input; the three screens fixtures changed only in `fingerprint` |
| 7 | the title is built in `show_layout.plan_and_scene`, so a perfboard (no title yet) is untouched and a later title gets the name too | build | acted | one place, no per-kind code |
| 8 | a blank, untrimmed or multi-line name reached the title as "Breadboard ·    " | lens | acted | fixed: `brief._name` collapses whitespace, gives None for a blank name and caps it at 60 characters; one test |
| 9 | a name of 5000 characters or with a newline went straight into the title | lens | acted | fixed with row 8 |
| 10 | `--replies` is ignored in silence on a dry run or when a name already exists | lens | rejected | dropped because "ask once" is the plan's rule and a dry run writes nothing |
| 11 | json.md did not list init's new `open` key | lens | acted | fixed: the line names `open` |
| 12 | the "the terminal" fallback in init's write_brief call was dead code | lens | acted | fixed: removed |
| 13 | the next step of an `--ask-name` run kept only `--project` and `--replies`, so the name reply wrote a brief with no goal, no must lines and no board | refuter | acted | fixed: the next step is `yes_argv` plus `--replies`; a test runs the next step and reads the goal back |
| 14 | the text view of an `--ask-name` run printed nothing, so a person never saw the question | refuter | acted | fixed: the result's lines are the question and its fix; a test reads stdout |
| 15 | `--help`'s exit codes did not name the open name question | refuter | acted | fixed: exit 2 names `--ask-name` and `needs_reply` |
| 16 | nothing in `/spark:idea` or `/spark:init` asked for the name, so the card's "init asks once" was reachable only by hand | refuter | acted | fixed: `/spark:idea` asks the name with the goal and writes it in the answers; `/spark:init` says how, and `--ask-name` stays for runs with no conversation |
| 17 | a held preview could go stale or a Keep be refused after a goal edit, because the whole brief is in the fingerprint | refuter | rejected | dropped because the fingerprint is read only by show-layout's `--seen` shortcut, so an edit costs one re-plan; layout.md now says the whole brief is in it |
