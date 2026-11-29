# P1391 #1995: the options, side by side (2026-11-29)

> **The short version.** There are three axes, and you pick one value on each. The screens: no framework, a
> TypeScript app, Rust to WebAssembly, a Python UI or a native toolkit. The server: Python beside the core,
> TypeScript, Rust, or none (all in WebAssembly). Claude: none in the server, the Agent SDK with a key, or
> LangGraph after the MVP. A fourth Claude route is open: the server starts the person's own Claude Code. Each
> option below has what it is, a diagram, its stack, its cost, what it rules out and its risks. The
> recommendation is the last section, and it is marked as one.

The PO's answers of 2026-11-29 are in [decisions.md](decisions.md). Question 4 went against the lean.

The versions come from the seats, who read the registries on 2026-11-29 (the store's
councils/frontend-2026-11-29/fe-apps.md section 9, ai.md section 10, mcp-apps.md). The synthesis checked again only
the claims in "What the synthesis checked" at the end. Every time estimate is a seat's guess. Nobody measured one.

## 1. The words

| Word | Meaning here |
| --- | --- |
| the screens | the viewer, the editor and the store, as one bundle |
| a host | the program that shows a screen: a browser, Claude Desktop, claude.ai |
| a shell | the small entry file that starts the screens in one host |
| the bridge | the one interface between a screen and spark: `run(op, values)` gives events, then the envelope |
| an adapter | one way to carry the bridge: HTTP, the MCP App's messages, later WebAssembly in a worker |
| the local server | the "BE": a second frontend of the core beside the CLI, on 127.0.0.1 (P1298, decision 4) |
| the scene | what the core says a drawing holds: holes, parts, joins, steps, each with its place |

Two seats named the bridge differently ("Transport port" and "Bridge port"). It is one thing. `Port` is already a
USB port in spark (`scripts/spark/bench/board_look.py:49`), so this file says "bridge".

## 2. The five uses against the screens' options

| Use | 0. No framework | A. Svelte 5 | B. React 19 | C. Lit 3 | D. Rust to WASM | E. Python UI | F. Native |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1. Viewer, read-only | yes | yes | yes | yes | yes | yes | yes |
| 2. Editor over the local server | yes, with hand-written state | yes | yes | yes | yes | yes | yes |
| 3. MCP App | not tried: a hand-written handshake, or a bundler for this shell | yes | yes | yes | not by the spec's default, not measured in Claude | no: it is not one HTML file | no |
| 4. Installable web app (PWA) | yes, with a hand-written manifest and worker | yes | yes | yes | yes, a larger first load | weak: dead without its server | no |
| 5. Later: a server with LangGraph | yes | yes | yes, the most chat libraries | yes | yes | yes | yes |

Use 3 has two costs in every column. Claude Desktop's chat does not read a Claude Code plugin, so the person
installs spark's server a second time there. claude.ai reaches only a server with a public address, so a local
spark needs a tunnel there. Claude Code does not draw MCP Apps today.

## 3. The screens' options

### Option 0. No framework

**What it is.** Python draws the picture, as it does for the sheet today. `show-layout` answers with the scene as
JSON and with that SVG. One TypeScript file adds the step player, the hit test and the drag. tsc compiles it. There
is no bundler and no package manager.

```
 show-layout  ->  { scene JSON, svg text }      (Python: SvgBreadboardDiagram, exists)
                        |
 one page.ts  ->  mounts the svg, finds data-part / data-step / data-pad,
                  snaps a drag to the scene's holes, sends { op, values }
                        |
 the bridge   ->  HTTP to the local server
```

- **Stack.** TypeScript 7.0.2 with tsc only. Python's `SvgBreadboardDiagram` (`scripts/spark/breadboard/svg_diagram.py`).
- **Time.** The shortest to a first viewer, by the tech lead. Not estimated in days.
- **Money.** None.
- **A user installs.** A browser.
- **The hook and tests learn.** Nothing new. The hook already compiles `page_script.ts` with tsc 7.0 and compares
  the bytes with the committed `.js` (`tools/check_commit.py`).
- **Rules out.** Little by itself. It delays the "cool fast app" look: the picture is the sheet's, not the
  canvas design's. The diff look and the perfboard need new work in the Python Renderer.
- **Risks.** State for an editor (selection, proposal, undo line) written by hand grows into a small framework.
  The MCP App needs the `ui/initialize` handshake. With no bundler that is hand-written. Nobody tried it.

