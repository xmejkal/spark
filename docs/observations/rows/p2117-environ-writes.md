# P2117: the architecture check refuses a raw write of os.environ in a test: rows

Card: [P2117 #2990](https://github.com/xmejkal/spark/issues/2990). This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | T3 and T5 are named in `tests/test_architecture.py` as waiting for code, not retired, so the new rule takes T6 | build | acted | `measure.RULES["T6"]`; the docs list T6 |
| 2 | `tests/suite_temp.py` writes `TMPDIR` once for the whole process, on purpose (P172) | card | acted | a baseline entry `T6:tests/suite_temp.py:os.environ: 1` and a test that pins it, not an exemption |
| 3 | 54 raw writes sit in 18 baseline files today (fakes.py 3, test_mcp_server.py 12, test_store.py 13 and the rest) | build, refuter | raised | P2119 [#2993](https://github.com/xmejkal/spark/issues/2993) holds the 54 writes; the baseline holds them as it only shrinks |
| 4 | the row "a call of a method of any object counts" survived as an equivalent mutant | build, lens | acted | the prefix and the method name are one test now, `name.rpartition(".")`, so the row is written again and the planted test kills it (`other.pop`) |
| 5 | the aliases `from os import environ` and `env = os.environ`, and test_look's `plain_environ`, are not seen | build, refuter | raised | P2119 #2993 |
| 6 | a method passed without a call, `addCleanup(os.environ.__setitem__, ...)` (test_mcp_bench.py:52), was not counted | refuter | acted | the counter reads each `ast.Attribute` `os.environ.<writing method>`, called or not; the baseline entry of test_mcp_bench.py is 2; planted case and row "a method passed without a call is no write" |
| 7 | the docs say "a helper in tests/" | refuter | acted | "a `.py` file at the top of `tests/`" in the docs and in RULES["T6"]; RULES["T6"] names `+=`, popitem and the dunder methods |
| 8 | the count 55 in the report | refuter | acted | the 54 above; the baseline sums to 55 with the passed method |
| 9 | the `targets` line uses getattr and also catches for-targets | lens 1 | acted | two branches: Assign and Delete use `node.targets`, AugAssign uses `node.target` |
| 10 | T6 is not named in the SCRIPT_RULES comments | lens 2 | acted | both comments name T6 |
| 11 | `_dotted(...)` is computed twice | lens 3 | acted | once as `name`, one test for the prefix and the method |
| 12 | RULES["T6"] sits before T4 and is one long line | lens 4 | acted | after T4, wrapped |
| 13 | the planted test checks the counted and the uncounted forms together | lens 5 | acted | two tests: `..._each_form_of_a_write_of_the_environment_counts` and `..._a_read_a_string_a_patch_and_another_mapping_do_not_count` |
| 14 | the suite_temp test repeats the baseline check | lens 6 | acted | the test is dropped; the reason stays in the docs |
| 15 | the docs line names `enterContext` and puts the instruction last | lens 7 | acted | the instruction is first, `clear=True` only for a bare environment; `enterContext` is dropped because README.md:105 says Python 3.9 or newer and it needs 3.11 |
| 16 | the constant `ENVIRON_WRITES` | lens 8 | acted | `ENVIRON_WRITING_METHODS`; the row anchors follow |
| 17 | after the merge of main, `tests/suite_temp.py` holds a second process-wide write, `XDG_CACHE_HOME` (P2031 #2883), and T6 refused it | merge | acted | the entry is 2, and the docs name both writes and their reasons |
