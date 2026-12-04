# P1575: the App's OperationRunner: rows

Card: [P1575 #2238](https://github.com/xmejkal/spark/issues/2238). The plan had a plan check (the refuter on Opus) and the
small council on the PO's night delegation (his to change). This file holds the acted, raised and rejected findings of that
check and of the build. 2026-12-04.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the runner needs a real caller, so edit-layout-preview (P1491) goes first and the runner is proven on its answer | refuter | acted | P1491 merged first; a test runs the real bridge over a fake host and draws the preview's answer with `sceneOf` (`operation_runner.test.ts`) |
| 2 | the spec says a host rejects an App's `tools/call` for a tool without `app` in its visibility, and `edit-layout` is `["model"]` | refuter | acted | a host refusal is a `refused` result that reaches the caller (a test with `edit-layout`); the preview has no visibility limit |
| 3 | drop routing `notifications/tools/list_changed` to `onChanged`: it says the tool list changed, not a record | council | acted | the bridge ignores it as before; `onChanged` stays on the interface and no runner fires it (P1579 #2242) |
| 4 | a refused call counts for that call only; `available()` reads only `serverTools` | council | acted | `hostCan` and `available()` test; the bridge test asks again after a refusal. A JSON-RPC refusal (`refused: true`) and an `isError` envelope (`refused: false` with the finding) stay apart |
| 5 | one private safe request serves `ask` and `callTool` | council | acted | `safe()` in `mcp_app_bridge.ts`; `ask` and `callTool` have no try/catch of their own |
| 6 | the host refusal's words come from a shell `data-` attribute, as `data-failed` does | council | raised | to P1577 #2240: `RunResult.refused` carries no words, the button's shell does |
| 7 | `buttonMode` moves to P1577, because the pick's Tell Claude button runs no Operation | council | acted | not built here; the fallback is tested as a fact: a host with no `serverTools` still takes `ui/message` and `ui/update-model-context` |
| 8 | one name for one check: `available()` | council | acted | no `canRun` on the interface (the Fake's field is the test's switch) |
| 9 | the viewer reads edit-layout-preview's answer and the preview joins `APP_FOR` and `APP_SAYS` | P1491 review | acted | `sceneOf` takes `data.scene` of an `edit-layout` answer; `calls.py`, the servers' README and `layout.md` say so; the P1491 tests that pinned "no App yet" now pin the App (old assertions: `assertNotIn("_meta", tool)`, `len(texts) == 1`, `APP_FOR == ["show-layout"]`, `APP_SAYS == ["show-layout"]`; new: the viewer's link, two texts, both names) |
| 10 | a P1491 mutation row named the old APP_FOR line and two renamed tests | build | acted | the row moved to `p1575-operation-runner.json` with its new test name; the other row follows its renamed test |
| 11 | whether Claude Desktop announces `serverTools` to a local stdio App, and takes a `tools/call` from it, is unverified | plan | raised | the PO's try in Claude Desktop (the PR says so); no button depends on it until P1577 |
| 12 | the TypeScript logic has no `tools/mutate.py` rows (the tool runs Python tests) | build | raised | hand-run in the PR: eight mutations of `mcp_app_bridge.ts`, `operation_runner.ts` and `scene.ts`, each KILLED by `bun test`; a card for TypeScript rows is for the PO to file |
| 13 | a scene picture with `onerror` posted `tools/call edit-layout` to the host (the refuter reproduced it) | review | acted | `unsafeIn` in `viewer.ts` refuses a script, a foreignObject, an `on...` attribute, a `javascript:` link and an animation that sets an event attribute; the words are the shell's `data-unsafe`; six hand-run mutations KILLED. Not run in a real browser by me; the refuter's Chromium run is the check |
| 14 | a refused preview looked like a good one | review | acted | `isRefusedMove` in `app.ts` shows the finding's words; `calls.py` says the viewer's sentence only for a preview with status ok |
| 15 | the runner may be handed any tool name | review | acted | the constructor's allow-list; `run("edit-layout")` never reaches the bridge (test). A tool that ran and failed stays `refused: false`, `finding: null` |
| 16 | #2239 (P1576) is folded into this PR | council | acted | the PR body closes both |
