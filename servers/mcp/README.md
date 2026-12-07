# servers/mcp: spark's MCP server and its App (P1302)

A thin second frontend over the core. It serves its tools over stdio (Claude Desktop, Claude Code), with `--http` over Streamable HTTP (claude.ai through a tunnel, P1451), and with `--web` to a browser on one project ([below](#the-board-in-a-browser-p1687), P1687). It serves twenty-five tools, `show-layout`, `edit-layout`, `edit-layout-preview`, `add-surface`, `make-picture`, `undo-layout-edit`, `redo-layout-edit`, `show-flow`, `needs`, `match`, `offer`, `tally`, `requirements`, `requirements-preview`, `pick`, `pick-preview`, `needs-set`, `needs-set-preview`, `build-board`, `check-firmware`, `run-scenario`, `init-project`, `flash-image`, `look` and `deploy` (P1534: a chat reaches a project's needs, its build and its firmware checks; `run-scenario` only as its dry run; P1661: a project's setup, its flash image and the board, whose erase needs the person's own yes; P1688: the dry runs of `requirements`, `pick` and `needs-set` as reads), and one resource, `ui://spark/viewer.html`.
Claude Desktop shows the resource as an App: the surface's picture (the breadboard sheet, or a perfboard's two faces, side by side or one alone), opened on the finished board (P1768), with Back and Next and a "Wire it step by step" button that goes to step 1 and a light veil on a breadboard's steps after the first that leaves open the holes and parts the step puts in (P1549), and a pick of a part (a click or Tab, P1483: a ring, a readout of the part under the pointer or the picked one, Tell Claude and Copy). `edit-layout-preview` (the move shown before it is kept, P1491) shows the same App, which draws the plan as the move would leave it (P1575 #2238); `edit-layout` (a kept move, P1504) shows it too, opened on the finished board with the move marked, and `add-surface` and `make-picture` have no App. On a preview that is not kept, when the host can run a server tool, the App also shows one toggle, "Show the kept board" (P1592 #2265): a press runs `show-layout` with the `project` of the tool input and the move's own `surface` and shows the kept board with no marks, a press back shows the moved board again with no run, and each press tells Claude one line (the shell's `data-told-kept` or `data-told-move`, kept with the pick's line). The CLI has both views: `layout.py show --svg` (kept) and `layout.py edit --dry-run --svg` (moved). They are off until you add its entry to Claude Desktop's config. A wider server edits `ALLOW` in `spark_mcp/calls.py` (and `APP_FOR` for an Operation an App draws). The rules of every call (an absolute `project`, whose leading `~` the server expands, and `svg` set for an App's operation) are `McpRunPolicy` in `spark_mcp/policy.py`.

```mermaid
flowchart LR
    D[Claude Desktop] -- tools/call show-layout --> S[spark_mcp]
    D -- tools/call edit-layout --> S
    S --> R[CatalogueRunner] --> L[ShowLayout]
    R --> E[EditLayout]
    S -- content: the sentence, then the envelope without data.svg --> D
    S -- structuredContent: the whole envelope --> A[the App, viewer.html]
    D -- resources/read --> S
    C[claude.ai] -- HTTPS --> T[a tunnel that --online starts (Tailscale Funnel or localhost.run), or your own] -- 127.0.0.1:3917/secret path/mcp --> H[uvicorn and the SDK's streamable_http_app]
    H --> S
    B[Chrome] -- GET /, the bundle --> W[--web: 127.0.0.1:3917, stateless, JSON]
    B -- POST /mcp tools/call, Bearer --> W
    W --> S
```

Every job serves the one `make_server()`, so a tool cannot exist on one and not on the other. `--web` serves the same ones, with its own rules (`WebRunPolicy`).

## Set up

