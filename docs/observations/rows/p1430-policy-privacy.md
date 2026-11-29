# P1430: the policy hands the frontend's mask to `CatalogueRunner`, `needs_yes`, and what `describe()` hides: rows

Card: [P1430 #2047](https://github.com/xmejkal/spark/issues/2047), step 1 of the LangGraph plan (P1398
[#2004](https://github.com/xmejkal/spark/issues/2004), version 2). The plan was revised after its council: the
architecture lens (A, Opus) and the refuter (R, Opus, deciding). spark-main decided the open choice on `privacy_for`.
Rows 1 to 7 are the council's, rows 8 to 14 the build's, and rows 15 on the review's (the architecture lens and the
refuter, Opus). This file holds the acted, raised and rejected findings only.
2026-11-29.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | raw paths reach the envelope through `CatalogueRunner`: only 3 of the agent's 12 tools have a `privacy_for` | A1, R1 | acted | the frontend hands `privacy_for` in its `RunPolicy`; `ThePolicyPrivacyTest`, rows M1 to M3 |
| 2 | the runner calls `Privacy.of(project, store, home, secrets)` itself | A1 | rejected | the refuter: the core imports nothing outside `spark.core`, so the frontend hands the mask, as it hands `outside_builder_for` |
| 3 | `Privacy.mask_result` keeps a NextStep's `argv` and `env` raw, and an Operation's own mask wins in the core run | R1 | acted | under a preset the runner masks `argv` and `env`, and it masks the answer once more after the core run; rows M4 to M6 |
| 4 | the four `not_served` variants share one word, so a needs-yes refusal is told only by its prose | A2, R2 | acted | `codes.NEEDS_YES`, its own word in `CODES`; row M8 |
| 5 | a `needs_yes(envelope)` helper in the runner | A2 | rejected | the refuter: a frontend over HTTP or in TypeScript cannot import it |
| 6 | `describe()` lists the preset project and every Path, which the local server refuses | A3, R3 | acted | `RunPolicy.hidden`, the local server's adds the Paths; `TheDescribeHidesTest`, rows M9 and M10 |
| 7 | `privacy_for` optional or required on `LocalServerRunPolicy` | plan, open choice 2 | acted | optional, default None, behaviour as today (spark-main); each frontend hands one and tests it |
| 8 | the runner masks three times: `RunOptions.privacy`, the Reporter and the answer | plan | acted | two: the mask over the answer covers every result this run gives (no trace, no follow-up), so `RunOptions.privacy` added nothing and its row could never be caught; M1 is "handed no project" instead |
| 9 | a raising `privacy_for` fails closed as the core run's | plan | acted | the runner returns `cli._crash_result`, the one crash helper (P1263); a rename would move P1263 M13's anchor |
| 10 | the toy's `lines` reach the envelope | build | acted | the full envelope holds no `lines` (the text view's), so the tests check `data`, the Findings and `next` |
| 11 | test_self_confirmation's allow-list names `codes.NOT_SERVED_NEEDS_YES` | build | acted | the plan's "fix each reader": the key is `codes.NEEDS_YES`, its reason kept; no assertion changed |
| 12 | the own-flag describe test is red first | plan | acted | it pins what `DescribeOperations` already does and was green from the start; the two others were red |
| 13 | the ten rows are critical | plan | acted | no tier: the PO's cap of 50 critical rows is full; all ten planted by hand and caught |
| 14 | the mask over the answer also masks the paths of a pasted Finding that an Operation's own Privacy keeps raw | build | rejected | dropped because unreachable today: of the Operations with a pasted-code Privacy (bench_privacy), only register-project passes the local server's effects rule, and it writes no pasted code or key; masking more is the safe direction (the architecture lens and spark-main, 2026-11-29) |
| 15 | a refusal of `_checked` skips the mask: a key or an op that quotes a path and a token comes back raw (edit-layout's `turn`, match's `start`) | review | acted | fixed: `run()` masks the refusal and the op's name with the policy's Privacy, red first; row M11 |
| 16 | `ThePolicyPrivacyTest`'s docstring names the run's options, which the runner no longer masks | review | acted | fixed |
| 17 | the home-path scan reads every file under `servers/`, an untracked venv or node_modules too | review | acted | fixed: it skips node_modules and any dot folder, checked with planted files |
| 18 | words.md's preset row says `argv` and `env` are masked under any preset | review | acted | fixed: "when the policy hands a `privacy_for`" |
| 19 | the PR body says test_self_confirmation's reason was kept | review | acted | fixed: the reason gained "P1430" |
| 20 | a later trace on the runner sees values and refusals that `RunOptions.privacy` no longer masks (row 8) | review | raised | P1416 [#2033](https://github.com/xmejkal/spark/issues/2033): a trace must build its Privacy in `run()` and mask refusals and values, written on the card |
| 21 | a `privacy_for` that raises on an op off the registry leaves that op's text raw in the envelope's `op` | build | rejected | dropped because only a frontend's bug reaches it (a privacy_for that raises), and the crash Finding names that bug; spark-main, 2026-11-29 |
