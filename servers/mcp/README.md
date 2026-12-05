# servers/mcp: spark's MCP server and its App (P1302)

A thin second frontend over the core. It serves its tools over stdio (Claude Desktop, Claude Code) and, with `--http`, over Streamable HTTP (claude.ai through a tunnel, P1451). It serves seven tools, `show-layout`, `edit-layout`, `edit-layout-preview`, `add-surface`, `make-picture`, `undo-layout-edit` and `redo-layout-edit`, and one resource, `ui://spark/viewer.html`.
Claude Desktop shows the resource as an App: the surface's picture (the breadboard sheet, or a perfboard's two faces, side by side or one alone), with Back and Next from step 1 (a move opens on its last step, P1504) and a light veil on a breadboard's steps after the first that leaves open the holes and parts the step puts in (P1549), and a pick of a part (a click or Tab, P1483: a ring, a readout of the part under the pointer or the picked one, Tell Claude and Copy). `edit-layout-preview` (the move shown before it is kept, P1491) shows the same App, which draws the plan as the move would leave it (P1575 #2238); `edit-layout` (a kept move, P1504) shows it too, opened on the finished board with the move marked, and `add-surface` and `make-picture` have no App. On a preview that is not kept, when the host can run a server tool, the App also shows one toggle, "Show the kept board" (P1592 #2265): a press runs `show-layout` with the `project` of the tool input and the move's own `surface` and shows the kept board with no marks, a press back shows the moved board again with no run, and each press tells Claude one line (the shell's `data-told-kept` or `data-told-move`, kept with the pick's line). The CLI has both views: `layout.py show --svg` (kept) and `layout.py edit --dry-run --svg` (moved). They are off until you add its entry to Claude Desktop's config. A wider server edits `ALLOW` in `spark_mcp/calls.py` (and `APP_FOR` for an Operation an App draws). The rules of every call (an absolute `project`, whose leading `~` the server expands, and `svg` set for an App's operation) are `McpRunPolicy` in `spark_mcp/policy.py`.

```mermaid
flowchart LR
    D[Claude Desktop] -- tools/call show-layout --> S[spark_mcp]
    D -- tools/call edit-layout --> S
    S --> R[CatalogueRunner] --> L[ShowLayout]
    R --> E[EditLayout]
    S -- content: the sentence, then the envelope without data.svg --> D
    S -- structuredContent: the whole envelope --> A[the App, viewer.html]
    D -- resources/read --> S
    C[claude.ai] -- HTTPS --> T[a tunnel, outside spark] -- 127.0.0.1:3917/secret path/mcp --> H[uvicorn and the SDK's streamable_http_app]
    H --> S
```

Both transports serve the one `make_server()`, so a tool cannot exist on one and not on the other.

## Set up

