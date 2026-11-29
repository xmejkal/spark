# P1393: wave 1 of the frontend epic, a research summary for the PO (2026-11-29)

> **The short version.**
> 1. Three throwaway spikes run today: a viewer mock, a thin MCP server and an MCP App that steps through the breadboard sheet.
> 2. The App drew and stepped in the reference host. Claude Desktop's Chat tab is not yet seen to draw it. That is your check.
> 3. The App's six messages are plain JSON-RPC, so a hand-written bridge of about 100 lines beats the SDK.
> 4. Nothing real can be served before R1 puts the privacy mask into the core run. Then the editor needs P1237's four PRs on main.
> 5. Waiting on you: the look in Claude Desktop, and the spending cap for the LangGraph spike P1398.

Wave 1 is research and proof of concept, as you asked at 12:18 CET. Three draft spikes show that a screen can run
from spark's core through an MCP server, and that it draws in the MCP App reference host. The research found the
messages, the limits and the cost of each choice, and the plan now builds the core parts on main first, so the spikes
stand on real Operations. This page gives what works, what was found, the shape, the plan, the choices the councils
made for you and what waits on you.

## What you asked

The words of the PO on the epic's card, [P1393 #1997](https://github.com/xmejkal/spark/issues/1997), 2026-11-29, 12:18 CET:

> keep on going full auto, mainly I want the research nad mvps and POCs of the architecture and techn for the FE and
> the server, or the MCP, Langchain, etc where it wants interface and the perfboard or beradboard editing tools are
> interactive, one acn do stuff there, wire/solder/place/rotate, etc irl. I'd like to have that working and in th mvp
> it can just say copy pront, or it can already directly tell the BE and it calls claude, etc.. And the MCPApp demo
> would be reat, just as the multiplatform tools all these

At 12:39 CET you answered four questions on the same card. Build P1237's layout parts for main now. One fixture
perfboard is enough. On the local page, Apply writes `.spark/layout-edits.json` after one click, for `edit-layout`
only. You add the ext-apps example to Claude Desktop yourself. Your twelve decisions of the morning are in
[decisions.md](decisions.md).

## What works today

All three are draft PRs that are never merged. Each holds only `servers/` or `screens/`. Nothing under `scripts/`
changed. The push hook passed on the two that report it.

