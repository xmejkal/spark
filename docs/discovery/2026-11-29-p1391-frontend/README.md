# P1391 #1995: the frontend council, the synthesis (discovery draft, 2026-11-29)

> **The short version.** All seven seats reached one shape, and the refuter says it holds. spark's core makes the
> scene. The screens only draw it and send commands. One small bridge, with one adapter per host, carries the
> commands. Three choices stay open, and they are almost independent: the screens' stack, the local server's
> language, and how Claude is used. Each option's cost, and what it rules out, is in options.md, before any
> recommendation. Nothing is decided here. Ten questions for you are at the end, and your CV date comes first. In
> every option the first work is in spark's Python core.

The PO's answers of 2026-11-29 are in [decisions.md](decisions.md). Question 4 went against the lean.

The council had seven seats in two waves, then this synthesis, then the refuter. The options differ most in what
they rule out, not in what they can draw. P1393 #1997 puts the epic's spikes after the perfboard plan (P1359
#1949). In your words only the web app with LangGraph waits for the MVP.

## Council

- **Wave 1:** the frontend apps seat (Opus 5.5), the MCP Apps seat (Opus), the AI seat (Opus 5.5).
- **Wave 2:** the survey seat, the PO assistant seat, the design and UX seat, the tech lead seat (each Opus 5.5).
- **The synthesis:** the architect, on the best model. It checked the disputed claims in the code and at their
  sources.
- **The refuter, last, on the best model. Its verdict: holds with fixes.** The shape and almost every fact that
  the options rest on reproduce. It found eight faults, and four of them misled your answers. None changes the
  shape.

What changed after the refuter:

