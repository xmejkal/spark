# MCP servers — which spark uses, and how to add the others

spark drives tscircuit and Wokwi through their command-line tools (a CLI costs nothing until it is
called; an MCP server's tools load into every session). Two MCP servers earn their place, because
spark's research agents call them; the rest are offered here for anyone who wants them, each with
what was checked on 2026-10-03.

## Declared by spark (`.mcp.json`) — used by its agents

| server | used by | what it gives | needs | checked |
| --- | --- | --- | --- | --- |
| **jlcpcb** — `npx -y @jlcpcb/mcp@0.5.0` | `part-finder` | `component_search`: candidates with a datasheet link and an LCSC code in one call (distributor data — it finds a part; the maker's datasheet is the fact source) | Node | answered `tools/list` with 6 tools, on Node 18 and later; 0.5.0 answered it on 2026-12-26 |
| **espressif-docs** — `npx -y mcp-remote@0.19.0 https://mcp.espressif.com/docs` | `datasheet-reader` | `search_espressif_sources`: semantic search over Espressif's official documentation, for facts about the ESP32 itself | **Node 20 or newer** — `mcp-remote` fails on Node 18 with `ReferenceError: File is not defined` | "Espressif Documentation" 3.3.1 answered on Node 24; 0.19.0 started on 2026-12-26, but was not tried against Espressif's server |

spark's own server, `servers/mcp` (P1302), is not in `.mcp.json`: it is for Claude Desktop, off until you add its entry
(`servers/mcp/setup.sh` prints it), and it serves these tools: `show-layout`, with the surface's picture (the breadboard sheet, or a perfboard's two faces) as an App, `edit-layout`, which moves a part (no App), and `add-surface`, which adds a perfboard to the project (no App; its dry run is the read `add-surface-preview`), and, since P1485, `undo-layout-edit` and `redo-layout-edit`, which step a kept layout edit back and forward (the viewer draws their answer, and its History line runs them). Since P1534 it also serves `show-flow`, `needs`, `match`, `offer` and `tally`, which read a project (no App), and `requirements`, `pick`, `needs-set` and `build-board`, which write it: your client asks before each, and the viewer never runs one. It also serves `drawer`, which lists what you own, and `drawer-set`, which sets counts in your store (with `drawer-set-preview`, the dry run, as a read; on the page a count changes only through Keep on the shown preview, and if the drawer changed since that preview, Keep keeps nothing and the page shows the new preview). It also serves `check-design`, which runs every check of the design on a project and writes its check record (only `project` is given: the other inputs are found from it), and `check-firmware`, the free checks of the firmware (it runs the project's own tests on this machine, so say "Allow once", and only for a project that is already on your list: a folder that is not gets the line for your own terminal, and neither `pick` nor `init-project` lists such a folder here, its dry run included (P1939): it joins your list in your own terminal, with `scripts/init_project.py --project FOLDER`; a new project needs no terminal, because `init-project` makes one in a new or empty folder outside any git repository, with your goal in it, [#3189](https://github.com/xmejkal/spark/issues/3189)), and `run-scenario` only as its dry run (the free checks, no Wokwi minute): a paid run is never served here, and you run it yourself in your own terminal with `python3 scripts/run_scenario.py SCENARIO --project PROJECT`. Since P1696, on the page, Keep on a preview of `requirements`, `pick` and `needs-set` keeps nothing when the record it was planned from changed since, and shows the new preview. Since P1688 the dry runs of `requirements`, `pick` and `needs-set` are tools of their own, `requirements-preview`, `pick-preview` and `needs-set-preview`, which only read, so your client need not ask. Since P1661 it serves `init-project` and `flash-image` (the image only as a `sim/*.bin` of a project that holds `requirements.json`), and `look` and `deploy`: the deploy erases the board only with your yes, typed in your own terminal on the line its answer gives, or with a deploy grant you gave there earlier; the server never asks in its own window, and a yes in the chat is not one. While a deploy grant lasts, a deploy from Claude Desktop or Claude Code runs with no question. claude.ai, through `--online` or `--http`, gets `deploy` only as its dry run, as the page does (P1942). Over `--online` and `--http` the server serves the one project named at its start with `--project`, as the page does (P1943): a call there names no project, the server fills it in, and another folder is refused. Each path of a call is absolute (or starts with `~`), and `build-board` builds as the flow's build step, with `requirements` the file `requirements.json` of the folder `keep` names. The client is expected to ask you before it runs, and to keep the call for Claude alone; the host enforces both, not spark's server, which serves any name in its allow-list to any caller, and both are unchecked in Claude Desktop until the PO's try. See
[its README](../servers/mcp/README.md).

Both start in one exact version, so a new one reaches you only with an update of spark. The packages that they
load themselves still follow the ranges of their makers. To move one, read what changed in the
package, then change its version in `.mcp.json` and in the table above (`tests/test_tools.py` compares the two).

If `/mcp` shows espressif-docs failing, check which Node your shell starts: `node --version`. With
nvm, `nvm alias default 22` makes new sessions use Node 22.

## Offered — add them yourself

Each is one choice in `/spark:setup`; it adds the server for you (or, with `--project`, for this
project), not for every spark user. `/spark:setup remove <name>` takes it away again.

**wokwi** — drive a simulation interactively (start, press, read the serial port). Every run spends
minutes from your Wokwi plan, so spark itself only runs `wokwi-cli` when you ask.
```
/spark:setup add wokwi-mcp
```
Installs `wokwi-cli` if it is missing — Wokwi's own release binary for your machine, version 0.28.0,
its checksum checked, into `~/.local/share/spark/downloads/` (it is not an npm package) — and registers
the server by `wokwi-cli`'s full path, since wherever it lives is often not on the PATH Claude Code
starts. Needs `WOKWI_CLI_TOKEN`
set in your shell — never in a file you commit. Not checked here: the
check would start the paid simulator's server.

**sigrok** — a bench scope or logic analyzer, from the machine the instrument is plugged into.
```
/spark:setup add sigrok
```
Installs `sigrok-cli` (Homebrew) and registers the server. Needs
[KenosInc/sigrok-mcp-server](https://github.com/KenosInc/sigrok-mcp-server), which you install yourself.
Not checked here: neither is installed on the machine this was written on. spark's bench steps
(P73) will want it.

**KiCad** — not offered. The `kicad-mcp` package on PyPI drives a *running* KiCad editor through its
socket and asks for an OpenAI API key; under `uvx` it also fails to start with the newest `mcp`
library (`No module named 'mcp.server.fastmcp'`) unless run as `uvx --with "mcp<2" kicad-mcp`. spark
draws boards in tscircuit, so no step of its journey needs it.
