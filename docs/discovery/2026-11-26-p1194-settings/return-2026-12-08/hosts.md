# P1194 hosts: when must the MCP server or page restart on a settings change?
Read 2026-12-08. E = source or file:line, H = my belief. Time limit kept; one or two searches per question.

## TL;DR
A stdio server's environment is fixed by the host at spawn, so a new env or arg needs a new process, and in Claude Desktop that means quitting the app (E). The cheapest way around it: let spark read its own settings file on every call, as it already reads SPARK_HOME from os.environ per call, and keep only the port and the --http secret path fixed per start. A host reconnect is then needed only for what the host passes (command, args, env, URL).

## 1. Claude Desktop
- Edit of claude_desktop_config.json: quit Claude Desktop completely and start it again. E: "completely quit Claude Desktop and restart it. The application needs to restart to load the new configuration" https://modelcontextprotocol.io/docs/develop/connect-local-servers (read 2026-12-08).
- Reload without restart: none documented. H: no hot reload for this file. Desktop sends SIGTERM when it quits (spark relies on that: servers/mcp/spark_mcp/__main__.py on_quit, line ~83).
- Extension (.mcpb / .dxt) user_config: E, yes. Settings are "collected from users and passed to the MCP server at runtime"; types string, number, boolean, directory, file; `sensitive`, `required`, `default`, `multiple`; values go in by `${user_config.KEY}` in mcp_config args and env. https://github.com/modelcontextprotocol/mcpb/blob/main/MANIFEST.md (read 2026-12-08). Desktop shows the UI and keeps sensitive values in the OS vault (E, https://www.anthropic.com/engineering/desktop-extensions, via search snippet, 2026-12-08).
- Does changing user_config restart the server? Not stated anywhere I read (MANIFEST.md says nothing). H: substitution happens at launch, so a change reaches the server only when Desktop next spawns it; Desktop may respawn on save, but I did not verify. To settle it: change a value in a test extension and watch ~/Library/Logs/Claude/mcp-server-NAME.log (path E, same MCP page).

## 2. Claude Code
- /mcp: "Reconnect" on a server's menu; `/mcp reconnect all` from v2.1.284. E: https://code.claude.com/docs/en/mcp (read 2026-12-08). A stdio server that exits mid-session needs Reconnect (E, same page).
- Does Reconnect pick up a new env? Reconnect respawns the process from the config Claude Code holds. H: it re-reads .mcp.json only if the file watcher or session reloaded it; a new shell variable in the parent env does not arrive in a running session. Unverified.
- .mcp.json: `${VAR}` and `${VAR:-default}` expand in command, args, env, url, headers; an unset variable without default loads with the literal text and a warning. E, same page. `claude mcp add --scope local` writes the same config (H on the exact file).
- Plugin userConfig: prompted when the plugin is enabled; non-sensitive values go to pluginConfigs in settings.json, sensitive ones to the OS credential store. Used as `${user_config.KEY}` in MCP server config (command, args, env, url, headers), LSP config, exec-form hook args, skill and agent text. Hooks get `CLAUDE_PLUGIN_OPTION_<KEY>` in their environment; MCP stdio servers get only CLAUDE_PLUGIN_ROOT, CLAUDE_PLUGIN_DATA, CLAUDE_PROJECT_DIR, so a plugin server must name the option in its `env` block to receive it. E: https://code.claude.com/docs/en/plugins-reference#user-configuration (read 2026-12-08). Each non-sensitive option also appears as a row in /config (v2.1.269+, E, same page).
- Plugin changes in a session: enabling or disabling a plugin connects or disconnects its servers; reloads keep live connections for unchanged servers; without an interactive terminal /reload-plugins does not connect or disconnect plugin MCP servers (E, mcp page). H: a changed userConfig value changes the server's env, so it counts as a changed server and needs a reconnect or reload.

## 3. claude.ai custom connector over HTTP (spark --http / --online)
- Server restart invisible to the client? H, partly. With a Streamable HTTP server that holds no session state, a restart looks like a dropped request and the next request works. spark's --http gets a NEW secret path on each start (__main__.py:111 docstring: "a secret path that changes on each start"), so a restart breaks the URL the client holds: the person must paste the new URL. --online keeps the path in the Keychain (path_keeper=KeychainToken(account=PATH_ACCOUNT), __main__.py:224), so it survives a restart. E for the code, H for the client behavior.
- When the client re-reads tools: E for the spec (below) that it may after a list_changed notification; for claude.ai itself I found no primary source (H: at connect time, when the conversation starts, and on a manual reconnect or refresh of the connector).

