# P1813 #2587: a tool skip, a converter suite skipped in a worktree and a run of no test are could-not-run: rows

Card: [P1813 #2587](https://github.com/xmejkal/spark/issues/2587). The plan council (the lens on Sonnet, the refuter on Opus) of
2026-12-13 is in the PO's plans folder. This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `measure` should set `left = None` and add no fifth value | plan lens | rejected | dropped because `left` None already prints "what the suite left behind could not be counted", which would be false for a tool skip; `measure` returns `unchecked`, the could-not-run lines, as a fifth value (P172's row and the gate's stubs follow) |
| 2 | each tool skip's fix is one exact command | plan lens | acted | fixed: `tool_missing(tool, fix)`, the default fix is `/spark:setup add <tool>`; a tool with no command says "no install command; ask the person" |
| 3 | one helper, `needs_tool` | plan lens | acted | fixed: `needs_tool(found, tool, fix)` wraps `tool_missing`, which stays because eight `self.skipTest(...)` calls need the reason alone |
| 4 | a skip in setUpClass or setUpModule prints a bare `skipped '...'` line | plan refuter | acted | fixed: the regex starts `(?:^| \.\.\. )`; a test and the row bare-skip-line-dropped pin it |
| 5 | the tool name is the text up to the first `;` | plan refuter | acted | fixed: the lines group by it; "the converter's packages" keeps its apostrophe |
| 6 | a test that writes to stderr with no newline and then skips is missed | plan refuter | raised | accepted and said in a `shortcut:` comment of `skips_with`; no card |
| 7 | lend from the main folder only when the lock files are byte equal | plan refuter | acted | fixed: `same_lock`; a test and the row lock-not-compared pin it |
| 8 | the four `@slow` reasons with an apostrophe are counted as real skips | plan refuter | acted | fixed: the slow count reads both quote forms through `skips_with`; a test pins it |
| 9 | re-anchor p172, p208 and p1982 rows | plan refuter | acted | fixed: p172's count row, p208's verdict row, p1982's three fast rows and p452's row follow the new code |
| 10 | the sweep also takes "not available" and "no tsci" | plan refuter | acted | fixed: test_tool_python and test_needs; `TheToolSkipHasOneFormTest` scans every `tests/test_*.py` for "not installed", "not found", "is not there", "not available" and "no tsci" |
| 11 | keep the four early refusals (O1) | the store-drawer session | acted | kept: node, shell, MCP and the bun and tsc half of the screens refusal; each stops a push before minutes of story run |
| 12 | Python 3.12 and later exit 5 for NO TESTS RAN | plan | acted | fixed: `ok` takes exit 5 when the run said `Ran 0`; not run here (Python 3.10), so no test and no row pin the 5 |
| 13 | `screens_refusal` reads only this checkout's `screens/node_modules`, so a fresh worktree has no `three` and `TheGateNeedsBunAndTscForTheViewerTest.test_with_both_tools_or_without_the_contract_test_the_story_runs` is red there | the builder | raised | not this change (row 17 of the P1982 rows): a card for `screens_refusal` to read the main folder's packages |
| 14 | `tools/mutate.py` lends from its own root only, so a mutation run in a worktree skips the converter suite | plan | raised | a later card: the mutation run reads its tests' `tool missing:` skips as skips |
