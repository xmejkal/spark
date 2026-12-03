# P1569: the docs check runs each --help once per run: rows

Card: [P1569 #2231](https://github.com/xmejkal/spark/issues/2231). A chore with one small piece of logic, so one mutation row.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `missing_flags` kept its `--help` answers in a dict, but `helps.setdefault(key, _help(...))` evaluates `_help` before it looks at the dict, so every call ran the script: 358 runs for 38 pairs | cProfile of `test_the_docs_name_only_what_is_there`, 2026-12-03 | acted | `_cached_help` asks the dict first; `test_each_help_runs_once_per_script_and_verb_and_a_verb_keeps_its_own` counts 3 runs for 3 pairs |
| 2 | the check must find what it found before | `check_docs.problems()` | acted | `[]` before and `[]` after on this tree; `test_a_flag_its_script_does_not_have_is_named` still reports `--frob` |
| 3 | mutation row: a cache keyed by the script only gives a verb its script's help | `tests/mutations/p1569-docs-help-cache.json` | acted | KILLED by hand by the new test (one run is logged, not three); the full `tools/mutate.py` run stopped at its green-suite check, where `test_architecture` T2 failed on my first test (a mock.patch), now rewritten without one, and `tools/mutate.py` itself has not run this row since; `tools/mutate.py --anchors` passes. The review (Sonnet) read the test and agrees it kills the row |