## 4. ChatGPT apps (Apps SDK / MCP)
- E: after a change of the tools list or descriptions of a developer-mode MCP server, the person opens the connector in Settings and presses Refresh; published apps use reviewed metadata snapshots and need a new submission. https://developers.openai.com/apps-sdk/deploy/testing/ and https://community.openai.com/t/feature-request-public-api-for-refreshing-a-developer-mcp-apps-actions-in-chatgpt/1395374 (read 2026-12-08, via search snippets). No API to trigger the refresh (E, the feature request). A plain server restart behind the same URL needs no action, H.

## 5. Protocol: list_changed
- E: the `tools` capability carries `listChanged`; a server that declared it sends `notifications/tools/list_changed` when the tool list changes, and clients re-fetch with tools/list. https://modelcontextprotocol.io/specification/2025-11-25/server/tools (read 2026-12-08, via search snippet; the full text not read). The newest draft/2026-07-28 spec narrows delivery to clients that opened a `subscriptions/listen` stream (E, search snippet of /specification/draft/changelog), so a server written today should still answer a fresh tools/list correctly. Resources have the same pattern (`resources.listChanged`), H on exact wording.
- Claude Code honors it: E, "Claude Code fetches the updated list from that server, so you don't need to reconnect it" (mcp page, 2026-12-08).
- Claude Desktop, claude.ai: no source found. H: not reliable, so do not depend on it.
- Limit that matters: list_changed changes what the server LISTS. It cannot change the command, args, env or URL the host used to start or reach it.
- spark: make_server (__main__.py ~78) passes only on_list_tools/on_call_tool/on_list_resources/on_read_resource; I saw no listChanged capability sent and no notification. H: adding one means declaring the capability in the SDK's initialization options and sending the notification from a file watcher; only worth it if a setting changes which tools are listed.

## 6. spark's own servers (files read: servers/mcp/spark_mcp/__main__.py, policy.py, calls.py, token_store.py)
Fixed at start:
- Which job runs: stdio, --http, --web, --online (parser, __main__.py:155-183).
- Host and port: HttpTransportSettings(host, port) and uvicorn.run(... port=settings.port) (__main__.py:121, 204); --web binds the socket before the browser opens (:139). New process needed. E.
- The --web project: serve_web(settings, str(project.folder)) -> WebPolicy of ALLOW with the one project (calls.py:107-114). New process needed. E.
- The --web token: secrets.token_urlsafe(32) per start (:134), put in the URL fragment. New process (or a new URL). E.
- The --http secret path: made per start (:111 docstring). E.
- ALLOW: a module constant (calls.py:25), imported; changing it needs a new process, but nothing in code needs to change it at run time. E.
- Environment the host gave: os.environ, including SPARK_HOME. A running process cannot see a change in its parent's env. E (OS fact).
Read per call:
- The store folder: "read from the environment on every call (§6.1): SPARK_HOME, else default_store()" (scripts/spark/records/store.py:58). So changing os.environ["SPARK_HOME"] inside the process takes effect on the next call, but the server can only change its OWN os.environ, not the host's. E.
- Tool list: list_tools calls calls.listed(make_policy) per request (__main__.py list_tools), but over a constant ALLOW, so it is the same list. E.
- Bearer token: BearerToken(read_token) is called per request, which is why "--revoke-token ... a running --http server refuses within about 5 seconds" (:173). SPARK_MCP_TOKEN env wins over the Keychain (token_store.py:11,35); the env part is fixed at start, the Keychain part is live. E.
- Tunnel name: chosen_tunnel(arguments.tunnel, os.environ) once, in --online start (online.py:246-248). Fixed per run. E.
- Each call runs the operation through the core, so every settings value that an Operation reads from a file or the store is live (H: the epic P1194 settings seam decides this).
Could it re-read settings per call or watch a file? Yes: a per-call read of one small file in the store (a JSON read costs about nothing next to a build) is the least code and needs no watcher. A watcher or mtime check adds code for nothing at this call rate. H.
Could it os.execv itself on a change? Technically yes. For stdio it would keep the same pid and the same pipes (execv keeps file descriptors that are inheritable; Python sets stdio inheritable, other fds not), so the host would not notice. H, untested; risks: a call in flight is lost (spark guards calls: `calling` flag, on_quit), the MCP handshake state is lost, so the host's session is no longer initialized and the next request fails; for --http the new process makes a NEW secret path and --web a new token. So execv fits only an idle moment, and still breaks a stdio session. Not recommended. H.
Needs a truly new process: the port, the --web project, the --web token, the --http path, ALLOW, the tunnel choice, and any value that a host passes in env or args (including SPARK_HOME when set in the host config).