1. The Wokwi bundle is a precedent with no licence notices and nine packages. Question 7 now says so (P414 #541).
2. The privacy mask (P1263 #1822) is a sixth item of the first work in the core.
3. The scene in `show-layout` is PR 4 of P1237 #1790, a card that exists. It is not a new card.
4. "The epic waits behind the MVP walk" is the tech lead's lean, not P1393's text. Your CV date is now question 1.
5. The `basic-host` example is a React host with two nested iframes, not a plain one.
6. Zed's protocol is open, not settled. Question 9 has a fourth choice, marked "allowed? not checked".
7. The MCP App has two costs of its own. WebAssembly there is "not by the spec's default, not measured in Claude".
8. The short version no longer steers. Standard library against the `mcp` SDK is now question 4.

Your words, 2026-11-29. At 08:57 CET: the five uses, and "I want to see and understandoptions". At 09:02 CET:
"remember I'm open to tech stack, I want to know options first!". At about 09:04 CET: "for the BE, we can make
one in python, but also in rust for example, or the whole thing in webassemly". At 09:06 CET: "Basically I want
to explore the modern ways of FE for AI tools". Some seat files quote later times for the same words. These are
the true ones.

The other files: [options.md](options.md) has every option side by side, with the recommendation last.
[survey-summary.md](survey-summary.md) has the modern ways of FE for AI tools. [cards.md](cards.md) has the
candidate cards. The seats' files and the refuter's are the store's councils/frontend-2026-11-29/*.md.

## The shape every option shares

```mermaid
flowchart TD
  person["the person"]
  claude["Claude, the person's own client"]
  subgraph hosts["hosts: who shows the screen"]
    page["a browser page, or the installed PWA"]
    app["an MCP App in Claude Desktop, or in claude.ai through a public address"]
  end
  subgraph screens["the screens: one bundle"]
    view["viewer, editor, store: draw the scene, fill a command"]
    bridge["the bridge: run an op with its values, get events and the envelope"]
  end
  subgraph py["one Python process: the frontends of the core"]
    cli["the CLI, exists"]
    http["the local server, 127.0.0.1"]
    mcp["the MCP server"]
  end
  run["run_operation, with the privacy mask, over spark.operation_catalogue"]
  core["the one core: the scene, the checks, the Findings, the yes"]
  files["the project's files and the records: the truth"]
  person --> page
  person --> claude
  claude --> app
  page --> view
  app --> view
  view --> bridge
  bridge -->|"HTTP adapter"| http
  bridge -->|"MCP adapter: tools/call through the host"| mcp
  claude -->|"MCP"| mcp
  cli --> run
  http --> run
  mcp --> run
  run --> core
  core --> files
```

Four words, one meaning each. The **screens** are the viewer, the editor and the store. A **host** is the program
that shows a screen. The **bridge** is the one interface between a screen and spark. The **local server** is the
"BE" of your words. "Frontend" stays the core's word for the CLI, the local server and the MCP server.

The MCP App has two costs of its own. Claude Desktop's chat does not read a Claude Code plugin, so the person
installs spark's server a second time there. claude.ai reaches only a server with a public address, so a local
spark needs a tunnel there. Claude Code does not draw MCP Apps today.

## The option families

| Family | Screens' stack | Server language | How Claude is used | Hosts it reaches |
| --- | --- | --- | --- | --- |
| 0. No framework | Python draws the SVG, as the sheet does today. One `.ts` file, compiled by tsc 7.0, adds the step player and the drag. No bundler. | Python, in the core's process | None in the server. Your own Claude drives spark over MCP. | The local page and the Artifact page. The PWA and the MCP App need hand-written parts. |
| 1. A TypeScript app | Svelte 5, React 19, Lit 3 or Solid 2, built by Vite 8, drawn in SVG | Python in-process is the base. A TypeScript or a Rust server also fits. | None first. The Agent SDK with a key, or LangGraph, after the MVP. | All five uses |
| 2. Rust to WebAssembly | Leptos 0.8, Dioxus 0.7 or egui 0.37 | Python, or Rust | As family 1 | A page, a PWA, a Tauri window. The MCP App: not by the spec's default, not measured in Claude. |
| 3. All in WebAssembly, no server | The screens of family 1 or 2, with the core in the browser tab: Pyodide 314, or a Rust core | None | None in the page. A key in a browser is readable by anyone. | A hosted page and a PWA with no server, for the viewer only. No build, firmware or bench. The MCP App: as family 2. |
| 4. A Python UI | NiceGUI 4.1 or Flet 1.1 | Python. The UI is the server. | As family 1 | The local page only |
| 5. A native toolkit | Qt through PySide6 6.12, or Flutter | Python in-process | As family 1 | A desktop app only |

The server's language and the Claude route are axes of their own. They combine with families 0 to 2.

- **Server.** Python calls the core in its own process. A TypeScript or a Rust server as a wrapper also rewrites
  nothing, and it adds a second runtime and a hop per call. A Rust core is a rewrite of about 45,000 lines.
- **Claude.** (a) None in the server: no new cost beyond the Claude plan that Claude Code needs already. (b) The
  Agent SDK or the tool runner in the server, on an API key, paid per token. (c) LangGraph in the server, on the
  same key, after the MVP. (d) The server starts the person's own Claude Code. Allowed? Not checked.
- **JavaScript against WebAssembly.** An MCP App takes JavaScript. The spec's default CSP has no WebAssembly, and
  nobody measured Claude. So family 1 reaches all five uses today, and family 2 reaches four for certain.

## What the seats agree on

- The core makes the scene. The screens never compute a layout, a hole name or a label.
- A person's drop and Claude's request are the same typed command: an Operation with its values. The core checks it.
- One bridge, one adapter per host. The same bundle then serves the page, the PWA, the MCP App and a later window.
- The contract is generated from each Operation's `input_schema()`. Nobody types it by hand.
- The MCP server is Python beside the core, generated from the catalogue. Every agent is a client of it.
- No Claude in the server for the MVP. "Ask Claude" stays text with Copy (P1298, decision 1).
- LangGraph comes after the MVP, as a client of the same MCP server.
- Every screen has a text twin: the envelope.
- A Python UI and a native toolkit each rule out the MCP App and the PWA. A Rust core is a rewrite.

## Where they disagree

| Point | Who | What the checks found | Status |
| --- | --- | --- | --- |
| Where the drawing lives | fe-apps wants a `render-svg` with no framework and also the canvas moved into Svelte templates. Design says both cannot hold. | Python already has a Renderer of the scene to SVG, with `data-part`, `data-step` and `data-pad` on its groups. So there are three places, not two. | Open. Question 5. |
| "The canvas moves line by line" | fe-apps says almost 1:1. Design says half true. | Design is right. Between a third and a half of each artboard is script, and that script is layout. The scene replaces it. | Settled |
| A framework at all | The tech lead adds option 0. fe-apps and design lean to Svelte. The survey says React has the most AI libraries. | Option 0 is real for the local page: the hook already compiles one `.ts` and compares bytes. Nobody tried it in an MCP App. | Open. Question 6. |
| A committed bundle | The tech lead says it sits close to "never commit a vendor file". | A precedent is in git: 677 KB, nine npm packages inside, a sha256 of its sources, and no licence notices (P414 #541). The vendor rule was written for part vendors' documents. | Your call. Question 7. |
| WebAssembly in an MCP App | Three seats say blocked by default. One report loaded Pyodide in claude.ai in March 2026. A later comment says it fails in every host. | The stable spec's default CSP has no WebAssembly. The request to add it is still open. Nobody measured Claude. | Open. Not by the spec's default. P1302's spike measures Claude. |
| A web app as an MCP Apps host | The survey says it is possible since June 2026. | True. Both known hosts are React: the AI SDK's experimental part, and the `basic-host` example with two nested iframes. spark's page then needs a host layer of its own. | Open. One question for P1302's spike. |
| Zed's ACP for the editor | The survey passes it to the AI seat. | Zed's adapter wraps the Claude Agent SDK. Zed's docs let a person sign in "with an API key or with Claude Code where supported". A plain `claude -p` uses the person's login. | Open. Question 9, choice (d). |
| The order | P1393 says: after the perfboard plan. The tech lead says: after the MVP walk too. | P1393's text and your words put only the LangGraph web app after the MVP. | Open. Question 1. |

## What every option needs first in spark's core

All of it is Python. It also serves Claude and the terminal spike (P1392 #1996) with no screen at all.

1. `show-layout` answers with the scene as JSON. PR 4 of P1237 #1790 already plans its holes, parts, joins and
   edits. The screens add two things to that plan: the steps, and the SVG text. No Operation returns a scene today.
2. A schema for that answer's `data`, tested against a real answer. Only for this Operation, not for all 53.
3. A golden scene per golden breadboard. Every viewer and the terminal snapshot against it.
4. The privacy mask moves into the core's run (P1263 #1822). Today only the CLI picks an Operation's mask, and 14
   Operations have one, for home paths and account tokens. P1298's decision 4 puts the local server after this card.
5. A new frontend answers with the envelope for every Operation. Six Operations print another form under `--json`,
   so a server never shells out to the CLI.
6. `input_schema()` learns the groups of arguments that exclude each other.

## Questions for you, in this order

Each lean is the council's lean. None is a decision.

1. **Does your CV date change the order?** Example: you send spark with your CV. (a) Within a few weeks: the
   visible pieces (the MCP App, then LangGraph) move up, and the other nine questions need answers now. (b)
   Later: the perfboard plan and the MVP walk stay first, and the other nine can wait. *No lean. Only you know
   the date. The tech lead leans to "the whole epic after the MVP walk", which is answer (b).*
2. **Which screen comes first?** Example: the perfboard plan lands on the CLI, and next morning you open the first
   shared screen. (a) The breadboard of your button-and-LED walk: its scene exists today. (b) The perfboard plan, as
   P1393 says. (c) Both, one after the other. *Lean: (a) first. The perfboard follows P1359.*
3. **Where do you see it first?** Example: the same read-only screen from one bundle. (a) A local page on
   127.0.0.1. (b) An MCP App in Claude Desktop's chat, with a second install of spark's server there. (c) Both.
   *Lean: (c). A free check of half a day comes first: does Claude Desktop draw an App on your Mac at all?*
4. **The MCP server: the standard library, or the `mcp` SDK?** Example: spark's MCP server lists its tools from
   the catalogue. (a) The standard library only: spark stays on Python 3.9 and installs nothing, and spark owns
   the protocol's plumbing. (b) The official `mcp` SDK 2.3.0: less code to own. It needs Python 3.10 and 14
   direct requirements, 28 packages with their dependencies on a Mac, the first pip packages of spark's Python. (c) Choice (a) for the spike, then decide by how much
   plumbing the spike wrote. *Lean: (c).*
5. **What does the first viewer look like?** Example: you open the breadboard. (a) The picture of today's sheet,
   drawn by Python, with a step player on top. Nothing is drawn twice. (b) The canvas look, drawn in TypeScript by
   one plain function that any framework can mount. (c) The canvas look as Svelte components, the closest port,
   tied to Svelte. *Lean: (a) for the first spike. Then (b), as soon as the editor needs the diff look. The seats
   split here.*
6. **A framework, and which one?** Example: the editor needs panels, a parts list and a change strip around the
   drawing. (a) None until the editor needs one. (b) Svelte: the canvas markup moves in almost as it is. Lit and
   Solid serve the same uses, and they are smaller picks inside this choice. (c) React: the most AI chat libraries
   and the most common job skill. (d) One screen in each, half a day apiece, then you pick. *Lean: (a) now, then
   (b). The drawing stays plain, so a later move to React stays cheap.*
7. **Is a built bundle allowed in the repository?** Example: the viewer becomes one built HTML file with its
   framework inside. (a) Commit it, with a sha256 of its sources and each package's licence notice. The Wokwi
   converter is the precedent, and it has no notices yet (P414 #541 is open). (b) Build it at install: every
   user then runs a package install. (c) Stay on option 0, with no bundle. *Lean: (a), and only with the
   notices. It is your call, because the file holds other people's code.*
8. **Does a screen run a dry run by itself?** Example: you drop a part. The screen asks spark at once "does this
   move work?", before Claude sees anything. A dry run writes nothing. (a) Yes, for Operations that only read.
   (b) No, every run goes through Claude. *Lean: (a). The write still needs Claude or the yes card.*
9. **Who pays for a chat inside the standalone editor?** Example: you ask "why is this pin refused?" in the
   editor, not in Claude. (a) No new cost: the editor hands the text to your Claude with Copy, and your plan
   pays as today. (b) Your API key, about $0.015 a turn on Sonnet 5.5 by the AI seat's guess. (c) Each user's own
   key. For a local tool that is the same as (b). (d) The local server starts your own Claude Code, and your plan
   pays. Allowed? Not checked. Ask Anthropic first. *Lean: (a) until after the MVP. Choice (d) waits for
   Anthropic's answer.*
10. **How much Rust or WebAssembly do you want, as a lesson?** Example: the core stays Python. (a) None now. (b)
    One small spike: the read-only viewer in the browser with no server, through Pyodide, under P1304 #1875. (c)
    Rust later, as a Tauri window around the web app. *Lean: (a) now. Choice (b) follows the first viewer.*
