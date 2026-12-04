# P1581: a bearer token guards spark's MCP server over --http: rows

Card: [P1581 #2244](https://github.com/xmejkal/spark/issues/2244). The plan was checked by one refuter (Opus), and the small
council's decisions on the PO's night delegation (his to change) won over the plan's steps. This file holds the acted,
raised and rejected findings only. 2026-12-04.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `security add-generic-password -w <token>` shows the token in `ps` | plan refuter | acted | the token goes through the stdin of `security -i`; `test_the_keychain_gets_the_token_on_stdin_of_security_i_and_never_in_argv` and the default-runner test with a fake `security` on the path |
| 2 | a short or empty token must not count | plan refuter | acted | `BearerToken` refuses under 32 characters, `is_token` reads none; `--http` exits 2 (`test_with_no_token_or_a_short_one_the_server_refuses_to_start_before_any_bind`) |
| 3 | `--make-token` must not print into an agent's transcript | plan refuter | acted | it refuses when stderr is no terminal, copies with `pbcopy` and prints both dialog forms |
| 4 | `--revoke-token` leaves a set `SPARK_MCP_TOKEN` serving | plan refuter | acted | the revoke sentence names the variable |
| 5 | no `mcp.auth` setting and no `--auth` flag now | council | acted | the seam is `serve_http`; nothing was built for OAuth |
| 6 | the middleware must also refuse `websocket` | council | acted | `test_a_websocket_without_the_token_is_closed_and_a_lifespan_passes` |
| 7 | a test of the no-token start must not read the PO's Keychain | council | acted | a fake `security` that exits 44 is the only program on the child's PATH |
| 8 | `Basic <token>` fails by slicing alone, so the scheme-check row would survive | build | acted | the test adds `Digest <token>` (as long as `Bearer `); the row M2 is killed by it |
| 9 | the order env then Keychain was tested only with explicit parts | build | acted | `test_the_default_parts_are_the_environment_then_the_keychain` |
| 10 | the output of `security -i` for a read (prompt echo, exit code) is not checked against a real Keychain, which no test may touch | build | raised | the PO's own `--make-token` reads the item back and shows no token when it does not match; the README says it is unchecked |
| 11 | claude.ai may not send the header on `initialize` | plan | raised | the PO's try proves it; the README says it is unchecked |
| 12 | the mutation rows (`tests/mutations/p1581-bearer-token.json`, 11 rows: compare, scheme, short token, path, websocket scope, 401 body, store order, token length, open start, tty check, Keychain read-back) | build | acted | each run by hand against `tests.test_mcp_bearer`: 11 of 11 KILLED; `tools/mutate.py --anchors` found every anchor once. The tool's own run (whole suite per row) was stopped as too heavy for the machine and is left to the sweep |
| 13 | revoke says "removed" when `security` failed | PR review (lens, refuter) | acted | revoke reads back, says the token is still there and exits 1; test with a stubborn fake runner |
| 14 | `--http`, `--make-token`, `--revoke-token` could be combined | PR review | acted | a mutually exclusive group; test of the three pairs |
| 15 | two Authorization headers: the last one won | PR review | acted | exactly one header counts; test of both orders and a pair of equal ones |
| 16 | a short or odd `SPARK_MCP_TOKEN` was skipped in silence | PR review | acted | one stderr line names the variable, never its value; unit and subprocess tests |
| 17 | the README paraphrased the refusal | PR review | acted | the server's words are quoted exactly |
| 18 | mutation rows for 13 to 16 | PR review | acted | 4 more rows in the table, each hand-run KILLED (15 of 15 with the first 11); `--anchors` passes |
