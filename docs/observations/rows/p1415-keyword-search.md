# P1415: keyword search over the store, find-passages and index-passages: rows

Card: [P1415 #2032](https://github.com/xmejkal/spark/issues/2032), step 6 of the P1398 epic plan. The plan (v2) had a
plan council: the everyday lens on Sonnet and the refuter on Opus, last. This file holds the acted, raised and rejected
findings of the council and the build. The PR's review adds its own rows. 2026-11-30.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `write_place` over the old file reads it as UTF-8, so a second build crashes on the binary passage index | refuter | acted | the build unlinks the file and its `-journal`, then `write_place` makes it empty; the second-build test raised `UnicodeDecodeError` without the unlink |
| 2 | the filler words filtered in two places let the refusal and the search disagree | refuter | acted | one `retriever.query_words`; `FindPassages` refuses from it; mutation row 3 |
| 3 | 810 of 1450 passages had no origin, two expected cites among them | refuter | acted | a top-level key cites the record's own `sources`; a record with none says "no cited source" |
| 4 | the zigbee row was no meaning question, and the misses were not pinned | refuter | acted | two meaning rows whose words no library record holds; `TenQuestionsTest` pins that the misses are exactly those, over an empty scratch store |
| 5 | one step 5 was too big, and row 8's mask shows only through the CLI | refuter | acted | steps 5a, 5b and 5c; the mask tests run through `parts.main` |
| 6 | a refusal must say "older", never "stale"; both `--help` texts name the next step | lens | acted | `passage_index_older`'s sentence says older, and a test asserts no "stale"; `test_the_help_names_the_next_step` |
| 7 | three test modules, one per step | lens | rejected | the refuter: the story run picks any test that names a module (`tools/story_tests.py`), so one `tests/test_passages.py` serves |
| 8 | inlining `_spark_home` frees five lines of `store.py` | build, test_architecture (T1) | acted | two readers of `os.environ` raised T1 from 5 to 7; `_spark_home` stays, and three docstrings' closing quotes move up a line (599 lines) |
| 9 | `record_passages(record_id, kind, layer, file, sha256, record)` takes six parameters | build, test_architecture (R3) | acted | a `Source` value, `record_passages(source, record)` |
| 10 | a snippet cuts at a word, so one can start inside a path, and a cut home path matches no mask | build | acted | the store's and the home's paths are masked in each passage when it is indexed; the shelf test asserts `<store>/shelf` and no `private` |
| 11 | with the paths masked at the build, mutation row 8 (`privacy_for = None`) is caught only by what the answer echoes | build | acted | `test_through_the_cli_a_refusal_shows_the_store_s_path_masked`; the planted row is caught |
| 12 | `find-passages` with its flag left out crashed through CatalogueRunner | build, test_operation_catalogue | acted | no words is `bad_argument`; a direct test |
| 13 | the plan's "exit 1" for a missing passage index | build | acted | could-not-run exits 2 (`outcomes.EXIT_COULD_NOT_RUN`); the test pins 2 |
| 14 | `no_fts5` with `index-passages` as its next step would send an agent to a run that refuses the same way | build | acted | `no_fts5` has no next step; the two codes a rebuild settles have one |
| 15 | the pinned lists of the sourcing ops, modules and writers, the `--describe` golden and "every op has a case" | build, test_architecture, test_parts, test_golden_records | acted | each grows by the new names alone; two new golden cases |
| 16 | P989's mutation row found the `PRIVATE` line that gained `passage-index` | build, `tools/mutate.py --anchors` | acted | its find and replace hold `passage-index`; the mutant is the same (the board shelf leaves `PRIVATE`) |
| 17 | no test named `index_passages.py`, so a change to it ran no test of its own in a story run | build, `tools/map.py` | acted | `test_a_dry_run_only_reads` imports it |
| 18 | `PassageIndex` is a Store whose name does not end in `Store`, as the names table asks | build, PR review | acted | renamed `PassageIndexStore`, as the 14 other Stores are named; fixed in this PR |
| 19 | the drawer, the kept PDF pages, the embeddings, the project's own records and `need` over the passage index | plan's follow-ups | raised | P1432 to P1435, spark-main's cards under #2032 |
| 20 | `--find-passages` with "", "   ", "-", "*" or a lone quote mark answered ok | PR review | acted | `query_words` drops a word with no letter or digit, so each is `bad_argument`; a test of the five, red first; mutation row 3's find follows its line |
| 21 | the text answer named the file but not its sha256, which commands/research.md promises | PR review | acted | the second line gives `sha256` and its first 12 characters (`SHA256_SHOWN`) |
| 22 | a long origin filled the text answer | PR review | acted | the text cuts it at 200 characters with "..." (`ORIGIN_SHOWN`); the JSON keeps it whole |
| 23 | the join of two lines of json.md (the `assumptions` bullet) was unrelated to this PR | PR review | acted | reverted; the `--find-passages` text ends the `--keep` bullet's line instead, so the page stays at its budget |
| 24 | the lens's other points on the docs | PR review lens | rejected | the PR refuter rejected them; its reasons are in the review that spark-main holds |
| 25 | the lens's point on the help template | PR review lens | rejected | the PR refuter rejected it; its reasons are in the review that spark-main holds |
| 26 | the text answer prints the `next` step before the could-not-run item | PR review lens | rejected | dropped because the order is the shared printer's (`Answer.text_lines`), not this PR's |
