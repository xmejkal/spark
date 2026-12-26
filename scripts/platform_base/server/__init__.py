"""An app's Operations as a server: stdio, the web page, Streamable HTTP and a tunnel, copied and cut from spark's `servers/mcp`.
`command.serve_app` is the one call of an app. `policy`, `calls`, `http_settings`, `authenticator`, `token_store`, `token_commands`
and `online` need the standard library only; `web`, `http` and `stdio` need the extra `platform-base[server]`."""
