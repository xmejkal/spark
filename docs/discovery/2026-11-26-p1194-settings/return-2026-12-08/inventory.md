# P1194 inventory: every setting spark reads (read-only, 2026-12-08)

Scope: scripts/, servers/mcp/, screens/src/, commands/, skills/, data/, .claude-plugin/, tools/ (only where a user is affected). Repo: ~/Development/spark. Paths are relative to that repo.

Layers: D = spark's default (repo), S = the person's store (`<store>` or `$SPARK_HOME`), P = the project folder, H = the host's config (Claude Desktop, `claude mcp add`, shell), C = the command line, I = code constant (not a setting, listed only where a value is easy to mistake for one).

"Start" = read once when the process starts (module import or argparse in main()). "Call" = read each time the function runs. Where I did not confirm the call pattern, the row says so.

## A. Environment variables

| # | Name | Set where (layer) | Read at (file:line) | When read | Processes that read it | Reaches a running server without restart? |
|---|---|---|---|---|---|---|
| 1 | `SPARK_HOME` | H (Claude Desktop `env`, servers/mcp/README.md:47), shell, or C-less; set by spark for its children | `scripts/spark/records/store.py:54` (`home()`), `:62`-`:63` via `default_store`; `scripts/spark/records/launcher.py:38` (sets it on the child); `scripts/spark/records/tool_finder.py:39-40` (`PERSONAL`, `DOWNLOADS` built at import through `store.place`) | `home()` on every call (store.py:53 says so); `PERSONAL` and `DOWNLOADS` at module import (start) | every script run; the stdio and --http MCP server; --web; the test suite overrides it (`store.py:47`) | Partly. A change to the path reaches new calls of `home()`, but `PERSONAL` and `DOWNLOADS` in a running process stay at the value they had at import. Not a restart-free change for those two. |
| 2 | `XDG_DATA_HOME` | shell / host env (no spark file sets it) | `scripts/spark/records/store.py:64-65` (`default_store`) | Call | same as #1 | Yes, per call, except the import-time constants in #1 |
| 3 | `SPARK_MCP_TOKEN` (bearer token, 32+ chars) | H (Claude Desktop env, or the shell) or the Keychain (#16) | `servers/mcp/spark_mcp/token_store.py:11,35` (`ENV_NAME`, `EnvToken` read); `servers/mcp/spark_mcp/token_commands.py:23,58,68`; `servers/mcp/spark_mcp/__main__.py:191` (`TokenMaker(..., os.environ)`), `:217-218` (`ignored_variable_line`) | Start of `main()` for `--http`, `--make-token`, `--revoke-token`. Whether `EnvToken.get` runs per request in `--http` was not confirmed. | the --http server and the --make-token / --revoke-token runs | No for the --http server (token checked at start, not confirmed per request). Yes for the Keychain entry only through a new start. |
| 4 | `SPARK_MCP_TUNNEL` (tunnel name) | H (shell env) | `servers/mcp/spark_mcp/online.py:32` (constant `TUNNEL_SETTING`), `:247-248` (`chosen_tunnel`); `servers/mcp/spark_mcp/__main__.py:221-223`, error text at `:223` | Start of `--online` (`main()`) | the `--online` run only | No: read once when `--online` starts. A new `--online` run is needed. |
| 5 | `WOKWI_CLI_TOKEN` (the `account_env` of the `simulator`) | Set by the shell or host env. The name is a value in D (`data/tools.json:55`), and a project's `.spark/tools.json` can rename or blank it (row 13; see also the brief's C5) | `scripts/spark/firmware/scenario_run.py:273-274` (`find_simulator`), `:286` (`os.environ.get(token)`); `scripts/spark/records/tool_finder.py:361` (`needs_account`); `scripts/spark/bench/bench_privacy.py:36-41` (`read`, which collects values of every `account_env` to mask) | Call (each `find_simulator`, each `tool_finder` status, each bench privacy read) | the CLI for each run; the MCP servers when a sim run is asked | Yes, per call. |
| 6 | `CLAUDE_CODE_SESSION_ID` | Set by Claude Code, not by the person. Spark sets it in tests (`store.py:49`) | `scripts/spark/sourcing/run_cost.py:73` (`session_id`), `:81` | Call | CLI runs started from Claude Code | Yes, per call. Not a setting the person picks. |
| 7 | `NO_COLOR`, `FORCE_COLOR`, `TERM` | Shell (the person's env) | `scripts/spark/core/text_style.py:45-46` (`TERM`, `FORCE_COLOR`, `NO_COLOR`); `scripts/spark/core/replies.py:163` (passes `os.environ`) | Call (the `environ` argument is read when `text_style` runs) | every CLI run that prints; the --web and MCP servers only if they print through this path (not confirmed) | Yes, per call. |
| 8 | `SPARK_BOARD_JSON` | Set by spark for its own child process, not by the person | Set: `scripts/spark/build/board_engine.py:233`. Read: `tools/circuit-to-wokwi/lib/board.ts:78` | Call (per converter run) | the circuit-to-wokwi converter, started by the CLI | Not a setting. Listed so that nobody mistakes it for one. |
| 9 | `PYTHONPATH` | H (the `env` of the Claude Desktop entry) | Documented only: `servers/mcp/README.md:43`, `:85`, `:87`. Python reads it at interpreter start. | Start | stdio and --http MCP server | No; start only. |
| 10 | `GIT_*` names | not a setting | `scripts/spark/records/project_commit.py:39`, `tools/check_commit.py:339`, `tools/board.py:143`, `tools/check_docs.py:258`, `tools/mutate.py:189,499`, `tools/snapshot.py:175` (env passed to children) | Call | tests and tools only | Not a setting for a person. Listed only so it is not mistaken for one. |

Not found: any `os.environ` or `getenv` read in `servers/mcp/spark_mcp/` other than rows 1, 3, 4. Not found: any env read in `screens/src/` (grep for `process.env`, `import.meta.env`, `localStorage`: none; the viewer uses the URL, see row 23).

## B. Files the person or project writes that spark reads for choices

| # | Name | Layer | Read at (file:line) | When read | Processes | Reaches a running server without restart? |
|---|---|---|---|---|---|---|
| 11 | `data/tools.json` (spark's tools list: tools, roles, contracts, versions, install lines; `account_env`, `needs_account`) | D | `scripts/spark/records/tool_finder.py:36` (`DEFAULTS`), `:92-115` (`merged`, first layer) | Call (`merged()` opens the file each time) | every CLI run; the MCP server where its tools reach `merged()` (call path not fully traced) | Yes, per call, for the file's content. |
| 12 | The person's tools list `<store>/tools.json` (tools, roles; choices from `tools.py --on/--off/--use/--pin/--new` with no `--project`) | S | `scripts/spark/records/tool_finder.py:39` (`PERSONAL`, built at import through `store.place`), `:95` (read in `merged`); `scripts/spark/records/tool_choices.py:20-23` (the write target) | Path: at import (start). Content: each call of `merged()` | CLI; MCP server (path); bench privacy read (`bench_privacy.py:36`) | Content: yes. The path: no, the constant is fixed at import (see row 1). |
| 13 | A project's tools list `<project>/.spark/tools.json` (overrides rows 11 and 12 field by field; can point a role at its own program, row 22) | P | `scripts/spark/records/tool_finder.py:41` (`PROJECT_FILE`), `:95` (`paths.append`), `:267`; written by `scripts/tools.py` with `--project` | Call | CLI; MCP server through any `merged(project)` call | Yes, per call. |
| 14 | A project's brief `<project>/.spark/project.json`: `prefer` (vendor order), `sellers` (shops), `must`, `goal`, `name` | P | `scripts/spark/records/brief.py` `Brief.from_project` (around :41-70: reads the file, `_names` for `prefer`/`sellers`); `scripts/spark/sourcing/brief_choices.py:13-19` (`DEFAULT_VENDOR_ORDER = ("dfrobot", "seeed")`, the spark default, and `vendor_order`), `:24-27` (`sellers`) | Call (`vendor_order()`, `sellers()`, `Brief.read` each re-read the file) | CLI (`build`, `idea`, `sourcing`); MCP where these run | Yes, per call. |
| 15 | Writer of row 14: `init_project.py --answers` | C | `scripts/spark/build/project_setup.py:357-358` (cited in brief C9) | Write, not a read | CLI | Not a read setting; listed because it writes row 14. |
| 16 | Keychain items: service `spark-mcp`, accounts `bearer` (the --http token) and `path` (the --online secret path) | S (the macOS login Keychain, not a file) | `servers/mcp/spark_mcp/token_store.py:12` (`SERVICE, ACCOUNT, PATH_ACCOUNT`), `:47` (find), `:53` (add), `:56` (delete); `servers/mcp/spark_mcp/__main__.py:28,191,194,224` | Start of `--http`, `--online`, `--make-token`, `--make-path`, `--revoke-token`; `--revoke-token` also tells a running --http server to refuse within ~5 s (the help text, `__main__.py:173`) | --http, --online, the token commands | Partly: the --http server reads the token at start; the revoke message says a running server refuses within about 5 seconds, which implies a per-request check that I did not confirm in `authenticator.py`. |
| 17 | The live grant `<store>/grants/<mac>.json`, deploy grant `<store>/grants/<mac>-deploy.json`, and the switch file `<store>/grants/direct_flashing_disallowed` | S | `scripts/spark/bench/board_grant.py:16-17` (file names), `:86-89,98-99,206-215` (cited in the brief, C13) | Call | the bench CLI; the MCP bench tools (`deploy`) | Yes, per call. A consent, not a setting (brief C13). |
| 18 | The store's project list `<store>/projects.json` and `<store>/registered-projects.json` (`--web` refuses a folder not on the list) | S | `scripts/spark/records/store.py:113-116` (`PLACES`); the reader of the list was not located; `servers/mcp/README.md:61` names the rule | not found: read site | --web | not found |
| 19 | Store folders `shelf/`, `boards/`, `drawer/`, `sources/`, `catalog/`, `downloads/` | S | `scripts/spark/records/store.py:113-116` (`PLACES`), `:125-134` (`layers`: project, shelf, library, nearest first) | Call | CLI and MCP | Yes, per call. These hold records, not choices. |

## C. CLI flags and arguments (per run, read at start of main())

| # | Name | Set where (layer) | Read at | When | Process | Notes |
|---|---|---|---|---|---|---|
| 20 | `tools.py --project DIR`, `--personal`, `--dry-run` and the choice flags `--status`, `--install`, `--on`, `--off`, `--use`, `--pin`, `--new` | C | `scripts/tools.py:9-16` (docstring), `:52-62` (argparse) | Start of `main()` | CLI | Without `--project` a choice goes to the store (S), and nothing asks which layer was meant (brief C8). `tools.py` has no `--json` (brief C9). |
| 21 | MCP `--http`, `--web`, `--online`, `--online-stop`, `--make-path`, `--make-token`, `--revoke-token` (mode flags, one of them per start) | C | `servers/mcp/spark_mcp/__main__.py:160-173` | Start of `main()` | MCP server | Mode is fixed for the life of the process. |
| 22 | MCP `--host` (default 127.0.0.1), `--port` (default 3917), `--allow-host` (repeatable), `--log-level` (hidden, tests only) | C | `servers/mcp/spark_mcp/__main__.py:179-183`; `servers/mcp/spark_mcp/http_settings.py:33` (defaults); `__main__.py:204` (`HttpTransportSettings`) | Start | --http, --web, --online | Loopback only (`http_settings.py` `refusal()`). A change needs a restart. |
| 23 | MCP `--project DIR` (for `--web`, the one built project) | C | `servers/mcp/spark_mcp/__main__.py:174`; `:205-210` (refusals) | Start | --web | A different project needs a restart. |
| 24 | MCP `--minutes N` (default 60), `--tunnel {localhost.run,funnel,...}` | C | `servers/mcp/spark_mcp/__main__.py:175-176`, `:224-225` | Start of `--online` | --online | Set only for one run; the tunnel also takes row 4 as its default. |
| 25 | Secret path of `--http` (new per start unless `--online` keeps one) and `--web` bearer token (new per start, in the URL fragment) | D (code) | `servers/mcp/spark_mcp/http_settings.py:37` (`secrets.token_urlsafe(24)`); `servers/mcp/README.md:62,68` | Start | --http, --web | Not a person's setting: code makes it. Listed because the README calls it a setting row. |

## D. Host configuration that starts spark

| # | Name | Layer | Read at | Notes |
|---|---|---|---|---|
| 26 | Claude Desktop `mcpServers` entry: `command` (`<store>/venvs/mcp/bin/python`), `args` (`-m spark_mcp`), `env` (`PYTHONPATH`, optional `SPARK_HOME`, `SPARK_MCP_TOKEN`, `SPARK_MCP_TUNNEL`) | H | `servers/mcp/README.md:36-48` (the entry; "It edits no config. You paste the entry"); `servers/mcp/setup.sh` prints it (not read) | Read by Claude Desktop at its start; spark's stdio server gets `env` at its start. A change needs a Claude Desktop restart. |
| 27 | `claude mcp add` / Claude Code plugin registration | H | not found in spark's repo (`.claude-plugin/plugin.json` and `marketplace.json` have no `mcpServers` and no `userConfig`; see row 33). | not found |
| 28 | Repository `.mcp.json` (server entries `espressif-docs` via `npx mcp-remote`, `jlcpcb` via `npx @jlcpcb/mcp`) | H (the repo, for developers of spark) | `.mcp.json` | Not spark's setting; a dev-side host config. Flagged because the repo ships it. Plugins off unless used (his rule). |
| 29 | claude.ai connector (Streamable HTTP through a tunnel) | H (claude.ai) | `servers/mcp/README.md:77-89` (`--http --allow-host <tunnel host>`, the connector URL printed at start) | The tunnel host comes from `--allow-host` (row 22) and the secret path from row 25; both fixed at start. |

## E. Plugin config and the viewer

| # | Name | Layer | Read at | When | Notes |
|---|---|---|---|---|---|
| 30 | `userConfig` in `.claude-plugin/plugin.json` | H | not found. `.claude-plugin/plugin.json` has no `userConfig` key (checked whole file). | not found | Brief C14 says plugin `userConfig` values are not in a Bash environment; spark does not declare any. |
| 31 | `.claude-plugin/marketplace.json` | H | not searched in depth | not searched | Listed in D's scope; no setting found in the head read. |
| 32 | Viewer `?dev` (developer's menu, generic form) and `?surface` (which screen opens) | URL, set by the person or by the page | `screens/src/tool_screen.ts:18` (`isDeveloper`), `screens/src/app.ts:77` (chosen once at load), `screens/src/web_bridge.ts:51` (`?surface`) | page load | viewer bundle in the browser | Read once per page load; a change needs a reload. |
| 33 | Viewer token in the URL fragment `#TOKEN` | URL (set by --web at start) | `screens/src/web_bridge.ts:44-49` (kept in `sessionStorage`, fragment cleared) | page load | viewer in Chrome for --web | Set by the start (row 25); a restart changes it. |
| 34 | `sessionStorage` key for the token | browser | `screens/src/web_bridge.ts:22,46,49` | page session | viewer | Not a person's setting. |

## F. Defaults in code that look like settings (not person-changeable)

- `scripts/spark/build/board_engine.py:26` `CONVERTER_TIMEOUT_S = 120`: code constant.
- `scripts/spark/bench/bench_privacy.py` `MIN_SECRET`: a constant used at line 41; its definition was not located by my pattern.
- `scripts/spark/sourcing/brief_choices.py:13-19` `DEFAULT_VENDOR_ORDER`: spark default, used when `prefer` is absent (row 14).
- `servers/mcp/spark_mcp/http_settings.py:8-16` loopback lists and `NO_WEB_PROJECT` text: code.

## Counts

Rows 1-34 in sections A-E. Not settings (listed for the reader): rows 8, 10 (internal or OS-level names spark sets or passes on), 15 (a writer), 25 (a code-made secret), 27 (not found), 30 (not found), 31 (not searched), 34 (browser storage).

Real settings a person or host can change: rows 1, 2, 3, 4, 5, 7, 9, 11, 12, 13, 14, 16, 17, 18, 19, 20, 21, 22, 23, 24, 26, 28, 29, 32, 33 = **25**.

Of those 25, read at process start (module import or argparse in main()): rows 3, 4, 9, 12 (the path), 16 (the token at start), 20, 21, 22, 23, 24, 26, 33 = **12 of 25**, plus row 1 (its import-time constants `PERSONAL` and `DOWNLOADS`), so **13 of 25** have a part read at start.

Read on each call, or per page load: rows 1 (`home()`), 2, 5, 6, 7, 11, 12 (the content), 13, 14, 17, 18, 19, 32 = the rest.

Restart rule: flags (rows 20-24), the MCP host's env (rows 1, 3, 4, 9, 26) need a restart of the process that reads them. The person's and project's files (rows 11-14) are read per call, so a change reaches a running MCP or web server without a restart, subject to the call path being confirmed. Row 1's `PERSONAL` and `DOWNLOADS` are the exception: fixed at import in `scripts/spark/records/tool_finder.py:39-40`.

## Did not search (or only partly)

- Claude Code's own settings (`~/.claude/settings.json`, allow rules, auto mode), which the brief C14 mentions and which spark does not own.
- `skills/`, `commands/` beyond `commands/setup.md:77-82`: only the layer text was read, not every command file for env use. `hooks/` does not exist in this repo.
- `servers/mcp/spark_mcp/authenticator.py`, `policy.py`, `calls.py`: not read for per-request token or project checks; row 3 and row 16 call-time behaviour is unconfirmed.
- `screens/src/` beyond the grep for storage, URL and fetch patterns; no full read of the bundle.
- `tools/` beyond the grep for env names: `tools/measure.py`, `tools/check_commit.py`, `tools/mutate.py` and others are developer tools; only env passing was checked.
- `scripts/spark/bench/` beyond `board_grant.py` and `bench_privacy.py`; `scripts/spark/flow/`, `scripts/spark/perfboard/`, `scripts/spark/layout/`, `scripts/spark/checks/` not searched for file-based choices.
- `servers/mcp/spark_mcp/online.py` beyond the tunnel name; `token_commands.py` beyond env lines.
- `.claude/worktrees/` copies (ignored: a second checkout of the repo).
- `docs/` beyond `servers/mcp/README.md` and `commands/setup.md`.
- No runtime run was done; every "when read" claim is from reading code.