| Spike | What it shows | Tests |
|---|---|---|
| [PR 2010](https://github.com/xmejkal/spark/pull/2010), the viewer mock, [P1395 #1999](https://github.com/xmejkal/spark/issues/1999) | A plain TypeScript page draws spark's own breadboard SVG of the button-and-LED walk. Back, Next and the arrow keys step through the wires. The page says "A mock, no spark call". No framework, no package, no outside address. | 4 tests in `player.test.ts` (counted in the file, not run by me) |
| [PR 2011](https://github.com/xmejkal/spark/pull/2011), the thin MCP server, [P1394 #1998](https://github.com/xmejkal/spark/issues/1998) | A stdio server that serves two Operations, `list-boards` and `needs`, through the official `mcp` SDK. A real stdio client reads the tool list and calls one. | 10 Python tests, all OK |
| [PR 2012](https://github.com/xmejkal/spark/pull/2012), the first MCP App, [P1302 #1872](https://github.com/xmejkal/spark/issues/1872) | One tool, `show-breadboard-mock`, and one built HTML file. The App does the handshake, draws the sheet from the tool's result and steps through it. After each step it sends one line to the model context. | 17 bun tests (13 bridge and viewer, 4 for the built file) and 18 Python tests, all OK |

**How to open each one.** The exact commands are in each PR's text and in `servers/mcp/APP_DEMO.md` on its branch.

- The viewer: build with `bun build screens/src/mock.ts`, serve the folder with `python3 -m http.server 8765 --bind 127.0.0.1`
  and open `http://127.0.0.1:8765/shells/mock.html`.
- The server: make a venv with Python 3.10 or newer, install `mcp==2.3.0`, then add it to Claude Code with
  `claude mcp add --scope local`. Claude Code shows the tool's text. It draws no screen.
- The App: run `bun screens/build_app.ts`, start the server with `--http-port 3011`, start the ext-apps clone's
  `basic-host` with that address, open `http://127.0.0.1:8080/`, pick the tool and press Call Tool.

**What the pictures show.** Two screenshots were taken, and they are not committed. The first is the viewer mock in
Chrome. It is the sheet of the button, the red LED and the XIAO board with the label "A mock, no spark call" above,
and Back, Next and a step number below. The second is the App inside `basic-host`. The same sheet is drawn at step 8,
and `basic-host`'s panels around it show "Model Context: The person looks at step 8 of the breadboard sheet." and a
20011-character tool result.

Four gaps of the mock are written on its PR. The picture draws small in a wide window, it opens on the last step,
parts carry no step number and no step sentence shows. They went to the plan of P1237's first PR as scene needs.

## What the research found

**MCP Apps: who draws them.** The community client matrix and Claude's support article list Claude Desktop, Claude on
the web and the phone apps. Claude Code is not in the list, so it shows the text of a tool's answer and nothing else.
Every spark tool therefore returns its facts as text too. One open risk: a Windows report
(ext-apps issue 671, 2026-11-23) says Desktop never reads the screen of a local stdio server. No Mac result exists yet.

**The reference host check.** On 2026-11-29 the unchanged ext-apps example drew in `basic-host` in Chrome. A click in
the screen reached the server and the new time came back at once. The step is in the store's councils folder.

**The handshake.** The App side needs six JSON-RPC 2.0 messages over `window.parent.postMessage`. The App asks
`ui/initialize`, the host answers, the App sends `ui/notifications/initialized`, and only then may the host send
`tool-input` and `tool-result`. The App must not call a tool before it has sent `initialized`, or a strict host can hide
the screen. It must register its `tool-result` handler before it sends `initialized`, or the first result can be lost.
The spec's own "no SDK" sample is stale and spark follows the typed messages instead.

**A hand-written bridge or the SDK.** The SDK's App side is 2347 lines plus 188 for its transport, and it pulls in the
client, core, zod and more. Its built example page is 248,808 bytes. A hand bridge is about 80 to 120 lines of
TypeScript. It adds no vendor code and no licence notice, which fits "never commit a vendor file". The spike's bridge
is that hand version, tested against a fake host that replays the messages. The SDK stays as the reference. Switch to
it if the draft spec changes the handshake.

**One slot, overwritten.** `ui/update-model-context` replaces the last context the App sent. So the App sends the
whole state each time, never one change, and nothing else may share the slot. The host may also hand it to the model
only at the next message of the person. A rule that sent each write's sentence alone would lose all but the last.

**CSP and `connectDomains`.** With no `csp` the host closes all outside addresses (`connect-src 'none'`). A one-file App
with inline script that only calls `tools/call` needs no CSP, and that is what the spike does. A fetch to
`127.0.0.1` works in `basic-host` only if the server lists that origin in `connectDomains`. Claude's rule is not
measured. WebAssembly worked in `basic-host` only because its own header allows `unsafe-eval`. The spec's default does
not, so the first build uses no WebAssembly.

**The MCP SDK.** `mcp` 2.3.0 needs Python 3.10 or newer. Its venv holds 28 packages. It lives in the server's own
folder with its own requirements, and spark's core stays on Python 3.9 with the standard library. The SDK's handler
names changed from 1.x. A tool's annotations pass through over a real stdio client.

**The privacy gap that R1 closes.** The CLI masks private values only inside `run_cli`. A server that calls
`run_operation` alone would return the data unmasked, and 14 of the 53 Operations have a mask. That is why the thin
server serves two Operations and no more. R1, [P1263 #1822](https://github.com/xmejkal/spark/issues/1822), puts the mask
into the core run, so every later frontend gets it. The R1 council found the plan sound and fixed its count of builders.

**The runner.** A frontend must rebuild the CLI's argv to run an Operation, and nothing turns values back into argv yet.
R1 adds `argv_of` with a round trip over all 53 Operations. R2, [P1402 #2009](https://github.com/xmejkal/spark/issues/2009),
is the `CatalogueRunner` that takes a name and JSON values and gives the envelope.

**The size of the scene.** On the button-light fixture the holes weigh 55.6 KB and the SVG 35.1 KB. So the holes cost
more than the picture. Claude's call lists only the taken holes, and the `--svg` flag guards the smaller part.

**What the council changed.** The architect first made P1237 five PRs before any Operation. The refuter showed that
`show-layout` only reads and needs no new predicate, so it goes first. The UX lens found that a write from the page
would leave Claude with the old layout. So the write answers with its own sentence, the page shows it with Copy and the
line "Claude does not know this yet". The L1 council found that a server must reach `show-layout` through a runner
that applies the mask.

## The architecture

One core, many thin frontends. The screens draw a scene that the core makes. The bridge has one method per need and
one adapter per host.

```mermaid
flowchart TD
  person["the person"]
  claude["Claude Desktop or Claude Code"]
  subgraph hosts["hosts"]
    browser["a browser on 127.0.0.1"]
    apphost["MCP App host: basic-host, then Claude Desktop"]
  end
  subgraph screens["screens/, one set of files for every shell"]
    pageshell["page shell, with Keep"]
    appshell["App shell, one file, no Keep"]
    ui["viewer, step player, editor"]
    bridge["Bridge"]
    httpb["HttpBridge"]
    mcpb["McpAppBridge, by hand"]
  end
  subgraph fronts["frontends, each thin"]
    cli["the CLI scripts"]
    local["local server on 127.0.0.1"]
    mcp["MCP server, the mcp SDK"]
  end
  subgraph core["the core on main"]
    runner["CatalogueRunner, R2"]
    runop["run_operation with the mask, argv_of, R1"]
    ops["Operations: show-layout, edit-layout"]
  end
  person --> claude
  person --> browser
  claude --> mcp
  claude --> apphost
  browser --> pageshell
  apphost --> appshell
  pageshell --> ui
  appshell --> ui
  ui --> bridge
  bridge --> httpb
  bridge --> mcpb
  httpb --> local
  mcpb -->|tools/call through the host| mcp
  local --> runner
  mcp --> runner
  cli --> runop
  runner --> runop
  runop --> ops
```

The core makes the scene and the screens only draw it. The local server and the MCP server never hold a second copy
of any rule. The App's write goes through Claude's turn. The page's write goes through the yes card.

## The plan from here

Seven rounds, at most two agents that run tests at one time and one push at a time.

1. **P1237 on main, as four PRs** ([#1790](https://github.com/xmejkal/spark/issues/1790)), one after the other.
   L1 is `show-layout`, the scene with its steps. L2 is the one predicate `why_not_here`. L3 is the layout record
   and `edit-layout` for a part, with its `tell`. L4 is join edits. Each has its own plan, council and review.
2. **R1 and R2 on main** (#1822 and #2009), beside L1 to L4. Then the thin MCP server lists three tools, `show-flow`,
   `show-layout` and `edit-layout`.
3. **Demo 1, Move and Keep on the local page** ([P1397 #2001](https://github.com/xmejkal/spark/issues/2001)). Run the
   local server on button-light, drag the button, press R, see the dry run redraw, press Keep it, press Copy, paste
   the write's sentence into Claude Code, and Claude runs `show-layout` and says where the button is.
4. **Demo 2, the MCP App.** Claude calls `show-layout`, the App draws, a drop sends the whole state to the model
   context, and Claude's next answer knows the open proposal. First in `basic-host`, then in Claude Desktop.
5. **Then the editor.** Wire and Solder as "move one end of a join that spark planned", on the breadboard and on one
   fixture perfboard.
6. **Then LangGraph** ([P1398 #2004](https://github.com/xmejkal/spark/issues/2004)), after you set the spending cap.
   The editor then calls Claude itself.
7. **Then multiplatform** ([P1399 #2005](https://github.com/xmejkal/spark/issues/2005)), a spike of Tauri or Dioxus on
   the viewer. The PWA ([P1396 #2000](https://github.com/xmejkal/spark/issues/2000)) imports `screens/` unchanged.

The wave's cost is zero. One free download, the `mcp` SDK into a venv outside the repository. No Claude API call and
no key anywhere in this wave. The viewer on L1's real scene (step B4 of the plan) waits for L1.

## The choices the councils made for you

Each is delegated in auto mode, and each is yours to change.

- **P1237 is four PRs in this wave, not five.** `show-layout` needs no row 8, so it goes first. [#1790](https://github.com/xmejkal/spark/issues/1790).
- **Row 9, the kept moves on the predicate, folds into row 13 after L4.** It changes the design's DC1. [#1790](https://github.com/xmejkal/spark/issues/1790).
- **`tell` on the breadboard moves into L3, ahead of the perfboard rows.** The perfboard half stays on [P1360 #1950](https://github.com/xmejkal/spark/issues/1950).
- **The runner is two small PRs, R1 and R2, built for main.** [#1822](https://github.com/xmejkal/spark/issues/1822) and [#2009](https://github.com/xmejkal/spark/issues/2009).
- **The MCP server lists an allow-list of three tools at first, not all 53.** A tool that always refuses is not listed. [#1998](https://github.com/xmejkal/spark/issues/1998).
- **A hand-written `McpAppBridge`, not the SDK.** [#1872](https://github.com/xmejkal/spark/issues/1872).
- **The App has no Keep. Its write goes through Claude's turn or Copy.** The host's consent is not yet seen. [#1872](https://github.com/xmejkal/spark/issues/1872).
- **The App sends the whole state in one text after each step.** The slot overwrites. [#1872](https://github.com/xmejkal/spark/issues/1872).
- **The spikes hold only `servers/` and `screens/`.** They import the Operations from main, so no layout rule is written twice. [P1394 #1998](https://github.com/xmejkal/spark/issues/1998), [P1395 #1999](https://github.com/xmejkal/spark/issues/1999).
- **Bun bundles the screens.** It is already installed, so no esbuild download. [#1999](https://github.com/xmejkal/spark/issues/1999).
- **Wire means moving one end of a planned join.** Clicking two holes would mostly end red. [#2001](https://github.com/xmejkal/spark/issues/2001).
- **The demo order puts your loop first.** Demo 1 is the page and demo 2 is the chat. [#1997](https://github.com/xmejkal/spark/issues/1997).
- **The key's rule becomes one line on P1398.** The key is read into the agent's process only and is never exported. The MCP server starts with an explicit environment. [#2004](https://github.com/xmejkal/spark/issues/2004).

## What waits on you

- **The Chat tab look.** Does Claude Desktop's Chat tab draw an MCP App from a local server on your Mac? The steps are
  in the store's councils folder, in the step 0 note. Add the example to Claude Desktop's config file with absolute
  paths, restart Desktop, ask for the `get-time` tool and look. The four-button screen means yes. Only the time as
  text means Desktop called the tool and did not draw the screen, and then demo 2 stays in `basic-host`. Remove the entry
  after the test. Result goes to [#1872](https://github.com/xmejkal/spark/issues/1872).
- **The spending cap for [P1398 #2004](https://github.com/xmejkal/spark/issues/2004).** The LangGraph spike needs an
  API key with a hard limit that you set in Anthropic's console. The amount is yours. Nothing in this wave spends.
- Nothing else. No merge of these three spikes is planned, and this page is docs only.

## What was not checked

Claude Desktop's own CSP, the draft MCP Apps spec, `ui/message` on a real host, whether a host asks the person before
a tool call, which packages a bundler would keep, and the length of today's quick run.
