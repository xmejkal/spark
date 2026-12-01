# servers/mcp: spark's MCP server and its App (P1302)

A thin second frontend over the core. It serves two tools, `show-layout` and `edit-layout`, and one resource, `ui://spark/viewer.html`.
Claude Desktop shows the resource as an App: the breadboard sheet, with Back and Next from step 1, and the name of the
part or join under the pointer. `edit-layout` has no App. It is off until you add its entry to Claude Desktop's config. A wider server edits `ALLOW` in `spark_mcp/calls.py` (and `APP_FOR` for an Operation an App draws). The rules of every call (an absolute `project`, whose leading `~` the server expands, and `svg` set for an App's operation) are `McpRunPolicy` in `spark_mcp/policy.py`.

```mermaid
flowchart LR
    D[Claude Desktop] -- tools/call show-layout --> S[spark_mcp]
    D -- tools/call edit-layout --> S
    S --> R[CatalogueRunner] --> L[ShowLayout]
    R --> E[EditLayout]
    S -- content: the sentence, then the envelope without data.svg --> D
    S -- structuredContent: the whole envelope --> A[the App, viewer.html]
    D -- resources/read --> S
```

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
| the served tools, `show-layout` and `edit-layout` | `ALLOW` in `calls.py` | code |
| the transport | stdio only | code |

## What a call sends

One run of `show-layout`, with `svg` set by the server (the listed schema has no `svg`, and a call's own is ignored). The envelope's `tool` is `spark-mcp`, the frontend that ran it, as the CLI's names its script; the server's own name is `spark`. The envelope always carries empty `notes` and `assumptions`. `content` is the text for Claude. Its last part is the envelope without `data.svg`: 5 to 8 KB. A call that the viewer drew starts with one more part, the sentence `APP_SAYS` in `calls.py` holds: the viewer already shows this layout and plays its steps, so Claude knows that a picture is shown. The tool's description ends with the same sentence. A refused call, a stopped plan and any run with no picture get no sentence: the envelope only.
`structuredContent` is the whole envelope, 25 KB, for the App. Whether Claude Desktop keeps `structuredContent` out of
Claude's context is checked by a person (the PR's checklist). The App calls no tool and sends nothing to Claude.

`edit-layout` has no App and no sentence: the text is the envelope (about 6 KB), the same in `structuredContent`. Its hints are `readOnlyHint` false and `destructiveHint` true (a write replaces a kept edit, and a clear alone removes them), and its `_meta.ui.visibility` is `["model"]`, so the viewer App should not be able to run it without Claude. Both that and the next are expected of the host and enforced by it, not by this server: `call_tool` in `spark_mcp/__main__.py` serves any name in `ALLOW` to any caller, with no ask and no check of who calls. The client should ask the person before it runs, by `readOnlyHint` false, also before a dry run: choose "Allow once", never "Always allow", or a later write may run with no ask. Whether Claude Desktop does either is unchecked until the PO's try. A move that stands has `data.tell`. A refused move is status `problems` with its finding, not an error. A kept move's `next` is `show-layout`, which this server serves (its picture holds the edit at once), then the build, which this server does not serve; the `argv` is the CLI's, with the whole project path, in the person's own chat; Claude Desktop also logs server messages to `~/Library/Logs/Claude/mcp-server-spark.log`, which holds that path and stays on the machine. Call `show-layout` again to see a kept move.

## When it fails

| What | What you see | The fix |
| --- | --- | --- |
| no venv | Claude Desktop lists the server as failed (expected, and checked in the PO's step); `tools/check_commit.py` says `could not run` for `test_mcp_server` | `sh servers/mcp/setup.sh` |
| no `mcp` package in the venv | the server exits at once; Desktop's log for it shows `No module named 'mcp'` | `sh servers/mcp/setup.sh` after removing the venv, or `uv pip install --python <venv>/bin/python -r servers/mcp/requirements.txt` |
| a missing bundle | `resources/read` fails, so the host shows no App; the error names the command | `bun screens/build_app.ts` |
| a move the place check refuses | a result that is no error, status `problems`, with the finding's sentence and fix. Nothing is written | Claude says it and picks another hole |
| no project in the call | an error result, `could-not-run`, with a fix that names `project` (and the checkout's folder of that name, when there is one); the App shows it | Claude calls again with `project` |
| a project that is not built | an error result with the finding's sentence and fix (`not_built`); the App shows them | build the project (`check_spine.py --keep .`) |
| a store problem (`store_problem`, `breadboard/planned_layout.py`) | an error result with that finding; the App shows it. Untested: it was not reproduced, because `show-layout` on the golden projects never reads the store | the fix in the finding |

The App tells the host the document's size (`ui/notifications/size-changed`, `{ width, height }`) once after the first render and again when its content changes size, so the host can size the frame. The step line "Step N of M" stands above the words, and the words box is sized once per width to the tallest step's words, so nothing is cut and the sheet does not move between steps.

The App shows every finding of the envelope, in the envelope's own order, whenever the call is an error. Two sentences are fallbacks only, for a frame that would otherwise be blank: "The call failed and gave no finding." (an error result with no finding) and "Not connected: " (a host that never connected).

## Tests

`tests/test_mcp_server.py`: the spark side with no SDK, and a round trip that starts the server with the store's venv and
speaks JSON-RPC to it over stdio. Without the venv the gate stops (`check_commit.mcp_refusal`).
