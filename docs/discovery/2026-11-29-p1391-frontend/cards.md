# P1391 #1995: the candidate follow-up cards (2026-11-29)

> **The short version.** 32 candidates, one line each. 6 are Python only and come first in every option. 20 are
> lines for cards that exist, most of them the spikes P1394 to P1397, P1302 and P1392. 12 are new cards. 5 wait
> until after the MVP. Nothing is filed and nothing is ordered. The order is yours.

The PO's answers of 2026-11-29 are in [decisions.md](decisions.md). Question 4 went against the lean.

Each line is a candidate, written as "problem, then outcome". "New" means a new card under the epic P1393 #1997.
A line mapped to a card that exists is a line to add to that card, not a second card.

## First in every option: the core, Python only

| # | Candidate | Goes to |
| --- | --- | --- |
| 1 | No Operation returns a scene. PR 4 of P1237 already plans `show-layout` with each hole, part, join and edit. The screens need two more things in its answer: the steps, and Python's SVG text. The perfboard follows P1359 #1949. | P1237 #1790, exists (PR 4). A requirement on it, not a new card and not a second Operation. |
| 2 | `data` has no schema. `show-layout` gets a schema for its `data` beside `data_keys`, tested against a real answer. Other Operations get one by need. | New, before P1395 #1999. It also answers question 2 of P1392 #1996. |
| 3 | No viewer has a fixture. One golden scene per golden breadboard in `tests/golden-breadboard/`. | New, with P1395 #1999 |
| 4 | Only the CLI picks an Operation's privacy mask, and `run_operation`'s default masks nothing. 14 Operations have a mask, for home paths and account tokens. The mask moves into the core's run before any second frontend. | P1263 #1822, exists. It comes before candidates 5 and 22 (P1298, decision 4). |
| 5 | Six Operations do not print the envelope under `--json`. A frontend that is not the CLI answers with the envelope for every Operation, built from the OperationResult. | New, with P1394 #1998 |
| 6 | `input_schema()` has no groups of arguments that exclude each other, so a client can send a pair that the CLI refuses. | New, with P1394 #1998 |

## Into the spikes that exist

| # | Candidate | Goes to |
| --- | --- | --- |
| 7 | The MCP server has two ways: the standard library alone, or the `mcp` SDK (Python 3.10, 14 direct requirements, 28 packages with their dependencies on a Mac). The PO answers question 4 of the README. The spike counts the plumbing it wrote by hand. | P1394 #1998 |
| 8 | Each effect maps to a tool hint: reads, writes, deletes, fetches, asks, board. A screen's helper tool is visible to the app only. | P1394 #1998 |
| 9 | Every tool with a screen also returns the envelope as text, so a client that does not draw still gets the facts. | P1394 #1998 |
| 10 | spark's Question reaches an MCP client as an elicitation form. Does that fit the seam of `replies`? | P1394 #1998, as a finding |
| 11 | Step 0, half a day, no spark code: the unchanged ext-apps example runs from a local server in Claude Desktop's chat on the PO's Mac, then in `basic-host`. It also names the second install in Claude Desktop, and the public address that claude.ai needs. | P1302 #1872 |
| 12 | Measure in Claude Desktop: the iframe's CSP (WebAssembly, a fetch to 127.0.0.1), the inline width, whether `ui/update-model-context` reaches the next turn, and how a `tools/call` prompt looks. | P1302 #1872 |
| 13 | Does the same single file run unchanged in `basic-host`, as a stand-in for spark's own page as a host? One dialect, or two adapters. `basic-host` is a React host with two nested iframes, so the spike also names the cost of a host layer for spark's page. | P1302 #1872 |
| 14 | Where the drawing lives: Python's SVG, a plain TypeScript function, or framework components. The spike tries the PO's answer and names the parity test. | P1395 #1999 |
| 15 | The TypeScript types of each Operation's values and of `show-layout`'s data are generated from `--describe --json`. The hook fails on a stale file, as it does for the page script. | P1395 #1999 |
| 16 | "Send to Claude" on a part or a hole: a click gives a short typed reference with ids only. | P1395 #1999 |
| 17 | The canvas fonts come from Google Fonts, which an MCP App blocks. Bundle the files or fall back to the system font. Check the licences. | P1395 #1999 |
| 18 | The live canvas is newer than the council's copy of 27 Nov. Any port reads the live files. | P1395 #1999, a note |
| 19 | The PWA's parts: a manifest, a service worker, a fixed port, and a "no server" state with the command to start it. | P1396 #2000 |
| 20 | The editor: drag with a snap to named holes, a keyboard path, a dry run from the screen, the yes card, undo only through Operations. It needs `edit-layout` (P1237 #1790). | P1397 #2001 |
| 21 | The terminal's ASCII view reads the same scene and the same golden scenes as the viewer. | P1392 #1996 |

## New cards under the epic

| # | Candidate | Goes to |
| --- | --- | --- |
| 22 | spark has no local server. A second frontend beside `core/cli.py`, over `run_operation`, on 127.0.0.1, with one contract test per route. | New, before P1395 #1999. It carries out decision 4 of P1298 #1867. Whether a card for it exists is not checked. |
| 23 | A built bundle has no rule. The PO's answer becomes one: committed with a sha256 of its sources and each package's licence notice, or built at install, or none. The Wokwi bundle, the precedent, has nine packages and no notice yet. | New, a decision card. It names P414 #541, which is open for the Wokwi bundle's notices. |
| 24 | The seam has three names. One word for the bridge, and "screens" beside the core's word "frontend", in `docs/guide/words.md`. `Port` already means a USB port. | New, small, docs |
| 25 | The editor does not learn of a change by Claude or the CLI. A file watch in the local server pushes it to the page. | New, with P1397 #2001 |
| 26 | A change has no author on screen. The diff look as a written rule, the change strip with "who", and each state of a screen as one story picture. | New, a design card, with P1397 #2001 |
| 27 | `tools.py --status` is not an Operation, so an MCP tool cannot reach it. | P1276 #1838, exists |

## After the MVP

| # | Candidate | Goes to |
| --- | --- | --- |
| 28 | A chat inside the editor on the Agent SDK with a key. The cost is measured on a real walk first. Does the SDK load spark's plugin unchanged? | New, under P793 #1105 |
| 29 | One Reporter on the core's event seam writes the AG-UI events, so the editor's chat does not depend on the agent framework. | New, under P793 #1105 |
| 30 | The look runs as a LangGraph node and as an MCP tool, from the same Operation. | P417 #545, exists |
| 31 | The read-only viewer on a hosted page with no server, through Pyodide. A WebAssembly lesson. | P1304 #1875 |
| 32 | The standalone editor has no chat at no new cost. One question to Anthropic: is a local tool allowed to start the person's own Claude Code (`claude -p`, or an ACP adapter) on their plan? No build before the answer. | New, a question, under P793 #1105 |

Also later, on a card that exists: a Tauri or Electron window around the web page (P834 #1196).