It needs uv or Python 3.12 (and a `python3` to ask the venv's path, `spark_mcp/venv.py`, the one owner of it).

```
sh servers/mcp/setup.sh
```

It makes the venv `<store>/venvs/mcp` if it is missing (the default store: `XDG_DATA_HOME/spark`, else
`~/.local/share/spark`; `uv` or `python3.12`), installs `requirements.txt` into it when the venv cannot import one of its packages (`mcp==2.3.0`, and what
the bench tools import in the server's process: `littlefs-python` for `flash-image`, `esptool` and `mpremote` for `look` and
`deploy`, at `data/tools.json`'s versions; P1661). A venv made before P1661 lacks the bench tools, so they answer
`tool_missing`: run `sh servers/mcp/setup.sh` again. It prints the entry for the `mcpServers` of Claude Desktop's config,
with this checkout's paths:

```
"spark": {
  "command": "<store>/venvs/mcp/bin/python",
  "args": ["-m", "spark_mcp"],
  "env": {"PYTHONPATH": "<repo>/servers/mcp"}
}
```

It edits no config. You paste the entry and restart Claude Desktop. Add `"SPARK_HOME": "<a store>"` to `env` to give the
server another store than the default. The venv stays in the default store whatever `SPARK_HOME` the entry sets.

## Settings

| Setting | Default | Layer |
| --- | --- | --- |
| the server's Python | `<store>/venvs/mcp/bin/python` | your machine, never the repo |
| the entry | absent: off | your Claude Desktop config |
| `SPARK_HOME` of the server | spark's default store | the entry's `env` |
| the project | none: each call names its project argument (`project`; `requirements` and `keep` of `build-board`; the first item of `project_and_picks` of `pick` and of `project_and_items` of `needs-set`). Every path of a call (`Operation.path_arguments`: `project`, `keep`, `requirements`, `replies`, `answers`, `circuit`, `files`, `output`, `micropython`; a board's `port` is a device name, no path) is an absolute path or one that starts with `~` (the form that spark's answers show); a call with none, or a relative one (`.` too), is refused, and the server's working folder is never read. When the checkout this server runs from holds a folder of the relative name that holds `requirements.json`, the refusal of `project` names its path. A flash image (`firmware`) is relative to the simulation project, and a `scenario` of `run-scenario` is relative to the project (it must resolve inside it), as the CLI says: neither is a path of this rule. `micropython` is a path. An Operation that writes inside its project declares where (`Operation.inside_project`, P1661): `scenario` anywhere in the project, `files` anywhere in it and `output` only as a `sim/*.bin` of it, each resolved with its links followed (`resolves_inside` in the core), and such a call's project must hold `requirements.json` | each call |
| the served tools, `show-layout`, `edit-layout`, `edit-layout-preview`, `add-surface`, `make-picture`, `undo-layout-edit`, `redo-layout-edit`, `show-flow`, `needs`, `match`, `offer`, `tally`, `requirements`, `pick`, `needs-set`, `build-board`, `check-firmware`, `run-scenario`, `init-project`, `flash-image`, `look` and `deploy` | `ALLOW` in `calls.py` | code |
| the Operations whose dry run is a tool of its own, `<op>-preview` (today `edit-layout`, `needs-set`, `pick` and `requirements`) | `PREVIEWED` in `calls.py` | code |
| the transport | stdio; Streamable HTTP with `--http`; a browser's page with `--web` | the command |
| the project of `--web` | none: `--web` refuses to start without `--project`, on a folder with no `requirements.json`, or on one that is not on the store's list of projects (its refusal names the `init_project.py --project` line that lists it) | the command (`--project`) |
| the token of `--web` | a new one on each start (`secrets.token_urlsafe(32)`), in the address's fragment; never the Keychain's or `SPARK_MCP_TOKEN` | code |
| the port of `--http` and `--online` | 3917 | the command (`--port`) |
| the tunnel's host | none | the command (`--allow-host HOST`, repeatable, exact) |
| the tunnel of `--online` | `localhost.run` | your environment (`SPARK_MCP_TUNNEL`, such as `funnel`), and the command for one run (`--tunnel`) |
| the host of Funnel | read from Tailscale (`<machine>.<tailnet>.ts.net`); Funnel serves 127.0.0.1 or localhost only | Tailscale |
| the secret path of `--online` | made at the first successful start and kept in the Keychain (item `spark-mcp`, account `path`) | `--make-path` makes a new one |
| the secret path of `--http` | new on each start | code |
| the kept path across tunnels | one path for every `--online` tunnel; localhost.run ends TLS on its servers, so after a run over it, make a new path with `--make-path` before you rely on that path with Funnel | `--make-path` |
| how long `--online` stays on | 60 minutes | the command (`--minutes`) |
| where `--online` keeps its URL and what `--online-stop` needs | `<store>/mcp-online.json`, 0600, removed at the end | code (`OnlineState`) |
| the address of `--http` | loopback only (127.0.0.1, localhost, ::1); any other host is refused: a tunnel is the way in | code (`HttpTransportSettings`) |
| the bearer token of `--http` | none: the server refuses to start without one. A token has 32 or more characters of `A-Z a-z 0-9 - _`; the environment variable `SPARK_MCP_TOKEN` wins, then the macOS Keychain item `spark-mcp` (account `bearer`) | your machine (`--make-token`, `--revoke-token`) |

## Serve claude.ai through a tunnel (P1451)

`python -m spark_mcp --http --allow-host <the tunnel's host>` serves the same tools over Streamable HTTP on 127.0.0.1:3917, at a **secret path** (`/<secret path>/mcp`) that is new on each start of `--http` (`--online` keeps its own) and has 192 bits. `python -m spark_mcp --help` is the one help of its flags. With `--online` (P1752) spark starts the tunnel too, and this is the short way:

1. Once, `--make-token` in your own terminal (step 0 below).
2. `sh servers/mcp/serve.sh --online` (or `/spark:online` in Claude Code; `--minutes N` sets the time, 60 by default). It starts `ssh -R` to localhost.run (free, no account, a new host on each start), or with `--tunnel funnel` (or `SPARK_MCP_TUNNEL=funnel`) runs `tailscale funnel --bg --https=443` to a fixed host `<machine>.<tailnet>.ts.net`, reads the host, serves `--http` in the same process with that host allowed, and puts the connector URL **on your clipboard and in `<store>/mcp-online.json` (0600)**. It shows the URL on stderr only when stderr is a terminal, so no agent's transcript holds it. Paste it into claude.ai as in step 3.
3. It stops by itself at the time limit, on Ctrl-C, when the tunnel ends, or with `sh servers/mcp/serve.sh --online-stop` from another terminal: the tunnel closes first, then the local server. A tool call that runs holds the end of the local server until it finishes, so `--online-stop` can say "still stopping": the tunnel is closed already.

The way with two terminals below is the fallback, for your own tunnel. There the tunnel is outside spark: run it yourself, in your own terminal, because the start line prints the secret path once to stderr, and an agent's transcript would keep it.

0. Once, in your own terminal (never through an agent: it refuses a pipe, so no transcript holds the token): `SPARK_HOME=<a store> PYTHONPATH=<repo>/servers/mcp <store>/venvs/mcp/bin/python -m spark_mcp --make-token`. It keeps a new token in the macOS Keychain, copies it to your clipboard and shows it once, in both forms of Claude's dialog.
1. Terminal A, the tunnel first: `ssh -R 80:127.0.0.1:3917 nokey@localhost.run` (free, no account, no install; the domain rotates on each run). Note its host, like `<id>.lhr.life`.
2. Terminal B: `SPARK_HOME=<a store> PYTHONPATH=<repo>/servers/mcp <store>/venvs/mcp/bin/python -m spark_mcp --http --allow-host <that host>`. Copy the connector URL from its start line. It ends with `(token: set)`: without a token the server exits 2 and says "no token: run `python -m spark_mcp --make-token` in your own terminal first" (then the rest of its sentence), and never serves open.
3. claude.ai: Settings, Connectors, Add custom connector, paste the URL, open Advanced and give the token in the form your dialog has: in **Request headers**, header `Authorization` with the value `Bearer <the token>`; or, where the form says **Send as: Authorization: Bearer**, the token alone. Then ask for `show-layout` of a built project.
4. At the end stop both with Ctrl-C. The old secret path is dead; the token stays until you make a new one (`--make-token` again replaces it) or remove it (`--revoke-token`; if `SPARK_MCP_TOKEN` is set, that variable still serves and you unset it). A running `--http` server reads the token again every 5 seconds: after a revoke it refuses every request within about 5 seconds, and after a new token it accepts only the new one (P1607). A variable set in the server's own environment changes only with a restart. A stream or tool call already open before a revoke runs until it closes.

Claude cannot edit a connector's auth after you add it. After a new token, or a wrong paste, remove the connector and add it again (the secret path of `--http` changes on each start, so its URL needs a paste each time; `--online` keeps its own, so with `--tunnel funnel` the URL stays).

A Cloudflare quick tunnel does not work: claude.ai stops after `initialize` (spike P1449).

**Two guards stand against a tunnel: the secret path and the bearer token.** Every request needs `Authorization: Bearer <token>` (a wrong or missing one gets a bare 401 with an empty body, asked before the path (404) and the Host check (421); the compare is `hmac.compare_digest`), and the path holds a secret (new on each start of `--http`; `--online` keeps it in the Keychain, account `path`, so the connector is added once). Funnel ends TLS on this Mac, so Tailscale's relays do not see the headers; its `.ts.net` host is public and fixed, so the time limit matters more. The token is made by `--make-token` (`secrets.token_urlsafe(32)`, 256 bits), kept in the Keychain through the stdin of `security -i`, so it never shows in `ps`, and shown only to a terminal. It guards against a leaked URL, not against the tunnel's operator: localhost.run ends TLS, so it sees the headers as well as the URL. The SDK's Host check is a DNS-rebinding guard, not a tunnel guard: a tunnel that rewrites Host to `127.0.0.1:<port>` (with the port; a Host with no port gets 421) passes the loopback rule even without `--allow-host`. `edit-layout` writes (`edit-layout-preview` reads only), so run the tunnel only while you try it. The access log of uvicorn is off, because it prints the path. A bind to any other address is refused. The guard is an `Authenticator` (`spark_mcp/authenticator.py`): `BearerToken` is the first member, and OAuth, which claude.ai's custom connectors do not yet manage, will be the next behind the same seam in `serve_http`. Over stdio and `--http` a call runs at a time: a long one blocks the others. Under `--web` each call runs in a worker thread (P1690), so a build of a minute holds no other request.

Whether claude.ai sends the `Authorization` header on every request, `initialize` included, is unchecked until the PO's try. The Keychain read through `security -i` is unchecked on a real Keychain; `--make-token` reads it back and shows no token when it does not match.

Each App tool carries the flat `_meta["ui/resourceUri"]` beside `_meta.ui.resourceUri` (as ext-apps' `registerAppTool` writes it), and `resources/list` carries the resource's `_meta`, because claude.ai drew no App with the nested key alone (P1757, the online look of 2026-12-07). Until the next online look it is unchecked whether claude.ai draws it now, and whether it asks before `edit-layout`. `--http` is stateful (SSE, an `mcp-session-id`); `--web` is stateless JSON. claude.ai likely uses protocol 2026-07-28 (`server/discover`), which the tests cover for `tools/list` only.

## The board in a browser (P1687)

**One write at a time under `--web` (P1690).** A call that is not read-only (by its effects, as `hints_of` says) takes the start's one `WriteSlot`. While another one holds it, a second such call is refused at once with the core code `write_running`, never queued, so a reload or a second tab cannot start a second build. A read, a preview and a dry run take no slot and answer while a build runs. The slot is per process: a CLI run beside the page is not kept out.
**Ctrl-C during a build.** The first one waits for the running build, up to `BUILD_TIMEOUT_S` (900 s), so the project is not left half written. A second one stops the server's loop. A third, at exit, can cut the build in the middle of a write (anyio's worker thread is not a daemon). No test checks these three claims.

`python -m spark_mcp --web --project <a built project>` serves spark's journey to Chrome (P1688): the page opens on the home, a view of `show-flow` (P1732: the title, each station with its status, the NOW sentence and one button; the Tool menu and the generic form show only with `?dev` in the address), where
the project stands (its NOW sentence and heading are the core's own `says_on_page` and `heading_on_page`, put in place of `says` and `heading` by `WebRunPolicy.for_host` with `host_words.on_page`, P1733: the page names no chat and no slash command; a sentence with no page words yet keeps the chat's), and every served tool has a screen there (`deploy` as its dry run alone); `needs` opens its own page (P1689): the needs, each one's candidates with their pictures, the cost line, and Pick this, then Keep this pick. `requirements` shows its preview (the board and the parts with their pictures, what the picks leave off), Keep, then Build the board; `build-board` shows its stages as chips, the files it kept and The board (P1690). With `?surface=` it opens the board's viewer and editor
instead: the steps, the pick, the drag, Keep, Undo and Redo, as the App in Claude Desktop has them. It is the same server, the same
bundle (`screens/app/viewer.html`) and the same calls; the page speaks MCP `tools/list` and `tools/call` with one `fetch` per call
(`screens/src/web_bridge.ts`).

```mermaid
flowchart LR
    page["the page (ToolScreen)"] -- "tools/list" --> S["spark_mcp --web"]
    page -- "a read: tools/call" --> S
    page -- "a previewed write: <op>-preview, then Keep: <op>" --> S
    page -- "any other write: the yes card, then Yes: <op>" --> S
    S -- "WebRunPolicy fills the project" --> core["CatalogueRunner"]
```

```
SPARK_HOME=<a store> PYTHONPATH=<repo>/servers/mcp <store>/venvs/mcp/bin/python -m spark_mcp --web --project <a built project>
```

The start line prints `http://127.0.0.1:3917/#<token>` and opens it in the default browser (`BROWSER` names another, as Python's
`webbrowser` reads it). Add `?surface=perfboard` before the `#` for a project's perfboard. Ctrl-C stops the server, and the token
dies with it. `--port` sets the port; `--host` takes 127.0.0.1, localhost or ::1.

- **One project per start.** The page names no project, and the server fills in its own (`WebRunPolicy` in `policy.py`): the page
  holds no path, and the tool list names no project place. Each Operation says its project places (`project_places`, static) and what it fills in
  them (`fills_in(project)`, P1691): a single place gets its value when it is empty or missing (`project` and
  `keep` the project, `build-board`'s `requirements` its `requirements.json`), and `flash-image` also gets `files` (the project's `firmware/`) and
  `output` (the image that `sim/wokwi.toml` names, else `sim/flash-with-firmware.bin`), named in the tool's `_meta` `spark/fills` for the page's yes card; a bad
  firmware line gives no `output`, so it stays required and the run refuses in its own words. `choices_in(project)` lists the project's scenarios as the
  `enum` of `run-scenario`'s `scenario`. The paid scenario run stays a line to copy; a list's first item gets the project before the page's
  items (`project_and_picks` of `pick`, `project_and_items` of `needs-set`, which stay required and list the rest). A place that is
  not exactly that value after `Path.resolve`, a subfolder too, is refused, and so is any other path of a call that lies outside the
  project. `McpRunPolicy`'s own rules run first, so every guard of the
  base holds in the browser too (decision 15). The folder must be on the store's list of projects, or the start refuses with the
  `init_project.py --project` line that lists it.
- **Every tool**, and `deploy` as its dry run (P1692): the one dry-only map of a host (`WEB_DRY_ONLY` in `calls.py`, the stdio `DRY_ONLY` and `deploy`)
  lists `dry_run` as required and `const` true, with the hints of the entry's own dry run (`DryOnly.preset`: a read for `run-scenario`, and for `deploy` its widest dry run, with `no_simulation` true, which runs the compile check, so its hints say reads and runs and the page asks first, P1738; deploy lists `no_simulation` and hides `replies`, the agent's), and the policy refuses any other call, a missing `dry_run` too, naming the cost of the real run (each entry of the map is a `DryOnly`: the cost, the line the person runs, the arguments left out, the preset), with
  `bad_argument` and no run. The real deploy erases and writes the board, and that yes stays in the person's terminal. `DeployView` has one
  button that sends the dry run (the maker's form draws the port alone, and a step's button brings `no_simulation`), and `LookView` the look (a yes card first, since the board restarts), whose deploy step is only a line to copy,
  with the erase said before it (the step's own `deletes` effect). `--web` leaves the home folder out of `data.commands` (it shows `"$HOME"`) and does not send the agent's own step (the one with the replies-file placeholder).
- **Each next step carries `values` and `pressable`** (P1738, `WebRunPolicy._press_of`), so the page computes neither. `values` is what the core's one
  parse of the step's argv (`cli.values_of`) gives the tool's listed arguments, with no project place and no default (the free dry run: `no_simulation` and
  `dry_run` true). `pressable` is true when the step's Operation is listed, it needs no typed yes (`needs_yes`: the real deploy), no word of its argv is a
  placeholder that someone still fills in (`<part>`), and an Operation served as its dry run alone has `dry_run` true. A step that needs the person is
  pressable here: on `--web` the press is the person's own act (P1686). A step's button opens its tool with its `values`, under what the form sends. The
  stdio App never reads these keys.
- **One generic screen per tool** (`screens/src/tool_screen.ts`), drawn from the tool list alone: the form from its `inputSchema` (each
  label the argument's own help), the answer's status, findings, `data` and `next` steps (a step the server lists is a button that opens
  its screen, unless it needs the person's own act; any other is the line the server sends, `renderers.copy_line`'s, to copy). Each
  tool of `--web` also carries `_meta` `spark/effects` (the core's effect words) and `spark/project` (the project's name), which the
  yes card says. A read (`readOnlyHint`) runs. A write whose `<op>-preview` is listed runs the preview,
  and Keep runs the write with the same values. Any other write shows a yes card, the tool's own description and the values, and runs
  on Yes. A tool an App draws (`show-layout`) draws the board under the journey.
- **A token per start, in the fragment.** A fragment reaches no server, log or Referer. The page keeps the token in `sessionStorage`
  (a reload keeps it, a closed tab loses it) and clears the address with `history.replaceState`. Every POST to `/mcp` needs
  `Authorization: Bearer <token>`, else a bare 401. Only `GET /` passes with none: the bundle holds no data, no path and no token.
- **Its own port only.** The Host and Origin checks take 127.0.0.1, localhost and [::1] on the start's own port; a page on another
  loopback port gets 403. `--web` refuses `--allow-host`: no tunnel carries the page's writes.
- **No version header.** The page sends `Accept: application/json, text/event-stream` and no `MCP-Protocol-Version`: the MCP Apps
  version (2026-01-26) is no transport version, and the server answers it 400.
- **No Claude.** Tell Claude hides in a browser, and the pick and a drop's words go nowhere; Copy works.

Two known limits, both on this Mac and for its own user only, and both end when the server stops:

- The first address, with the token in its fragment, can stay in the browser's history until `replaceState` clears it.
- With `BROWSER` set, the browser's command gets the address as an argument, so `ps` shows the token to the same user while
  that command runs.

The page asks for Keep or a yes card; the server does not demand either: whoever holds the start's token can call a write directly
(P1686 decision 1), as Claude can over stdio. The person's press on Keep, Undo or Redo, Keep on a shown preview or Yes on the yes card is the yes for a write from the page (the
PO's rule of 2026-12-03 for the App, and spark-main's decision 1 on P1686 for `--web`). Keep on the previews of `needs-set`, `pick` and
`requirements` checks no fingerprint: a record that changes between the preview and Keep is still written (accepted for P1688,
decision 3). Under `--web` a build holds no other read, and a second write is refused with `write_running`. Not checked by a test: the page in a real Chrome (the PR's
look), and that the App in Claude Desktop still draws after the bundle's new `connect-src 'self'` and `chooseBridge` (a person's look).

## What a call sends

One run of `show-layout`, with `svg` set by the server (the listed schema has no `svg`, and a call's own is ignored). It has no `seen` either (P1579): that argument is the viewer App's, the fingerprint of the scene it holds, and a call that gives it the fingerprint now gets `data` null and the note `scene_current`. The envelope's `tool` is `spark-mcp`, the frontend that ran it, as the CLI's names its script; the server's own name is `spark`. The listed schema of `show-layout` and `edit-layout` holds `track_routing` (P1559, P1587), an enum of `one-pass`, `rail-crossing` and `bus-together` that follows from the same list, and `trail_spacing` (P1523), an enum of `close`, `one-free-pad` and `strict` that follows from the layout kinds' own `settings` list; it sets a perfboard's trail spacing for one call, and a breadboard refuses it (`bad_argument`). The envelope always carries empty `notes` and `assumptions`. `content` is the text for Claude. Its last part is the envelope without `data.svg`: 5 to 8 KB. A call that the viewer drew starts with one more part, the sentence `APP_SAYS` in `calls.py` holds: the viewer already shows this layout, opened on the finished board with a button that walks its steps from the first, so Claude knows that a picture is shown. The tool's description ends with the same sentence. A refused call, a stopped plan and any run with no picture get no sentence: the envelope only.
`structuredContent` is the whole envelope, 25 KB for a breadboard and 153,720 bytes for a perfboard's two faces (P1530; measured on the fixture `button-light.perfboard.scene.json`, the CLI's envelope of button-light on the FIT0193 as the contract test writes it), for the App. Whether Claude Desktop keeps `structuredContent` out of
Claude's context is checked by a person (the PR's checklist). The App calls one tool, `show-layout` with `seen` (P1579, `revalidator.ts`: on focus, when the view turns visible and every 30 s, it asks whether the layout it shows is current and draws a new one), and its runner (`OperationRunner`, P1575) may call a tool only when the host announces `serverTools` at `ui/initialize`. The drag of a perfboard trail (P1636) and of a breadboard part or jumper end (P1637, which also runs `show-layout` with `holes: "all"` once for each surface) run `edit-layout-preview` that way and nothing else. After each drop of either board, the App tells Claude spark's own words for it (`data.tell`, or the finding of a refused one) by `ui/update-model-context`, and never a sentence of its own. The writes an App may call are `edit-layout` (P1577, #2240), from the Keep button of a shown preview: it runs `edit-layout` with the preview's own values and `seen` (the preview's `data.fingerprint`), and the press is the yes; and `undo-layout-edit` and `redo-layout-edit` (P1629, #2313), from the History line's Undo and Redo on a board as it stands: each runs with the board's project, surface, settings and `seen` (the board's `data.fingerprint`), through the one press path that Keep uses. `APP_WRITES` in `calls.py` is the one list of such writes, and `APP_RUNS` in `screens/src/app.ts` is the App's own list; a test keeps them in step. When the layout changed since the preview, `edit-layout` keeps nothing and answers `scene_changed`. Claude is told the outcome in one quiet line. It tells Claude a pick of a part by `ui/update-model-context` (once per pick, and an empty one when cleared) and, when the person presses Tell Claude, by `ui/message`; the resource's `_meta.ui.permissions` asks for `clipboardWrite` for its Copy button (`APP_META` in `calls.py`).