### Options A, B and C. A TypeScript app with a framework

**What it is.** A workspace of small packages. The screens draw the scene in SVG. Vite builds one bundle per
shell. The MCP App shell is one HTML file with everything inside.

```
 contract (generated types)   scene (types, hit test, snap)   drawing (scene -> SVG)
            \                        |                         /
             state (commands, the bridge)        ui (panels, Finding, parts list)
                         \                       /
              features: viewer | editor | store
                 /                |                  \
   shell: web page, PWA     shell: MCP App       later: a window
   HTTP adapter             MCP adapter          around the web page
```

| | A. Svelte 5.59 | B. React 19.3 | C. Lit 3.3 (web components) |
| --- | --- | --- | --- |
| What it is | compiled components, runes for state | the most used UI library, JSX | custom elements, a browser standard |
| The canvas markup | moves in almost as it is | every style string is written again as an object, and SVG attributes change case | moves in almost as it is |
| State | runes or stores | Zustand 5.1 | signals or a plain store |
| AI chat libraries | some (`@ai-sdk/svelte` 5.0) | the most: AI SDK 7.0, CopilotKit 1.90, assistant-ui 0.15 | few |
| Time to a viewer (a seat's guess) | 2 to 3 days | about 3 days | 2 to 3 days |
| Risk | a smaller ecosystem than React | a heavier runtime, care with re-renders | more hand wiring |

Solid 2.0 is close to Svelte and serves the uses the same way.

- **Shared stack.** TypeScript 7.0.2, Vite 8.4, Vitest 5.1, Playwright 1.65, `vite-plugin-singlefile` 2.3 for the
  MCP App, `vite-plugin-pwa` 2.0 for the PWA, `@modelcontextprotocol/ext-apps` 2.0.4, `json-schema-to-typescript`
  16.0 for the contract. bun 1.4 workspaces: bun is already used by `tools/circuit-to-wokwi`.
- **Money.** None.
- **A user installs.** A browser. With a committed bundle, only a developer needs Node and bun (section 4.2).
  For the MCP App: Claude Desktop, and spark's server installed there a second time.
- **The hook and tests learn.** A workspace and a lockfile. Vitest in the story run. A drift check of the
  generated contract. A snapshot of each golden scene. Playwright downloads browsers, so it stays out of the hook.
- **Rules out.** Nothing that you named.
- **Risks.** The hook gets slower. A second copy of layout logic can creep into TypeScript: the rule against it
  goes into the first card. The live canvas is newer than the council's copy, so a port reads the live files.

### Option D. Rust to WebAssembly

**What it is.** The screens in Rust, compiled to WebAssembly. Leptos and Dioxus write SVG. egui draws on its own
canvas.

```
 Rust screens (Leptos | Dioxus | egui)  --cargo, trunk or dx-->  .wasm + a small .js loader
        |
 the bridge, in Rust  -->  HTTP to the local server      (the MCP App: not by the spec's default)
```

- **Stack.** Leptos 0.8.23, Dioxus 0.7.10 or egui 0.37.0. wasm-bindgen 0.2.130. Tauri 2.13 for a window.
- **Time.** 1 to 2 weeks to a viewer (a seat's guess).
- **Money.** None.
- **A user installs.** A browser.
- **The hook and tests learn.** cargo and a WebAssembly target. A third language in the repository.
- **Rules out.** The MCP App, by the spec's default. Nobody measured Claude: one report loaded Pyodide in
  claude.ai, and a later comment says WebAssembly fails in every host. The canvas markup, which is written again
  by hand.
- **Risks.** Types are shared with the Python core only through JSON Schema. Time goes to a stack, not to the walk.

### Option E. A Python UI

**What it is.** The UI is written in Python. A Python server drives the page over a live socket.

```
 browser page  <== live socket ==>  NiceGUI or Flet, in the Python process  -->  run_operation
```

- **Stack.** NiceGUI 4.1.0 or Flet 1.1.4, from PyPI.
- **Time.** About 2 days to a viewer (a seat's guess).
- **Money.** None.
- **A user installs.** The pip packages. They are the first packages beside a standard-library core.
- **The hook and tests learn.** Python only.
- **Rules out.** The MCP App: the page is not one HTML file, and it needs a live socket, which the default CSP
  blocks. A PWA that works offline. A hosted website with no server per user. And "a cool fast app in typscript".
- **Risks.** The MCP App then needs a second UI.

### Option F. A native toolkit

**What it is.** A desktop app with no browser.

```
 Qt window (PySide6) or a Flutter app  -->  run_operation in-process, or HTTP
```

- **Stack.** PySide6 6.12.0, or Flutter with its SDK.
- **Time.** About 1 week (a seat's guess).
- **Money.** None.
- **A user installs.** The app, with the Qt or Flutter runtime inside. That is heavy.
- **The hook and tests learn.** A second UI toolkit and its test tools.
- **Rules out.** The MCP App, the PWA and the website: three of the five uses.
- **Risks.** Two UIs by the time the web comes.

## 4. Three choices inside the TypeScript options

### 4.1 Where the drawing lives

| | In Python | In plain TypeScript | In framework components |
| --- | --- | --- | --- |
| What | The core's Renderer writes the SVG. The screen mounts it. | One function, scene to SVG, with no framework. Any framework mounts it. | The canvas markup becomes Svelte or Lit components. |
| Exists | Yes, for the breadboard, in the sheet's look | No | No. The canvas designs are the source. |
| Second drawing of one scene | No | Yes. It needs a parity test against Python's. | Yes. The same test. |
| Canvas look | Not without work in Python | Yes | Yes, the closest port |
| A later change of framework | Free | Free | The drawing is written again |
| Snapshot test | bytes from Python | a string in Node | Svelte's server render gives a string |

A second Renderer of one value is allowed in spark: the Wokwi diagram and the SVG are two Renderers of one scene.
A Renderer decides nothing again. So the cost of the TypeScript drawing is the parity test, not a broken rule.

### 4.2 How the bundle reaches a user

| | Commit the built bundle | Build at install | No bundle (option 0) |
| --- | --- | --- | --- |
| A user installs | nothing | Node and a package install, every time | nothing |
| Precedent | `tools/circuit-to-wokwi/dist/converter.mjs`: 677,322 bytes, nine npm packages inside (four are direct dependencies), a sha256 of its sources checked by `tests/test_check_spine.py`. It holds no licence notice, and P414 #541 is open for that. | none | `page_script.js`, compiled from `page_script.ts` |
| Against a rule | AGENTS.md says "Never commit a vendor file". Its source decision is about part vendors' documents. A framework inside a bundle is not that, but it is other people's code in the repository. | "A user installs nothing heavy" | none |
| Cost | the repository grows, and each licence notice must stay in the file. The precedent does not keep them yet. | slow installs | the limits of option 0 |

### 4.3 One bridge with two adapters, or spark's page as an MCP Apps host

```
 two adapters (wave 1)                      one dialect (the survey, section 7)
 screen --MCP adapter--> Claude             screen --MCP Apps messages--> any host
 screen --HTTP adapter-> local server       host = Claude, or spark's own page
                                            spark's page --tools/call--> local server
```

- **Two adapters.** One interface and two small classes. One contract test per adapter.
- **One dialect.** The screen speaks only the MCP Apps messages. spark's own page then becomes a host. Two web
  hosts are known, and both are React. The AI SDK has `experimental_MCPAppRenderer` in `@ai-sdk/react`, marked
  experimental. The ext-apps `basic-host` example is a React host with two nested iframes as its sandbox. So this
  way costs a host layer written for spark's page, with that sandbox.
- **What decides it.** One question for P1302's spike: does the same single file run unchanged in `basic-host`?
  The bridge stays useful in both, because it keeps the screen's logic away from the messages.

## 5. The server options

### Python beside the core, in the same process

```
 one Python process:  CLI | local HTTP server | MCP server  -->  run_operation  -->  the core
```

- **What it is.** A second and a third frontend beside `scripts/spark/core/cli.py`. Both list
  `spark.operation_catalogue` and call `run_operation`.
- **Stack.** `http.server` from the standard library. For MCP there are two ways, and the choice is yours
  (question 4 of the README). The standard library alone keeps Python 3.9 and installs nothing, and spark owns
  the protocol's plumbing. The official `mcp` SDK 2.3.0 is less code to own. It needs Python 3.10 and 14 direct requirements, 28 packages with their dependencies on a Mac.
- **Time.** Small. The MCP server is P1394's spike.
- **Money.** None.
- **A user installs.** Nothing new with the standard library. 14 direct requirements, 28 packages with their dependencies on a Mac with the SDK.
- **The hook and tests learn.** One contract test per route. A test that the tools match the catalogue.
- **Needs first.** The privacy mask in the core's run (P1263 #1822). Today `run_operation`'s default masks
  nothing, and only the CLI picks an Operation's mask. 14 Operations have one, for home paths and account tokens.
- **Rules out.** Nothing.
- **Risks.** spark's Python is 3.9 or newer today. The `mcp` SDK, the Agent SDK and LangGraph need 3.10. They
  belong in the server's own folder, never in the core.

### A TypeScript server (Node or bun)

```
 TS server  --a subprocess per call, or MCP-->  the Python core
```

- **What it is.** A Node server on the ext-apps SDK and the MCP TypeScript SDK. It reads the tools from
  `--describe --json`.
- **Cost.** It rewrites nothing. It adds a second runtime in the server and a hop per call. Six Operations
  print another form than the envelope under `--json`, so a server that shells out meets six special cases.
- **A user installs.** Node, which spark needs already.
- **Rules out.** A spark that is Python only.
- **Risks.** A second error mapping in a second language.

### A Rust server

```
 Rust server  --a subprocess per call-->  the Python core       or       the core written again in Rust
```

- **Stack.** `rmcp` 3.12.0, the official Rust SDK (the AI seat). Whether it supports MCP Apps is not checked.
  The crates `pmcp` 2.x and `tower-mcp` 0.20 do (the MCP Apps seat). No official Anthropic SDK for Rust.
- **Cost.** As a wrapper it gains little over Python. As a rewrite it is about 45,000 to 47,000 lines and every
  golden test again. That is months.
- **A user installs.** One program per platform, built and signed.
- **Rules out.** As a rewrite it rules out the MVP date, and two cores exist until the old one goes. As a
  wrapper it rules out nothing.

### All in WebAssembly, with no server

```
 browser tab:  screens  -->  the bridge  -->  WebAssembly worker: spark's Python in Pyodide, or a Rust core
 cannot reach:  tsci, wokwi-cli, esptool, mpremote, the project folder, USB
```

- **Stack.** Pyodide 314.0.8, about 13.9 MB unpacked. Or a Rust core (the rewrite above).
- **What works.** The scene and the layout: outside the build and the bench, spark's Python is standard library.
- **What cannot work.** The build, the firmware, the bench and the board. A browser starts no program.
- **A user installs.** Nothing. The first load is large.
- **Rules out.** The MCP App, by the spec's default: its CSP has no WebAssembly. Nobody measured Claude. One
  report loaded Pyodide in claude.ai in over 2 minutes. A full editor with no server.
- **Where it fits.** A hosted read-only viewer, as a first step of P1304 #1875 (spark online).

## 6. The three ways to use Claude

| | (a) None in the server | (b) The Agent SDK with a key | (c) LangGraph, after the MVP |
| --- | --- | --- | --- |
| What it is | Your own Claude Code or Claude Desktop drives spark's MCP server. The standalone editor hands text over with Copy. | The server runs an agent loop and calls Claude. Two forms: the tool runner of the `anthropic` SDK, or `claude-agent-sdk` 0.2.189, which loads spark's skills and commands by path. | A graph of nodes in the server, `langgraph` 1.2.24, with saved state and planned pauses. Claude is the model. |
| Who pays | No new cost beyond your Claude plan, which Claude Code needs already (Pro $20 a month, Max from $100) | An API key, per token. Sonnet 5.5: $2 in and $10 out per million tokens. About $0.015 a turn by the AI seat's guess. | The same key and prices |
| A user installs | Claude Code, which a spark user has. Claude Desktop for the MCP App. | An API account and a key. New Python packages, Python 3.10. | The same, plus LangGraph and its adapters |
| The yes | The host's prompt, then spark's own Question | spark's Question goes to the editor's dialog through a new ReplyStrategy | spark's Question appears at `interrupt()` |
| Rules out | A chat inside the standalone editor | A free server | A free server. Before the MVP it delays the walk. |
| Risks | The server cannot ask Claude anything by itself | A key in a local file. A cost with no natural limit. | The graph copies the skills, and spark gets two fat layers |

```
 (a)  person -- Claude Code / Desktop --MCP--> spark MCP server --> run_operation
 (b)  editor --HTTP + events--> server --> agent loop --API key--> Claude ;  tools --> the same MCP server
 (c)  editor --HTTP + events--> server --> LangGraph graph --> the same MCP server
```

In all three routes the MCP server is the one tool layer, so nobody writes the tools twice.

### A fourth route, open: (d) the server starts the person's own Claude Code

```
 (d)  editor --HTTP + events--> server --starts--> the person's Claude Code (claude -p, or an ACP adapter)
                                                        |  the person's own login, the person's plan
                                                        +--MCP--> the same MCP server
```

- **What it is.** The local server starts the Claude Code that the person installed and signed in to. The editor
  shows its turns. Zed does this through the Agent Client Protocol (ACP), with an adapter over the Agent SDK.
- **Who pays.** The person's plan, on the evidence so far. Zed's docs let a person sign in "with an API key or
  with Claude Code where supported". Claude Code's page on `claude -p` says that bare mode does not use the
  subscription login. So a plain `claude -p` does use it.
- **Allowed? Not checked. Ask Anthropic first.** The Agent SDK page says a third-party product does not offer
  claude.ai login or rate limits "unless previously approved". Nobody checked whether a local tool that starts
  the person's own Claude Code counts as such a product.
- **A user installs.** Claude Code, which a spark user has.
- **Rules out.** Nothing by itself. A hosted app cannot use it.
- **Risks.** The terms. Also, the same page says `--bare` becomes the default for `-p` in a later release, and
  bare mode needs an API key.

## 7. Later, around the web page: a window

| | Electron 45.5 | Tauri 2.13 |
| --- | --- | --- |
| Engine | its own Chromium | the system webview (WebKit on macOS) |
| Size | large, not measured | "less than 600KB" for a minimal app, by Tauri's site |
| The Python server | a child process | a sidecar |

P1298's decision stands: the local server first, a window later. Both wrap the web page with no change.

## 8. What the synthesis checked

| Claim | Found | Where |
| --- | --- | --- |
| No Operation returns a scene | True. `show-layout` is planned, not in the catalogue. | `scripts/spark/operation_catalogue.py:27-32`, `docs/guide/words.md:79` |
| The catalogue has 53 Operations, all with an input schema | True. 11 have no `data_keys`. | a run over `CATALOGUE` on main at 04a0ce90 |
| `data` has no schema | True | `scripts/spark/core/operation.py:87`, `:124-126`, `scripts/spark/core/result.py:62-66` |
| Six Operations do not print the envelope under `--json` | True. Five print a flat line, and check-design prints an indented document. | `build_board.py:156`, `check_design.py:120`, `issue_grant.py:73`, `check_grant.py:55`, `run_live_code.py:124`, `reach_board.py:121` |
| Python draws the scene as SVG with hooks for a player | True | `scripts/spark/breadboard/svg_diagram.py:79-93`, `:170`, `:215`, `:227` |
| The hook compiles one `.ts` and compares bytes | True | `tools/check_commit.py` (`TSC_VERSION`, `SCRIPT_SOURCES`) |
| A committed bundle with npm code inside exists | True. Nine packages by its paths, four of them direct. No licence or copyright text in it (P414 #541, open). | `tools/circuit-to-wokwi/dist/converter.mjs`, `bundle.sh`, `tests/test_check_spine.py:2901-2908` |
| About half of each canvas artboard is script | Between a third and a half. Markup and script lines: Breadboard 133 and 74, BbDiagram 71 and 72, LayoutDrag 61 and 57, Perfboard 137 and 125, Store 100 and 88. | the store's councils/hosts-2026-11-27/canvas, counted today |
| The MCP Apps default CSP has no WebAssembly | True for the spec. Issue https://github.com/modelcontextprotocol/ext-apps/issues/605 and PR https://github.com/modelcontextprotocol/ext-apps/pull/667 are open. Claude's own CSP is not measured. | the stable spec of 2026-01-26, lines 278 to 283 (https://github.com/modelcontextprotocol/ext-apps/blob/main/specification/2026-01-26/apps.mdx), and GitHub, read today |
| Claude Code does not draw MCP Apps | True. Its cell is empty. | the official client matrix (https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/extensions/client-matrix.mdx), read today |
| A web app can host an MCP App | True. Both known hosts are React. `basic-host` has react 19.2 and a sandbox of two nested iframes. | https://vercel.com/kb/guide/ai-sdk-mcp-apps (2026-06-25), and `examples/basic-host` in ext-apps (its `package.json` and README) |
| Zed's Claude adapter wraps the Agent SDK | True. The post says nothing on payment. Zed's docs name both ways to sign in. | https://zed.dev/blog/claude-code-via-acp (2025-09-03), the adapter's README, https://zed.dev/docs/ai/external-agents |
| A plain `claude -p` uses the person's login | True by the page: only bare mode does not use the subscription login | https://code.claude.com/docs/en/headless, read today |
| Only the CLI picks an Operation's privacy mask | True. `DEFAULT_RUN` passes everything through. | `scripts/spark/core/cli.py:57`, `:280-287`, and P1263 #1822 |
| `show-layout` with holes, parts, joins and edits is already planned | True, as PR 4 of P1237 #1790 | `docs/discovery/2026-11-28-perfboard-step/design.md:340` |
| The `mcp` SDK needs Python 3.10 and 14 direct requirements, 28 packages with their dependencies on a Mac | True. 16 requirement lines, 14 distinct packages. | https://pypi.org/pypi/mcp/json (2.3.0), read today |
| A product cannot offer a person's Claude plan | True, "unless previously approved" | https://code.claude.com/docs/en/agent-sdk/overview, read today |
| Svelte renders a component to a string on a server | True | https://svelte.dev/docs/svelte/svelte-server |

Not checked by anyone: an MCP App drawn on this Mac, Claude's own iframe CSP, and option 0 inside an MCP App.
Also not checked: any bundle size, any hook time with Vitest, the time estimates, and most versions the seats
cite. Whether Anthropic allows route (d) is a question of terms. That claude.ai needs a public address is seen
only in the steps of issue https://github.com/modelcontextprotocol/ext-apps/issues/513.

---

## 9. The recommendation (one view, marked as one. You choose.)

This is the architect's recommendation after the options. It is not a decision.

1. **The server: Python, in the core's process.** One process serves the CLI's Operations over HTTP and over MCP.
   It calls the core with no hop. With the standard library it installs nothing. The privacy mask (P1263 #1822)
   comes before it.
2. **Claude: route (a) for the MVP.** Then (b) with the Agent SDK for a chat in the editor, and (c) where a fixed
   graph earns its place. Both are clients of the same MCP server. Name the cost and ask before any API call.
   Route (d) is worth one question to Anthropic, because it gives a chat in the editor at no new cost.
3. **The screens: start at option 0, then grow into a TypeScript app.** The first viewer mounts Python's SVG and
   reads the scene JSON. It proves the whole shape end to end: the scene Operation, the schema, the local server,
   the bridge. It adds no bundler and no bundle question. When the editor needs the canvas look and real state,
   add Vite and a framework for the panels. Keep the drawing a plain function of the scene, so that Svelte
   against React stays a late and cheap choice. Between the two, Svelte fits the canvas better. React fits a
   chat inside the editor better, and that chat comes after the MVP.
4. **Not now:** Rust, WebAssembly, a Python UI, a native toolkit, Electron or Tauri. A Pyodide viewer is a fair
   small lesson later, under P1304.
5. **The order, which changes P1393's order in three places.** P1393 #1997 says: after the perfboard plan
   (P1359 #1949), the shared viewer, P1392, the MCP server spike, P1302, the editor, the installable web app.
   This recommendation says: the core cards, the MCP server (P1394), the half-day check of P1302, the viewer
   (P1395) in two shells, the PWA (P1396), the editor (P1397) last. Each change is a lean, yours to accept or
   refuse:
   - The MCP server moves before the viewer. It needs no stack choice, and the MCP App shell needs it.
   - The PWA moves before the editor. It is small after the viewer, and the editor waits for `edit-layout`.
   - P1392's terminal leaves the line and runs beside it, because it reads the same scene.
   - "After the MVP walk" is the tech lead's lean. P1393 says only "after the perfboard plan". Question 1 of
     the README decides it.

The option this recommendation rejects with the most regret is "the canvas look from day one, in Svelte". It is
the "cool fast app" of your words, sooner. It costs a bundler, the bundle question and a second drawing before
the shape is proven. Does the look matter more to you than the order? Then answer (b) or (c) to question 5 of
the README. The recommendation then changes to option A at once.
