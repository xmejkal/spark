# P2136: the interface matrix tool: rows

Card: [P2136 #3035](https://github.com/xmejkal/spark/issues/3035). The review of PR #3049 (a lens on Sonnet and the refuter on Opus). This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the `live` details carry the store and the checkout path (`board_grant.GRANT_COMMAND`) into the CSV | review lens, refuter | acted | fixed: `tidy` drops `SPARK_HOME=<path> ` and writes the checkout as `<spark>` before the `~` swap; the CSV test asserts both are absent |
| 2 | `or ".py," in command` is dead, and the firmware step's `partly:` split has no test | review lens | acted | fixed: the branch is deleted and a test pins `partly: The import passes on a Mac` |
| 3 | a comment, `script_has`, the output flags and a shadowed `home` in `views_of` read badly | review lens | acted | fixed: the comment is reworded, `script_has` is inlined, `--csv` and `--json` exclude each other, `home` is renamed to `tool` |