`add-surface` (P1500) is served the same way: no App, the same hints and visibility as `edit-layout`, and its `next` after a dry run is the write and after a write `show-layout`, both served here. `edit-layout` is drawn by the App too (P1504: `APP_FOR` and `APP_SAYS` hold it; its `_meta.ui.visibility` is `["model", "app"]`, P1577, and the server sets `svg` on it): its text starts with the viewer sentence, then the envelope without its picture and its `data.preview`, and `structuredContent` is the whole envelope. It moves a part (`part`, `pin`, `hole`, `turn`) or, since P1237 L4, a join (`join`, a list of one or two ends, and `holes`, a list of two holes); `clear` with `part` or `join` puts one back. Its hints are `readOnlyHint` false and `destructiveHint` true (a write replaces a kept edit, and a clear alone removes them), and its `_meta.ui.visibility` is `["model", "app"]` (`APP_WRITES`, P1577: the person's press on Keep on a shown preview is the yes, and Claude Desktop runs an App's call to a local stdio server with no prompt, the PO's test of 2026-12-05). Who may call is enforced by the host, not by this server: `call_tool` in `spark_mcp/__main__.py` serves any name in `ALLOW` to any caller, with no ask and no check of who calls, on stdio and on `--http` alike (the bearer token guards `--http`). The client should ask the person before Claude's own call, by `readOnlyHint` false: choose "Allow once", never "Always allow", or a later write may run with no ask. A dry run is the tool `edit-layout-preview`, below, which is read-only and needs no ask. Whether Claude Desktop does either is unchecked until the PO's try. A move that stands has `data.tell`. A refused move is status `problems` with its finding, not an error. A kept move's `next` is `show-layout`, which this server serves (its picture holds the edit at once; the write's own App draws the kept move on the finished board where the host shows Apps, so no second call is needed to show it), then the build, which this server serves (`build-board`, P1534); the `argv` is the CLI's, with the whole project path, in the person's own chat; Claude Desktop also logs server messages to `~/Library/Logs/Claude/mcp-server-spark.log`, which holds that path and stays on the machine. The write now draws both pictures and compares the ways, about 5 s more on the e-paper board (0.8 s to 6 s, P1573's timings).

`undo-layout-edit` and `redo-layout-edit` (P1485) are served as `edit-layout` is, with no preview tool (the dry run is their own `dry_run`): the hints of `edit-layout` (`readOnlyHint` false, `destructiveHint` true), the viewer as their App (P1629, #2313: `APP_FOR` and `APP_SAYS` hold them, so the server sets `svg` on them and the App draws the layout after the step, with what moved marked) and `_meta.ui.visibility` `["model", "app"]` (`APP_WRITES`). A refused step (status `problems`, e.g. `scene_changed`) is shown as its findings and its text has no viewer sentence. `seen` is never listed to a model. An undo puts the surface back as it was before its newest kept edit, a redo puts an undone edit forward again, and the answer's `data.history` says what is left of each; the `next` of a dry run is the write and of a write `show-layout`, both served here. With nothing to step through the status is `problems` (`nothing_to_undo`, `nothing_to_redo`), not an error.

`edit-layout-preview` (P1491) is the dry run of `edit-layout` as a tool of its own: the same run with `dry_run` true, which the server presets, so a call that says `dry_run` false still writes nothing and the schema lists no `dry_run`. Its hints come from the Operation's own `effects_of` for a dry run: `readOnlyHint` true, `destructiveHint` false, and no `_meta.ui.visibility` limit, so the viewer App may call it. The envelope is `edit-layout`'s (`op` stays `edit-layout`, and `next[0]` is the write, served here), the same as the CLI's `layout.py edit --dry-run --svg --json` apart from `tool` and the `argv` of each next step. The server sets `svg` on it (the Operation's `--svg`, never listed, never set by a model): the picture of the plan after the edit, or as it stands when the place check refuses the edit, is `data.scene.svg`. Claude's text leaves it out. The preview links the viewer (P1575 #2238: `sceneOf` takes the scene from `data.scene`), so a call that carries the picture starts with its own `APP_SAYS` sentence (where the host shows MCP Apps, the viewer draws this move as the plan would stand, and Claude cannot tell whether it did) and the tool's description ends with it; a refused move (status `problems`) is shown as its findings, not a plan, and its text has no viewer sentence; the viewer draws only spark's own SVG vocabulary (`screens/src/svg_vocabulary.ts`) and refuses any other picture whole; `tests/test_svg_vocabulary.py` fails when a renderer writes a name that the list lacks. The App's page carries a CSP meta (`build_app.ts`) that admits its one inline script by hash: it adds to the host's default (`default-src 'none'`, `frame-src 'none'`, which allows inline script), so the strictest of both holds. It needs no ask, because it is read-only. `data.preview` (P1504, `scripts/spark/layout/move_preview.py`) is what the App marks the move with: Python's strip words, and for each changed part its old and new boxes, its ghost (the part's own group from the picture before the edit) and a tag with its own place (`tag_at`, P1591, clear of every part body, label, caption, way and other tag), and for each changed join its old and new way and its tag word, with a place (`tag_at`) and the size of its words (`tag_extent`) only where the picture draws the tag: not every changed join has a tag (the edited join, a put-back and a join not drawn do; a join that rides on the moved part and a rewired or re-routed one have none, P1705), all in one `tag_size`. Each change also has its `rank`, its `words` (its holes before and after) and its `because`, its `subject`, each join the `parts` at its ends, and the preview its `groups` (Moved, Moved to fit, and the surface's join noun in the plural), so the App counts and words nothing (P1705, `ChangeList`). The App opens on the last step, the finished board, draws the marks on that step only (Back walks the steps and shows none; an unkept move keeps its strip and its line "Preview · step N of M", and a kept one shows a plain line and no strip, P1594) and puts the strip of Python's words over them ("Preview: nothing is kept yet." or, after a write, "Kept. This move is now the layout.", each followed by one sentence for the person that Python writes from `data.preview`'s own facts, P1593: "TactileButton, pin A, moves to 16t.e, turned 90°. LedRed5mm and R1 move to fit, and 2 jumpers are rewired.", in the past after a write; the edit's `tell` is Claude's and is not in the strip; no file path). Claude's text leaves `data.preview` out (`_without_svg`). A write tool and its preview are two names for one plan: preview, then write.

