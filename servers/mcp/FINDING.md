# Finding: the thin MCP server (P1394, A1)

A spike. This branch is never merged.

## The SDK

- `mcp` 2.3.0 from PyPI, with `mcp-types` 2.3.0 beside it. It needs Python 3.10 or newer. The venv uses Python 3.12.11.
  Spark's core stays on 3.9 and the standard library, and `spark_mcp/tools.py` and `calls.py` run on it too. The tests skip the round trip there.
- The names used: `mcp.server.Server` with the constructor handlers `on_list_tools` and `on_call_tool` (this is not the 1.x
  decorator API), `mcp.server.stdio.stdio_server`, `mcp_types.Tool`, `ListToolsResult`, `CallToolResult`, `TextContent`.
  On the client side `mcp.Client` and `mcp.StdioServerParameters`. `Client` initializes by itself on entry.
- The Python fields are snake_case (`input_schema`, `is_error`, `read_only_hint`) and the wire keys are camelCase.
  `Tool.model_validate` takes spark's camelCase dicts as they are.
- Annotations pass through. The round trip test reads `readOnlyHint` and `destructiveHint` from a real stdio client.
- `_meta` is a field of `Tool` and of `TextContent` (alias `_meta`), and a `Tool` with a `_meta` dict serializes it back
  (checked on the model only). I did not send one over the wire, because A1 lists no tool with a `_meta`.

## The venv

28 packages, counted from `uv pip freeze` (`mcp` and `mcp-types` included). It lives at
`/Users/petr/.local/share/spark/venvs/mcp`, made with `uv venv --python /opt/homebrew/bin/python3.12`, and is never committed.
`requirements.txt` pins `mcp==2.3.0` only. The other 27 are its dependencies, unpinned there.

## What the spike showed about spark

- `DescribeOperations` rows are too thin for the hints. A row's `effects` prints `network` for `fetches` and leaves out
  `reads`, `runs`, `asks` and `board`, so an empty list could be reads alone or a runner. `tools_of(rows, classes)` takes
  the Operation classes too and reads `effects` and `input_schema()` from them.
- `input_schema()` marks nothing required for `needs`, because its one argument is the Operation's own flag. A call with
  no `project` crashes inside the Operation and comes back as a could-not-run envelope with code `crash`. A full catalogue
  needs `required` for an own-flag argument.
- `run_operation` runs the two Operations with `build_bare_outside_world` and the core's `FullEnvelope`. Nothing
  prints on stdout but the SDK's frames. Events go to stderr.

## What a full catalogue needs

- R1, the mask. Fourteen of the 53 Operations have a `privacy_for` (counted), and a direct `run_operation` returns their data unmasked. The thin
  list avoids them. A full list needs the run to apply the Operation's Privacy for every call, as the CLI does.
- R2, the runner. Operations that run programs, ask the person or fetch need an `OutsideWorld` that the thin form does
  not build (`build_bare_outside_world` refuses them). A runner picks the outside by the Operation's effects and hands
  a client's questions on (`ClientAsks`).
- The allow-list stays a list. Nothing in the catalogue says an Operation is safe to serve.
