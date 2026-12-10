# P1817: safe store writes: rows

Card: [P1817 #2591](https://github.com/xmejkal/spark/issues/2591). The plan writer (Opus), an Opus architecture lens
and an Opus refuter checked the plan before the build. This file holds their findings and what the build did with them.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the fingerprint is taken on the call's values; what the hook gathers goes only to `build_answer` | architecture lens | acted | `AnswerOperation.run`; `test_a_write_keeps_the_fingerprint_of_the_call_not_of_what_its_hook_gathered`; mutation row 6 |
| 2 | the hook is `before_lock(self, outside, values)`, and `FindDocuments` uses it and drops its `run` override | architecture lens | acted | `FindDocuments.before_lock` returns `today`; the override is gone, and its tests stayed green |
| 3 | `document_too_large` ends "so it was not downloaded" | architecture lens | acted | `records_codes.DOCUMENT_TOO_LARGE`; `store.fetch`'s sentence |
| 4 | `write_skeleton.py` writes through `store.write_file` too | architecture lens | acted | one line; no behaviour test can tell it from `write_text` (the file is new, and a link at its name is refused as "already held"), so its mutation row 13 is killed by `tests.test_architecture` (the T1 file-write entry is gone) |
| 5 | `tools.py` has no Operation: it is a plain `main`, off the core | architecture lens | raised | P1234 #1786; this card does not move it |
| 6 | a download cut short: `read(amt)` returns the partial bytes with no error | refuter | acted | `store.fetch` raises `IncompleteRead` when `answer.length` is left; the test serves a short body from a loopback `http.server` thread, so it is the real `HTTPResponse`, no fake; mutation row 4 |
| 7 | `choose` can now raise a `StoreError`, and `tools.py` caught only `ToolError` | refuter | acted | `tools.py` catches `CodedMessageError`; `test_a_tool_choice_the_store_refuses_is_one_sentence_not_a_traceback`; mutation row 12 |
| 8 | `pin` and `use` check with `merged()` before `choose` takes the lock, so two runs can both pass the check | refuter | raised | P1234 #1786, with the misfit of row 5 |
| 9 | the plan said `store.py` counts 453 lines and has room; the rule counts every line, and `store.py` was at 599 and `tool_finder.py` at 600 | build, then architecture lens | acted | no new R1 breach: `file_name_problem` and `FILE_NAME_MAX_BYTES` moved into `core/text_guards.py` (imported back into `store.py`, so `store.file_name_problem` works), `choose` has a one-line docstring and a joint assignment; `part_name` joined the leaves of rule U1, because `text_guards` now imports its `PART_SUFFIX`; the four `p97`/`p444` rows on that function point at `text_guards.py` |
| 10 | the plan said `T1:...tool_finder.py:file-write` and `T1:...board_records.py:file-write` go to 0 | build | acted | both entries are gone from the baseline, and so is `T1:...write_skeleton.py:file-write` |
| 11 | the three `AnAnswer` tests need `read(size)` | plan | acted | `AnAnswer.read(self, size=-1)`: the fake matches the real answer, no assertion changed |
| 12 | `measure.py --rules --accept` also lowered `R3:...deploy_image.py:DeployImage.run` from 7 to 6 | build | acted | not this card's change: the code was already below the baseline on origin/main, and the accept wrote the lower value down |
| 13 | `AnswerOperation.before_lock`'s docstring said "None by default", and it returns `{}` | architecture lens | acted | "Nothing by default" |
| 14 | `FetchDocuments(fetch=)` is a third way to swap the download | architecture lens | acted | dropped, with the `fetch` parameter of `download_documents`; the tests stand in for `store.fetch` by one assignment with a cleanup (no `mock.patch`, T2) |
| 15 | `research_source._problem` gave a file over the cap the retry fix, and replies.md promises the code's | refuter | acted | `DOCUMENT_TOO_LARGE.fix`; `test_a_file_over_the_cap_keeps_its_codes_fix_not_the_retry_one`; mutation row 15 |
| 16 | `choose` took the store's lock for a project's own `.spark/tools.json`, so `tools.py --project P` failed when the store could not be written | refuter | acted | `store.locked_for(path)`: the lock only for a file of the store; `test_a_project_s_own_tool_choice_needs_no_store`; mutation row 14 |
| 17 | `download_documents` holds every cited file in memory before keeping | refuter | acted | one docstring sentence (up to 50 MiB each) |
| 18 | `test_a_tool_choice_waits_while_another_holds_the_store` sleeps 1.5 s, so on a loaded Mac a slow start lets the lock-less mutant survive by chance | refuter | raised | kept: nothing small makes it deterministic (a process blocked on `flock` cannot be seen from outside); the row survives only if the child takes over 1.5 s to start; destination: the day close reads it, a card only if it is seen to fail |
| 19 | the fingerprint is taken on the call's values and `FindDocuments` is unchanged by it | refuter | rejected | the plan already says so; `FindDocuments`' today is no part of any fingerprint (it has no `previewed_from`) |
| 20 | `npm` is run under the lock by `turn_on` | refuter | rejected | `install` runs outside `choose`; the lock is held only for the read and the write |
| 21 | `locked()` inside `locked()` hangs | refuter | rejected | it is re-entrant in one thread (`store.py`, the `_HELD` set) |
| 22 | the hook's quick run failed `test_every_finding_and_error_of_the_area_names_a_code_of_the_table_and_gives_no_fix` | hook | acted | `CAUGHT_FIXES` named the old fix of `DfrobotWikiSource._problem` (`cls.RETRY_FIX`); it now names row 7's expression, and the scan's own test gives that site the same text, so a fix away from its site still fails |

## Mutation rows

Two old rows had an anchor that the new code moved: `p722-fetch-failed.json` (the problem line of `fetch_documents.py`) and
`p97-fetcher.json` (the HEAD line of `store.fetch`; it has no tier, the critical row is the `_must_be_web` one). Only their `find` and `replace` text follows the built code; each was run by hand and is still killed.

The fix round also retargeted `p935-sourcing-records.json` (the research `_problem` line), `sprint-10-p82-6.json` (`choose`'s read line) and the four rows on `file_name_problem` (now in `text_guards.py`); each was run by hand and is still killed.

`tests/mutations/p1817-safe-store-writes.json`: fifteen rows, none critical. Each was run by hand against its test and killed.

## What was not run

- No full suite, no `mutate.py --copy`, no push.