## 7. Patterns elsewhere (one line each)
- VS Code: `workspace.onDidChangeConfiguration` fires for each setting change; the extension re-reads with getConfiguration and applies it with no reload; a few settings are marked "requires restart" in the UI. E (well-known API, https://code.visualstudio.com/api/references/vscode-api#workspace, not re-read today) .
- LSP: the client sends `workspace/didChangeConfiguration` to a running language server. E (appears in the plugins reference above as the `settings` field of lspServers, https://code.claude.com/docs/en/plugins-reference).
- Claude Code settings.json: watched, changes apply in the session (H, not re-read); MCP config is the exception above.
- nginx/Unix daemons: SIGHUP re-reads config without restart. H, standard practice. Fits a spark `--reload` flag only if a signal is wanted; per-call read is simpler.

## Table: host x kind of change -> restart needed?
| Host | Change | Restart? | Source |
|---|---|---|---|
| Claude Desktop | claude_desktop_config.json: command, args, env | yes, quit and reopen the app | MCP connect-local-servers page (E) |
| Claude Desktop | extension user_config value | unknown; H: new spawn at next start | MANIFEST.md is silent (E for silence) |
| Claude Desktop | a file that spark reads itself (store settings) | no, if read per call | store.py:58 pattern (E), settings file is H |
| Claude Code | .mcp.json or `claude mcp add` env/args | reconnect (/mcp), H that a new session may be needed for a new parent env | mcp page (E for Reconnect) |
| Claude Code | plugin userConfig value | reconnect/reload (H); /config row for non-sensitive | plugins-reference (E for storage, H for effect) |
| Claude Code | server's tool list changed | no (list_changed) | mcp page (E) |
| claude.ai connector (--http) | server restart, same URL | no (--online) / yes, new URL (--http) | __main__.py (E), client behavior H |
| claude.ai connector | tool list changed | reconnect or refresh of the connector (H) | no source |
| ChatGPT | tool list changed | Refresh in connector settings | OpenAI testing page (E) |
| any, --web | port, project, token | yes, new process | __main__.py:121-146 (E) |
| any | spark setting read per call from a file | no | design (H) |

## Ways around a restart, ranked by the code each needs in spark
1. Read the settings file in the store on each call (a small SettingsReader behind the core; the Operation or policy asks it). Same pattern as store.py:58 and the Keychain token's 5-second check. Smallest change; no host cooperation. Covers every setting that is not host-given.
2. Keep host-given values to the minimum: only SPARK_HOME (and optionally SPARK_MCP_TOKEN), which already live in the host config, and tell the person once that those need an app restart (Desktop) or a reconnect (Claude Code). Docs only.
3. Make the --online path survive a restart (already done through the Keychain) so a restart is invisible to claude.ai; extend to --http only if wanted. Small code, already half there.
4. Send notifications/tools/list_changed when a setting changes the listed tools (declare listChanged, send from a settings-change hook). Helps Claude Code now; Desktop and claude.ai unproven. Medium code; do it only if a setting changes the list.
5. Watch the file or handle SIGHUP. More code than 1 for the same result. Skip.
6. os.execv on change. Breaks the MCP session and changes the --http path; not recommended.

Not checked: claude.ai's actual re-read behavior, Desktop's behavior on saving an extension's user_config, whether Claude Code Reconnect re-expands env from the shell, and the full 2025-11-25 tools page (snippet only). Each is a one-hour bench test.
