# P2163: the feedback notes over MCP: rows

Card: [P2163 #3071](https://github.com/xmejkal/spark/issues/3071). The rows are the independent review's (the refuter). This file holds the acted, raised and
rejected findings only. 2026-12-31.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the card puts the Operations in the write set, and `take-feedback` and `close-feedback` are not in `APP_WRITES` | review | raised | for the PO, in the pull request: "Save is the yes" is about saving a note, and no screen has a press for the two |
| 2 | on a start on one project, `add-feedback` still names `list-feedback` as the next step, which that start does not serve | review | raised | older than this change; the page shows no press for it; said in the pull request |
| 3 | three sentences still say that every host serves all of `ALLOW` | review | acted | fixed in `servers/mcp/README.md`, `scripts.md` and `WebPolicy`'s docstring |
| 4 | no test that runs in the cloud covers `spark_mcp/app.py` | review | raised | `tests/test_mcp_app.py` needs the whole platform-base; the push gate runs it |
| 5 | a start on one project reaches another project's notes by a tool, a next step, a script or the map | review | rejected | dropped because each route is refused or not there |