`make-picture` (P1467 F4) has no App and is read-only: `readOnlyHint` true, no `_meta`. Its arguments are `part_id`, `family`, `parameters` (an array of `"KEY=VALUE"` strings), `maker` and `project`; the description is the help of `--make-picture`. Its `data.svg` is a whole SVG file, and it stays in the text Claude reads, up to 65,536 bytes of UTF-8 (`SVG_TEXT_MAX_BYTES` in `policy.py`; the largest picture spark draws today is 21,104). Over that, `svg` is null, the status is `problems` with one `no_picture` problem, and `data.declines` gains a decline of `spark-mcp` that says so and names the Operation's own next steps (`MakePicture.oversize_steps`): for a part, call `make-picture` again with `maker` `frame` (a small drawing of the part's frame), then the shell command; for a `family`, the shell command alone. `structuredContent` is capped the same way, so no svg over the cap leaves the server. A null `data.pins_on_holes` is no pass (it says nothing was checked).

## The needs and the build (P1534)

`show-flow`, `needs`, `match`, `offer` and `tally` read a project and are listed as reads, with no App. `requirements`, `pick`, `needs-set` and `build-board` write it: `readOnlyHint` false, `destructiveHint` true and `_meta.ui.visibility` `["model"]`, so Claude Desktop asks before each call and the viewer App never runs one (none is in `APP_WRITES`; `APP_RUNS` in `screens/src/app.ts` is unchanged). A dry run of the first three (`dry_run`) writes nothing but still asks, because the hints are those of the class. claude.ai asked nothing before a write in the PO's try (P1517, open), so these four can run there unasked.

