# P1302: spark's viewer as an MCP App in Claude Desktop, slice A3: rows

Card: [P1302 #1872](https://github.com/xmejkal/spark/issues/1872), slice A3 of P1438 #2060. The plan had a plan council:
the everyday lens on Sonnet, the architecture lens on Opus and the refuter on Opus. This file holds the acted, raised and
rejected findings of that council and of the build. 2026-11-30.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a skipped round-trip test passes green in the hook (`measure` counts exit 0) | refuter | acted | `check_commit.mcp_refusal`, wired into `gate` beside `screens_refusal`, tested as those are; the round trip is a stdlib JSON-RPC client over the store's venv |
| 2 | one call only: the text without `data.svg` for Claude, the whole envelope as `structuredContent` for the App | refuter, lens | acted | `calls.result_of`; the App's `bridge.run` and `svgRequest` are gone |
| 3 | keyboard focus and `ui/update-model-context` are not in the Done-when | lens | acted | cut from A3; the bridge has no `run` and no `context` |
| 4 | the tool list is `runner.describe()` rows, with only the hints and `_meta` added | architecture | acted | `calls.listed()`; a test compares the description with `summary_of(ShowLayout)` |
| 5 | the effect words are the core's | architecture | acted | `tools.py` imports `READS`, `DELETES`, `FETCHES` from `spark.core.operation` |
| 6 | the reporter writes to stderr, and stdout carries protocol frames only | architecture | acted | `TerminalReporter(sys.stderr)`; a round-trip test parses every stdout line as a frame; the envelope's tool name is `TOOL` in `calls.py` |
| 7 | `_meta.ui.resourceUri` from a one-entry map beside `ALLOW` | architecture | acted | `APP_FOR` |
| 8 | a call with no project is refused with a fix, never a read of the working folder | architecture | acted | `calls.result_of`, a test that changes into a golden project and calls with no project |
| 9 | `RunPolicy(privacy_for=paths_privacy)` now; `__main__` calls `app_html` only | architecture | acted | `calls.runner`, `__main__.read_resource`. No test isolates the policy's mask: `show-layout`'s own `privacy_for` masks the same paths, so a mutation row on it would survive, and none is written |
| 10 | the equality test drops `tool` | refuter | acted | `without_tool` also drops the empty `notes` and `assumptions`, which `full_envelope` always holds and the CLI's `--json` leaves out (its docstring says so); the other keys are equal |
| 11 | a "when it fails" table, and the App shows the finding when `is_error` | lens | acted | `servers/mcp/README.md`; `findingWords` in `screens/src/envelope.ts`. A store problem is not reproduced: show-layout on the golden projects never reads the store |
| 12 | `servers/mcp/setup.sh` makes the venv and prints the entry, and edits no config | lens | acted | `SetupTest` runs it against a fake store |
| 13 | the tests import `calls` by its stem, so `near_tests` finds them | lens, refuter | acted | `mutate --anchors` passes on 10 rows |
| 14 | no `map.py` step; AGENTS.md names `screens/` and `servers/`; one names row | lens | acted | AGENTS.md, `patterns-and-names.md`. `map.py --write` is not run |
| 15 | the AGENTS.md fact line "the CLI is the only frontend today" changes, the principles bullet stays | delegated by spark-main | acted | the PO may change it |
| 16 | the PO's step: his yes before the Desktop config changes, then his look | plan | raised | the PR's last section; no file outside the worktree was edited |
| 17 | the venv path: `store.home()` is a scratch store in every unittest process, so the test could never find the venv | build | acted | `check_commit.mcp_python` is the default store's (`store.default_store()`), the one `setup.sh` fills |
| 18 | bun's bundle comments name each source by its path from the cwd, so a rebuild from the repo root gave other bytes | build | acted | `build_app.ts` changes into `screens/` first; the rebuild test runs from the root |
| 19 | keyboard focus (Tab names the part) is not in A3 | lens | raised | a card under P1438 after release B, for spark-main to file |
| 20 | the Desktop host may keep `structuredContent` in Claude's context, or not draw in the Chat tab | plan, risks 1 to 3 | raised | the PO's checklist; unchecked until he looks |
