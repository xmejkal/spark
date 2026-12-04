# P1607: a running --http server follows a revoked or a new token: rows

Card: [P1607 #2284](https://github.com/xmejkal/spark/issues/2284), an expedite fix. No plan council: one small change. This file holds the acted, raised and rejected findings only. 2026-12-04.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `--revoke-token` and `--make-token` change only the Keychain, and a running server kept the token it read at start | card | acted | `BearerToken` takes the store's `read` and asks it again after `CACHE_SECONDS` (5); `LiveTokenTest` |
| 2 | a missing token after a revoke must refuse every request | card | acted | `_expected` is None then, and `allows` is False; `test_a_revoke_refuses_the_next_request_past_the_cache_and_a_missing_token_fails_closed` |
| 3 | `BearerToken(str)` is kept, so the 23 older tests stay as they were | build | acted | a string is a reader that always answers it; none of the old assertions changed |
| 4 | the read (`security`, 30 s at most) blocks the event loop once per window | build | raised | dropped because the server serves one person on loopback; a code comment names the limit and when to upgrade |
| 5 | `SPARK_MCP_TOKEN` is read from the environment at each read, but a process's environment does not change, so a revoke of that variable needs a restart | build | raised | dropped because it was already said ("unset it") and cannot be fixed from outside the process |
| 6 | the five mutation rows (`tests/mutations/p1607-token-revoke.json`: read once, read always, last token kept, missing token open, revoke words) | build | acted | proven with `tools/mutate.py --anchors`; every anchor present, once; each run by hand against `tests.test_mcp_bearer`: 5 of 5 KILLED |
