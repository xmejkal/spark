# P671 #899: one refusal, one exit code, and a note goes to stderr: PR 1 (the core frontend) rows

Card: [P671 #899](https://github.com/xmejkal/spark/issues/899). The plan council (a lens on the everyday model and the refuter on Opus) of 2026-12-13. PR 1 builds parts 3 and 4 (P913, P1177); PR 2 (parts 1 and 2) follows it. This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `init_project.py --replies <missing>` exits 2 with no line, because `project_init.py` loads the file inside `run` | plan refuter (A1) | acted | `_name` returns `refused_answer`; a test in `test_init_project.py` |
| 2 | the cites moved after P1909: the lock form, `_guarded_result`, `_refusal_line` | plan lens | acted | the builder gets its own `try` in `_guarded_result`; the lock docstring and the patterns paragraph are untouched |
| 3 | PR 1 and PR 2 both edit the stderr section of `agents.md` | plan lens | acted | PR 1 writes one sentence for both: a refusal before the run and a note go to stderr in both modes |
| 4 | `research.py --replies <missing> --json` already prints the line on stderr, so the text-only claim is wrong | plan refuter | acted | `test_research.py` now asserts the line on stderr and an empty stdout; research's own copy of the line is deleted |
| 5 | the needs_person Next line must not say "then Claude runs it": the step is the person's | plan lens | acted | `PERSON_FIRST_MESSAGE = " you first, as its why says."` |
| 6 | `stopped_by` must not go around the stage table (P852) | plan refuter | raised | PR 2, step 2.2 |
| 7 | `json.md` says exit 2 for the pin refusals, which becomes false | plan lens | raised | PR 2 docs |
| 8 | a flow test and a golden for a pin conflict | plan lens | raised | PR 2, step 2.2 |
| 9 | the doc budgets are full (agents.md, json.md, patterns-and-names.md) | plan lens | acted | edited in place; `check_docs.py` passes |
| 10 | `ToolError` is not a SparkError and is raised inside `run`; MCP `isError` turns false for the pin refusals | plan refuter | raised | PR 2 note (not checked in PR 1) |
| 11 | `agents.md:131` and `:141` ("answer 2 instead of crashing") should change | plan lens 4 | rejected | they are about an input that cannot be loaded, and stay true |
| 12 | `research.py --replies <missing> --json` "text mode only" | plan lens | rejected | reproduced on stderr in both modes |
