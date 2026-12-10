# P1821: the requirements page answers the removal question: rows

Card: [P1821 #2596](https://github.com/xmejkal/spark/issues/2596). This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `--reply` on the CLI is a second channel that an agent can fill, with the trust of the replies file | plan risks | raised | [P1789 #2553](https://github.com/xmejkal/spark/issues/2553); stdio and `--http` do not take `reply` until then |
| 2 | a replies file outside the project cannot be a `previewed_inputs` name | build | acted | its bytes go into the fingerprint through the call's values (`WriteRequirements._fingerprint`) |
| 3 | `tests.test_architecture` V1: the `--reply` error template was a named constant, not inline in the raise | review | acted | inlined in `reply_of`, the constant dropped |
| 4 | `tests.test_map` red: `docs/guide/map.md` stale | review | acted | `python3 tools/map.py --write` |
| 5 | the stale-key note of a `--reply` had `subject: "reply"`, so the page showed "reply: The parts list changed…" | review | acted | `subject: None`; `replies` kept for the file branch; the test asserts the subject |
| 6 | the left-alone outcome could reach the page's Keep with the file's words ("write it again") | review | acted | it has `sentence_on_page`: "…Press Remove again to try again."; tested |
| 7 | json.md, idea.md and replies.md said the outcome is in the `kept as yours` line only | review | acted | each says the outcome is a note with a null subject too |
| 8 | the stale-preview shell test did not pin the refusal words or the removal block | review | acted | `requirements_view.test.ts` asserts both |
| 9 | no test took the Keep with `--seen` from a `--reply` preview end to end | review | acted | `tests/test_needs.py`: the same call removes the entry; a `--seen` from a preview with no `--reply` is refused and changes no byte |
| 10 | `REPLY_HELP` and the `--requirements` help told a stdio agent about `--reply` | review | acted | "on the CLI and spark's page"; goldens and `web-tools.json` regenerated |
| 11 | the question disappears after Remove or It is mine; only Preview asks again | review | rejected | the delegated design A: neither button writes, Preview resets |
| 12 | the P1692 `no_simulation` row survives by hand | review | rejected | dropped because it predates this PR and survives at the base too |
| 13 | the question has no box, and Remove is not filled, so the two buttons look equal and touch | Chrome look | raised | a comment on [P1807 #2578](https://github.com/xmejkal/spark/issues/2578), the one stylesheet |
| 14 | "(you said no)" after a press on It is mine reads oddly: the person said no word | Chrome look | acted | the page's outcome notes leave out "(you said …)" (`_outcome_on_page`); the chat and the terminal keep it; a test and a mutation row hold it |
| 15 | when the last part goes, the "Parts" heading goes too; the board drew "Parts: none" | Chrome look | raised | [P1826 #2605](https://github.com/xmejkal/spark/issues/2605) |
| 16 | the hook: `tests.test_flow.TheOfferStepTest` pins the values that the parts-list step parses to, and they gained `"reply": None` | hook | acted | the test's expectation changed, for a reason: plan step 1 adds the `--reply` Argument, and every Argument the step does not give parses to its default. The step and its run are the same |
| 17 | the hook: `tests.test_run_request.EachKindRunsItsStepTest` pins the same parsed values | hook | acted | the test's expectation changed, for the same reason as row 16 |
| 18 | the hook: ruff E731, a `lambda` assigned to `record` in `_with_origin` | hook | acted | the code changed: a `def` |
