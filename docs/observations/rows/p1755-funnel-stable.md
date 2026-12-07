# P1755: `--tunnel funnel` and a stable secret path: rows

Card: [P1755 #2494](https://github.com/xmejkal/spark/issues/2494). The plan council (the refuter, Opus) gave 8 notes; the plan's table holds each verdict. This file holds the acted, raised and rejected findings only. 2026-12-07.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | with `--host ::1` Tailscale stores the proxy without brackets, so a stop never matches | refuter note 1 | acted: fixed | `Funnel.start` refuses any host but 127.0.0.1 and localhost; `FunnelTest` |
| 2 | a foreground funnel on 443 is missed by the busy check | note 2 | acted: fixed | `port_443_busy` reads `Foreground[*].TCP`; row 2 |
| 3 | `funnel --https=443 off` wipes every mount of the port | note 3 | acted: fixed | the stop turns 443 off only for handlers exactly `{"/": ours}`; rows 3 and 12 |
| 4 | a crash between `--bg` and the state write leaves Funnel on with no state | note 4 | acted: fixed | the state is written before the start; a busy 443 that is exactly ours has its own sentence; rows 9 and 10 |
| 5 | a refusal wrote the Keychain path and printed "the tunnel is closed" | note 5 | acted: fixed | the path is made only after a successful start; a refusal prints only its sentence; rows 14 and 15 |
| 6 | the docs had lines that the plan made untrue | note 6 | acted: fixed | the seven lines of step 6 |
| 7 | `secret_paths` is plural but holds one keeper | note 8 | acted: fixed | the keyword is `path_keeper` |
| 8 | the SIGTERM handler was set after the start (the #2498 refuter case 1) | refuter of #2498 | acted: fixed | set before the start; row 8 |
| 9 | `--online-stop` said "the tunnel is closed" for a record it could not check (case 2) | refuter of #2498 | acted: fixed | `Tunnel.stop()` returns whether it checked; row 11 and 12 |
| 10 | a real Funnel turned on by the code is not tested; a `localhost` proxy's stored text is unchecked | plan, Unchecked | raised: the PO's first live run; a stop that cannot match says "not checked" and turns nothing off | |
| 11 | a Funnel turned off outside spark is seen only at the time limit | plan, Risks | raised: dropped because the run ends at its limit and `--online-stop` still ends it; upgrade to a poll if a run shows it | |
| 12 | a failed stop deleted the state, so `--online-stop` could not retry | refuter of #2499 | acted: fixed | the `finally` keeps the state when the stop was not checked; `ServiceTest`, row 17 |
| 13 | the "not checked" end line named `tailscale funnel status` for every tunnel | refuter of #2499 | acted: fixed | `Tunnel.look` names the command per tunnel; same test |
| 14 | the kept path is shared by both tunnels, and localhost.run ends TLS | refuter of #2499 | acted: said | one README row: `--make-path` after a run over localhost.run |
