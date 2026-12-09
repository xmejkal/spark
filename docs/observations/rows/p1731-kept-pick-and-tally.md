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
| 14 | the Chrome look of the page against the board `ViewerWebKeptPickP1731Proposed` (the kept line, the fold closed and open, a project with no transcript) | plan step 6 | raised | to spark-artifact's look before the PR; a gap it finds gets its card. Not done here |
| 15 | the Built canvas artboard and the Miro story map | plan | raised | to spark-main after the merge, outside this PR |
| 16 | the rows were proved by `--anchors` only; their tests were not run row by row | build | raised | to the sweep, which runs the new rows |
