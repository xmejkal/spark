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
| 11 | a "when it fails" table, and the App shows the finding when `is_error` | lens | acted | `servers/mcp/README.md`; `findingWords` in `screens/src/envelope.ts`. The README's store-problem row says untested |
| 12 | `servers/mcp/setup.sh` makes the venv and prints the entry, and edits no config | lens | acted | `SetupTest` runs it against a fake store |
| 13 | the tests import `calls` by its stem, so `near_tests` finds them | lens, refuter | acted | `mutate --anchors` passes on 10 rows |
| 14 | AGENTS.md names `screens/` and `servers/`; one names row | lens | acted | AGENTS.md, `patterns-and-names.md`. `map.py --write` ran once, because the near-tests column of the map changed with the new test |
| 15 | the AGENTS.md fact line "the CLI is the only frontend today" changes, the principles bullet stays | delegated by spark-main | acted | the PO may change it |
| 16 | the PO's step: his yes before the Desktop config changes, then his look | plan | raised | the PR's last section; no file outside the worktree was edited |
| 17 | the venv path: `store.home()` is a scratch store in every unittest process, so the test could never find the venv | build | acted | `check_commit.mcp_python` is the default store's (`store.default_store()`), the one `setup.sh` fills |
| 18 | bun's bundle comments name each source by its path from the cwd, so a rebuild from the repo root gave other bytes | build | acted | `build_app.ts` changes into `screens/` first; the rebuild test runs from the root |
| 19 | keyboard focus (Tab names the part) is not in A3 | lens | raised | a card under P1438 after release B, for spark-main to file |
| 20 | the Desktop host may keep `structuredContent` in Claude's context, or not draw in the Chat tab | plan, risks 1 to 3 | raised | the PO's checklist; unchecked until he looks |
| 21 | the store-problem finding of row 11 cannot be reproduced: `show-layout` on the golden projects never reads the store | review, refuter | raised | dropped because it could not be reproduced; the README marks it untested |
| 22 | `tools/call show-layout {"project": "."}` read the server's working folder, and the list still said `"default": "."` and "(default: here)" | refuter | acted | fixed: `McpRunPolicy.why_not` refuses a missing, empty or non-absolute `project`; `listed_schema` drops the default; rows for None, {}, "", "." and a relative path |
| 23 | `resources/list` and `read` named one uri, and an unknown uri answered code 0 | refuter | acted | fixed: both go over `APP_FOR.values()`, the answer carries the uri asked for, an unknown one is -32002 (test and mutation row) |
| 24 | a change to `catalogue_runner.py` or `operation_catalogue.py` chose no server test | refuter | acted | fixed: `story_tests.SERVER_DEPENDENCIES`. `catalogue_runner.py` is in the core, so its change is a quick run, which discovers every test, this one too; the test says so |
| 25 | the manifest held no sha256 of `viewer.html` | refuter | acted | fixed: `bundle` in `viewer.sources.json`, checked by `test_the_bundle_is_the_one_the_manifest_names` |
| 26 | the required project and the forced svg applied to every op in ALLOW, and the refusal built its own envelope beside the runner | architecture | acted | fixed: one `McpRunPolicy(RunPolicy)` (`spark_mcp/policy.py`); the refusal goes through the core's path, so the core masks it |
| 27 | `svg` is preset for the ops in APP_FOR only and hidden from the listed schema | architecture | acted | fixed: `hidden` and `values_for`; a call with `svg: false` still gets the picture, and a test says so |
| 28 | `__main__` listed and read one constant uri | architecture | acted | fixed, as row 23 |
| 29 | `MCP_TEST` repeated the test's name | architecture | acted | fixed: `check_commit.MCP_TEST = story_tests.SERVERS_TEST` |
| 30 | the shared helper for the gate's refusals (venv, bun, node, shell) | architecture | raised | card P1439 #2064; not built here |
| 31 | two owners of the venv path | architecture | acted | fixed: `spark_mcp/venv.py`, which the gate and the test import and `setup.sh` asks with the plain python3 |
| 32 | `TOOL = "spark-mcp"` differs from the server's name `spark` without a word | architecture | acted | fixed: a comment in `calls.py` and a line in the README: the envelope names the frontend |
| 33 | the story-run dependencies of the server were implicit | architecture | acted | fixed, as row 24 |
| 34 | the App ranks problems over unchecked and shows one finding | everyday | acted | fixed: `findingWords` shows every finding in the envelope's order; the two fallback sentences are named as fallbacks in a comment and the README |
| 35 | the README's store-problem row claims what was not tested | everyday | acted | fixed: it says untested |
| 36 | the venv stays in the default store whatever `SPARK_HOME` a Desktop entry sets | everyday | acted | fixed: README |
| 37 | the MCP envelope always carries empty `notes` and `assumptions` | everyday | acted | fixed: README |
| 38 | "needs uv or Python 3.12" is missing before the setup command | everyday | acted | fixed: README |
| 39 | the "no venv" row's Desktop messages are not marked as expected | everyday | acted | fixed: README says they are expected and checked in the PO's step |
| 40 | the lens's seventh point, the README line 45 claim that the project has no default | everyday | acted | fixed: true now, with the policy and its tests |
