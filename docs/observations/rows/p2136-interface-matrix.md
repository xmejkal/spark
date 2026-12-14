# P2136 interface matrix: review findings

- Acted (fixed): the `live` details carried the store and the checkout path (`board_grant.GRANT_COMMAND`); `tidy` now drops `SPARK_HOME=<path> ` and writes the checkout as `<spark>` before the `~` swap, and the CSV test asserts both are absent.
- Acted (fixed): the dead `or ".py," in command` is deleted; the firmware step's `partly:` split is pinned by a test.
- Acted (fixed): the VERB_TABLES comment is reworded, `script_has` is inlined, `--csv` and `--json` exclude each other, and `views_of` no longer shadows `home`.
