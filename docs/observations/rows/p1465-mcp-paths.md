# P1465: show-layout over MCP takes `~`, and a relative path's refusal names the path to use: rows

Card: [P1465 #2091](https://github.com/xmejkal/spark/issues/2091). The paths' mask writes a path under home as `~/...`,
which the server refused as not absolute. This file holds the acted, raised and rejected findings of the plan check and
the review. 2026-11-30.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `why_not` must see the values that `values_for` expanded, because the runner builds the mask from them | plan check | acted | `expanded()` is called from `values_for` only, on the `project` key of a JSON object; `why_not` only checks `isabs` |
| 2 | the tests must pin exact paths | plan check | acted | `HOME` set to `ROOT` asserts `~/tests/data/breadboard/button-light-xiao`; a home elsewhere asserts the absolute path |
| 3 | one name for the folder the server runs from | plan check | acted | the constant `CHECKOUT` in `calls.py`, `APP_HTML` derives from it; the words are "checkout" |
| 4 | the words about `~` belong to the listed schema only, as only this server expands it | plan check | acted | `TILDE_WORDS` in `listed_schema`; the CLI's help is unchanged |
| 5 | the fix that names the checkout's folder helps only paths inside the checkout | plan check | rejected | the PO's looks use the fixtures, which are in the checkout, so the second call works |
| 6 | the core masks the folder that a relative `project` names from the working folder, so with the working folder in the checkout the fix shows `<project>` | build | raised | fixed in the tests, which move the working folder off the checkout; Claude Desktop does not start the server in the checkout. The core's mask is not changed |
