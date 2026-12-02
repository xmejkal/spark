# P1394: the MCP server spike's finding

Card: [P1394 #1998](https://github.com/xmejkal/spark/issues/1998). Written 2026-12-02 against main at `0cb0bb47` (after PR #2184). It answers the four items that the card's cut-down of 2026-12-02 left open.

## Short version

- **Clients.** Today `tools/list` and `show-layout` ran through a hand-written stdio client, and a Claude Code session called `show-layout` on an older build whose setup is unknown. Claude Desktop ran `show-layout` and `edit-layout` in the PO's try of 2026-12-01 and asked before each call. claude.ai ran both through a tunnel in his try of the same day and did not ask before `edit-layout`. The connector marks `edit-layout` "Needs approval"; why it did not ask is open ([P1517 #2156](https://github.com/xmejkal/spark/issues/2156)). `add-surface` and `make-picture` were not tried in Desktop or claude.ai.
- **Left out.** The catalogue holds 60 Operations, not 54, so 56 stay out of `ALLOW`, not 50. A table below sorts them by the reason. 19 of them only read.
- **Next to allow, for a breadboard with working firmware:** `show-flow`, then `needs`, `match`, `offer` and `tally`, then `build-board`, then `check-firmware` and `run-scenario`. `build-board` needs a requirements file that only `requirements`, `pick` and `needs-set` write, so the chat needs them too (step 2 below). The server's policy must change first: it asks every call for a `project` and never checks other paths.
- **Elicitation.** It fits spark's questions, but do not build it yet. Keep `needs_reply` and the replies file as the one path. Add elicitation later as an optional layer of the MCP frontend, with the replies file as its fallback.
- **The test.** `tests/test_mcp_server.py` passes: 64 tests, OK, run alone today.

## The path of a call

```mermaid
flowchart LR
    CC[Claude Code, stdio] --> S
    CD[Claude Desktop, stdio] --> S
    CA[claude.ai] -- HTTPS --> T[a tunnel, outside spark] --> H[--http, secret path] --> S
    S[spark_mcp: call_tool, ALLOW of 4] --> P[McpRunPolicy: project required, svg set]
    P --> R[CatalogueRunner]
    R --> O[Operation: ShowLayout, EditLayout, AddSurface, MakePicture]
    R -- envelope --> S
    S -- content: text without data.svg; structuredContent: whole envelope --> CC
    S --> CD
```

Source: `servers/mcp/README.md` (the diagram and "What a call sends"), `servers/mcp/spark_mcp/calls.py:23` (`ALLOW`), `:51-54` (the runner), `servers/mcp/spark_mcp/policy.py:57` (`why_not`).

## 1. Which free clients run the server

"Checked" means a run or a person's try on that client, on a date. "Unchecked" means a claim that nobody tried.

| Client | Transport | What it confirmed | Status and source |
| --- | --- | --- | --- |
| Claude Code, as a stdio client | stdio | A stdio JSON-RPC session against the server of this worktree: `initialize` answered protocol 2025-06-18, server `spark`, capabilities `resources` and `tools`. `tools/list` gave `show-layout`, `edit-layout`, `add-surface` and `make-picture`, with `readOnlyHint` true only on `show-layout` and `make-picture`, and `destructiveHint` true on `edit-layout` and `add-surface`. `tools/call show-layout` on `tests/data/breadboard/button-light-xiao` gave status `ok`, two content parts (the sentence, then the envelope with no `data.svg`) and a `structuredContent` whose `data.svg` is 23,119 bytes. | Checked 2026-12-02, by a script of mine (a hand-written stdio client, not Claude Code itself). |
| Claude Code itself | stdio | A Claude Code agent session called `show-layout` of a server named `spark` on the same project, and got status `ok` and the envelope. That server is older than main: its list held `show-layout` and `edit-layout` only, and its text still held `data.svg`. I could not find where it is configured: the repository's `.mcp.json` does not hold it, and `claude mcp list` in the worktree does not list it. So this confirms the client path, not main's build. | Checked 2026-12-02. Build unknown. [docs/mcp.md](../mcp.md) says the server is not in `.mcp.json`. |
| Claude Code in the Claude Desktop app, Code tab | stdio | The PO saw the mock App draw and step in the Code tab. The session's Claude saw text and `structuredContent` only. The Chat tab was not checked then. | Checked 2026-11-29 15:27, [P1302 #1872](https://github.com/xmejkal/spark/issues/1872) (comment). Mock server of PR #2012, never merged. |
| Claude Desktop | stdio | `show-layout` and the `edit-layout` dry run, keep, a refusal and `--clear` all ran. Desktop asked before each call. The viewer cannot call `edit-layout`. | Checked 2026-12-01, [P1490 #2121](https://github.com/xmejkal/spark/issues/2121) (comments). `add-surface` and `make-picture` came later: unchecked. `structuredContent` out of Claude's context: unchecked ([servers/mcp/README.md](../../servers/mcp/README.md)). |
| claude.ai | Streamable HTTP, through a tunnel (`localhost.run`) | The connector works. `show-layout` answered `ok` and the viewer opened with Back and Next. `edit-layout` dry runs answered `ok` and gave the write as `next`. **It did not ask before `edit-layout`** in the PO's try; the connector marks `edit-layout` "Needs approval" (said in review of this PR, not seen by me), and why it did not ask is open. A Cloudflare quick tunnel does not work (spike P1449). | Checked 2026-12-01, [P1451 #2076](https://github.com/xmejkal/spark/issues/2076) (comment), PR [#2149](https://github.com/xmejkal/spark/pull/2149); the open question is [P1517 #2156](https://github.com/xmejkal/spark/issues/2156). Protocol 2026-07-28 is tested for `tools/list` only (`servers/mcp/README.md`). |
| Visual Studio Code, Cursor, others | not tried | Not run. A community database of clients lists VS Code and Cursor as MCP clients. | Unchecked. Source: [mcp-client-capabilities 0.0.14](https://cdn.jsdelivr.net/npm/mcp-client-capabilities@0.0.14/dist/mcp_client_capabilities/mcp-clients.json), the data behind the [clients page](https://modelcontextprotocol.io/clients). I stopped at this one match. |

Three facts follow. The server must not be trusted to ask: `call_tool` in `servers/mcp/spark_mcp/__main__.py:27` serves any name in `ALLOW` to any caller, and Claude Desktop asks while claude.ai does not. The hints are only hints. And the one place that counts the guard is the host, so a write Operation must stay behind the person's click until P1517 is answered.

## 2. The 56 Operations left out of ALLOW

Counted by `spark.operation_catalogue.CATALOGUE` and each class's `effects` today: 60 Operations, 4 allowed (`show-layout`, `edit-layout`, `add-surface` in area `layout`; `make-picture` in `sourcing`), so 56 left out. The card's "50" and "51" were counted before later Operations joined the catalogue. The group of an Operation is its `effects` words (`scripts/spark/core/operation.py:31`).

| Group (effects) | Count | Operations, by area | Why it stays out today |
| --- | --- | --- | --- |
| Reads only | 19 | sourcing 11: `list`, `show`, `validate`, `signals`, `unverified`, `picture-frame`, `read`, `kept`, `find-passages`, `catalog`, `drawer`. design 7: `list-boards`, `audit`, `need`, `needs`, `match`, `offer`, `tally`. flow 1: `show-flow` | No effect keeps them out. The chat does not need them yet, they have no App, and the server's policy refuses a call with no `project` (`policy.py:16`, `:57`). `drawer` and `catalog` have no `project` at all. |
| Reads and writes, in the project or the store | 20 | idea 2: `needs-drop`, `move-hold`. sourcing 11: `skeleton`, `keep`, `keep-picture`, `index-passages`, `promote`, `step`, `drawer-set`, `drawer-import`, `function-set`, `fact-set`, `features-set`. design 3: `requirements`, `needs-set`, `pick`. checks 1: `check-design`. bench 2: `register-project`, `disallow-direct-flashing`. flow 1: `write-flow-page` | They write, so they need the person's yes: today the client asks, by the hints, and claude.ai does not (P1517). Some write the person's store, not the project. `pick` takes `project_and_picks`, not `project`. |
| Reaches the network (`fetches`) | 4 | sourcing: `sources`, `fetch`, `find-documents`. sourcing.research: `research-part` (also asks) | Network and a possible cost. `research-part` asks questions of the person (see item 3). The core's `NETWORK` tuple lists the four. |
| Runs a tool on the machine (`runs`) | 8 | build: `build-board`, `init-project`. firmware: `check-firmware`, `run-scenario`. bench: `show-bench`, `check-grant`, `record-deploy`. flow: `run-request` | `McpRunPolicy` does not refuse them, but P1494 [#2125](https://github.com/xmejkal/spark/issues/2125) is the open card to refuse effects beyond reads and writes. `build-board` takes a `requirements` file path, not a `project`. They are the first to add (below). |
| Touches the board on USB (`board`, `asks`) | 5 | bench: `look`, `deploy`, `issue-grant`, `live`, `reach` | They flash or restart a real board, and each asks the person a question first (`asks`). Out until questions work in the chat (item 3), and until the PO's bench says so. |

The groups add up: 19 + 20 + 4 + 8 + 5 = 56.

### Which to add first, for a breadboard with working firmware

The journey is: needs, parts, requirements, build, breadboard sheet, firmware check, flash. Today the chat can only draw and edit a layout that something else built. In this order:

1. **`show-flow`, then `needs`, `match`, `offer`, `tally`.** All read-only and take a `project`, so they need no policy change. `show-flow` says where the project stands and what comes next, which the chat lacks.
2. **`build-board`, with `requirements` (and what it needs).** Without `build-board` the chat cannot make the board that `show-layout` draws. It runs a tool and writes, and takes a `requirements` file. Only `requirements`, `pick` and `needs-set` write that file, so `build-board` alone leaves a gap: the person would still need the shell for the requirements. Add `requirements` in this step, and `pick` and `needs-set` with it, or name the gap plainly in the card (they write, so they need the person's yes). The policy must learn path arguments other than `project` (P1494 is related).
3. **`check-firmware` and `run-scenario`.** They test the firmware that the conversation writes. They run a tool, take a `project`, and write only in the project.
4. Later: `deploy` and `look` with questions.

The first card is small and safe. The second one changes `McpRunPolicy`. Today `REQUIRED = ("project",)` (`policy.py:16`) and `why_not` (`policy.py:57`) checks only `project` and refuses a call with no absolute one, for every Operation. The new precondition is that every path argument of the call must be absolute: `project`, `requirements`, `scenario`. A relative path would be read from the server's working folder, which is `/` in Claude Desktop. An Operation with no `project` (`build-board`, `drawer`) must not be refused for lacking one.

## 3. Does a question to the person fit MCP elicitation

**Specification read:** [Elicitation, version 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/client/elicitation) (the released current version; `/specification/latest/` redirects there), read 2026-12-02, and [Elicitation, version 2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25/client/elicitation). Our server speaks 2025-06-18 (the `initialize` of item 1). In 2026-07-28 a server asks while it handles a client request, by an `InputRequiredResult` that holds an `elicitation/create` request, and the client retries the request with the answer (the page's flow shows `tools/call` twice). The page says URL mode came with 2025-11-25. In 2025-11-25 the page has no `InputRequiredResult`: the server sends the request on the open session. There are two modes. Form mode takes a flat JSON schema of strings, numbers, booleans and enums. URL mode sends the person to a link and keeps data off the client. The person answers `accept`, `decline` or `cancel`. A client declares the `elicitation` capability. A server must not send a mode that the client did not declare, and must not ask for passwords or keys in form mode.

**spark's side:** an Operation puts each open question in `data.open` with `key`, `text`, `kind` (`yes_no`, `value`, `choice`), `asked_of` (`agent`, `person`, `either`), `answer_form`, `choices` and `cites`. The run ends `could-not-run`, exit 2, with a `needs_reply` finding per question. The answer comes in the replies file, and the next run is the same command with `--replies` ([docs/guide/agents/replies.md](../guide/agents/replies.md), `scripts/spark/core/codes.py:58`, `scripts/spark/core/replies.py:317`).

| spark | Elicitation | Fit |
| --- | --- | --- |
| `key`, `text` | the property name, `message` | yes |
| `kind` yes_no, value, choice | boolean, string or number, enum | yes |
| `choices` | `enum` or `oneOf` | yes |
| `asked_of` person or either | the person answers in a form | yes; an `agent` question is not for a person, so it never goes to elicitation |
| `cites` (a kept document and a page) | no field; only text in `message` | partial |
| the answer lands in a file and the next run reads it | the answer returns in the retry of the same call | a different way, same facts |
| a run with no tty and no client (a script, `--json`) | none | only the replies file works |

**Clients, today:** Claude Code documents elicitation: a dialog in the terminal, form and URL modes, an `Elicitation` hook to auto-answer, and for stdio servers both modes from v2.1.287 ([Claude Code MCP docs, "Respond to MCP elicitation requests"](https://code.claude.com/docs/en/mcp), read 2026-12-02). The community database lists VS Code with `form` and `url` and Cursor with a bare `elicitation` ([mcp-client-capabilities 0.0.14](https://cdn.jsdelivr.net/npm/mcp-client-capabilities@0.0.14/dist/mcp_client_capabilities/mcp-clients.json)); it lists no elicitation for `claude-ai` and `claude-code` and has no row for Claude Desktop, and it is older than Claude Code's own page, so I do not read that as "no". For a cloud session, the same Claude Code docs say the request shows as a card in the Desktop app's Code tab (or at claude.ai/code), where the person fills the form or clicks Decline ("Answer an elicitation request in a cloud session", same page). For Claude Desktop's Chat tab and for claude.ai connectors I found no document that says yes or no. Unchecked.

**Recommendation.** Keep `needs_reply` and the replies file as the one way a question travels, because it works in every frontend, in a script and with no client support, and an agent can answer it. Do not build elicitation now: the two clients that the PO has tried, Claude Desktop and claude.ai, have no checked support, and the server speaks 2025-06-18 while the released 2026-07-28 changed how a server asks (a retry with `InputRequiredResult`, not a request on the session), so a build for one version may need a rewrite for the other. When a question for the person blocks the journey, which is the board question before `look` and `deploy` and the questions of `research-part`, add one thin layer in the MCP frontend that turns the `data.open` of a `person` or `either` question into an elicitation when the client declared the capability, writes the accepted value into the replies file and reruns, and otherwise returns the `needs_reply` as it does now. Probe Desktop and claude.ai first with one throwaway tool that asks one question, and write down what each did. A later use may close P1517 for writes: the server itself asks a yes before `edit-layout`, so the guard no longer depends on the client.

## 4. The test that the tools match the catalogue

`tests/test_mcp_server.py` holds `test_the_list_is_exactly_the_allow_list_with_the_catalogue_s_own_words` (line 112; the card said :110). It checks that the listed tools are the four names of `ALLOW`, that the description of `show-layout` is the summary of `ShowLayout` plus the App's sentence, and its hints and required `project`. Run on its own today, only this module:

```
SPARK_HOME=<store> python3 -m unittest tests.test_mcp_server
Ran 64 tests in 13.087s
OK
```

The test does not, and by design cannot, check that the 56 others are left out for a reason: that is the table above, written by hand. A later card that adds an Operation changes `ALLOW` and this test in one commit.

## What waits on the PO

- The probe of elicitation in Claude Desktop and claude.ai (item 3), if he wants it.
- Whether the next card is `show-flow` and the four read-only ones, then `build-board` (item 2).
- P1517 (claude.ai asks nothing before a write) stays open and bears on any write Operation added.