The call's own words come from the catalogue: the schema, the description and the hints are the Operation's row, and one test compares each tool with it. `pick` takes `project_and_picks`, a list whose first item is the project and the others `NEED=ID`; `needs-set` takes `project_and_items`, the project and then the list of needs as a JSON array; `passed_over` is a JSON object, not a file. `requirements` finishes no removal in a chat, because its yes comes only through a `--replies` file.

`build-board` is served as the flow's build step (`build-board <project>/requirements.json --keep <project>`, `offer_steps.build_step`): `requirements` and `keep` are required (a call with neither would build the reference design into a person's project), `requirements` must be `<keep>/requirements.json` (`offer_steps.kept_requirements`; the listed help says so), and `sim_dir` is not listed and is refused (the simulation project goes to `<keep>/sim`). The Operation itself says this (`BuildBoard.step_refusal`, `unset_in_step`, `step_help`), and the policy asks every Operation the same. After a kept edit (`edit-layout`) the next build draws the sheet from it, so the call is the step after a move: `breadboard.md` then differs. The paths' mask is made for the project that the Operation writes to (`Operation.written_project`), so `keep` is masked as `project` is. A next step of an answer carries no `SPARK_HOME` over this server (`calls._without_store`): the server's own store serves each step, and a store path other than the default would show the person's folder. The run needs the toolchain that the build asks for; a machine without it answers `could-not-run` with the fix, never a pass.

