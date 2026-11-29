# P1263 R1: the core run masks every Operation, one envelope, `checked_values`: rows

Card: [P1263 #1822](https://github.com/xmejkal/spark/issues/1822). The story plan (Opus, version 2) was revised after the
plan council: the everyday-model lens (L, Sonnet), the architecture lens (A, Opus) and the refuter (R, Opus, deciding).
spark-main decided the four open choices of version 1 from the council, the PO's to change. Rows 1 to 16 are the
council's, and rows 17 on are the build's. This file holds the acted, raised and rejected findings only. 2026-11-29.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | eleven one-argument builders on main (three in scripts, eight in tests), and the spike's `servers/mcp/spark_mcp/calls.py:71` is a twelfth | L1, A6, R1 | acted | step 1a: all eleven take `(effects, reporter)`; the spike's builder goes to R2, P1402 [#2009](https://github.com/xmejkal/spark/issues/2009) |
| 2 | `test_deploy_gate.py:558` runs deploy through `run_operation`, a privacy run site the plan missed | R1 | acted | step 1c ran test_deploy_gate: green, its raw-path assertions are on the caller's `report`, which the core does not mask with `outside` given |
| 3 | step 1 in three parts, so its red is an assertion and not a crash | L3, R8 | acted | 1a green (547 tests, the four new tests red on assertions alone), 1b red, 1c green |
| 4 | a raising `privacy_for` fails closed: no run, no trace, one crash helper shared with `_guarded_result` | L4, A4, R4 | acted | step 1d: `_crash_result`, its own red test and row M13 |
| 5 | with `outside` given the core does not mask the events | A5, R5 | acted | one sentence in `run_operation`'s docstring |
| 6 | step 2's red is an ImportError | L6 | acted | it was |
| 7 | step 3 splits: the shared payload helper and `_put_payloads`, then `_argv_of` behind one public `checked_values` | L3, A2, R2, R8 | acted | steps 3a and 3b; `values_of` stays public |
| 8 | a list or a dict for a one-value flag that is no payload, and a payload that is no object or list, are refused | R2 | acted | rows M14 and M15 |
| 9 | NAME of register-project and record-deploy is `required=True`, and a catalogue test holds every one-value positional required | A3, R3 | acted | step 3b; `--describe` reads only `properties`, so no byte changes; row M17 |
| 10 | the table of the six non-envelope `--json` forms goes into `full_envelope`'s docstring, and every doc edit stays inside the existing lines | A1, R6 | acted | step 4: patterns-and-names.md 272 of 272, developing.md 379 of 379 |
| 11 | test_firmware_scenario.py:229 passes the run's `reporter` in place of `FakeReporter()` | L2 (a nit, R1) | acted | step 1a |
| 12 | the words: Privacy is the step, mask the verb, MaskingReporter the class, the consent question what `make_consent` asks | L7 | acted | the docstrings use them |
| 13 | L2 as a defect: test_firmware_scenario.py:229 hides a masking gap | L2 | rejected | the refuter: it asserts nothing on its FakeReporter, and run-scenario has no `privacy_for` |
| 14 | the eleven lambda edits are red first through TheCoreMaskTest | L5 | rejected | the refuter: that red is a TypeError crash Finding, red for the wrong reason; row 3's order replaces it |
| 15 | 3a writes `_put_payloads` before the helper | L3 | rejected | the refuter: it writes `load_payloads`' rule twice |
| 16 | A3 cannot be in R1 because it changes the `--describe` bytes | A3 | rejected | the refuter: `--describe` reads only `input_schema()["properties"]` (describe_operations.py:72) |
| 17 | 15 Operations print `JsonEnvelope` | plan | acted | 16 after L1 (show-layout); the docstring says 16. 15 Operations have a `privacy_for` |
| 18 | test_show_layout calls `run_operation`, so it joins step 1c | plan (A6) | acted | it does not call it; step 1c ran without it |
| 19 | the dash refusal (M12) is caught by `-b` | build | acted | Python 3.10's argparse refuses `-b` itself, so the mutant survived it; the refusal test adds `-1`, which argparse takes as a value |
| 20 | named templates for the six refusals | build | acted | rule V1 counts a template that is no string constant, and rule T2 a `mock.patch` in a test file: the templates are inline, and the stdin test swaps `sys.stdin` by hand |
| 21 | a str for a counted or a repeated flag goes through as its characters | build | acted | `_argv_of` refuses a value that is no list for them (`argument %s: takes a list`) |
| 22 | M1, M2, M3 and M13 are critical rows | plan | raised | the hook's test_ledger holds the PO's cap of 50 critical rows, and main has 50, so the four rows went in with no tier. Dropped because the PO chose (2026-11-29, about 16:43 CET) to keep M1, M2, M3 and M13 with no tier |
| 23 | row 22 names no destination | review, A | acted | fixed: row 22 now says the PO chose to keep the four rows with no tier |
| 24 | no mutation row for the refusals "takes true or false" and "takes a list" | review, A | acted | fixed: two rows, each caught by `TheCheckedValuesTest.test_each_refusal_is_a_bad_argument` |
| 25 | a JSON bool passes as text for a value that is no bool (`build-board`, `{"requirements": True}` gave `'True'`) | review, R | acted | fixed: `_token_of` refuses it, with a red-first subtest and one row |
| 26 | the body's "One place masks every run" leaves out a run given `outside=` | review, A | acted | fixed in the PR body: "every run the core builds the outside for" |
| 27 | the renderers.py module docstring has a line of 194 characters | review, A | acted | fixed: rewrapped at 118 characters, the same words |
