# P1817: safe store writes: rows

Card: [P1817 #2591](https://github.com/xmejkal/spark/issues/2591). The plan writer (Opus), an Opus architecture lens
and an Opus refuter checked the plan before the build. This file holds their findings and what the build did with them.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the fingerprint is taken on the call's values; what the hook gathers goes only to `build_answer` | architecture lens | acted | `AnswerOperation.run`; `test_a_write_keeps_the_fingerprint_of_the_call_not_of_what_its_hook_gathered`; mutation row 6 |
| 2 | the hook is `before_lock(self, outside, values)`, and `FindDocuments` uses it and drops its `run` override | architecture lens | acted | `FindDocuments.before_lock` returns `today`; the override is gone, and its tests stayed green |
| 3 | `document_too_large` ends "so it was not downloaded" | architecture lens | acted | `records_codes.DOCUMENT_TOO_LARGE`; `store.fetch`'s sentence |
| 4 | `write_skeleton.py` writes through `store.write_file` too | architecture lens | acted | one line; no test can tell it from `write_text` (the file is new, and a link at its name is refused as "already held"), so it has no mutation row |
| 5 | `tools.py` has no Operation: it is a plain `main`, off the core | architecture lens | raised | P1234 #1786; this card does not move it |
| 6 | a download cut short: `read(amt)` returns the partial bytes with no error | refuter | acted | `store.fetch` raises `IncompleteRead` when `answer.length` is left; the test serves a short body from a loopback `http.server` thread, so it is the real `HTTPResponse`, no fake; mutation row 4 |
| 7 | `choose` can now raise a `StoreError`, and `tools.py` caught only `ToolError` | refuter | acted | `tools.py` catches `CodedMessageError`; `test_a_tool_choice_the_store_refuses_is_one_sentence_not_a_traceback`; mutation row 12 |
| 8 | `pin` and `use` check with `merged()` before `choose` takes the lock, so two runs can both pass the check | refuter | raised | P1234 #1786, with the misfit of row 5 |
| 9 | the plan said `store.py` counts 453 lines and has room for the change; the module rule counts every line, and `store.py` was at 599 and `tool_finder.py` at 600 | build | raised | the baseline holds both modules over 600 (`R1:...store.py:<module>` 612 and `...tool_finder.py:<module>` 602), set with `measure.py --rules --accept-new`; a card to split each module is the destination, to be filed by the PO assistant |
| 10 | the plan said `T1:...tool_finder.py:file-write` and `T1:...board_records.py:file-write` go to 0 | build | acted | both entries are gone from the baseline, and so is `T1:...write_skeleton.py:file-write` |
| 11 | the three `AnAnswer` tests need `read(size)` | plan | acted | `AnAnswer.read(self, size=-1)`: the fake matches the real answer, no assertion changed |
| 12 | `measure.py --rules --accept` also lowered `R3:...deploy_image.py:DeployImage.run` from 7 to 6 | build | acted | not this card's change: the code was already below the baseline on origin/main, and the accept wrote the lower value down |

## Mutation rows

Two old rows had an anchor that the new code moved: `p722-fetch-failed.json` (the problem line of `fetch_documents.py`) and
`p97-fetcher.json` (the HEAD line of `store.fetch`, a critical row). Only their `find` and `replace` text follows the built code; each was run by hand and is still killed.

`tests/mutations/p1817-safe-store-writes.json`: twelve rows, none critical. Each was run by hand against its test and killed.

## What was not run

- No full suite, no `mutate.py --copy`, no push.
