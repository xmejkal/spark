# P1905: three files and a page at their limit: rows

Card: [P1905 #2731](https://github.com/xmejkal/spark/issues/2731), a code move with no change of behavior, done before
P1872 #2685 adds code to the same files. No plan; the review is one refuter. This file holds the acted, raised and
rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `kept_files.py` (600) holds one cohesive job that can leave: comparing the traces of a kept board with the build's | build | acted | moved to `build/kept_traces.py`; `kept_files.py` is 543 lines; 9 rows of `p660-kept-board.json` re-pointed |
| 2 | `kept_files.py` typed 21 `"did"` words by hand though `WROTE`, `NOT_KEPT` and `LEFT_ALONE` exist | the coordinator, the PO's standing rule of 2026-12-11 | acted | each is the constant, in its own commit; `NOT_WRITTEN` and `REMOVED` are new constants for the two words that had none; row 2 of `p891-dist-failure.json` re-anchored on `NOT_KEPT` |
| 3 | `flow_codes.py` (600) holds the words of the page's script, which only `flow_page.py` reads | build | acted | moved to `flow/page_script_words.py`; `flow_codes.py` is 542 lines; nothing of the Parts phase moved, nor `TO_GET_MESSAGE` (P1900 #2723) |
| 4 | `project_setup.py` (597) holds init's refusals and `boards_offered`, a job apart from the files it writes | build | acted | moved to `build/project_refusals.py`; `project_setup.py` is 533 lines; `merged`, `rules_for` and `find_circuit` stay beside each other for P1872 |
| 5 | `map.md` is at the 400-line budget of `check_docs.py` | build | acted | the registries go to `docs/guide/map-registries.md`, written by `tools/map.py --write`; `map.md` is 391 lines |
| 6 | `kept_files.py` imports the private `_compare_traces` of `kept_traces.py` | build | raised | the brief said the find texts stay byte-equal, and the rows find `_compare_traces(`; renaming it public belongs to a card that may re-anchor those rows |
