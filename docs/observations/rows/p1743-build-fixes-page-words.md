# P1743: on `--web`, each fix of the build screen says what the maker does there, in page words: rows

Card: [P1743 #2480](https://github.com/xmejkal/spark/issues/2480). The plan was written by the plan writer (Opus) and
revised by the plan refuter (Opus) and the plan lens (everyday model). Rows 1 to 8 are the plan council's, rows 9 to 11 the plan's, and rows 12 on the
build's. This file holds the acted, raised and rejected findings only.

- Verdicts: acted (fixed in the PR), raised (a card or a decision, named in its row), rejected (with its reason).
- Source of each row: the plan's refuter and lens, then the build.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the field that carries the id is `part_id`, not `subject` (`subject` already means `Finding.subject`) | plan lens | acted | `DesignError.part_id` and `Stage.part_id`; `patterns-and-names.md` says `line_on_page` is the copyable command |
| 2 | `loader.record` re-codes `NO_SUCH_PART` as `part_unusable`, so only a field keeps the id; `loader.py` must import `sourcing_codes` | plan refuter | acted | `loader.py` imports it; test_build_service has the id test and the contract-broken test (None) |
| 3 | no new module: `stage_words` goes beside the Operation, the fallback sentence in `page_words.py`, which never imports `build_board` | plan refuter | acted | `build_board.stage_words`; `page_words.STOPPED_FIX_ON_PAGE`, read by its own NOW sentence, bytes unchanged |
| 4 | the research line quotes the id, as `find_offers.py` does | plan refuter, plan lens | acted | `/spark:research "<id>"`; an id that is not a plain slug gets the fallback (row 13) |
| 5 | the refusal paragraph is hidden only when its code is a failed row's code; a `write_running` stays | plan refuter, plan lens | acted | `build_view.ts`; bun test "a write_running refusal still shows over an earlier build's fix rows" |
| 6 | the missing-fact list is a comprehension; write a loop | plan refuter | acted | `missing_facts.list_missing_facts` is a loop with the sentence filled once |
| 7 | the research words say where to paste the line | plan lens | acted | "Open Claude Code in this project, paste this line and press Enter. Claude names the token cost before it starts." |
| 8 | the fallback leaves the other stopped stages' `detail` in chat words on `--web` | plan lens | raised | card P1832 (filed by the lane on 2026-12-10); not built here |
| 9 | the developer mode on `--web` still draws the Findings in the chat's words (the Finding has no `on_page`) | plan, choice 2 | rejected | dropped because the developer mode is the chat's words by design; named in the PR |
| 10 | the App (Claude Desktop) is not `--web`: `for_host` returns its envelope unchanged, and it has no `/progress` | plan, Risks | rejected | dropped because the App keeps the chat words as before, so it is no regression |
| 11 | the contract of `check_spine.py --json` gains the siblings `fix_on_page`, `detail_on_page`, `line_on_page` on a stopped row, and `sentence_on_page` and `fix_on_page` on each `missing_facts` item | plan step 3 | acted | `test_json_contracts` key list changed on the card's order: `["code", "fix", "sentence", "subject"]` to `["code", "fix", "fix_on_page", "sentence", "sentence_on_page", "subject"]`; json.md says it |
| 12 | the stage fixes are drawn once from the rows at paint (the server's rows, else the answer's or the error envelope's), and not again by a poll | build | acted | a failed build's error envelope holds the same rows, so the last poll adds nothing; fewer parts than the plan's `fixBox` redraw |
| 13 | an id with a newline, a space or `../` also breaks the copy line, and `loader.requested_parts` does not check a bare string id | review, refuter | acted | `build_board.PLAIN_ID`, `re.fullmatch`; `test_an_id_that_is_not_a_plain_slug_gets_no_line` (quote, newline, space, `../x`); mutation rows 3 and 12 |
| 14 | the fix box and the missing-facts list each add a `build-then` paragraph, so it can show twice | review, refuter | acted | `build_view.ts` adds it once after both blocks; bun test "once, after both blocks"; mutation rows 13 and 14 |
| 15 | "Or measure it on the bench." brings a word the maker has not met | review, refuter | acted | `FIX_ON_PAGE` says "Or measure it with a multimeter."; `test_missing_facts` pins it; no fixture or golden held it |
| 16 | `part_id` is a field name that needs one line in the names page | review, refuter | acted | `patterns-and-names.md` says `part_id` is the id of the part with no record, never `subject` |
| 17 | the Chrome look of the page (frames in spark-looks, 2026-12-10) passed apart from one thing | coordinator, Chrome look | acted | see row 18 |
| 18 | a missing fact's sentence and fix join with no full stop on `--web` | coordinator, Chrome look | acted | `build_view.ts` ends the sentence with a full stop in the one place that joins them; bun test pins it; mutation row 15 |
| 19 | the lens's "Open Claude Code..." for `STOPPED_FIX_ON_PAGE` | review, lens | rejected | dropped because it keeps the same bytes as `BUILD_PARTIAL_NOW`, by the plan |
| 20 | the plan lens's claim that ids are validated slugs | review, plan lens | rejected | dropped because row 13 is the evidence: `loader.requested_parts` checks no bare string id |
| 21 | the kept `pins.py` row repeats the chat reason on the page | review | raised | a comment on card P1832 [#2619](https://github.com/xmejkal/spark/issues/2619) (already posted) |
| 22 | the home and files-table words and the 375 px table column, seen in the Chrome look | coordinator, Chrome look | raised | a comment on card P1832 [#2619](https://github.com/xmejkal/spark/issues/2619) (the coordinator posts it) |
| 23 | the second Chrome look (frames 7 to 9) passed apart from one thing | coordinator, Chrome look | acted | see row 24 |
| 24 | "Then press Build again." sat below the Build again button, because the missing-facts list was drawn after the buttons | coordinator, Chrome look | acted | `build_view.ts` draws the missing facts and then the then-line before the buttons; bun test "the then-line comes before the Build again button"; mutation row 16 |
| 25 | the chip of a stopped stage shows the whole "no part called 'A B'. available: ..." id list | coordinator, Chrome look | raised | a comment on card P1832 [#2619](https://github.com/xmejkal/spark/issues/2619) (the coordinator posts it) |
