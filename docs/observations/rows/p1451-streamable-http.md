# P1451: Streamable HTTP for spark's MCP server: rows

Card: [P1451 #2076](https://github.com/xmejkal/spark/issues/2076). This file holds the acted, raised and rejected rows of the build.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | The Host check is a DNS-rebinding guard, not a tunnel guard; the secret path is the only guard against a tunnel | plan council | acted | README "Serve claude.ai through a tunnel" says so |
| 2 | The tunnel operator and claude.ai see the whole URL; a tunnel that rewrites Host passes the loopback rule | plan council | acted | the same README section |
| 3 | The secret path has 192 bits | plan council | acted | `secrets.token_urlsafe(24)` in `HttpTransportSettings` |
| 4 | The refusal of a non-loopback host sits in `main()` | plan council | acted | `parser().error(settings.refusal())`; `serve_http` only wires |
| 5 | One word per thing: `HttpTransportSettings`, `http_settings.py`, `allowed_hosts` / `--allow-host`, "secret path" | plan council | acted | code, tests and README |
| 6 | Mutation rows use full paths from the repo root | plan council | acted | `tests/mutations/p1451-mcp-http.json`, proven with `--anchors` |
| 7 | No tunnel origin is allowed; the SDK's loopback origins only | plan council | acted | `HttpTransportSettings.allowed_origins` |
| 8 | Rows of this server exist in three other tables | plan council | acted | noted; the new rows are a fourth table |
| 9 | Whether claude.ai shows the viewer on protocol 2026-07-28 and asks before `edit-layout` | plan | raised | fixed: stays unchecked until the PO's try (README says so) |
| 10 | A call runs at a time (`call_tool` is synchronous) | plan | raised | dropped because it is acceptable for one person |
| 11 | test changes | build | acted | none: no existing assertion changed; `tests/test_mcp_server.py` only gained two classes and an import |
| 12 | review: test 9 cannot catch `access_log=True` while `log_level` is warning | review | acted | a hidden `--log-level` (tests only); the class starts the server at info. Proven by hand: the mutant fails `test_the_server_logs_nothing_with_the_secret_path_and_prints_it_once`, then reverted |
| 13 | review: `local_url()` always printed 127.0.0.1 | review | acted | built from `self.host`, brackets for ::1; `test_the_local_url_follows_the_host_with_brackets_for_ipv6` |
| 14 | review: README said a Host rewritten to 127.0.0.1 passes | review | acted | it must carry the port (`127.0.0.1:<port>`); a Host with no port gets 421 |
| 15 | review: README said "127.0.0.1 only" | review | acted | "loopback only (127.0.0.1, localhost, ::1)" |
| 16 | review: test 10's "nothing listens" probe was always true, the mutant was caught only after 60 s | review | acted | the probe is gone and the timeout is 20 s; a server that binds anyway fails by timeout |
