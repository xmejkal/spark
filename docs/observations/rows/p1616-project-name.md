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
