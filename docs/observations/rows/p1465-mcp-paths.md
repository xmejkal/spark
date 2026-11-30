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
| 6 | Claude Desktop starts the server in `/`; the core makes a relative `project` absolute from the working folder, so the mask, with no start boundary, masked the end of the checkout's path (`~/Development/spark<project>`) | refuter | acted | a real defect, fixed here: `_privacy_of` in `calls.py` gives the mask only an absolute project; the tests chdir to `/`; a row proves it. The core's missing start boundary of the mask goes to a card: [P1474 #2103](https://github.com/xmejkal/spark/issues/2103) |
| 7 | the row "an empty project names the checkout itself" is an equivalent mutant: the checkout holds no `requirements.json` | refuter | acted | the `and value` guard and the row are dropped |
| 8 | the README and the layout page must say that the checkout's folder of that name has to hold `requirements.json` | refuter | acted | both say so |
| 9 | `spark_mcp/__init__.py` computes the same folder with `parents[3]` as `CHECKOUT` | refuter | acted | `CHECKOUT` is defined in `__init__.py` and `calls.py` imports it |
| 10 | a `~` could reach the run unexpanded | refuter | rejected | `values_for` expands it before the run and its mask; no `~` reaches the run unexpanded |
| 11 | the P1302 rows no longer plant their faults after the re-anchor | refuter | rejected | they still plant them: each re-anchored row's mutant changes the same behaviour and its test catches it |
