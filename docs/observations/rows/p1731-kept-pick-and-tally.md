# P1731: a written pick clears "Aside", the row shows Python's "Kept" line, and the tally reads in words: rows

Card: [P1731 #2464](https://github.com/xmejkal/spark/issues/2464). The plan writer (Opus) wrote the plan and the refuter (Opus)
checked it before the build. This file holds their findings and what the build did with them.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a refused write gave "Kept: ..." too, because the picks rows come from `after` even with problems | refuter F1 | acted | the condition is `written` (`not problems and not dry_run`) in `pick_parts.build_answer`; `test_needs` pins a dry run and a refusal with no `says_on_page`, and mutation row 4 points at the condition |
| 2 | the JSON golden `parts-tally-could-not-run-no-transcript.json` stores the whole data object, so it changes | refuter F2 | acted | regenerated on purpose with `SPARK_ACCEPT=parts`; no other golden moved by the tally; the CLI text and the text goldens are byte-equal |
| 3 | the gloss's third line named `--tally` on the page, against P1733, and a list `gloss_on_page` cannot work | refuter F3 | acted | the PO's delegated answer on #2464: Python rewords the line for both hosts ("These counts come from the Claude Code transcripts of the sessions the steps ran in, tool names and counts only."); two assertions of `test_cost.py` and the `p97-council` mutation row that held the old line changed with it |
| 4 | a failed match page and an unlisted folder leave the tally null, so they show no box and no meter | refuter F4 | raised | fixed in the PR text: it names this in its risks; the Chrome look uses a listed project copy |
| 5 | the page shows only "its cost was not counted" for a could-not-run, not the finding's sentence | refuter F5 | raised | fixed in the PR text: it says so |
| 6 | `paint` already had a local `kept` | refuter F6 | acted | the focus local is now `focus`; `NeedsView.kept` is the written pick's line |
| 7 | rows for "a need with no aside gets no line" and for the row test `this.kept?.need === need.id` | refuter F7 | acted | mutation rows 3 and 13 in `tests/mutations/p1731-kept-pick-and-tally.json` |
| 8 | `--move-hold` clears TO's aside too, because it plans the pick through `plan_pick` | plan risk | raised | fixed in the PR text: it is a written pick, so it follows decision 1, and the PR names it |
| 9 | a needs.json that holds both an aside and a pick keeps both until its next pick | plan risk | rejected | no migration: `flow/phase_readers.py` still counts such a need as picked, and nobody reads the pair as a fault |
| 10 | the PO's yes on ViewerWebKeptPickP1731Proposed, with three answers and the open choices | plan | verified | approved 2026-12-09 on the card; the meter's `aria-label` is the new `needs_line` key |
| 11 | the existing `pick` help names the clearing, so `--describe`'s golden and the web tools fixture changed | build | acted | one clause in `pick_parts.py`'s `--pick` help; `parts-describe-ok.txt` and `screens/tests/fixtures/web-tools.json` rewritten on purpose |
| 12 | five older rows of `p97-picks.json` and `p97-picks-detail.json` held lines this change rewrote | build | acted | their `find` text follows the new lines (`if written:`, `"written": written,`, `cleared + [`, the aside filter); `mutate.py --anchors` finds every anchor once |
| 13 | `docs/guide/journey/recorded-run.md` still shows the old third gloss line | build | rejected | it is the recorded output of a dated run (spark 0.7.0), not a claim about today's words |
| 14 | the Chrome look of the page against the board `ViewerWebKeptPickP1731Proposed` (the kept line, the fold closed and open, a project with no transcript) | plan step 6 | acted | spark-artifact's look in Chrome passed; its two choices are rows 21 and 22 |
| 15 | the Built canvas artboard and the Miro story map | plan | raised | to spark-main after the merge, outside this PR |
| 16 | the rows were proved by `--anchors` only; their tests were not run row by row | build | raised | to the sweep, which runs the new rows |
| 17 | drop "(P1731)" from the `--pick` help | lens point 1 | rejected | the help cites its cards, as the other clauses of `parts.py`'s help do |
| 18 | `PickPlan` is built twice on a written pick | lens point 2 | rejected | the lens marks it optional; the second build is one call on the same small needs file, and it changes no answer |
| 19 | a long line at `needs.py` 542 | lens point 3 | acted | split into a comment and two lines; the `p97-picks-detail` row on that line follows them, and `--anchors` finds it once |
| 20 | the refuter on the branch: F1, F2 and F4 are no risk; F3, F6 and F7 are correct; its point 6 is that a test comment named more than the test checks | refuter | acted | the comment names only what the test checks (commit "the test comment names only what the test checks") |
| 21 | the page says "3 picks: 1 from the store (3 owned)", the board draws "3 picks. 1 was known to spark before this project. You own 3." | Chrome look | acted | the PO's answer on #2464, "The board's words": `run_cost.picks_line` says the board's sentence for the CLI and the page; the whole line ends "You own 3 — <the work half>"; the gloss line now explains "known to spark before this project"; `test_cost.py`, the could-not-run golden, the p934 fixture and `needs_view.test.ts` follow, and a new test and mutation row 14 pin "1 was". `recorded-run.md` keeps its dated output (row 13). The `--tally` help still defines the data key `from_store` |
| 22 | the "Kept: ..." line goes after a browser reload | Chrome look | closed | the PO's answer on #2464, "Accept as built"; spark-artifact marks the board |
| 23 | `docs/guide/commands.md` still glossed "from the store" and "owned" as the cost line's words | refuter on fc9121ca9 | acted | the two bullets say "known to spark before this project" and "You own" |
| 24 | the new test sat above `TheCostLineTest`'s docstring | refuter on fc9121ca9 | acted | moved below it |
