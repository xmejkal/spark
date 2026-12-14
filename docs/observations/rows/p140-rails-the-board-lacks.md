# P117 #51 PR 2: P140 rails the board lacks, and the PO's broken-board-file decision rows

Card: [P117 #51](https://github.com/xmejkal/spark/issues/51) (P140 merged in from #74). The plan council and the PR review (each a lens on the everyday model and the refuter on Opus) of 2026-12-14. This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `rail_span_volts` also counts a rail of another board, so the remote hears that SERVO has no voltage | plan lens, plan refuter | acted | the span counts only rails that are nets of the board; the remote test asserts no SERVO or TRACTION line but the note |
| 2 | a filter of the rails in `run()` gives a false `rails-not-stated` and drops `resistor_currents` | plan refuter | acted | no filter in `run()`; the trace rule and the span rule each skip a rail that is no net |
| 3 | `not-examined` reads as "no rule reads the signal", and a typo looks like another board's rail | plan lens | acted | the note lists the board's nets and says names are case-sensitive; the severity's comment and words.md name the case |
| 4 | a mutation to needs-measurement survives, because both land in `unmeasured` | plan lens | acted | the unit tests assert severity `not-examined` |
| 5 | `net_names` misses a rail with copper | plan refuter, PR refuter | rejected | both `narrowest_by_net` and `net_names` read the source_net names (netlist.py:84, physics_board.py:52) |
| 6 | P732 #1002 shares the cause | plan refuter | rejected | #1002 is a rail of the wrong shape in the rules file; it stays its own card |
| 7 | four P1325 tests change, not three, and a broken file also refuses a run with `--boards` | plan refuter | acted | four tests name the PO's decision; a test with `--boards`; json.md says it |
| 8 | the build-refused test pins no code | PR lens | acted | it asserts `requirements_field_wrong` |
| 9 | json.md's "not resolved" line can no longer be reached | PR lens | rejected | a board with no record, or no board chosen, still gets it (`discover_boards`, the empty-folder run of 2026-12-14) |
| 10 | `boards()` reads the requirements files twice per run | PR lens | rejected | dropped because the files are small JSON and no slow run was seen; one caller each, the refusal and the notes |
| 11 | no mutation row swaps `board_refusal() or empty_refusal(...)` | PR lens | rejected | no folder reaches both: a folder with a requirements file is never empty, so the order cannot be seen |
| 12 | a project's broken requirements.json also refuses its sub-folder, and a broken active.json refuses only when no requirements.json names the board; the docs did not say so | PR refuter | acted | json.md and the `--project` help say both |
| 13 | a rail that is no net now always adds a line | PR refuter | rejected | such a rail gave a line before too: "no maximum current stated" or "no routed trace" |