### A long call

Known: `call_tool` runs the build synchronously inside an async handler (`__main__.py`), so stdio serves nothing else until it ends, and the App's 30-second re-check waits behind it (a long one blocks the others); it draws after the build. A reference build took 7 s on 2026-11-01, and a build of `button-light-xiao` took 8 s on 2026-12-06. Unknown: Claude Desktop's time limit for a model's `tools/call` on a local stdio server, and the time of a cold build; P1443 ([#2068](https://github.com/xmejkal/spark/issues/2068)) times the App's `callServerTool`, another path, so a model's `build-board` call is to be timed there too. No progress notification and no job is built before P1443 answers.

`look` and `deploy` (P1661) run longer, and nobody has timed a typical call. A look lists the boards (`mpremote devs`, 15 s at most) and reads the chip (`esptool flash-id`, 60 s at most); after a failed read the board doctor reads 2 s of the console (12 s at most); with `no_simulation` the compile adds up to 30 s: about 2 minutes at most. A deploy looks again, then erases and writes with no time limit of its own, then waits for `ready` (20 s) and the port (10 s and 7 s), and a board left in download mode adds a RESET wait of 60 s. Over the client's limit the run still finishes in the server: the deploy writes its board log and the store's record, and the answer goes to a client that may have stopped waiting. After a lost answer, call `look`: it reads the last deploy from the store (`last_deploy`) and gives a new token, so a second deploy is never blind; `show-flow` shows the deploy phase too. Whether Claude Desktop sends a cancel, and what the SDK does with one while the handler blocks, is unchecked: a cancel can only land after the handler returns, so it never cuts a flash in half. A quit can: Claude Desktop quitting sends the server SIGTERM, which `serve_stdio` makes the Ctrl-C of a running call (`__main__.quit_as_interrupt`; between calls it ends the server as before, because an interrupt inside the SDK's loop can hang it), so a flash cut there writes "flash not finished" in the board log and the store, as P1096's Ctrl-C does, and the look after it says so. Over `--http` uvicorn's own handler lets the call finish.

`check-firmware` is served whole: it reads the project, runs its imports (5 s each) and its own tests (60 s at most) in child processes on this machine, and writes the check record, so it is listed as a write and the client asks before each call. A child gets only the variables `PATH`, `HOME`, `LANG`, the seven locale names `LC_ALL`, `LC_CTYPE`, `LC_COLLATE`, `LC_MESSAGES`, `LC_MONETARY`, `LC_NUMERIC` and `LC_TIME`, `TMPDIR` and `TZ` (`isolated_python.ALLOWED_NAME`, an allow-list: P1678 #2394), so the Wokwi token, `SSH_AUTH_SOCK` and any other variable of the shell never reach a project's own code; the tests are the project's own Python, so `McpRunPolicy.why_not` runs them only for a project that is already on the store's projects list (P1675: the Operation declares `runs_project_code`, and the policy asks `store.find_listed_name`): a folder that is not listed is refused before any program starts, with the line for the person's own terminal (`scripts/init_project.py --project FOLDER`). Over MCP only `init-project`, behind the client's ask that names the folder, adds a folder to the list: an Operation that lists the folder as a side effect (`pick`, `step`, `move-hold`) declares `lists_project` and is refused on an unlisted folder the same way (a dry run is not). A listed project's code still runs as the person, with the person's filesystem reach, and the client's ask guards each call. `run-scenario` is served ONLY as its dry run (P1534 PR 2): its free checks, no token, no Wokwi minute, nothing written. A paid run spends Wokwi CI minutes, and that is the person's own decision, so a call whose `dry_run` is not true (a missing one too) is refused by `McpRunPolicy.why_not` (the server's own gate, `calls.DRY_ONLY`) before any program starts, with the CLI line that the person runs themselves (the script's whole path). The token in the shell or the entry is no gate, because a server added with `claude mcp add` inherits the shell's. The tool is listed with the hints of a dry run (read-only), `scenario` and `dry_run` (`const: true`) are required, and the `scenario` must resolve inside the project (`..`, an absolute path outside and `~` are refused: the Operation declares it, `RunScenario.inside_project`, and `McpRunPolicy.why_not` checks it, P1661). The listed `required` is the required paths plus each Argument that the Operation marks `required`.

## The project, the image and the board (P1661)

`init-project` and `flash-image` are served whole, listed as writes for the model only (`readOnlyHint` false, `destructiveHint` true, `_meta.ui.visibility` `["model"]`), so the client asks before each and, in Claude, the viewer App never runs one (on `--web` the page runs `flash-image` from its yes card, P1691). `init-project` sets a folder up as `/spark:init` does; the folder must exist, a chat cannot make one, and its brief stays null where the answers would need a file (`answers`, the name's reply). A dry run writes nothing but still asks, because the hints are those of the class. It adds the folder to the store's projects list, so any absolute folder can become a known project (P1675). `flash-image` writes the image only as a `sim/*.bin` inside a project that holds `requirements.json`, from `files` inside that project: a call that names any other place (an absolute path elsewhere, `..`, `~`, a link out, the project's own `.zshrc`) is refused before anything is written. `micropython` and `replies` are read, from any absolute path.

`look` and `deploy` are served whole, also for the model only. The look reads the board (it restarts the chip, and erases nothing); the deploy erases ALL of the board's flash and writes the image. The yes that opens the erase is the area's own gate (`deploy_gate.require_open_gate`), never this server, and over MCP it has only two forms:

1. **The person types `yes` in their own terminal.** A chat's deploy answers `could-not-run` with `no_terminal`, and `data.run_in_terminal` is the line for the person's own terminal, whole as the CLI's (the server's mask keeps the bench's pasted places raw, `bench_privacy.PASTED`); over MCP the bench's `PASTED` keys (`run_in_terminal`, `board_log`, `commands`, `repl_command`) and `PASTED_CODES` keep their paths whole, as the CLI does; `next` holds the same deploy and the grant line. The server never asks in its own window: `CatalogueRunner` binds `terminal` false (`cli.bound_builder`, `TERMINAL_DEST`), so the bench's yes is not live, on stdio and on `--http` started in a terminal alike. A "yes" or "go ahead" typed in the chat is not the yes.
2. **A deploy grant the person gave earlier in their own terminal** (`grant.py --scope deploy`). While it lasts, a chat's deploy after a matched look erases and writes with no further question. `issue-grant` is not served, so no call makes a grant.

A relayed yes (another program's) never opens the erase. The client's ask before the call is a third guard, not the yes. The first look on a board that spark does not keep for the project asks a question that only a replies file or the terminal answers, so it runs once in the person's terminal (`look.py`), which keeps the board; after that a chat's look reads it with no question.

**A grant answers claude.ai too.** Its own words are "let Claude erase ALL of the flash of the board ... and write any passed image of any project, with no yes from you for each deploy" (`board_grant.DEPLOY_QUESTION`). Over `--http` claude.ai asked nothing before a write in the PO's try (P1517), so while a grant lasts a web chat's deploy runs unasked. Give no deploy grant while a web chat is connected.

```
chat: look(project)          -> esptool flash-id (the board restarts) -> token, next: deploy
chat: deploy(project, token) -> look again -> gate:
        a stop / no token / a stale token  -> could-not-run, nothing erased
        a deploy grant + a matched look    -> erase + write (the person's yes, typed earlier in their terminal)
        else                               -> could-not-run `no_terminal`, data.run_in_terminal for the person
person, own terminal: deploy.py ... --token T  -> types yes -> erase + write
```

## When it fails

| What | What you see | The fix |
| --- | --- | --- |
| no venv | Claude Desktop lists the server as failed (expected, and checked in the PO's step); `tools/check_commit.py` says `could not run` for `test_mcp_server` | `sh servers/mcp/setup.sh` |
| no `mcp` package in the venv | the server exits at once; Desktop's log for it shows `No module named 'mcp'` | `sh servers/mcp/setup.sh` after removing the venv, or `uv pip install --python <venv>/bin/python -r servers/mcp/requirements.txt` |
| a missing bundle | `resources/read` fails, so the host shows no App; the error names the command | `bun screens/build_app.ts` |
| a move the place check refuses | a result that is no error, status `problems`, with the finding's sentence and fix. Nothing is written | Claude says it and picks another hole |
| no project in the call, or a path that is not absolute | an error result, `could-not-run`, with a fix that names the argument (for `project`, the checkout's folder of that name, when there is one); the App shows it. Nothing is written | Claude calls again with the absolute path |
| a `build-board` call that is not the flow's build step | an error result: `requirements` is not the file `requirements.json` of the folder `keep` names, or `sim_dir` is given. Nothing is built | Claude calls again with `requirements` `<keep>/requirements.json` and `keep` |
| a `run-scenario` call whose `dry_run` is not true, or whose `scenario` is outside the project | an error result, `bad_argument`, with the CLI line for the real run or the fix for the scenario. No program starts. The same holds for `deploy` on `--web` | Claude calls again with `dry_run` true; the person runs the real one in their own terminal |
| a project that is not built | an error result with the finding's sentence and fix (`not_built`); the App shows them | build the project (`check_spine.py --keep .`) |
| HTTP: 421 `Invalid Host header` | claude.ai or the tunnel is refused by the Host check | start the server with `--allow-host <the tunnel's current host>` (the free domain rotates) |
| HTTP: 401, empty body | the connector has no token or an old one (after `--make-token` again) | remove the connector and add it again with the new token (its auth cannot be edited) |
| HTTP: 404 | the connector's URL holds an old secret path (an `--http` server restarted, or `--make-path` ran) | copy the new connector URL into the connector |
| `--host` that is not loopback | exit 2 with "binds only to 127.0.0.1, localhost or ::1" | none: use a tunnel |
| `--http` with no token | exit 2 with "no token: run `python -m spark_mcp --make-token` in your own terminal first" | `--make-token` in your own terminal |
| `--online`: "localhost.run gave no host" | exit 1 after 30 seconds, the tunnel stopped | ssh out to port 22 must be allowed (a sandbox can block it); try again |
| `--online` on a port that is in use | uvicorn fails after the tunnel started, exit 1; the tunnel is stopped | free the port or give `--port` |
| `--online --tunnel funnel`: no `tailscale` command, Tailscale stopped or signed out, Funnel or HTTPS off for the tailnet, a host other than 127.0.0.1 or localhost | exit 1 with a sentence that names the step; nothing is changed | install Tailscale with its command line and sign in; connect; turn on HTTPS and Funnel in the admin console; start without `--host ::1` |
| `--online --tunnel funnel`: port 443 already serves something | exit 1; spark leaves it on. If it is exactly a proxy to this port, the sentence says it is probably a leftover of a spark run | `tailscale funnel status`, then `tailscale funnel --https=443 off` if you no longer need it |
| `--online-stop` or a stale start: "was not checked" | the run was gone and its tunnel's record could not be checked (a crash, or a Funnel that holds more than spark's proxy) | `tailscale funnel status` (funnel) or `ps -p <pid>` (localhost.run) |
| `--online`: "the Keychain keeps no secret path" | the Keychain did not keep the path (a sandbox can block it): this connector URL is new on each start | run in your own terminal |
| `--online` while one is on | exit 2, "already online until ..." | `--online-stop` |
| the tunnel ended early | the run ends by itself with exit 0 and says "the tunnel ended" | start again (a new host) |
| `--online-stop`: "still stopping" | the tunnel is closed; a tool call holds the local server | it ends after the call |
| `--online` from an agent in a sandbox | the Keychain read looks like "no token", or ssh is blocked | the person runs it in their terminal, or turns the sandbox off for this command |
| `--make-token` with no terminal | exit 2, no token shown or kept | run it in your own terminal |
| a store problem (`store_problem`, `breadboard/planned_layout.py`) | an error result with that finding; the App shows it. Untested: it was not reproduced, because `show-layout` on the golden projects never reads the store | the fix in the finding |

The App tells the host the document's size (`ui/notifications/size-changed`, `{ width, height }`) once after the first render and again when its content changes size, so the host can size the frame. The step line "Step N of M" stands above the words, and the words box is sized once per width to the tallest step's words, so nothing is cut and the sheet does not move between steps.

The App shows every finding of the envelope, in the envelope's own order, whenever the call is an error. Two sentences are fallbacks only, for a frame that would otherwise be blank: "The call failed and gave no finding." (an error result with no finding) and "Not connected: " (a host that never connected).

## Tests

`tests/test_mcp_server.py`: the spark side with no SDK, and a round trip that starts the server with the store's venv and
speaks JSON-RPC to it over stdio. `HttpTransportSettingsTest` tests the HTTP rules with no SDK, and `HttpRoundTripTest` starts `--http` once on loopback with a token made at run time and compares its tool list with stdio's, on both protocol paths, and checks the 401. `WebRunPolicyTest` tests `--web`'s rules with no SDK, and `WebRoundTripTest` starts `--web` once on a scratch
copy of a golden project (with `BROWSER=true`, so no browser opens) and checks the page, the token, the Origin port, the version header,
Keep and Undo, and the refusals. `tests/test_mcp_bearer.py` tests the guard, the token store and the make and revoke jobs with no SDK and a fake runner: no test reads or writes a real Keychain. `tests/test_mcp_online.py` tests `--online` (P1752) with no SDK and no network: a Python child stands in for ssh, and the rest are fakes; the CLI refusals are in `test_mcp_server.py`. Without the venv the gate stops (`check_commit.mcp_refusal`).
