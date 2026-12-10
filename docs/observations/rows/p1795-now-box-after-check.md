# P1795: the NOW box names the design checks' problem and the next step: rows

Card: [P1795 #2563](https://github.com/xmejkal/spark/issues/2563). The PO approved the board
ViewerWebHomeCheckProblemsP1795Proposed on 2026-12-09: the line names the part, and its next step is P1790's Check the design button. Rows 1 to 6 are
the plan refuter's findings, rows 7 and 18 are raised, rows 8 to 11 and 12 to 16 the test expectations and the golden that changed on purpose. This file holds the acted, raised and
rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | no check gives a part as data, so the record cannot keep it | plan refuter | acted | a `parts` list beside `fixes`: vendor-truth fills it with the board, the rules check with the component of a floating input, every other problem has none and is named by the check's page name; the record keeps `problems`, `first_part` and `first_check` (`check_design.problem_data`); `test_check_all.py` "P1795" tests and a mutation row hold it |
| 2 | the board's example "no cached pin header" is a refusal, which is could-not-run, and this card leaves that status alone | plan refuter | acted | the build and its tests use a floating input and a vendor-style problem; the could-not-run home line is the card of row 7 |
| 3 | the ask must follow the count (it, them) | plan refuter | acted | `DESIGN_PROBLEM_NOW` and `DESIGN_FIX_ASK_NOW` are (one, several) pairs chosen by the count; `TheDesignNowLineTest` holds one, three and unnamed, and a mutation row holds the count |
| 4 | "Press Check the design" only where the free steps are given | plan refuter | acted | `guide.gives_free_steps` is the one rule of `simulate_steps` and of the page's press ask; with no sim files, or a failed run, the line asks Claude; `test_the_line_does_not_say_press_where_the_free_steps_are_not_given_P1795` and a mutation row hold it |
| 5 | docs and help beside the ones the plan named | plan refuter | acted | `scripts/flow.py` (`--help`), `docs/guide/agents/flow.md` (two places), `json.md`, `words.md`, `journey/checks.md` and the comment in `guide.py` say the problem line |
| 6 | a firmware that changed after its checks passed must bring Check the design back first | plan refuter | acted | `test_firmware_changed_after_its_checks_passed_brings_the_design_step_back_first_P1795` |
| 7 | a current could-not-run record still gives the home no line, so a refusal such as "no cached pin header" is not named | plan refuter | raised | card [P1827 #2607](https://github.com/xmejkal/spark/issues/2607) (spark-main) |
| 8 | `test_a_current_record_is_no_text_at_any_status` listed problems among the statuses that give no text | test change | acted | renamed `test_a_current_record_is_no_text_unless_it_found_problems`: ok and could-not-run stay None; the contract changes on purpose (P1341's rule), a problems record names its problem |
| 9 | `test_a_current_record_of_problems_gives_null_and_the_build_row_still_says_it` expected `design_checks` null | test change | acted | renamed; it expects the unnamed line, because its record keeps no data; the build row's assertion is unchanged |
| 10 | `test_a_simulate_with_no_sim_files_names_the_build_in_its_sentence_and_its_step` expected the page line to press Check the design | test change | acted | it expects the Claude ask (`DESIGN_NOW_PAGE`), because the build is that step, not Check the design (row 4); and `test_after_a_problem_the_firmware_step_comes_first_and_the_design_step_is_gone_P1790` is replaced by the P1795 tests, since after a problem Check the design stays first until the free checks pass (the PO's answer) |
| 11 | the golden `tests/golden-checks/check-all-problems-floating-input.json` differs from today's output | golden change | acted | the diff is the new `parts` key only: `"parts": []` on the vendor-truth result and `"parts": ["TactileButton"]` on the rules result, the component of its floating input (row 1); no other line moved, and it was accepted with `SPARK_ACCEPT=check-all` |
| 12 | a problem with no part named the check's page title as a place ("in The board obeys physics") | lens | acted | only the fallback is wrapped: `in the check "<name>"`, one and several (`CHECK_PLACE`); `test_checks_reading.py` pins both |
| 13 | a problems record on a firmware or deploy NOW must ask Claude, not press | lens | acted | `test_a_problems_record_on_a_firmware_or_deploy_now_asks_claude_not_the_button_P1795` |
| 14 | `show_flow.py` and the module docstring of `checks_reading.py` still said no current record, or at any status | lens | acted | both say a current record of problems while the free checks have not passed (P1795) |
| 15 | mutation rows 1 and 5 of `p1341-now-design-checks.json` cite the renamed test | refuter | acted | both cite `test_a_current_record_is_no_text_unless_it_found_problems`, and row 1 is named for an ok or a stopped record |
| 16 | `IMAGE_OLDER_NOW` on the page names fixed steps, so NEXT and the button disagree after this card | Chrome look | acted | `page_words.py`: "Use the button below, one step at a time, until the image is made again."; no test or golden pinned the sentence, so no writer was needed |
| 17 | `DESIGN_FIX_ASK_NOW` wording | lens | rejected | the words are the PO's board words |
| 18 | only floating-input and vendor-truth name a part | lens | raised | a comment on P1827 #2607 |

Seven mutation rows of earlier cards (P1034, P1341, P1733, P1790) were re-anchored to the moved lines (`gives_free_steps`, `design_step_first` and the `pressed` rule); each was run by hand and is killed.
