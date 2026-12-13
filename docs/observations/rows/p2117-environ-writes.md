# P2117: the architecture check refuses a raw write of os.environ in a test: rows

Card: [P2117 #2990](https://github.com/xmejkal/spark/issues/2990). This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | T3 and T5 are named in `tests/test_architecture.py` as waiting for code, not retired, so the new rule takes T6 | build | acted | `measure.RULES["T6"]`; the docs list T6 |
| 2 | `tests/suite_temp.py` writes `TMPDIR` once for the whole process, on purpose (P172) | card | acted | a baseline entry `T6:tests/suite_temp.py:os.environ: 1` and a test that pins it, not an exemption |
| 3 | 17 other files hold raw writes today (fakes.py 3, test_mcp_server.py 12, test_store.py 13 and the rest) | build | raised | the baseline holds them as they only shrink; the card says fixing them is not this card; a card for the clean-up is for the coordinator to file |
| 4 | the planted row "a call of a method of any object counts" (`startswith("os.")` for `startswith("os.environ.")`) survives | build | rejected | an equivalent mutant: the method-name check right after it keeps `os.getcwd` and the like out; the row is not written |
| 5 | a write inside `mock.patch.dict(os.environ, ...)` still counts, and `from os import environ` or `env = os.environ` is not seen | card, build | raised | by the card's own choice for the first; the aliases are not counted (a limit of the counter, as T1's `aliases_of` is for other names); no card yet |
