# P1839: the automatic browser walk in the push gate: rows

Card: [P1839 #2630](https://github.com/xmejkal/spark/issues/2630). The plan is the plan writer's (Opus), and rows 1 to 5 are the
refuter's fixes (Opus), which override the plan's text. Rows 6 to 9 are the build's. This file holds the acted and confirmed
findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `WALKED` must also name `boards/`, `parts/`, `chips/` and `tools/circuit-to-wokwi/`, which the build reads | refuter | acted | `browser_walk.WALKED` names them; `NeedsWalkTest` walks a file of each, and a mutation row drops `boards/` |
| 2 | a branch's walk must not count before its merge | refuter | acted | each record line has a `commit` key and a note that starts with it; P1838's `last_walks` skips a line whose commit is not on origin/main, and `RecordTest` reads the lines back through it; the writer does not filter |
| 3 | the PO's own walk needs a writer | refuter | acted | `python3 tools/browser_walk.py record PHASE passed --by NAME`; the line has no commit, so it always counts (`RecordTest`) |
| 4 | the server must not outlive a killed walk | refuter | acted | `exits_on_signals` turns SIGTERM and SIGHUP into `SystemExit`; `SignalsTest` and a mutation row for SIGHUP |
| 5 | a walk that could not run writes no record line | refuter | acted | `record` writes nothing for a result with no phase; the gate's exit 2 line says "no walk line is kept" |
| 6 | the older button-light `light.py` (no console read) passes "2 of 2 imported, 2 pin names" | plan, "not checked" | closed | the first walk by hand passed all 9 steps, and the slow test's planted `STATUS_LEDX` failed the firmware step |
| 7 | no step needs another venv or the whole `downloads` folder | plan, "not checked" | closed | the walk ran with one copied `.bin` and the MCP venv's Python run by its path |
| 8 | P1838's reader keeps only the four keys, so a test cannot read the note back through it | build | acted | `RecordTest` reads the file itself for the commit and the note, and the reader for the step, result and by |
| 9 | the gate imports `browser_walk`, which needs `check_commit.lend_node_modules` | build | acted | `browser_walk.walk` imports `check_commit` inside the function, so no import cycle |
