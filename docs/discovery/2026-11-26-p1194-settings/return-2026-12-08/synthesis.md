# P1194 return: which settings restart what, and how a change applies itself (synthesis, 2026-12-08)

Read-only on the tree. One scratch experiment ran in the scratchpad and was removed. E = evidence with a pointer, H = belief.

## Short version

- The restart problem is not in spark's settings. It is in the values that the host hands to spark when it starts it, and in spark's own code.
- A CLI run is a new process, so all 25 settings are live there. Only the three long-lived readers can be stale: the MCP server process, the `--web` server and the page in the browser.
- Recommended: option B. Every spark-owned setting is read per call from a file per layer, and one settings catalogue in code says for each setting who reads it and what a change needs.
- Git goes under each layer (history, sync, two people on one file). A plain overlay goes across the layers.
- The settings epic alone would probably not have removed the restart of 12-08 (H). The cheap test is a one-hour bench test of a Desktop extension's `user_config`.

## 1. Findings

**Three kinds, by who sets the value and when it is read** (25 settings in `inventory.md`, split by me from its rows):

| Kind | k of 25 | Inventory rows | Reaches a running server or page? |
|---|---|---|---|
| 1. A file or Keychain item that spark reads per call | 8 | 11-14, 16-19 | Yes, at the next call (E `tool_finder.py:92-115`; the token within 5 s, E `authenticator.py:10-33`) |
| 2. Read once at start inside spark (flags, the page's URL) | 7 | 20-24, 32-33 | No. It needs a new process, or a page reload for 32-33 |
| 3. Set by the host that starts spark (environment, the host's entry) | 10 | 1-5, 7, 9, 26, 28, 29 | No. It needs a new process started by the host |

- In kind 1, only 4 of the 8 are a person's choices: the three tools lists and the brief's `prefer` and `sellers`. Row 16 is the token, row 17 is a consent (brief ★C13), and rows 18-19 hold records.
- None of D11's settings exists as a kept value yet. No `show-settings`, `set-setting` or `.spark/settings.json` is in the code (E, grep on 2026-12-08), and P1227 #1779, P1230 #1782 and P1233 #1785 are open; P1228 to P1232's settings cards were merged into P1771 #2521 and P1772 #2522 that morning (correction 2).
- The inventory's "13 of 25 have a part read at start" counts by when. My split counts by who.
- Correction to the inventory: an environment variable "read per call" (rows 1, 2, 5, 7) still does not reach a running server, because a process cannot see a change in its parent's environment (E `hosts.md` §6). So a server has 8 of 25 live and 17 of 25 fixed.
- A fourth cause is in neither report: spark's own code. A running server keeps the code and the `ALLOW` list it imported (E `servers/mcp/spark_mcp/calls.py:24-26`). H: this, or a host value, caused the restart of 12-08.

**Host table** (from `hosts.md`):

| Host | Spark's own settings file | Host value (env, args, URL) | Tool list changed |
|---|---|---|---|
| Claude Desktop, pasted entry | none | quit and reopen the app (E) | restart (H) |
| Claude Desktop, `.mcpb` `user_config` | none | unknown (H: a new spawn) | as above |
| Claude Code | none | `/mcp` reconnect (E); a new shell variable may need a new session (H) | none, `list_changed` (E) |
| claude.ai connector | none | `--online`: none; `--http`: a new address after each restart (E code, H client) | reconnect (H) |
| ChatGPT | none | none behind the same address (H) | Refresh in the connector's settings (E) |
| `--web` and its page | none | new process; the page reloads | does not apply |

**Defects found on the way:**

1. `scripts/spark/records/tool_finder.py:39-40` fixes `PERSONAL` and `DOWNLOADS` at import, while `store.home()` reads `SPARK_HOME` per call (`store.py:57-59`). The comment at `:37-38` is right for a CLI run. In a server, A server imports `tool_finder` for the life of the process (correction 4: `operation_catalogue.py:26` imports `build_tool_outside_world`). It is harmless today and becomes a bug the day a setting or a server changes the store. It has 16 uses in three files.
2. `servers/mcp/README.md` (from line 50) holds a second, hand-written settings table whose layer words ("your machine", "the command", "code") are not D11's.
3. A restart of `--http` gives a new secret path, so claude.ai's connector must be added again. `--online` keeps its path in the Keychain.
4. The server declares no `listChanged` (E, grep empty). This is fine while no setting changes the tool list.
5. The tools list's choices have no Operation and no `--json` (brief ★C9, F3), so no page or MCP tool can change them.

## 2. Options

| | What | Cost in code | Needs from hosts | Answers |
|---|---|---|---|---|
| A | A settings file per layer, read by every Operation per call. Host values stay at the host and are named as such. | P1227 #1779 and P1771 #2521 (was P1228), plus one rule (the reader holds no value between calls) and one test that changes the file between two calls in one process | nothing | "apply itself, no restart" for every spark-owned setting |
| B | A plus a settings catalogue in code, the one list. Each row holds the name, default, layers that may set it (D12), kind (D13), reader kind and what applies a change. | one module, one more list in `tools/design_basis.py`, and the README table generated | nothing | "which settings, which layer, which restart, of which interface", and a list that stays current |
| C | For the start-time values: re-exec, `list_changed`, or tell the person | see below | varies | the 17 that A cannot reach |
| D | Git as the merge of the layers | a JSON merge driver and a merged file per read | git on every machine | history and sync, not the lookup |

**A.** The pattern already exists three times (E): `store.home()`, `merged()` and the 5-second token read. H: a JSON read per call costs nothing beside a build.

**B.** It reuses the catalogue pattern.
- `CATALOGUE` already feeds `--describe`, `tools/doc_blocks.py`, `tools/design_basis.py` and the MCP server (E, the importers of `operation_catalogue`).
- `tests/test_design_basis.py:47` already fails on a stale generated file.
- Host and start-time rows are plain facts in the table. One test keeps them in step with the server's flags, as a test already does for `APP_WRITES` (E `calls.py:35-37`).
- H: the canvas artboard is still redrawn by hand from the generated JSON. The test catches a stale JSON, not a stale artboard.

**C.** Four parts:
- Re-exec: rejected. It loses the MCP handshake, makes a new `--http` path and a new `--web` token (H, `hosts.md` §6, untested).
- `list_changed`: not needed, because no setting changes the list. Only Claude Code is proven to honour it (E).
- Tell the person: free with B. `set-setting` answers "applies: now", or names the interface to reconnect.
- A `.mcpb` extension: Desktop's own form would replace the pasted entry. This answers his "why should I edit this application support config". Whether a save respawns the server is unknown (E for the silence, `hosts.md` §1).

**D.** Weighed against an overlay:
- **Where git does not fit: resolving a value per key at read time.**
  - Layers are not two edits of one file. Both are valid at once, with a fixed order and per-setting rules (D12, D25).
  - A three-way merge reports a conflict on the same or neighbouring keys, where the overlay has an answer (keys three or more lines apart merge cleanly, correction 5). Both my scratch cases conflicted, with the same key and with neighbouring keys (E, `git merge-file`, git 2.49.0).
  - A merge also loses whose word a value is (D11), and it cannot say "a project may not set this".
  - A merged file is a cache, which brings the restart problem back.
  - Git's own config is an overlay with scope and origin (E, scratch run of `git config --show-scope --show-origin`).
- **Where git fits:**
  - The history and take-back of each layer file, through the git discovery's exchangeable strategy (D5 to D9). H until P1149 to P1157 are built.
  - Who changed what.
  - Sync between machines and people (P1193). D21 says he uses one Mac today.
  - The one true conflict, two people editing the same layer. A project's repository gives this for free.
- **"Resulting permissions"** are D12's rule in the catalogue row. Git can carry who signed a change, but it cannot decide it.

## 3. The interfaces, in AGENTS.md's order

1. **CLI.**
   - `show-settings [--project DIR] [--json]` gives per row: name, value, default, whose word, who may set it, and when a change applies.
   - `set-setting NAME VALUE [--layer] [--dry-run]` names the layer and the projects it reaches. This is D17's confirm.
   - Both are Operations (D23).
2. **MCP.** Both names go into `ALLOW` and `set-setting` into `PREVIEWED` (`calls.py:24-31`). The `set-setting-preview` tool then comes for free.
3. **Web page.** A settings surface of the viewer draws the JSON of `show-settings`.
   - A change shows the preview, and Keep runs the write. `drawer-set` set the precedent (P1720, commit 6616edae).
   - The same bundle is the widget in the Claude Desktop App and, H, in ChatGPT after one Refresh.
4. **How a change applies with no restart:**

```
page: Keep -> set-setting -> writes <layer>/settings.json
                                   |
   the next call in ANY process (Desktop's server, --web, a CLI run)
   reads the file again -> new value; the page re-reads show-settings
```

## 4. Recommendation

Take B (which contains A), the "tell the person" part of C, and git under the layers only.

**Riskiest assumption:** that his restarts come from settings spark owns. If the restart of 12-08 came from a host value or from new code, B does not remove it.

**Cheap tests:**
- Read what the P1751 look changed (5 minutes).
- Pack a throwaway `.mcpb` with one `user_config` value, change it in Desktop, and read `~/Library/Logs/Claude/mcp-server-NAME.log`. Pass line, set before the run: the server sees the new value at the next call with no app quit. About one hour.
- Edit a brief's `prefer` between two calls of one running server, to prove the per-call path through MCP (2 minutes). Cannot run as written: no served tool reads `prefer` (correction 1); the refuter ran the same proof with the store's tools.json.

## 5. Proposed next cards, in order

1. the person's tools file and downloads folder are fixed at import while the store's folder is read per call → both read per call (bug; touches #94)
2. nobody can see which settings spark has, on which layer and what a change needs → a settings catalogue in code and a read-only `show-settings` over today's values (first half of P1227 #1779; replaces the README table)
3. the settings list on the canvas is drawn by hand and goes stale → the design basis carries it, a test fails on a stale one, and the Settings artboard is redrawn from it (touches P1230 #1782)
4. it is not known whether Desktop respawns a server when `user_config` is saved → spike with one recommendation on packing the server as an extension (beside P1754 #2493)
5. P1227 #1779 as filed, plus the no-held-value rule and its test
6. P1771 #2521 (merged from P1228 and P1229), plus the "applies" line and a dry run
7. `show-settings` and `set-setting` are not served over MCP → both served, `set-setting` previewed (touches P1228)
8. P1230 #1782 widened to the settings screen with Keep, in `--web` and the App (changes D17)
9. a restart of `--http` gives claude.ai a new address → `--http` keeps its path as `--online` does (touches P1754)
10. `set-setting`'s writes have no history → they go through the project-history strategy (touches P1149 to P1157 and P1193 #1738)

P1772 #2522 (merged from P1231 and P1232) and P1233 #1785 stay as filed.

## Decisions, each with its reason and the rejected option

- **Overlay across layers, git under each layer.** The scratch merge conflicts where D11 has an answer. Rejected: git as the resolver.
- **Per-call read, no watcher, no SIGHUP, no re-exec.** It is the least code, and the pattern exists three times. Rejected: a file watcher (more code, same result) and `os.execv` (breaks the session).
- **Host and start-time rows are plain facts in the catalogue, pinned by a test.** The catalogue may not import a frontend (`operation_catalogue.py:3-5`). Rejected: the server contributing rows at run time, which is a layer for one caller.
- **The page changes a setting through preview and Keep.** The path exists (P1688, P1720). Rejected: D17's sentence to Claude, kept only as the fallback.
- **No `list_changed` now.** No setting changes the list.
- **The catalogue starts with the rows the PO asked to see.** His words of 12-08 are the need. Rejected: waiting until each setting moves through the seam.

## Claims I checked

- `scripts/spark/records/tool_finder.py:37-40` (import-time constants and their comment), `:92-115` (`merged` opens each file per call) and the 16 uses (grep).
- `scripts/spark/records/store.py:57-59` (`home()` per call), `:120-122` (`place`).
- `scripts/spark/operation_catalogue.py:15-49` and its importers: `describe_operations.py`, `catalogue_runner.py`, `servers/mcp/spark_mcp/calls.py`, `policy.py`, `tools/doc_blocks.py`, `tools/design_basis.py`, `tools/map.py`.
- `servers/mcp/spark_mcp/calls.py:24-37` (`ALLOW`, `PREVIEWED`, `APP_WRITES`); `authenticator.py:10-33` (`CACHE_SECONDS = 5`); `__main__.py:155-183` (flags).
- No `list_changed` in `servers/mcp/spark_mcp`, and no settings code under `scripts`, `servers`, `screens/src`, `docs/guide`, `commands` or `skills` (grep).
- `servers/mcp/README.md:40-48` and the Settings table from line 50.
- `scripts/spark/sourcing/brief_choices.py:13-19`; `tests/test_design_basis.py:47,98`.
- The board (before the morning's merge): P1227 to P1233 were open sub-issues of #1740; see correction 2. #1740 was parked after-mvp on 2026-12-07.
- The scratch run: `git merge-file` conflicts in both cases, and `git config --show-scope` shows an overlay.

## What I did not check

- What the P1751 look changed in Desktop's config. The card's comments gave no match.
  - Answered by spark-main after this synthesis was returned (its word, not checked by me): the P1751 look needed a restart for two reasons. Claude Desktop's spark server had started at 19:34 on 2026-12-07 (the zone was not stated), before P1751 merged, so it ran the old code. And the scratch store was a host value (`SPARK_HOME` in Desktop's entry). So the restart of 12-08 came from new code plus a host value, as the riskiest assumption in section 4 suspected, and option B alone would not have removed it.
- Any host behaviour: Desktop's `user_config` save, claude.ai's re-read, ChatGPT widgets. All of it is from `hosts.md`.
- How the design canvas consumes `design-basis.json`.
- Row 18's read site, and the call path from an MCP tool to `merged()`.
- Whether I8 (the tools list's choices as Operations) was filed.
- The tests that patch `PERSONAL`, which card 1 will touch.
- `docs/guide/patterns-and-names.md` in full. I grepped it for "setting", "layer" and "catalogue".
- No runtime run of spark was made.

## Open choices for the PO, each with my recommendation

1. **Does settings work start now, although #1740 was parked after-mvp on 12-07?** Recommend cards 1 to 4 now, because they are small and answer his questions. Cards 5 to 10 wait until after the MVP walk, since they do not move a board closer to working firmware (P100).
2. **Does D17 change to "preview and Keep on the page"?** Recommend yes.
3. **May a model call alone change a setting that shares his data or spends money (D12, D19)?** Recommend no: only Keep or the CLI.
4. **Which area holds the two Operations?** Recommend `records`, which holds the store. It has no table in the catalogue yet.
5. **Do the settings files join the git discovery's "kept steps" (its D8)?** Recommend yes for the project layer. The user layer waits for P1193.

Ponytail note: I skipped the full 25-row settings table per layer (the inventory holds it; card 2 generates it) and built no merge driver to give git a fairer trial. The risk to know: every host fact above is second-hand from `hosts.md`.

Files:
- docs/discovery/2026-11-26-p1194-settings/brief.md
- docs/discovery/2026-11-25-spark-and-git/brief.md
- ./inventory.md
- ./hosts.md
- scripts/spark/operation_catalogue.py
- scripts/spark/records/tool_finder.py
- scripts/spark/records/store.py
- servers/mcp/spark_mcp/calls.py
- servers/mcp/spark_mcp/authenticator.py
- servers/mcp/README.md
- tools/design_basis.py

## Refuter's corrections (Opus, 2026-12-08), applied by spark-main

1. The per-call read reaches a running stdio server: proven for the store's tools.json (three `look` calls in one session: no file, a broken file, the file gone; each call answered from the file as it stood). The brief's `prefer` and `sellers` reach no MCP tool: only `FindOffers` (op `need`) reads them, and `need` is not in ALLOW. So the vendor order is CLI-only until `need` is served. Cheap test 3 cannot run as written.
2. Cards: P1228 #1780, P1229 #1781, P1231 #1783, P1232 #1784 are closed, merged into P1771 #2521 and P1772 #2522. Proposed card 2 is P1773 #2523's outcome. P1214 #1763 (the simulator setting, the only MVP-tagged one) is missing and bears on open choice 1.
3. operation_catalogue.py:3-5 says no core or area module imports the catalogue. A `show-settings` in `spark.records` can therefore not read a table kept beside it: the settings table lives in `spark.records`.
4. Card 1 (the import-time `PERSONAL`) also touches tests/test_tools.py, test_init_project.py and test_check_spine.py (25 lines patch it). operation_catalogue.py:26 imports `build_tool_outside_world`, not the constants.
5. git merge-file: keys three or more lines apart merge cleanly (exit 0); same or neighbouring keys conflict.
6. Seams (the PO's words posted to #1740 at 08:29 CET): none needs a new interface now.
   - Resolver: `tool_finder.merged()` already overlays three layers per call. It becomes the one overlay, `LayeredSettings`, used by the tools list and the settings; no second overlay.
   - Layer storage: plain JSON files; no seam until a second member is carded (a git-backed layer keeps the same file).
   - History: reuse P1152 #1688's exchangeable project timeline: MVP member `ProjectCommit` (git), carded second member P1151's human strategy.
7. The apply seam (the PO's words posted to #1740 at 08:30 CET: "a general settings and tools like reload settings and restart etc that then interfaces implement"). The core says, per setting in the catalogue, what a change needs: `now` (read per call), `reload` (a page re-reads), `restart` (a new process), or `host` (the host's own config). Each interface implements one `SettingsApplier` (name to check in the plan's council): the CLI (nothing: the next run reads it), the stdio server under Claude Desktop (cannot restart itself: tells the person, or a later `.mcpb` form), Claude Code (`/mcp` reconnect), `--web` (it owns its process and its page: re-reads, or restarts itself and reloads the page), `--online` and `--http` (restart; `--online` keeps its Keychain path). Real members: five interfaces today, so the seam is warranted. `set-setting` answers with the apply kind, and the interface acts on it.
