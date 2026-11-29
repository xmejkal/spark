# The first MCP App demo (P1302 #1872, spike C). Never merged

One tool, `show-breadboard-mock`, with no arguments. It returns one sentence of text and `structuredContent`
`{svg}`, the bytes of `screens/tests/fixtures/button-light-xiao.svg`. Its `_meta.ui.resourceUri` is
`ui://spark/screens.html`, served as `text/html;profile=mcp-app` from `screens/dist/app.html`, with no CSP (the App
uses only the host's `tools/call` and `ui/update-model-context`). It is a mock: no spark Operation runs.

Build and test (from the repository root):

    bun screens/build_app.ts            # writes screens/dist/app.html, one file, the script inline
    (cd screens && bun test)
    <venv>/bin/python servers/mcp/tests/test_tools.py

Run in `basic-host` (the ext-apps clone's `examples/basic-host`):

    <venv>/bin/python -m spark_mcp --http-port 3011      # run from servers/mcp; binds 127.0.0.1 only
    SERVERS='["http://127.0.0.1:3011/mcp"]' bun serve.ts  # in basic-host; then open http://127.0.0.1:8080/

Pick `show-breadboard-mock`, press Call Tool. Back, Next and the arrow keys step the sheet, and each step sends one
`ui/update-model-context`.

Claude Desktop (stdio), an entry for `claude_desktop_config.json`, with the paths of this machine:

    "spark-screens-mock": {
      "command": "<venv>/bin/python",
      "args": ["-m", "spark_mcp"],
      "env": {"PYTHONPATH": "<repo>/servers/mcp"}
    }

The `--http-port` flag adds a CORS header for local pages only, so a spike page on 127.0.0.1 can reach it.
