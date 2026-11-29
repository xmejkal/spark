# P1430: the policy hands the frontend's mask to `CatalogueRunner`, `needs_yes`, and what `describe()` hides: rows

Card: [P1430 #2047](https://github.com/xmejkal/spark/issues/2047), step 1 of the LangGraph plan (P1398
[#2004](https://github.com/xmejkal/spark/issues/2004), version 2). The plan was revised after its council: the
architecture lens (A, Opus) and the refuter (R, Opus, deciding). spark-main decided the open choice on `privacy_for`.
Rows 1 to 7 are the council's and rows 8 on the build's. This file holds the acted, raised and rejected findings only.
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
| 14 | the mask over the answer also masks the paths of a pasted Finding that an Operation's own Privacy keeps raw | build | raised | for the review: a frontend that hands `privacy_for` runs an op by name and pastes no line, so the builder leans to keep it |
