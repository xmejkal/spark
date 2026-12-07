# P1752: `--online` starts the tunnel and the server in one command: rows

Card: [P1752 #2491](https://github.com/xmejkal/spark/issues/2491). The plan council (the architecture lens and the refuter, both Opus) gave A1 to A6 and R1 to R10; the plan's table holds each verdict. This file holds the acted, raised and rejected findings only. 2026-12-07.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a supervisor that gets SIGKILL leaves the tunnel on, and the stale branch of the stop cleans nothing | architecture lens A1 | acted: fixed | the state keeps the tunnel's `record`; `OnlineStopper` stops the tunnel from it in every branch; `StopperTest` |
| 2 | the port is fixed at 3917 | A2 | acted: fixed | `main` makes the settings from `--host` and `--port` with `refusal()`; `--allow-host` with `--online` is refused |
| 3 | `ignored_variable_line` runs only on the `--http` path | A3 | acted: fixed | the `--online` branch comes after it |
| 4 | the SIGTERM handler and `sys.exit(143)` make a normal end exit 143 | A4, R4 | acted: fixed | `OnlineService` has its own handler that raises `OnlineStop`, and `run` gives 0; a test for each end |
| 5 | `**server_options` lets any uvicorn keyword through | A5 | acted: fixed | one keyword, `graceful_seconds`, goes to `timeout_graceful_shutdown` |
| 6 | `OnlineState.stop` makes a record send signals | A6 | acted: fixed | `OnlineState` only reads, writes and removes; `OnlineStopper` sends the signals |
| 7 | a running tool call holds the stop of the local server | R2 | acted: fixed (said plainly) | the tunnel closes first in each stop path; the stopper says "still stopping" after 15 s; the README says it |
| 8 | a SIGTERM during the clean-up stops it halfway | R3 | acted: fixed | the first line of the `finally` sets SIGTERM to `SIG_IGN`; no mutation row, because a test needs a real signal inside the `finally` |
| 9 | a zombie or a pid reused for `--online-stop` would be signalled | R5 | acted: fixed | the whole `ps` command must equal the one in the state; `test_a_command_that_is_online_stop_and_not_online_gets_no_signal` |
| 10 | the no-token CLI test can touch the real Keychain | R6 | acted: fixed | it uses `run_without_a_token` |
| 11 | `allowed-tools` blocks nothing, so the words of `commands/online.md` are the only guard for `mcp-online.json` | R8 | acted: said | the command page, the README and `agents/scripts.md` say it |
| 12 | a port in use is found only after the tunnel starts | R9 | rejected: dropped because the `finally` stops the tunnel and the README names the case | "When it fails" |
| 13 | the host line of localhost.run, `-T` with no tty, and no prompt with `accept-new` | step 0, a real 10-second run | acted: checked | the line is `<id>.lhr.life tunneled with tls termination, https://<id>.lhr.life`, with a CR at its end, after a banner; no prompt; output with `-T`; pinned in `test_mcp_online.RECORDED` with the host replaced |
| 14 | `tailscale funnel --https=443 off` can remove a Funnel that the person made by hand | plan, Unchecked | raised: for P1755 ([#2494](https://github.com/xmejkal/spark/issues/2494)) | |
| 15 | the end line said "the tunnel ended" on `--online-stop` and on Ctrl-C: uvicorn re-raises the signals in reverse and the watcher's SIGTERM won (F1) | refuter, seen live by spark-main | acted: fixed | `OnlineStopper` marks `stopping` in the state before it closes the tunnel, `_watch` reads it and keeps a reason that is set; ssh runs in its own session so Ctrl-C does not reach it; a test for each reason; one mutation row |
| 16 | `commands.md` said every network operation needs the person's yes, while `/spark:online` opens a tunnel without asking (F4) | refuter | acted: fixed | one sentence names `/spark:online` (the person typed it; it stops by itself) and a short section |
| 17 | `allowed-tools` of `/spark:online` and the sandbox: the first start in a sandbox is unchecked | builder | raised: for P1756 (spark-main tests by itself) | |
| 18 | F2 and F3 of the refuter on the stable path | refuter | raised: card P1755 [#2494](https://github.com/xmejkal/spark/issues/2494), as comments filed by spark-main | |
