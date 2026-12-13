# P671 #899: one refusal, one exit code, and a note goes to stderr: PR 1 (the core frontend) and PR 2 (the design area) rows

Card: [P671 #899](https://github.com/xmejkal/spark/issues/899). The plan council (a lens on the everyday model and the refuter on Opus) of 2026-12-13. PR 1 builds parts 3 and 4 (P913, P1177); PR 2 (parts 1 and 2) follows it. This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `init_project.py --replies <missing>` exits 2 with no line, because `project_init.py` loads the file inside `run` | plan refuter (A1) | acted | `_name` returns `refused_answer`; a test in `test_init_project.py` |
| 2 | `_guarded_result` already holds the refusal form for EACCES (`cli.py:241`): reuse it for the builder, not a new form | plan lens | acted | the builder gets its own `try` in `_guarded_result` and says `refusal_line`; the lock docstring and the patterns paragraph that P1909 changed are untouched |
| 3 | PR 1 and PR 2 both edit the stderr section of `agents.md` | plan lens | acted | PR 1 writes the sentence for a refusal before the run; PR 2 adds the note to it and merges after PR 1 |
| 4 | `research.py --replies <missing> --json` already prints the line on stderr, so the text-only claim is wrong | plan refuter | acted | `test_research.py` now asserts the line on stderr and an empty stdout; research's own copy of the line is deleted |
| 5 | the needs_person Next line must not say "then Claude runs it": the step is the person's | plan lens | acted | `PERSON_FIRST_MESSAGE = " you first, as its why says."` |
| 6 | `stopped_by` must not go around the stage table (P852) | plan refuter | acted | `DESIGN_PROBLEM` is a PROBLEMS ending of the schematic stage; `stopped_by` picks it by the error's status, `ENDS_AS` and the help table follow; `test_stages` pins it |
| 7 | `json.md` says exit 2 for the pin refusals, which becomes false | plan lens | acted | the json.md bullet says problems, exit 1, and lists the nine codes; agents.md says it under the outcomes table; how-it-works.md is regenerated |
| 8 | a flow test and a golden for a pin conflict | plan lens | acted | `test_flow` pins a build record with a schematic stage of `problems` (it passes on the old flow too: the flow reads statuses as they stand); two new goldens, `emit-board-problems-pin-taken.txt` and `check-spine-problems-pin-taken.txt`; no old golden moved |
| 9 | the doc budgets are full (agents.md, json.md, patterns-and-names.md) | plan lens | acted | edited in place; `check_docs.py` passes |
| 10 | `ToolError` is not a SparkError and is raised inside `run`; MCP `isError` turns false for the pin refusals | plan refuter | acted | named in the PR text for the PO: `_is_error` is true only on could-not-run, so `build-board` answers `problems` with `isError` false for a pin conflict |
| 11 | `agents.md:131` and `:141` ("answer 2 instead of crashing") should change | plan lens 4 | rejected | they are about an input that cannot be loaded, and stay true |
| 12 | `research.py --replies <missing> --json` "text mode only" | plan lens | rejected | reproduced on main: on stdout in text, on stderr with `--json`; after PR 1 the core says it on stderr in both |
| 13 | `init_project.py --replies <missing>` says the raw sentence only, with no code or fix, though the docs say the fix | review lens | acted | its line is the core's form, `<sentence> (bad_argument); fix: <fix>`; the test asserts one line with both |
| 14 | the needs_person test asserted the constant against its own literal | review lens | acted | the test asserts the literal line in the text view |
| 15 | the early return added an empty `added` to the line | review lens | acted | the line alone |
| 16 | init's line shows the real home path while its envelope masks it, and copies the core's line by hand | review refuter | acted | `refusal_line` moved to `core/errors.py`, public; the core and init call it, and the run's Privacy masks it |
| 17 | init's text mode and a replies file that is not JSON have no test | review refuter | acted | the init test runs both files in text and `--json` |
| 18 | the agents.md sentence named every refusal before the run, but an argparse refusal says nothing on stderr with `--json` | review refuter | acted | the sentence names the replies file and the lock |
| 19 | the library note was on stdout before a refusal and lost under `--json` | plan (P673) | acted | the note is a diagnostics line of the result, on stderr in both modes; the old test that pinned it on stdout changed on purpose |
| 20 | all nine `ImpossibleError` codes exit 1 in the three scripts (the PO, 2026-12-13) | the PO | acted | `ImpossibleError.status = PROBLEMS`, read by `RefusedInputError`, `emit_board.py`, the build stage and `assign_pins` |
