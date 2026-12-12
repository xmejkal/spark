# P1900 #2723: the quick answer at the pick (`--pick … --owned N` and the "Do you own …?" box): rows

The plan, its two refuters, the architecture lens and the UX lens are in the PO's plans folder; the PO approved the frame
ViewerWebNeedsQuickAnswerP1900Proposed on 2026-12-11. This file holds the acted, raised and rejected findings only. Rows 1 to 4
are the builder's; the PR's review (the refuter, the lens and the architecture lens) adds the rest.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | "I have this part now" on every card with `to_get` would pick a part that another need keeps to get for the selected need | build, the look in the browser | acted | fixed: the button shows only on the card the selected need picks (`picked_for`); a needs_view test and a mutation row pin it |
| 2 | `reserved` read `change["now"]["used_in"]` of every change, so an owned change with no hold change would raise | second refuter, must 1 | acted | fixed: `reserved` and `released` read the hold changes before `OwnedPick.merge`; the p97-picks-detail row is re-anchored on `holds` |
| 3 | `LINE_BARE` and its record-less tally test | UX lens fix 5 | rejected | dropped because the UX lens took "Spark has a record of each" out of the line, so `LINE` and `LINE_BARE` are one sentence; mutation row 14 goes with it |
| 4 | the yes-card says "Adds to your drawer: LABEL × N" in place of "Now" | UX lens fix 3 (should) | raised | not built: the words would need a new Python key on the pick's preview; card [P1978](https://github.com/xmejkal/spark/issues/2814), with the lens's Keep label |
| 5 | `--owned` kept the need's other picks, so "I have it" gave `[x-soil, x-other]` where "I will order it" gave `[x-other]`; the plan's refuter-7 row was wrong: a plain pick drops the other picks too | the PR's refuter, point 1 (CONFIRMED); architecture lens 3 | acted | fixed: `OwnedPick.plan` gives the pairs as given; test 10 compares with the plain pick; row 8 now adds the other picks back and is killed |
| 6 | the count rule "1 or more" is in TypeScript and in Python | architecture lens 6 | raised | card [P1979](https://github.com/xmejkal/spark/issues/2815) |
| 7 | the core fit, the dependency direction, no old form left, the callers, the seams | architecture lens, found fine | acted | nothing to change: one `Argument`, one path for the CLI, the MCP server and the screen; flow imports design, never the other way |
| 8 | a bad N is let through | the PR's refuter, point 2 | rejected | 0 and -1 are refused with `bad_argument`, `abc` and `1.5` stop in argparse, a preview writes nothing, two pairs are refused |
| 9 | a second run is not safe, or a part you already own breaks it | the PR's refuter, point 3 | rejected | a retry changes nothing; a part owned at the same N is held with its count; a project's own record is refused (test 8) |
| 10 | the unplanned test edits weaken an assert | the PR's refuter, point 4 | rejected | each adds `"owned": None` or `["owned", "number"]` to an exact-equality assert, which makes it tighter |
| 11 | move_hold's behaviour changed | the PR's refuter, point 5 | rejected | move_hold never calls `build_answer`; only `drawer_after` moved to `drawer` with the same body, one caller (Graphify) |
| 12 | the re-anchored rows mutate something else | the PR's refuter, point 6 | rejected | every anchor present once; p1869 row 0, p829 row 8, p97-picks-detail row 45 and P1900 rows 3, 8, 9, 13 were killed |
| 13 | the card button rule is a bug | the PR's refuter, point 7 | rejected | the button only on the card the need picks follows the plan |
| 14 | public-repo leaks or stale docs | the PR's refuter, point 8 | rejected | no home path or secret in the diff; `check_docs.py` names nothing missing |
| 15 | the to-get line says to press a button on "its card", which Claude cannot do and which shows only once the need is open | the PR's lens, 1 and 2 | acted | fixed: one `to_get.LINE` for the tally, the needs page and the home, "On the needs screen, open the need and press …"; `STATION_LINE` and `line`'s `words` went with it |
| 16 | the question says "own", the box and the refusal "have" | the PR's lens, 4 | acted | fixed: "Say how many you own", and `OWNED_NONE` "--owned takes how many you own, 1 or more: got N" |
| 17 | the CLI's ask line gives only the "I have N" command | the PR's lens, 5 | acted | fixed: `ASK_LINE` adds "on “I will order it”: keep the pick as it is" |
| 18 | the tally names the parts to get, and `to_get.line` runs the picks and the names again | architecture lens 1 | acted | fixed: `to_get.rows(plan)` gives {need, pick, name} once; the tally's `to_get` is those rows, and `line` builds the sentence from them |
| 19 | `pick_notes` builds a fake need only to call `to_get.picks` | architecture lens 2 | acted | fixed: `to_get.unowned(picks, entries)` takes bare picks; `picks` and `pick_notes` both call it; the p1869 row 0 is re-anchored |
| 20 | "after" has two meanings in design | architecture lens 4 | acted | fixed: `drawer.after` is `drawer.applied`; its callers are `owned_pick` and `move_hold`, and no row anchored it |
| 21 | `kept_picks(..., asking)` is a flag that carries a value | architecture lens 5 | acted | fixed: named `ask_for`, the project or None; row 9 is re-anchored |
