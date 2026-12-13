# P2069: the release guard reads milestones and refuses a release tag while a map refactor card is open: rows

Card: [P2069 #2933](https://github.com/xmejkal/spark/issues/2933). The plan (two council rounds and the PO's two answers on #2918), then PR A, the build. PR B (`scrum/` and GLOSSARY) is the PO's to merge. This file holds the acted, raised and rejected findings only. 2026-12-13.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the gate sentence keeps "no slice" while a milestone also fixes it | plan lens | acted | the sentence says "on no slice or milestone of the story map", with the assertions that quote it |
| 2 | "v0.12" must not match "v0.12.1" | plan lens, spark-coordinator | acted | an exact match of the milestone's first word; `--tag v9.9.9` names no release |
| 3 | GLOSSARY in PR A and the other renames in PR B: one word, two meanings between the merges | plan lens | acted | the GLOSSARY change is in PR B |
| 4 | the board's slices disagree with the map's releases, and two slices share each of v0.11 and v0.12 | plan refuter | acted | the guard reads milestones only, with rule (b): any open map card on no milestone refuses every tag. spark-coordinator made the milestones and placed the 14 map cards (delegated, the PO's to change) |
| 5 | the hook loop lets `gh` read its stdin, so a second pushed tag is not checked | plan refuter | acted | `</dev/null`, a two-tag hook test, mutation row 17 |
| 6 | the status view reads only the Slice, so a card on a milestone alone shows in no release line | plan refuter | raised | [P2072 #2937](https://github.com/xmejkal/spark/issues/2937) |
| 7 | a letter release's real tag (v0.13.0) matches no "v0.13a" milestone | plan refuter, round 2 | acted | the PO, "Number in run order": each milestone's first word is its exact tag; spark-coordinator renamed them |
| 8 | a later tag passes while an earlier release's map card is open | plan refuter, round 2 | acted | the PO, "Yes, refuse": rule (a) reads every earlier milestone by version sort; `--tag v0.12.0` names the open v0.11.1 and v0.11.3 cards |
| 9 | `gh release create` makes a tag with no push, so the hook never runs | plan refuter, round 2 | raised | PR B: DoD item 10 says to run `check_backlog.py --tag` before `gh release create` |
| 10 | a new map card with no milestone stops every tag | plan refuter, round 2 | rejected | by design, rule (b); a risk in the plan |
| 11 | five rows of `p102a-check-backlog.json` and `p146-process.json` lost their anchors | the build | acted | their `find` follows the new text with the same defect; each planted row is killed |
| 12 | a milestone whose first word is not a version is sorted last, so a map card on it never refuses | the build, the PR lens, the PR refuter (A) | acted | spark-coordinator agreed: such a card counts as a card on no milestone (rule b) and stops every tag; a test and mutation row 18 |
| 13 | `--tag ""` is falsy, so it ran the plain gate | PR lens | acted | `if args.tag is not None`; an empty tag names no release (a test of `tag_problems`). No test drives `main` here, because `main` reads the live board |
| 14 | the help says the gate "takes no arguments" one line above `--tag` | PR lens, PR refuter (D) | acted | "with no arguments" for check_commit's run, and the parser's docstring names `--tag` |
| 15 | "release" names both a tag and a slice | PR lens | rejected | the help calls `vX.Y.Z` a release tag, and the new text always says "milestone" for the board's object |
| 16 | a map card the board does not hold is never checked, so the tag passes | PR refuter (B) | acted | it refuses the tag with a sentence: put the card back on the board, or tick its line in the map when it is done. MAP_LINE now reads only lines not ticked. A test, mutation rows 19 and 20 |
| 17 | which releases exist is read from board cards only, so a release whose cards were all archived names no release | PR refuter (C) | rejected | the board's auto-archive workflow is off ("Item closed" closes, nothing archives), and the case fails closed with its sentence, so no tag slips through |
| 18 | a pushed tag such as `v-test` stops the whole push | PR refuter (E) | rejected | by design: a `v*` tag that names no release waits |
| 19 | `docs/guide/developing.md` grew to 388 lines, over its budget of 379 | the push hook (test_docs) | acted | the `--tag` paragraph became a pointer to `--help`, which holds the rules and now the `gh release create` note; the page is 379 lines |