It needs uv or Python 3.12 (and a `python3` to ask the venv's path, `spark_mcp/venv.py`, the one owner of it).

```
sh servers/mcp/setup.sh
```

It makes the venv `<store>/venvs/mcp` if it is missing (the default store: `XDG_DATA_HOME/spark`, else
`~/.local/share/spark`; `uv` or `python3.12`, and `mcp==2.3.0`), and prints the entry for the `mcpServers` of Claude
Desktop's config, with this checkout's paths:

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
| the project | none: each call names `project`; `project` is an absolute path or one that starts with `~` (the form that spark's answers show); a call with none, or a relative one (`.` too), is refused, and the server's working folder is never read. When the checkout this server runs from holds a folder of the relative name that holds `requirements.json`, the refusal's fix names its path | each call |
| the served tools, `show-layout`, `edit-layout`, `add-surface`, `make-picture`, `undo-layout-edit` and `redo-layout-edit` | `ALLOW` in `calls.py` | code |
| the Operations whose dry run is a tool of its own, `<op>-preview` (today `edit-layout`) | `PREVIEWED` in `calls.py` | code |
| the transport | stdio; Streamable HTTP with `--http` | the command |
| the port of `--http` | 3917 | the command (`--port`) |
| the tunnel's host | none | the command (`--allow-host HOST`, repeatable, exact) |
| the address of `--http` | loopback only (127.0.0.1, localhost, ::1); any other host is refused: a tunnel is the way in | code (`HttpTransportSettings`) |
| the bearer token of `--http` | none: the server refuses to start without one. A token has 32 or more characters of `A-Z a-z 0-9 - _`; the environment variable `SPARK_MCP_TOKEN` wins, then the macOS Keychain item `spark-mcp` (account `bearer`) | your machine (`--make-token`, `--revoke-token`) |

## Serve claude.ai through a tunnel (P1451)

`python -m spark_mcp --http --allow-host <the tunnel's host>` serves the same tools over Streamable HTTP on 127.0.0.1:3917, at a **secret path** (`/<secret path>/mcp`) that is new on each start and has 192 bits. `python -m spark_mcp --help` is the one help of its flags. The tunnel is outside spark. Run it yourself, in your own terminal: the start line prints the secret path once to stderr, and an agent's transcript would keep it.

0. Once, in your own terminal (never through an agent: it refuses a pipe, so no transcript holds the token): `SPARK_HOME=<a store> PYTHONPATH=<repo>/servers/mcp <store>/venvs/mcp/bin/python -m spark_mcp --make-token`. It keeps a new token in the macOS Keychain, copies it to your clipboard and shows it once, in both forms of Claude's dialog.
1. Terminal A, the tunnel first: `ssh -R 80:127.0.0.1:3917 nokey@localhost.run` (free, no account, no install; the domain rotates on each run). Note its host, like `<id>.lhr.life`.
2. Terminal B: `SPARK_HOME=<a store> PYTHONPATH=<repo>/servers/mcp <store>/venvs/mcp/bin/python -m spark_mcp --http --allow-host <that host>`. Copy the connector URL from its start line. It ends with `(token: set)`: without a token the server exits 2 and says "no token: run `python -m spark_mcp --make-token` in your own terminal first" (then the rest of its sentence), and never serves open.
3. claude.ai: Settings, Connectors, Add custom connector, paste the URL, open Advanced and give the token in the form your dialog has: in **Request headers**, header `Authorization` with the value `Bearer <the token>`; or, where the form says **Send as: Authorization: Bearer**, the token alone. Then ask for `show-layout` of a built project.
4. At the end stop both with Ctrl-C. The old secret path is dead; the token stays until you make a new one (`--make-token` again replaces it) or remove it (`--revoke-token`; if `SPARK_MCP_TOKEN` is set, that variable still serves and you unset it). A running `--http` server reads the token again every 5 seconds: after a revoke it refuses every request within about 5 seconds, and after a new token it accepts only the new one (P1607). A variable set in the server's own environment changes only with a restart. A stream or tool call already open before a revoke runs until it closes.

Claude cannot edit a connector's auth after you add it. After a new token, or a wrong paste, remove the connector and add it again (the secret path changes on each start anyway, so the URL needs a paste each time).

A Cloudflare quick tunnel does not work: claude.ai stops after `initialize` (spike P1449).

**Two guards stand against a tunnel: the secret path and the bearer token.** Every request needs `Authorization: Bearer <token>` (a wrong or missing one gets a bare 401 with an empty body, asked before the path (404) and the Host check (421); the compare is `hmac.compare_digest`), and the path holds a secret that is new on each start. The token is made by `--make-token` (`secrets.token_urlsafe(32)`, 256 bits), kept in the Keychain through the stdin of `security -i`, so it never shows in `ps`, and shown only to a terminal. It guards against a leaked URL, not against the tunnel's operator: localhost.run ends TLS, so it sees the headers as well as the URL. The SDK's Host check is a DNS-rebinding guard, not a tunnel guard: a tunnel that rewrites Host to `127.0.0.1:<port>` (with the port; a Host with no port gets 421) passes the loopback rule even without `--allow-host`. `edit-layout` writes (`edit-layout-preview` reads only), so run the tunnel only while you try it. The access log of uvicorn is off, because it prints the path. A bind to any other address is refused. The guard is an `Authenticator` (`spark_mcp/authenticator.py`): `BearerToken` is the first member, and OAuth, which claude.ai's custom connectors do not yet manage, will be the next behind the same seam in `serve_http`. A call runs at a time: a long one blocks the others.

Whether claude.ai sends the `Authorization` header on every request, `initialize` included, is unchecked until the PO's try. The Keychain read through `security -i` is unchecked on a real Keychain; `--make-token` reads it back and shows no token when it does not match.

Whether claude.ai shows the viewer, and whether it asks before `edit-layout`, is unchecked until the PO's try. claude.ai likely uses protocol 2026-07-28 (`server/discover`), which the tests cover for `tools/list` only.

## What a call sends

One run of `show-layout`, with `svg` set by the server (the listed schema has no `svg`, and a call's own is ignored). It has no `seen` either (P1579): that argument is the viewer App's, the fingerprint of the scene it holds, and a call that gives it the fingerprint now gets `data` null and the note `scene_current`. The envelope's `tool` is `spark-mcp`, the frontend that ran it, as the CLI's names its script; the server's own name is `spark`. The listed schema of `show-layout` and `edit-layout` holds `track_routing` (P1559, P1587), an enum of `one-pass`, `rail-crossing` and `bus-together` that follows from the same list, and `trail_spacing` (P1523), an enum of `close`, `one-free-pad` and `strict` that follows from the layout kinds' own `settings` list; it sets a perfboard's trail spacing for one call, and a breadboard refuses it (`bad_argument`). The envelope always carries empty `notes` and `assumptions`. `content` is the text for Claude. Its last part is the envelope without `data.svg`: 5 to 8 KB. A call that the viewer drew starts with one more part, the sentence `APP_SAYS` in `calls.py` holds: the viewer already shows this layout and plays its steps, so Claude knows that a picture is shown. The tool's description ends with the same sentence. A refused call, a stopped plan and any run with no picture get no sentence: the envelope only.
`structuredContent` is the whole envelope, 25 KB for a breadboard and 153,720 bytes for a perfboard's two faces (P1530; measured on the fixture `button-light.perfboard.scene.json`, the CLI's envelope of button-light on the FIT0193 as the contract test writes it), for the App. Whether Claude Desktop keeps `structuredContent` out of
Claude's context is checked by a person (the PR's checklist). The App calls one tool, `show-layout` with `seen` (P1579, `revalidator.ts`: on focus, when the view turns visible and every 30 s, it asks whether the layout it shows is current and draws a new one), and its runner (`OperationRunner`, P1575) may call a tool only when the host announces `serverTools` at `ui/initialize`. The drag of a perfboard trail (P1636) and of a breadboard part or jumper end (P1637, which also runs `show-layout` with `holes: "all"` once for each surface) run `edit-layout-preview` that way and nothing else. After each drop of either board, the App tells Claude spark's own words for it (`data.tell`, or the finding of a refused one) by `ui/update-model-context`, and never a sentence of its own. The one write an App may call is `edit-layout` (P1577, #2240), from the Keep button of a shown preview: it runs `edit-layout` with the preview's own values and `seen` (the preview's `data.fingerprint`), and the press is the yes. `APP_WRITES` in `calls.py` is the one list of such writes, and `APP_RUNS` in `screens/src/app.ts` is the App's own list; a test keeps them in step. When the layout changed since the preview, `edit-layout` keeps nothing and answers `scene_changed`. Claude is told the outcome in one quiet line. It tells Claude a pick of a part by `ui/update-model-context` (once per pick, and an empty one when cleared) and, when the person presses Tell Claude, by `ui/message`; the resource's `_meta.ui.permissions` asks for `clipboardWrite` for its Copy button (`APP_META` in `calls.py`).

`add-surface` (P1500) is served the same way: no App, the same hints and visibility as `edit-layout`, and its `next` after a dry run is the write and after a write `show-layout`, both served here. `edit-layout` is drawn by the App too (P1504: `APP_FOR` and `APP_SAYS` hold it; its `_meta.ui.visibility` is `["model", "app"]`, P1577, and the server sets `svg` on it): its text starts with the viewer sentence, then the envelope without its picture and its `data.preview`, and `structuredContent` is the whole envelope. It moves a part (`part`, `pin`, `hole`, `turn`) or, since P1237 L4, a join (`join`, a list of one or two ends, and `holes`, a list of two holes); `clear` with `part` or `join` puts one back. Its hints are `readOnlyHint` false and `destructiveHint` true (a write replaces a kept edit, and a clear alone removes them), and its `_meta.ui.visibility` is `["model", "app"]` (`APP_WRITES`, P1577: the person's press on Keep on a shown preview is the yes, and Claude Desktop runs an App's call to a local stdio server with no prompt, the PO's test of 2026-12-05). Who may call is enforced by the host, not by this server: `call_tool` in `spark_mcp/__main__.py` serves any name in `ALLOW` to any caller, with no ask and no check of who calls, on stdio and on `--http` alike (the bearer token guards `--http`). The client should ask the person before Claude's own call, by `readOnlyHint` false: choose "Allow once", never "Always allow", or a later write may run with no ask. A dry run is the tool `edit-layout-preview`, below, which is read-only and needs no ask. Whether Claude Desktop does either is unchecked until the PO's try. A move that stands has `data.tell`. A refused move is status `problems` with its finding, not an error. A kept move's `next` is `show-layout`, which this server serves (its picture holds the edit at once; the write's own App already shows the kept move on the finished board, so no second call is needed to show it), then the build, which this server does not serve; the `argv` is the CLI's, with the whole project path, in the person's own chat; Claude Desktop also logs server messages to `~/Library/Logs/Claude/mcp-server-spark.log`, which holds that path and stays on the machine. The write now draws both pictures and compares the ways, about 5 s more on the e-paper board (0.8 s to 6 s, P1573's timings).

`undo-layout-edit` and `redo-layout-edit` (P1485) are served as `add-surface` is: no App, no preview tool (the dry run is their own `dry_run`), the hints of `edit-layout` (`readOnlyHint` false, `destructiveHint` true) and `_meta.ui.visibility` `["model"]`, so the viewer App cannot run them; P1629 (#2313) adds them to `APP_WRITES`. An undo puts the surface back as it was before its newest kept edit, a redo puts an undone edit forward again, and the answer's `data.history` says what is left of each; the `next` of a dry run is the write and of a write `show-layout`, both served here. With nothing to step through the status is `problems` (`nothing_to_undo`, `nothing_to_redo`), not an error.

`edit-layout-preview` (P1491) is the dry run of `edit-layout` as a tool of its own: the same run with `dry_run` true, which the server presets, so a call that says `dry_run` false still writes nothing and the schema lists no `dry_run`. Its hints come from the Operation's own `effects_of` for a dry run: `readOnlyHint` true, `destructiveHint` false, and no `_meta.ui.visibility` limit, so the viewer App may call it. The envelope is `edit-layout`'s (`op` stays `edit-layout`, and `next[0]` is the write, served here), the same as the CLI's `layout.py edit --dry-run --svg --json` apart from `tool` and the `argv` of each next step. The server sets `svg` on it (the Operation's `--svg`, never listed, never set by a model): the picture of the plan after the edit, or as it stands when the place check refuses the edit, is `data.scene.svg`. Claude's text leaves it out. The preview links the viewer (P1575 #2238: `sceneOf` takes the scene from `data.scene`), so a call that carries the picture starts with its own `APP_SAYS` sentence (the viewer already shows this move, drawn as the plan would stand) and the tool's description ends with it; a refused move (status `problems`) is shown as its findings, not a plan, and its text has no viewer sentence; the viewer draws only spark's own SVG vocabulary (`screens/src/svg_vocabulary.ts`) and refuses any other picture whole; `tests/test_svg_vocabulary.py` fails when a renderer writes a name that the list lacks. The App's page carries a CSP meta (`build_app.ts`) that admits its one inline script by hash: it adds to the host's default (`default-src 'none'`, `frame-src 'none'`, which allows inline script), so the strictest of both holds. It needs no ask, because it is read-only. `data.preview` (P1504, `scripts/spark/layout/move_preview.py`) is what the App marks the move with: Python's strip words, and for each changed part its old and new boxes, its ghost (the part's own group from the picture before the edit) and a tag, and for each changed join its old and new way and a tag. The App opens on the last step, the finished board, draws the marks on that step only (Back walks the steps and shows none; an unkept move keeps its strip and its line "Preview · step N of M", and a kept one shows a plain line and no strip, P1594) and puts the strip of Python's words over them ("Preview: nothing is kept yet." or, after a write, "Kept. This move is now the layout.", each followed by one sentence for the person that Python writes from `data.preview`'s own facts, P1593: "TactileButton, pin A, moves to 16t.e, turned 90°. LedRed5mm and R1 move to fit, and 2 jumpers are rewired.", in the past after a write; the edit's `tell` is Claude's and is not in the strip; no file path). Claude's text leaves `data.preview` out (`_without_svg`). A write tool and its preview are two names for one plan: preview, then write.

`make-picture` (P1467 F4) has no App and is read-only: `readOnlyHint` true, no `_meta`. Its arguments are `part_id`, `family`, `parameters` (an array of `"KEY=VALUE"` strings), `maker` and `project`; the description is the help of `--make-picture`. Its `data.svg` is a whole SVG file, and it stays in the text Claude reads, up to 65,536 bytes of UTF-8 (`SVG_TEXT_MAX_BYTES` in `policy.py`; the largest picture spark draws today is 21,104). Over that, `svg` is null, the status is `problems` with one `no_picture` problem, and `data.declines` gains a decline of `spark-mcp` that says so and names the Operation's own next steps (`MakePicture.oversize_steps`): for a part, call `make-picture` again with `maker` `frame` (a small drawing of the part's frame), then the shell command; for a `family`, the shell command alone. `structuredContent` is capped the same way, so no svg over the cap leaves the server. A null `data.pins_on_holes` is no pass (it says nothing was checked).

## When it fails

| What | What you see | The fix |
| --- | --- | --- |
| no venv | Claude Desktop lists the server as failed (expected, and checked in the PO's step); `tools/check_commit.py` says `could not run` for `test_mcp_server` | `sh servers/mcp/setup.sh` |
| no `mcp` package in the venv | the server exits at once; Desktop's log for it shows `No module named 'mcp'` | `sh servers/mcp/setup.sh` after removing the venv, or `uv pip install --python <venv>/bin/python -r servers/mcp/requirements.txt` |
| a missing bundle | `resources/read` fails, so the host shows no App; the error names the command | `bun screens/build_app.ts` |
| a move the place check refuses | a result that is no error, status `problems`, with the finding's sentence and fix. Nothing is written | Claude says it and picks another hole |
| no project in the call | an error result, `could-not-run`, with a fix that names `project` (and the checkout's folder of that name, when there is one); the App shows it | Claude calls again with `project` |
| a project that is not built | an error result with the finding's sentence and fix (`not_built`); the App shows them | build the project (`check_spine.py --keep .`) |
| HTTP: 421 `Invalid Host header` | claude.ai or the tunnel is refused by the Host check | start the server with `--allow-host <the tunnel's current host>` (the free domain rotates) |
| HTTP: 401, empty body | the connector has no token or an old one (after `--make-token` again) | remove the connector and add it again with the new token (its auth cannot be edited) |
| HTTP: 404 | the connector's URL holds an old secret path (the server restarted) | copy the new connector URL into the connector |
| `--host` that is not loopback | exit 2 with "binds only to 127.0.0.1, localhost or ::1" | none: use a tunnel |
| `--http` with no token | exit 2 with "no token: run `python -m spark_mcp --make-token` in your own terminal first" | `--make-token` in your own terminal |
| `--make-token` with no terminal | exit 2, no token shown or kept | run it in your own terminal |
| a store problem (`store_problem`, `breadboard/planned_layout.py`) | an error result with that finding; the App shows it. Untested: it was not reproduced, because `show-layout` on the golden projects never reads the store | the fix in the finding |

The App tells the host the document's size (`ui/notifications/size-changed`, `{ width, height }`) once after the first render and again when its content changes size, so the host can size the frame. The step line "Step N of M" stands above the words, and the words box is sized once per width to the tallest step's words, so nothing is cut and the sheet does not move between steps.

The App shows every finding of the envelope, in the envelope's own order, whenever the call is an error. Two sentences are fallbacks only, for a frame that would otherwise be blank: "The call failed and gave no finding." (an error result with no finding) and "Not connected: " (a host that never connected).

## Tests

`tests/test_mcp_server.py`: the spark side with no SDK, and a round trip that starts the server with the store's venv and
speaks JSON-RPC to it over stdio. `HttpTransportSettingsTest` tests the HTTP rules with no SDK, and `HttpRoundTripTest` starts `--http` once on loopback with a token made at run time and compares its tool list with stdio's, on both protocol paths, and checks the 401. `tests/test_mcp_bearer.py` tests the guard, the token store and the make and revoke jobs with no SDK and a fake runner: no test reads or writes a real Keychain. Without the venv the gate stops (`check_commit.mcp_refusal`).
